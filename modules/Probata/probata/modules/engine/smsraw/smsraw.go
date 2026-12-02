// Package smsraw is the SMS raw copy: list the SMS Backup & Restore files in B2, list a file's threads, copy the chosen threads
// into new per-run tables in SurrealDB analysis/raw (SBV's own table shapes), and read a run back.
//
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21; Matt: "table is the run, index key is row id").
// Nothing here waits on a device, holder, P1 or review. A copy always runs.
package smsraw

import (
	"context"
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"path"
	"regexp"
	"sort"
	"strings"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	v4 "github.com/aws/aws-sdk-go-v2/aws/signer/v4"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
)

var backupName = regexp.MustCompile(`(^|/)sms-[0-9]+\.xml$`)
var runPattern = regexp.MustCompile(`^run_[0-9a-f]{12}$`)

// ErrNotFound is an unknown source or run.
var ErrNotFound = errors.New("not found")

// S3 is the object-store seam (the engine's B2 client satisfies it).
type S3 interface {
	ListObjectsV2(ctx context.Context, in *s3.ListObjectsV2Input, opts ...func(*s3.Options)) (*s3.ListObjectsV2Output, error)
	GetObject(ctx context.Context, in *s3.GetObjectInput, opts ...func(*s3.Options)) (*s3.GetObjectOutput, error)
}

// Config is everything the service needs; the only secret is the Surreal login.
type Config struct {
	Bucket       string   // B2 bucket, for example salem-data
	SourcePrefix string   // where backups live, for example vault/propria-containers/
	Own          []string // the phone's own lines, used only to compute thread keys
	Region       string   // B2 S3 region, for the attachment bucket backend
	Endpoint     string   // B2 S3 endpoint
	Surreal      rawcopy.Target
	LinkTTL      time.Duration // how long an attachment link stays valid (SMSRAW_LINK_SECONDS)
}

// Service serves the raw copy operations.
type Service struct {
	cfg     Config
	s3      S3
	presign Presigner
	http    *http.Client
}

// New builds the service. presign may be nil; then AttachmentLink reports that links are not configured.
func New(cfg Config, store S3, presign Presigner) (*Service, error) {
	if store == nil || cfg.Bucket == "" || cfg.SourcePrefix == "" || cfg.Surreal.URL == "" || cfg.Region == "" || cfg.Endpoint == "" {
		return nil, errors.New("smsraw: bucket, source prefix, region, endpoint, surreal target and object store are required")
	}
	cfg.Surreal.Namespace, cfg.Surreal.Database = "analysis", "raw"
	// The shared SURREAL_ANALYSIS_URL is the websocket form (ws://host:port/rpc); the copy talks HTTP to the same
	// host and port, whose SQL endpoint is at the root (/sql), so only the scheme and host are kept.
	u, err := url.Parse(strings.NewReplacer("wss://", "https://", "ws://", "http://").Replace(strings.TrimSpace(cfg.Surreal.URL)))
	if err != nil || u.Host == "" {
		return nil, fmt.Errorf("smsraw: surreal url %q is not a URL", cfg.Surreal.URL)
	}
	cfg.Surreal.URL = u.Scheme + "://" + u.Host
	return &Service{cfg: cfg, s3: store, presign: presign, http: &http.Client{Timeout: 5 * time.Minute}}, nil
}

// Source is one backup file.
type Source struct {
	SourceID     string `json:"source_id"`
	FileName     string `json:"file_name"`
	B2Address    string `json:"b2_address"`
	Size         int64  `json:"size"`
	MessageCount *int   `json:"message_count"`
}

func sourceID(key string) string { return base64.RawURLEncoding.EncodeToString([]byte(key)) }

func keyOf(id string) (string, error) {
	b, err := base64.RawURLEncoding.DecodeString(id)
	if err != nil || !backupName.MatchString(string(b)) || strings.Contains(string(b), "..") {
		return "", ErrNotFound
	}
	return string(b), nil
}

// query runs SurrealQL on analysis/raw and returns the result of every statement.
func (s *Service) query(ctx context.Context, q string) ([]json.RawMessage, error) {
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(s.cfg.Surreal.URL, "/")+"/sql", strings.NewReader(q))
	if err != nil {
		return nil, err
	}
	req.SetBasicAuth(s.cfg.Surreal.User, s.cfg.Surreal.Pass)
	req.Header.Set("Accept", "application/json")
	req.Header.Set("Surreal-NS", "analysis")
	req.Header.Set("Surreal-DB", "raw")
	resp, err := s.http.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	var out []struct {
		Status string          `json:"status"`
		Result json.RawMessage `json:"result"`
	}
	if err := json.Unmarshal(body, &out); err != nil {
		return nil, fmt.Errorf("surreal %d: %.200s", resp.StatusCode, body)
	}
	res := make([]json.RawMessage, 0, len(out))
	for _, o := range out {
		if o.Status != "OK" {
			return nil, fmt.Errorf("surreal: %.300s", o.Result)
		}
		res = append(res, o.Result)
	}
	return res, nil
}

