// Package smsraw is the Go-only part of the SMS raw copy: copy the chosen threads into new per-run tables in the SurrealDB analysis
// database (analysis/main; SBV's own table shapes), putting each attachment file into the cell's Surreal bucket. Every read (sources, runs, rows, attachments) is a plain lookup in the platform API
// (server/api/sms_routes.py), not here.
//
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21; Matt: "table is the run, index key is row id").
// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C; Matt 13:10: the copy puts each attachment into B2 with
// the worker's B2 client; superseded 15:06 by Matt: "a direct connection and then a simple Surreal command").
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-299/21, Matt "Go" 16:49): analysis/main from shared variables; each
// attachment is a Surreal file put into the cell's bucket; the row holds the file pointer.
// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-21; Matt 19:01 "we use sql light as rthe cache", 21:21 "Skip
// decoding pictures"): SBV reads each backup once into an SQLite cache under CacheRoot; a copy publishes the chosen threads
// from it and decodes only their pictures, from byte ranges of the same pinned B2 version, into
// <package folder>/attachments/<thread>/.
// The copy workflow queries saved thread decisions before publishing Matt's raw rows.
package smsraw

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"github.com/surrealdb/surrealdb.go/v2"
	"io"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
	"github.com/lowcarbdev/sbv/pkg/smsaddress"
	"golang.org/x/sync/semaphore"
)

var backupName = regexp.MustCompile(Names.BackupPattern)

// cellName is a cell id, which is also the name of its Surreal bucket.
var cellName = regexp.MustCompile(`^ctr_[0-9a-f]+$`)

// ErrNotFound is an unknown source.
var ErrNotFound = errors.New("not found")

// S3 is the object-store seam (the engine's B2 client satisfies it).
type S3 interface {
	GetObject(ctx context.Context, in *s3.GetObjectInput, opts ...func(*s3.Options)) (*s3.GetObjectOutput, error)
}

// Config is everything the service needs; the only secret is the Surreal login.
type Config struct {
	Scheme    string // provider scheme of the configured source store
	Bucket    string // source bucket or Drive root alias
	Surreal   rawcopy.Target
	CacheRoot string // folder of the SMS caches, one SQLite file per backup (SMSRAW_CACHE_ROOT)
}

// Service runs the scan and the copy.
type Service struct {
	cfg        Config
	s3         S3
	session    *analysisSession
	cacheLocks sync.Map // exact local cache path to its lease
}

// New builds the service.
func New(cfg Config, store S3) (*Service, error) {
	if store == nil || cfg.Scheme == "" || cfg.Bucket == "" || cfg.Surreal.URL == "" || cfg.Surreal.Namespace == "" || cfg.Surreal.Database == "" {
		return nil, errors.New("smsraw: scheme, bucket, surreal target (url, namespace, database) and object store are required")
	}
	// The shared SURREAL_ANALYSIS_URL is the websocket form (ws://host:port/rpc); the copy talks HTTP to the same
	// host and port, whose SQL endpoint is at the root (/sql), so only the scheme and host are kept.
	u, err := url.Parse(strings.NewReplacer("wss://", "https://", "ws://", "http://").Replace(strings.TrimSpace(cfg.Surreal.URL)))
	if err != nil || u.Host == "" {
		return nil, fmt.Errorf("smsraw: surreal url %q is not a URL", cfg.Surreal.URL)
	}
	cfg.Surreal.URL = u.Scheme + "://" + u.Host
	return &Service{cfg: cfg, s3: store, session: &analysisSession{target: cfg.Surreal}}, nil
}

// keyOf turns a source_id (the B2 key, base64url) back into the key; anything that is not an SMS backup is not found.
func keyOf(id string) (string, error) {
	b, err := base64.RawURLEncoding.DecodeString(id)
	if err != nil || !backupName.MatchString(string(b)) || strings.Contains(string(b), "..") {
		return "", ErrNotFound
	}
	return string(b), nil
}

// query runs SurrealQL on the analysis database and returns the result of every statement.
// A worker shares one authenticated SDK session across its per-Package stores.
// Only connection setup is serialized. Never replay a possibly committed query.
type analysisSession struct {
	mu     sync.Mutex
	target rawcopy.Target
	db     *surrealdb.DB
}

