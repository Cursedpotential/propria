// Package smsraw is the Go-only part of the SMS raw copy: copy the chosen threads into new per-run tables in the SurrealDB analysis
// database (analysis/main; SBV's own table shapes), putting each attachment file into the cell's Surreal bucket. Every read (sources, runs, rows, attachments) is a plain lookup in the platform API
// (server/api/sms_routes.py), not here.
//
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21; Matt: "table is the run, index key is row id").
// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C; Matt 13:10: the copy puts each attachment into B2 with
// the worker's B2 client; superseded 15:06 by Matt: "a direct connection and then a simple Surreal command").
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-299/21, Matt "Go" 16:49): analysis/main from shared variables; each
// attachment is a Surreal file put into the cell's bucket; the row holds the file pointer.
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
	"strings"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
)

var backupName = regexp.MustCompile(`(^|/)sms-[0-9]+\.xml$`)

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
	Bucket  string   // B2 bucket (SOURCE_BUCKET); the source backups are read from it
	Own     []string // the phone's own lines, used only to compute thread keys
	Surreal rawcopy.Target
}

// Service runs the scan and the copy.
type Service struct {
	cfg  Config
	s3   S3
	http *http.Client
}

// New builds the service.
func New(cfg Config, store S3) (*Service, error) {
	if store == nil || cfg.Bucket == "" || cfg.Surreal.URL == "" || cfg.Surreal.Namespace == "" || cfg.Surreal.Database == "" {
		return nil, errors.New("smsraw: bucket, surreal target (url, namespace, database) and object store are required")
	}
	// The shared SURREAL_ANALYSIS_URL is the websocket form (ws://host:port/rpc); the copy talks HTTP to the same
	// host and port, whose SQL endpoint is at the root (/sql), so only the scheme and host are kept.
	u, err := url.Parse(strings.NewReplacer("wss://", "https://", "ws://", "http://").Replace(strings.TrimSpace(cfg.Surreal.URL)))
	if err != nil || u.Host == "" {
		return nil, fmt.Errorf("smsraw: surreal url %q is not a URL", cfg.Surreal.URL)
	}
	cfg.Surreal.URL = u.Scheme + "://" + u.Host
	return &Service{cfg: cfg, s3: store, http: &http.Client{Timeout: 5 * time.Minute}}, nil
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
func (s *Service) query(ctx context.Context, q string) ([]json.RawMessage, error) {
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(s.cfg.Surreal.URL, "/")+"/sql", strings.NewReader(q))
	if err != nil {
		return nil, err
	}
	req.SetBasicAuth(s.cfg.Surreal.User, s.cfg.Surreal.Pass)
	req.Header.Set("Accept", "application/json")
	req.Header.Set("Surreal-NS", s.cfg.Surreal.Namespace)
	req.Header.Set("Surreal-DB", s.cfg.Surreal.Database)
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

// Prepared is a run ready to copy: what POST /runs answers, plus the source key and the copy options (which carry the cell).
type Prepared struct {
	Started Started         `json:"started"`
	Key     string          `json:"key"`
	Options rawcopy.Options `json:"options"`
}

// Prepare checks the source, mints the run id and builds the copy options. Nothing is written. Nothing gates it.
func (s *Service) Prepare(ctx context.Context, id string, threadKeys []string, cellID string) (*Prepared, error) {
	key, err := keyOf(id)
	if err != nil {
		return nil, err
	}
	if len(threadKeys) == 0 {
		return nil, errors.New("thread_keys is empty")
	}
	if !cellName.MatchString(cellID) {
		return nil, fmt.Errorf("cell_id %q is not a cell id (ctr_...)", cellID)
	}
	buf := make([]byte, 6)
	_, _ = rand.Read(buf)
	run := "run_" + hex.EncodeToString(buf)
	opts := rawcopy.Options{RunID: run, Filename: path.Base(key), B2Address: "b2:" + s.cfg.Bucket + "/" + key, Threads: threadKeys, Own: s.cfg.Own,
		AttachmentBucket: cellID, AttachmentDir: path.Base(path.Dir(key)) + "/attachments/" + run + "/", Extra: map[string]interface{}{"cell_id": cellID}}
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

// Copy streams the source file through SBV into the run's tables. Each attachment is put into the cell's bucket at
// <package folder>/attachments/<run_id>/<index>_<name>, and its row's bucket_file is that file's pointer. A failure is also
// written to the run row.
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

// fail records a run that could not even start; a run that started records its own failure.
func (s *Service) fail(ctx context.Context, run string, err error) {
	_, _ = s.query(ctx, fmt.Sprintf("UPSERT type::record('run', %s) MERGE {run_id: %s, status: 'failed', error: %s};", lit(run), lit(run), lit(err.Error())))
}