func lit(v any) string { b, _ := json.Marshal(v); return string(b) }

// Sources lists the SMS backups under the source prefix, with message counts where a scan is cached.
func (s *Service) Sources(ctx context.Context) ([]Source, error) {
	var out []Source
	var token *string
	for {
		page, err := s.s3.ListObjectsV2(ctx, &s3.ListObjectsV2Input{Bucket: aws.String(s.cfg.Bucket), Prefix: aws.String(s.cfg.SourcePrefix), ContinuationToken: token})
		if err != nil {
			return nil, fmt.Errorf("list backups: %w", err)
		}
		for _, o := range page.Contents {
			key := aws.ToString(o.Key)
			if backupName.MatchString(key) {
				out = append(out, Source{SourceID: sourceID(key), FileName: path.Base(key), B2Address: "b2:" + s.cfg.Bucket + "/" + key, Size: aws.ToInt64(o.Size)})
			}
		}
		if !aws.ToBool(page.IsTruncated) {
			break
		}
		token = page.NextContinuationToken
	}
	if r, err := s.query(ctx, "SELECT source_id, claimed_count FROM sms_source;"); err == nil {
		var rows []struct {
			SourceID string `json:"source_id"`
			Claimed  *int   `json:"claimed_count"`
		}
		_ = json.Unmarshal(r[0], &rows)
		counts := map[string]*int{}
		for _, row := range rows {
			counts[row.SourceID] = row.Claimed
		}
		for i := range out {
			out[i].MessageCount = counts[out[i].SourceID]
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].B2Address < out[j].B2Address })
	return out, nil
}

// Thread is one conversation of a source.
type Thread struct {
	ThreadKey    string   `json:"thread_key"`
	Participants []string `json:"participants"`
	Names        []string `json:"names"`
	SMS          int      `json:"sms"`
	MMS          int      `json:"mms"`
	FirstDate    int64    `json:"first_date"`
	LastDate     int64    `json:"last_date"`
}

// Threads lists a source's threads. The first call for a source parses the file once and caches the summary in sms_source.
func (s *Service) Threads(ctx context.Context, id string) ([]Thread, error) {
	key, err := keyOf(id)
	if err != nil {
		return nil, err
	}
	if r, err := s.query(ctx, "SELECT VALUE threads FROM sms_source WHERE source_id = "+lit(id)+";"); err == nil {
		var rows [][]Thread
		if json.Unmarshal(r[0], &rows) == nil && len(rows) == 1 {
			return rows[0], nil
		}
	}
	body, err := s.open(ctx, key)
	if err != nil {
		return nil, err
	}
	defer body.Close()
	res, err := rawcopy.ScanThreads(body, path.Base(key), s.cfg.Own)
	if err != nil {
		return nil, err
	}
	threads := make([]Thread, 0, len(res.Threads))
	for _, t := range res.Threads {
		threads = append(threads, Thread(t))
	}
	row := map[string]any{"source_id": id, "b2_address": "b2:" + s.cfg.Bucket + "/" + key, "claimed_count": res.Claimed,
		"threads": threads, "scanned_at": time.Now().UTC().Format(time.RFC3339)}
	if _, err := s.query(ctx, "UPSERT type::record('sms_source', "+lit(id)+") CONTENT "+lit(row)+";"); err != nil {
		return nil, fmt.Errorf("cache thread summary: %w", err)
	}
	return threads, nil
}

func (s *Service) open(ctx context.Context, key string) (io.ReadCloser, error) {
	o, err := s.s3.GetObject(ctx, &s3.GetObjectInput{Bucket: aws.String(s.cfg.Bucket), Key: aws.String(key)})
	if err != nil {
		return nil, fmt.Errorf("open %s: %w", key, err)
	}
	return o.Body, nil
}

// Started is what POST /runs returns. The copy runs on as its own workflow; read the run for progress and final counts.
type Started struct {
	RunID  string         `json:"run_id"`
	Status string         `json:"status"`
	Counts map[string]int `json:"counts"`
	Tables []string       `json:"tables"`
}

// Prepared is a run ready to copy: what POST /runs answers, plus the source key and the copy options.
type Prepared struct {
	Started Started         `json:"started"`
	Key     string          `json:"key"`
	Options rawcopy.Options `json:"options"`
}