func (a *analysisSession) open(ctx context.Context) (*surrealdb.DB, error) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.db != nil {
		return a.db, nil
	}
	t := a.target
	u, err := url.Parse(t.URL)
	if err != nil {
		return nil, err
	}
	switch u.Scheme {
	case "https":
		u.Scheme = "wss"
	case "http":
		u.Scheme = "ws"
	}
	if u.Path == "" || u.Path == "/" {
		u.Path = "/rpc"
	}
	db, err := surrealdb.FromEndpointURLString(ctx, u.String())
	if err != nil {
		return nil, err
	}
	if _, err = db.SignIn(ctx, &surrealdb.Auth{Username: t.User, Password: t.Pass}); err == nil {
		err = db.Use(ctx, t.Namespace, t.Database)
	}
	if err != nil {
		_ = db.Close(ctx)
		return nil, err
	}
	a.db = db
	return db, nil
}

func (a *analysisSession) close(db *surrealdb.DB) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.db != nil && (db == nil || a.db == db) {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = a.db.Close(ctx)
		a.db = nil
	}
}

func (s *Service) query(ctx context.Context, q string) ([]json.RawMessage, error) {
	db, err := s.session.open(ctx)
	if err != nil {
		return nil, err
	}
	result, err := surrealdb.Query[any](ctx, db, q, nil)
	if err != nil {
		if result == nil && ctx.Err() == nil {
			s.session.close(db)
		}
		return nil, err
	}
	rows := make([]json.RawMessage, len(*result))
	for i, row := range *result {
		if row.Error != nil {
			return nil, row.Error
		}
		rows[i], err = json.Marshal(row.Result)
		if err != nil {
			return nil, err
		}
	}
	return rows, nil
}

func lit(v any) string { b, _ := json.Marshal(v); return string(b) }

func (s *Service) sourceAddress(key string) string {
	return s.cfg.Scheme + ":" + s.cfg.Bucket + "/" + key
}

func (s *Service) open(ctx context.Context, key, version string, size int64) (io.ReadCloser, error) {
	if version == "" || version == "null" || size <= 0 {
		return nil, errors.New("SMS copy requires a pinned source version and size")
	}
	o, err := s.s3.GetObject(ctx, &s3.GetObjectInput{
		Bucket: aws.String(s.cfg.Bucket), Key: aws.String(key), VersionId: aws.String(version),
	})
	if err != nil {
		return nil, fmt.Errorf("open %s: %w", key, err)
	}
	if aws.ToString(o.VersionId) != version || aws.ToInt64(o.ContentLength) != size {
		o.Body.Close()
		return nil, fmt.Errorf("open %s: source response did not match the pinned version and size", key)
	}
	return &sizedSource{ReadCloser: o.Body, size: size}, nil
}

type sizedSource struct {
	io.ReadCloser
	size, read int64
}

func (r *sizedSource) Read(p []byte) (int, error) {
	n, err := r.ReadCloser.Read(p)
	r.read += int64(n)
	if r.read > r.size || (err == io.EOF && r.read != r.size) {
		return n, fmt.Errorf("SMS source returned %d bytes, expected %d: %w", r.read, r.size, io.ErrUnexpectedEOF)
	}
	return n, err
}

// Started is what POST /runs returns. The copy runs on as its own workflow; read the run for progress and final counts.
type Started struct {
	RunID  string         `json:"run_id"`
	Status string         `json:"status"`
	Counts map[string]int `json:"counts"`
	Tables []string       `json:"tables"`
}

// Prepared is a run ready to copy: what POST /runs answers, plus the source key and the copy options (which carry the cell).
type Prepared struct {
	CleanupActor   string          `json:"cleanup_actor,omitempty"`
	Started        Started         `json:"started"`
	Key            string          `json:"key"`
	ReadKey        string          `json:"read_key,omitempty"`
	VersionID      string          `json:"version_id"`
	Options        rawcopy.Options `json:"options"`
	UseKeptThreads bool            `json:"use_kept_threads,omitempty"`
	SourceStore    *SourceStore    `json:"source_store,omitempty"`

	MessageIndexQueue string `json:"message_index_queue,omitempty"`
}

// Prepare validates the request, mints the run id and builds the copy options without writing any records.
func (s *Service) Prepare(r StartRequest) (*Prepared, error) {
	key, err := keyOf(r.SourceID)
	if err != nil {
		return nil, err
	}
	readKey, err := resolveReadKey(key, r.ReadKey)
	if err != nil {
		return nil, err
	}
	if r.UseKeptThreads == (len(r.ThreadKeys) > 0) {
		return nil, errors.New("provide thread_keys or request saved Keep threads")
	}
	if !cellName.MatchString(r.CellID) {
		return nil, fmt.Errorf("cell_id %q is not a cell id (ctr_...)", r.CellID)
	}
	if r.VersionID == "" || r.VersionID == "null" || r.SourceSize <= 0 {
		return nil, errors.New("SMS copy requires a pinned source version and size")
	}
	buf := make([]byte, 6)
	_, _ = rand.Read(buf)
	run := "run_" + hex.EncodeToString(buf)
	rawTable := Names.RawTable
	if holderTable := Names.HolderRawTables[r.BackupHolder]; holderTable != "" {
		rawTable = holderTable
	}
	if r.UseKeptThreads && r.BackupHolder != "matt" {
		return nil, errors.New("saved Keep threads are only available for Matt's SMS table")
	}
	extra := map[string]interface{}{"cell_id": r.CellID, "source_b2_version_id": r.VersionID}
	if r.SourceStore != nil && r.SourceStore.Pin != nil {
		extra["vault_source"] = r.SourceStore.Pin
		extra["package_dir"] = path.Base(path.Dir(key)) + "/"
		extra["source_file_size"] = r.SourceSize
	}
	if readKey != key {
		extra["source_read_key"] = readKey
	}
	if r.BackupHolder != "" {
		extra["backup_holder"] = r.BackupHolder
	}
	opts := rawcopy.Options{RawTable: rawTable, RunID: run, Filename: path.Base(key), B2Address: s.sourceAddress(key),
		Threads: r.ThreadKeys, Own: ownLines(r.OwnLines), FileSize: r.SourceSize,
		AttachmentBucket: r.CellID, AttachmentDir: path.Base(path.Dir(key)) + "/attachments/",
		Extra: extra}
	preparedReadKey := ""
	if readKey != key {
		preparedReadKey = readKey
	}
	return &Prepared{Key: key, ReadKey: preparedReadKey, VersionID: r.VersionID, Options: opts, UseKeptThreads: r.UseKeptThreads, CleanupActor: r.CleanupActor, SourceStore: r.SourceStore, Started: Started{RunID: run, Status: "running", Counts: map[string]int{"messages": 0, "attachments": 0},
		Tables: []string{rawTable}}}, nil
}

// Processed is what Process answers: the backup is cached and its thread list is in the package.
type Processed struct {
	SourceID    string         `json:"source_id"`
	CellID      string         `json:"cell_id"`
	Package     string         `json:"package"`
	ThreadIndex string         `json:"thread_index"` // key inside the cell bucket: <package>/.PACK/threads.json
	Threads     int            `json:"threads"`
	VersionID   string         `json:"source_b2_version_id"`
	Native      *NativeReceipt `json:"native,omitempty"`
}

// Process is the SMS package's Process step: SBV reads the backup once into its SQLite cache (pictures left in the file)
// and the thread list is written to <package>/.PACK/threads.json in the cell's bucket.
// An approved native source uses the same workflow to persist the selected native RAW thread.
func (s *Service) Process(ctx context.Context, r ProcessRequest) (*Processed, error) {
	if r.Native != nil {
		return s.processNative(ctx, r)
	}
	key, err := keyOf(r.SourceID)
	if err != nil {
		return nil, err
	}
	readKey, err := resolveReadKey(key, r.ReadKey)
	if err != nil {
		return nil, err
	}
	if !cellName.MatchString(r.CellID) {
		return nil, fmt.Errorf("cell_id %q is not a cell id (ctr_...)", r.CellID)
	}
	cache, release, err := s.acquireCache(ctx, key, readKey, r.VersionID, r.SourceSize, ownLines(r.OwnLines))
	if err != nil {
		return nil, err
	}
	defer release()
	pkg := path.Base(path.Dir(key))
	n, err := rawcopy.WriteThreadIndex(cache, s.cfg.Surreal, r.CellID, pkg, s.artifactWriter(ctx, key))
	if err != nil {
		return nil, err
	}
	return &Processed{SourceID: r.SourceID, CellID: r.CellID, Package: pkg, ThreadIndex: pkg + "/.PACK/threads.json", Threads: n, VersionID: r.VersionID}, nil
}