// Prepare checks the source, mints the run id and builds the copy options. Nothing is written. Nothing gates it.
func (s *Service) Prepare(ctx context.Context, id string, threadKeys []string) (*Prepared, error) {
	key, err := keyOf(id)
	if err != nil {
		return nil, err
	}
	if len(threadKeys) == 0 {
		return nil, errors.New("thread_keys is empty")
	}
	buf := make([]byte, 6)
	_, _ = rand.Read(buf)
	run := "run_" + hex.EncodeToString(buf)
	opts := rawcopy.Options{
		RunID: run, Filename: path.Base(key), B2Address: "b2:" + s.cfg.Bucket + "/" + key, Threads: threadKeys, Own: s.cfg.Own,
		AttachmentBackend: s.attachmentBackend(path.Dir(key), run),
	}
	head, err := s.s3.GetObject(ctx, &s3.GetObjectInput{Bucket: aws.String(s.cfg.Bucket), Key: aws.String(key), Range: aws.String("bytes=0-0")})
	if err != nil {
		return nil, fmt.Errorf("open %s: %w", key, err)
	}
	if head.ContentRange != nil {
		if i := strings.LastIndex(*head.ContentRange, "/"); i >= 0 {
			fmt.Sscan((*head.ContentRange)[i+1:], &opts.FileSize)
		}
	}
	head.Body.Close()
	return &Prepared{Key: key, Options: opts, Started: Started{RunID: run, Status: "running", Counts: map[string]int{"messages": 0, "attachments": 0},
		Tables: []string{run, run + "_import_records", run + "_import_attachments", run + "_import_attachment_references"}}}, nil
}

// Copy streams the source file through SBV into the run's tables. A failure is also written to the run row.
func (s *Service) Copy(ctx context.Context, p Prepared) error {
	body, err := s.open(ctx, p.Key)
	if err != nil {
		s.fail(context.WithoutCancel(ctx), p.Started.RunID, err)
		return err
	}
	defer body.Close()
	if _, err := rawcopy.Run(body, s.cfg.Surreal, p.Options); err != nil {
		s.fail(context.WithoutCancel(ctx), p.Started.RunID, err)
		return err
	}
	return nil
}

// attachmentBackend is the SurrealDB bucket backend for one run's attachments: B2 over its S3 endpoint, the key prefix being
// the source file's own package folder (<package>/attachments/<run_id>). The B2 key itself comes from the server's AWS_* env.
func (s *Service) attachmentBackend(packageDir, run string) string {
	host := strings.TrimPrefix(strings.TrimPrefix(s.cfg.Endpoint, "https://"), "http://")
	return fmt.Sprintf("s3://%s/%s?region=%s&prefix=%s", strings.TrimRight(host, "/"), s.cfg.Bucket, s.cfg.Region,
		url.QueryEscape(packageDir+"/attachments/"+run))
}

// fail records a run that could not even start; a run that started records its own failure.
func (s *Service) fail(ctx context.Context, run string, err error) {
	_, _ = s.query(ctx, fmt.Sprintf("UPSERT type::record('run', %s) MERGE {run_id: %s, status: 'failed', error: %s};", lit(run), lit(run), lit(err.Error())))
}

// Runs lists runs, newest first, optionally for one source.
func (s *Service) Runs(ctx context.Context, sourceID string) ([]json.RawMessage, error) {
	q := "SELECT * OMIT id FROM run"
	if sourceID != "" {
		key, err := keyOf(sourceID)
		if err != nil {
			return nil, err
		}
		q += " WHERE source_b2_address = " + lit("b2:"+s.cfg.Bucket+"/"+key)
	}
	r, err := s.query(ctx, q+" ORDER BY created_at DESC;")
	if err != nil {
		return nil, err
	}
	var rows []json.RawMessage
	_ = json.Unmarshal(r[0], &rows)
	return rows, nil
}

// Run reads one run row.
func (s *Service) Run(ctx context.Context, run string) (json.RawMessage, error) {
	if !runPattern.MatchString(run) {
		return nil, ErrNotFound
	}
	r, err := s.query(ctx, "SELECT * OMIT id FROM run WHERE run_id = "+lit(run)+";")
	if err != nil {
		return nil, err
	}
	var rows []json.RawMessage
	_ = json.Unmarshal(r[0], &rows)
	if len(rows) != 1 {
		return nil, ErrNotFound
	}
	return rows[0], nil
}