func ownLines(values []string) []string {
	lines := make([]string, 0, len(values))
	for _, value := range values {
		if line := smsaddress.Party(value); line != "" {
			lines = append(lines, line)
		}
	}
	slices.Sort(lines)
	return slices.Compact(lines)
}

// resolveReadKey permits the logical source key or its one approved repaired sibling.
func resolveReadKey(key, requested string) (string, error) {
	if requested == "" || requested == key {
		return key, nil
	}
	repaired := strings.TrimSuffix(key, ".xml") + ".repaired.xml"
	if requested != repaired {
		return "", errors.New("read_key must be the logical source key or its repaired sibling")
	}
	return requested, nil
}

// acquireCache keeps an exact source version and grouping available until its consumer finishes.
func (s *Service) acquireCache(ctx context.Context, key, readKey, version string, size int64, lines []string) (string, func(), error) {
	if s.cfg.CacheRoot == "" {
		return "", nil, errors.New("SMS cache needs SMSRAW_CACHE_ROOT")
	}
	want := s.sourceAddress(key) + "@" + version
	cacheIdentity := lit(want) + lit(lines)
	if readKey != key {
		cacheIdentity += lit(readKey)
	}
	cacheID := sha256.Sum256([]byte(cacheIdentity))
	cache := filepath.Join(s.cfg.CacheRoot, path.Base(key)+"-"+hex.EncodeToString(cacheID[:])+".sqlite")
	value, _ := s.cacheLocks.LoadOrStore(cache, semaphore.NewWeighted(1))
	lock := value.(*semaphore.Weighted)
	if err := lock.Acquire(ctx, 1); err != nil {
		return "", nil, err
	}
	release := func() { lock.Release(1) }
	if source, err := rawcopy.CacheSource(cache); err == nil && source == want {
		return cache, release, nil
	}
	body, err := s.open(ctx, readKey, version, size)
	if err != nil {
		release()
		return "", nil, err
	}
	defer body.Close()
	if _, err := rawcopy.Cache(body, cache, rawcopy.CacheOptions{Filename: path.Base(key), Own: lines, Source: want}); err != nil {
		release()
		return "", nil, fmt.Errorf("cache %s: %w", readKey, err)
	}
	return cache, release, nil
}

// openRange opens n bytes at offset of the pinned source version: where one picture's base64 sits.
func (s *Service) openRange(ctx context.Context, key, version string) rawcopy.RangeOpener {
	return func(offset, n int64) (io.ReadCloser, error) {
		if n <= 0 {
			return io.NopCloser(strings.NewReader("")), nil
		}
		o, err := s.s3.GetObject(ctx, &s3.GetObjectInput{Bucket: aws.String(s.cfg.Bucket), Key: aws.String(key),
			VersionId: aws.String(version), Range: aws.String(fmt.Sprintf("bytes=%d-%d", offset, offset+n-1))})
		if err != nil {
			return nil, fmt.Errorf("open %s bytes %d+%d: %w", key, offset, n, err)
		}
		if aws.ToString(o.VersionId) != version || aws.ToInt64(o.ContentLength) != n {
			o.Body.Close()
			return nil, fmt.Errorf("open %s bytes %d+%d: source response did not match the pinned version and length", key, offset, n)
		}
		return o.Body, nil
	}
}