// Messages pages the run's raw rows in index order. cursor is the last index already read; next is 0 when there are no more.
func (s *Service) Messages(ctx context.Context, run string, cursor, limit int) ([]json.RawMessage, int, error) {
	if !runPattern.MatchString(run) {
		return nil, 0, ErrNotFound
	}
	if limit <= 0 || limit > 1000 {
		limit = 200
	}
	r, err := s.query(ctx, fmt.Sprintf("SELECT record::id(id) AS idx, * OMIT id FROM %s WHERE record::id(id) > %d ORDER BY idx LIMIT %d;", run, cursor, limit))
	if err != nil {
		return nil, 0, err
	}
	var rows []json.RawMessage
	_ = json.Unmarshal(r[0], &rows)
	next := 0
	if len(rows) == limit {
		var last struct {
			Idx int `json:"idx"`
		}
		_ = json.Unmarshal(rows[len(rows)-1], &last)
		next = last.Idx
	}
	return rows, next, nil
}

// Attachment is one attachment row with its link.
type Attachment struct {
	Index        int    `json:"index"`
	MessageIndex int    `json:"message_index"`
	FileName     string `json:"file_name"`
	MIME         string `json:"mime_type"`
	ByteCount    int64  `json:"byte_count"`
	Link         string `json:"link"`
	pointer      string
}

// Attachments lists the run's attachments. message_index is the index of the message row the attachment belongs to.
func (s *Service) Attachments(ctx context.Context, run string) ([]Attachment, error) {
	if !runPattern.MatchString(run) {
		return nil, ErrNotFound
	}
	r, err := s.query(ctx, fmt.Sprintf(`SELECT record::id(id) AS idx, original_name, mime_type, byte_count, <string>stored_path AS ptr,
		(SELECT VALUE record::id(id) FROM %s_import_records WHERE seq = $parent.record_seq LIMIT 1)[0] AS message_index
		FROM %s_import_attachments ORDER BY idx;`, run, run))
	if err != nil {
		return nil, err
	}
	var rows []struct {
		Idx          int    `json:"idx"`
		OriginalName string `json:"original_name"`
		MIME         string `json:"mime_type"`
		ByteCount    int64  `json:"byte_count"`
		Ptr          string `json:"ptr"`
		MessageIndex int    `json:"message_index"`
	}
	if err := json.Unmarshal(r[0], &rows); err != nil {
		return nil, err
	}
	out := make([]Attachment, 0, len(rows))
	for _, row := range rows {
		out = append(out, Attachment{Index: row.Idx, MessageIndex: row.MessageIndex, FileName: row.OriginalName, MIME: row.MIME, ByteCount: row.ByteCount,
			Link: fmt.Sprintf("/v1/sms/runs/%s/attachments/%d/content", run, row.Idx), pointer: row.Ptr})
	}
	return out, nil
}

// Presigner signs a time-limited GET for one object (the engine's B2 client, through s3.NewPresignClient).
type Presigner interface {
	PresignGetObject(ctx context.Context, in *s3.GetObjectInput, opts ...func(*s3.PresignOptions)) (*v4.PresignedHTTPRequest, error)
}

// AttachmentLink is a time-limited URL for one attachment's file in B2, where the run's Surreal bucket keeps it.
// The URL serves the file with the attachment's MIME type and file name.
func (s *Service) AttachmentLink(ctx context.Context, run string, index int) (string, error) {
	if s.presign == nil || s.cfg.LinkTTL <= 0 {
		return "", errors.New("smsraw: attachment links need a presigner and SMSRAW_LINK_SECONDS")
	}
	all, err := s.Attachments(ctx, run)
	if err != nil {
		return "", err
	}
	runRow, err := s.Run(ctx, run)
	if err != nil {
		return "", err
	}
	var meta struct {
		Backend string `json:"attachment_backend"`
	}
	_ = json.Unmarshal(runRow, &meta)
	u, err := url.Parse(meta.Backend)
	if err != nil || meta.Backend == "" {
		return "", ErrNotFound
	}
	for _, a := range all {
		if a.Index != index {
			continue
		}
		// The pointer prints as f"<run>:/<key>"; the object lives at <backend bucket>/<backend prefix>/<key>.
		key := strings.Trim(a.pointer[strings.Index(a.pointer, ":/")+2:], `"'`)
		in := &s3.GetObjectInput{Bucket: aws.String(strings.TrimPrefix(u.Path, "/")), Key: aws.String(u.Query().Get("prefix") + "/" + key),
			ResponseContentType: aws.String(a.MIME), ResponseContentDisposition: aws.String(fmt.Sprintf("inline; filename=%q", a.FileName))}
		req, err := s.presign.PresignGetObject(ctx, in, s3.WithPresignExpires(s.cfg.LinkTTL))
		if err != nil {
			return "", fmt.Errorf("sign attachment link: %w", err)
		}
		return req.URL, nil
	}
	return "", ErrNotFound
}