// Copy publishes the chosen threads from the backup's SMS cache (built first when missing) into the run's tables, then
// puts each of their pictures into the cell's bucket at <package folder>/attachments/<thread>/; each attachment row's
// bucket_file is that file's pointer. A failure is also written to the run row.
func (s *Service) Copy(ctx context.Context, p Prepared) error {
	readKey := p.ReadKey
	if readKey == "" { // Temporal histories created before read_key use the logical key.
		readKey = p.Key
	}
	// The run row exists before anything else, so a reader sees the run while the cache is still being built.
	_, _ = s.query(ctx, fmt.Sprintf("UPSERT type::record('run', %s) MERGE object::extend(%s, {run_id: %s, status: 'running', "+
		"source_b2_address: %s, source_file_name: %s, selected_threads: %s, tables: %s, created_at: time::now()});",
		lit(p.Started.RunID), lit(p.Options.Extra), lit(p.Started.RunID), lit(p.Options.B2Address),
		lit(p.Options.Filename), lit(p.Options.Threads), lit(p.Started.Tables)))
	cache, release, err := s.acquireCache(ctx, p.Key, readKey, p.VersionID, p.Options.FileSize, p.Options.Own)
	if err != nil {
		s.fail(context.WithoutCancel(ctx), p.Started.RunID, err)
		return err
	}
	defer release()
	selected, err := s.selectThreads(ctx, cache, p)
	if err != nil {
		s.fail(context.WithoutCancel(ctx), p.Started.RunID, err)
		return err
	}
	if len(selected) == 0 {
		if _, err := s.query(ctx, fmt.Sprintf("UPDATE type::record('run', %s) MERGE {status: 'completed', selected_threads: [], selected_count: 0, rows_added: 0, rows_already_present: 0, attachment_count: 0};", lit(p.Started.RunID))); err != nil {
			return err
		}
		if err := os.Remove(cache); err != nil && !errors.Is(err, os.ErrNotExist) {
			return fmt.Errorf("raw copy completed, but the SQLite cache could not be flushed: %w", err)
		}
		_, err := s.query(ctx, fmt.Sprintf("UPDATE type::record('run', %s) SET cache_flushed_at = time::now();", lit(p.Started.RunID)))
		if err != nil {
			return err
		}
		return retireDuplicate(ctx, p)
	}
	p.Options.Threads = selected
	p.Options.ArtifactWriter = s.artifactWriter(ctx, p.Key)
	if p.Options.ArtifactWriter == nil {
		return errors.New("no Cell artifact publisher")
	}
	summary, err := rawcopy.Publish(cache, s.cfg.Surreal, p.Options, s.openRange(ctx, readKey, p.VersionID))
	if err != nil {
		s.fail(context.WithoutCancel(ctx), p.Started.RunID, err)
		return err
	}
	if summary == nil {
		err := errors.New("SMS raw publish returned no receipt")
		s.fail(context.WithoutCancel(ctx), p.Started.RunID, err)
		return err
	}
	if err := os.Remove(cache); err != nil && !errors.Is(err, os.ErrNotExist) {
		return fmt.Errorf("raw copy completed, but the SQLite cache could not be flushed: %w", err)
	}
	_, err = s.query(ctx, fmt.Sprintf("UPDATE type::record('run', %s) SET cache_flushed_at = time::now();", lit(p.Started.RunID)))
	if err != nil || p.Options.RawTable != Names.RawTable {
		return err
	}
	if p.UseKeptThreads && summary.RowsAdded == 0 {
		return retireDuplicate(ctx, p)
	}
	return s.normalizeKeptThreads(ctx, p.Started.RunID)
}

func retireDuplicate(ctx context.Context, p Prepared) error {
	if p.CleanupActor == "" || !p.UseKeptThreads || p.SourceStore == nil || p.SourceStore.Pin == nil {
		return nil
	}
	_, err := (vaultRequest{Action: "retire_duplicate", Query: p.Started.RunID, Pin: p.SourceStore.Pin,
		Actor: p.CleanupActor, Apply: true}).metadata(ctx)
	return err
}

func (s *Service) artifactWriter(ctx context.Context, sourceKey string) rawcopy.ArtifactWriter {
	store, ok := s.s3.(interface {
		PutArtifact(context.Context, string, string, io.Reader, int64) (string, error)
	})
	if !ok {
		return nil
	}
	prefix := path.Dir(sourceKey)
	pkg := path.Base(prefix) + "/"
	return func(key, mime string, body io.Reader, size int64) (string, error) {
		relative, ok := strings.CutPrefix(key, pkg)
		if !ok || relative == "" {
			return "", errors.New("SMS artifact path is outside the Package")
		}
		version, err := store.PutArtifact(ctx, prefix+"/"+relative, mime, body, size)
		// SBV's version return is reserved for Drive IDs. The vault tracks the
		// Seafile commit under the exact part path and digest in .PACK.
		if s.cfg.Scheme == "seafile" {
			return "", err
		}
		return version, err
	}
}

// fail records a run that could not even start; a run that started records its own failure.
func (s *Service) fail(ctx context.Context, run string, err error) {
	_, _ = s.query(ctx, fmt.Sprintf("UPSERT type::record('run', %s) MERGE {run_id: %s, status: 'failed', error: %s};", lit(run), lit(run), lit(err.Error())))
}
