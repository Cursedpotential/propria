package internal

// sms_cache.go — the SMS cache: SBV reads a backup once into SQLite, and a thread copy publishes from it.
//
// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-21). Matt, 2026-12-02: "we use sql light as rthe cache" /
// "and extract desired threads froim there to move to raw" (19:01); "The MMS attached. Don't have to come at the
// beginning, they can come at the end" (19:08); "Skip decoding pictures" (21:21).
//
// BuildSMSCache runs the importer once over the whole backup with the surrealSink in cache mode: every record's raw rows
// (SBV's own shapes, the same rows a thread copy publishes) go into cache_row with the record's thread key, and every
// MMS payload stays in the source file, recorded by its byte offset and encoded length. Nothing is decoded. The file is
// written as <path>.partial and renamed only after the importer finished cleanly, so a reader never sees a half cache.
//
// PublishSMSThreads copies the chosen threads from a cache into one run's raw tables in SurrealDB, numbering the rows
// for that run exactly as the original single-pass copy did, and puts each selected thread's pictures into the cell's
// bucket last, decoded from their recorded byte ranges of the same source object.

import (
	"bufio"
	"crypto/sha256"
	"database/sql"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// SMSCacheOptions describes one cache build.
type SMSCacheOptions struct {
	Format   string   // "" = detect
	Filename string   // source file name, for detection and the cache's own record
	Own      []string // the phone's own normalized lines, used only to compute thread keys
	Source   string   // where the bytes came from (b2:<bucket>/<key>@<version>), recorded in cache_meta
}

// SMSCacheSummary is what a finished cache build reports.
type SMSCacheSummary struct {
	Path        string `json:"path"`
	Format      string `json:"format"`
	Claimed     *int   `json:"claimed_count"`
	Encountered int    `json:"encountered_count"`
	Records     int    `json:"record_count"`
	Threads     int    `json:"thread_count"`
	Seconds     int    `json:"seconds"`
}

// SMSThread is one thread of a cache.
type SMSThread struct {
	Key          string   `json:"thread_key"`
	Messages     int      `json:"messages"`
	SMS          int      `json:"sms"`
	MMS          int      `json:"mms"`
	Attachments  int      `json:"attachments"`
	Participants []string `json:"participants"`
	Names        []string `json:"names"`
	FirstDate    int64    `json:"first_date"`
	LastDate     int64    `json:"last_date"`
}

const smsCacheSchema = `PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF;
CREATE TABLE cache_row (
	ordinal INTEGER PRIMARY KEY,
	thread_key TEXT NOT NULL,
	msg_no INTEGER NOT NULL,
	kind TEXT NOT NULL,
	row_data BLOB NOT NULL,
	source_offset INTEGER,
	encoded_len INTEGER,
	original_name TEXT
);
CREATE TABLE cache_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);`

// BuildSMSCache reads one backup into a new SMS cache at path. Inputs: the backup stream, the cache path and options.
// Output: the summary. Effects: writes <path>.partial, renames it to path on success, removes it on failure; writes no
// attachment files.
func BuildSMSCache(r io.Reader, path string, opts SMSCacheOptions) (*SMSCacheSummary, error) {
	br := bufio.NewReaderSize(r, 64<<10)
	var imp Importer
	if opts.Format != "" {
		var ok bool
		if imp, ok = ImporterByFormat(opts.Format); !ok {
			return nil, fmt.Errorf("unknown import format %q", opts.Format)
		}
	} else {
		head, _ := br.Peek(detectPeekBytes)
		if imp = DetectImporter(head, opts.Filename); imp == nil {
			return nil, fmt.Errorf("unable to detect import format for %q", opts.Filename)
		}
	}
	if err := os.MkdirAll(filepath.Dir(path), 0700); err != nil {
		return nil, err
	}
	// A private partial name, so two builds of one backup never write the same file; the rename is atomic.
	partial := fmt.Sprintf("%s.partial-%d", path, time.Now().UnixNano())
	done := false
	defer func() {
		if !done {
			_ = os.Remove(partial)
		}
	}()
	db, err := sql.Open("sqlite3", partial)
	if err != nil {
		return nil, err
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	if _, err := db.Exec(smsCacheSchema); err != nil {
		return nil, fmt.Errorf("create SMS cache: %w", err)
	}
	tx, err := db.Begin()
	if err != nil {
		return nil, err
	}
	defer tx.Rollback()
	// The importer still asks for an artifact folder for its per-record spools; nothing stays in it.
	artDir, err := os.MkdirTemp(filepath.Dir(path), "sbv-cache-spool-")
	if err != nil {
		return nil, err
	}
	defer os.RemoveAll(artDir)
	sink := &surrealSink{stage: tx, cache: true, format: imp.Format(), artDir: artDir,
		own: opts.Own, tstats: map[string]*threadStats{}}
	started := time.Now()
	if err := imp.Run(sink, br); err != nil {
		return nil, err
	}
	if _, err := io.Copy(io.Discard, br); err != nil {
		return nil, fmt.Errorf("finish source read: %w", err)
	}
	claimed := ""
	if sink.claimed != nil {
		claimed = strconv.Itoa(*sink.claimed)
	}
	own, _ := json.Marshal(opts.Own)
	for k, v := range map[string]string{"format": imp.Format(), "filename": opts.Filename, "source": opts.Source,
		"own_lines": string(own), "claimed_count": claimed, "encountered_count": strconv.Itoa(sink.enc),
		"record_count": strconv.Itoa(sink.idx), "built_at": time.Now().UTC().Format(time.RFC3339)} {
		if _, err := tx.Exec("INSERT INTO cache_meta (key, value) VALUES (?, ?)", k, v); err != nil {
			return nil, err
		}
	}
	if _, err := tx.Exec("CREATE INDEX cache_row_thread ON cache_row(thread_key, ordinal)"); err != nil {
		return nil, err
	}
	if err := tx.Commit(); err != nil {
		return nil, err
	}
	if err := db.Close(); err != nil {
		return nil, err
	}
	if err := os.Rename(partial, path); err != nil {
		return nil, err
	}
	done = true
	threads, err := ReadSMSThreads(path)
	if err != nil {
		return nil, err
	}
	return &SMSCacheSummary{Path: path, Format: imp.Format(), Claimed: sink.claimed, Encountered: sink.enc,
		Records: sink.idx, Threads: len(threads), Seconds: int(time.Since(started).Seconds())}, nil
}

func openSMSCache(path string) (*sql.DB, map[string]string, error) {
	if _, err := os.Stat(path); err != nil {
		return nil, nil, err
	}
	u := url.URL{Scheme: "file", Path: path, RawQuery: "mode=ro"}
	db, err := sql.Open("sqlite3", u.String())
	if err != nil {
		return nil, nil, err
	}
	meta := map[string]string{}
	rows, err := db.Query("SELECT key, value FROM cache_meta")
	if err != nil {
		db.Close()
		return nil, nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var k, v string
		if err := rows.Scan(&k, &v); err != nil {
			db.Close()
			return nil, nil, err
		}
		meta[k] = v
	}
	return db, meta, rows.Err()
}

// SMSCacheSource returns the source a finished cache was built from.
func SMSCacheSource(path string) (string, error) {
	db, meta, err := openSMSCache(path)
	if err != nil {
		return "", err
	}
	db.Close()
	return meta["source"], nil
}

// ReadSMSThreads lists a cache's threads with their counts, participants, contact names and date range.
func ReadSMSThreads(path string) ([]SMSThread, error) {
	db, _, err := openSMSCache(path)
	if err != nil {
		return nil, err
	}
	defer db.Close()
	rows, err := db.Query(`SELECT thread_key, kind, row_data FROM cache_row WHERE kind IN ('messages', 'import_attachments') ORDER BY ordinal`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	byKey := map[string]*SMSThread{}
	order := []string{}
	seenP, seenN := map[string]map[string]bool{}, map[string]map[string]bool{}
	for rows.Next() {
		var key, kind string
		var data []byte
		if err := rows.Scan(&key, &kind, &data); err != nil {
			return nil, err
		}
		t := byKey[key]
		if t == nil {
			t = &SMSThread{Key: key, Participants: []string{}, Names: []string{}}
			byKey[key] = t
			order = append(order, key)
			seenP[key], seenN[key] = map[string]bool{}, map[string]bool{}
		}
		if kind == "import_attachments" {
			t.Attachments++
			continue
		}
		var m struct {
			RecordType  int    `json:"record_type"`
			Address     string `json:"address"`
			Date        int64  `json:"date"`
			ContactName string `json:"contact_name"`
		}
		if err := json.Unmarshal(data, &m); err != nil {
			return nil, err
		}
		t.Messages++
		if m.RecordType == 2 {
			t.MMS++
		} else {
			t.SMS++
		}
		if m.Address != "" && !seenP[key][m.Address] {
			seenP[key][m.Address] = true
			t.Participants = append(t.Participants, m.Address)
		}
		if n := strings.TrimSpace(m.ContactName); n != "" && n != "null" && n != "(Unknown)" && !seenN[key][n] {
			seenN[key][n] = true
			t.Names = append(t.Names, n)
		}
		if t.FirstDate == 0 || m.Date < t.FirstDate {
			t.FirstDate = m.Date
		}
		if m.Date > t.LastDate {
			t.LastDate = m.Date
		}
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	out := make([]SMSThread, 0, len(order))
	for _, k := range order {
		out = append(out, *byKey[k])
	}
	return out, nil
}

// RangeOpener opens n bytes at offset of the exact source object the cache was built from.
type RangeOpener func(offset, n int64) (io.ReadCloser, error)

// PublishSMSThreads copies the chosen threads of a cache into one run. Inputs: cache path, SurrealDB target, the run's
// options (RunID, Threads, AttachmentBucket, AttachmentDir = "<package folder>/attachments/", run-row fields) and the
// source range opener. Output: the run summary. Effects: writes the run row and the run's raw tables, then puts each
// selected picture at <AttachmentDir><thread key>/<record seq>_<part>_<name> in the cell's bucket, last.
func PublishSMSThreads(cachePath string, t SurrealTarget, opts SurrealRunOptions, open RangeOpener) (*SurrealRunSummary, error) {
	db, meta, err := openSMSCache(cachePath)
	if err != nil {
		return nil, fmt.Errorf("open SMS cache: %w", err)
	}
	defer db.Close()
	w := &surrealWriter{t: t, client: &http.Client{Timeout: 5 * time.Minute},
		pending: map[string][]json.RawMessage{}, bytes: map[string]int{}}
	format := meta["format"]
	first := mustJSON(map[string]interface{}{"id": opts.RunID, "run_id": opts.RunID, "status": "running",
		"source_file_name": opts.Filename, "source_b2_address": opts.B2Address, "source_file_size": opts.FileSize,
		"selected_threads": opts.Threads, "format": format})
	if err := w.exec("LET $r = " + string(first) + "; UPSERT type::record('run', $r.id) MERGE object::extend($r, {created_at: time::now()});"); err != nil {
		return nil, fmt.Errorf("write run row: %w", err)
	}
	started := time.Now().UTC()
	counts := map[string]int{}
	tstats := map[string]*threadStats{}
	runErr := publishCachedThreads(db, w, opts, open, counts, tstats)
	finished := time.Now().UTC()

	var claimed *int
	if n, err := strconv.Atoi(meta["claimed_count"]); err == nil {
		claimed = &n
	}
	encountered, _ := strconv.Atoi(meta["encountered_count"])
	selected := counts[opts.RunID]
	sum := &SurrealRunSummary{RunID: opts.RunID, Format: format, Claimed: claimed, Encountered: encountered,
		Selected: selected, RowCounts: counts, Started: started, Finished: finished}
	run := map[string]interface{}{
		"id": opts.RunID, "run_id": opts.RunID, "format": format, "source_file_name": opts.Filename,
		"source_b2_address": opts.B2Address, "source_file_size": opts.FileSize,
		"parse_started_at": started.Format(time.RFC3339Nano), "parse_finished_at": finished.Format(time.RFC3339Nano),
		"selected_threads": opts.Threads, "own_lines_used_for_key": opts.Own,
		"row_counts": counts, "claimed_count": claimed, "encountered_count": encountered,
		"selected_count": selected, "source_head": opts.SourceHead, "cache_source": meta["source"],
	}
	threadCounts := map[string]interface{}{}
	for key, ts := range tstats {
		parts := []string{}
		for p := range ts.participants {
			parts = append(parts, p)
		}
		threadCounts[key] = map[string]interface{}{"messages": ts.messages, "sms": ts.sms, "mms": ts.mms,
			"attachments": ts.attachments, "participants": parts}
	}
	run["threads"] = threadCounts
	run["tables"] = []string{opts.RunID, opts.RunID + "_import_records", opts.RunID + "_import_attachments", opts.RunID + "_import_attachment_references"}
	for k, v := range opts.Extra {
		run[k] = v
	}
	run["status"] = "completed"
	if runErr != nil {
		run["status"] = "failed"
		run["error"] = runErr.Error()
		sum.Error = runErr.Error()
	}
	q := "LET $r = " + string(mustJSON(run)) + "; UPSERT type::record('run', $r.id) MERGE object::extend($r, {" +
		"parse_started_at: <datetime>$r.parse_started_at, parse_finished_at: <datetime>$r.parse_finished_at});"
	if err := w.exec(q); err != nil && runErr == nil {
		runErr = fmt.Errorf("write run row: %w", err)
	}
	return sum, runErr
}

type cachedPicture struct {
	row    map[string]interface{}
	offset int64
	length int64
	key    string
}

// publishCachedThreads writes the selected threads' rows, numbered for this run, then their pictures.
func publishCachedThreads(db *sql.DB, w *surrealWriter, opts SurrealRunOptions, open RangeOpener,
	counts map[string]int, tstats map[string]*threadStats) error {
	if len(opts.Threads) == 0 {
		return errors.New("no threads selected")
	}
	holders := strings.TrimSuffix(strings.Repeat("?,", len(opts.Threads)), ",")
	args := make([]interface{}, len(opts.Threads))
	for i, k := range opts.Threads {
		args[i] = k
	}
	rows, err := db.Query(`SELECT thread_key, msg_no, kind, row_data, source_offset, encoded_len, original_name
		FROM cache_row WHERE thread_key IN (`+holders+`) ORDER BY ordinal`, args...)
	if err != nil {
		return err
	}
	defer rows.Close()
	idxOf := map[int]int{}
	idx, attIdx, refIdx := 0, 0, 0
	var pictures []cachedPicture
	for rows.Next() {
		var key, kind, name string
		var msgNo int
		var data []byte
		var off, n sql.NullInt64
		var nameN sql.NullString
		if err := rows.Scan(&key, &msgNo, &kind, &data, &off, &n, &nameN); err != nil {
			return err
		}
		name = nameN.String
		var row map[string]interface{}
		if err := json.Unmarshal(data, &row); err != nil {
			return err
		}
		if _, ok := idxOf[msgNo]; !ok {
			idx++
			idxOf[msgNo] = idx
		}
		ts := tstats[key]
		if ts == nil {
			ts = &threadStats{participants: map[string]bool{}}
			tstats[key] = ts
		}
		table := opts.RunID
		switch kind {
		case "messages":
			row["id"] = idxOf[msgNo]
			ts.messages++
			if rt, _ := row["record_type"].(float64); rt == 2 {
				ts.mms++
			} else {
				ts.sms++
			}
			if a, _ := row["address"].(string); a != "" {
				ts.participants[a] = true
			}
		case "import_records":
			table += "_import_records"
			row["id"] = idxOf[msgNo]
			row["legacy_row_id"] = idxOf[msgNo]
		case "import_attachment_references":
			table += "_import_attachment_references"
			refIdx++
			row["id"] = refIdx
		case "import_attachments":
			table += "_import_attachments"
			attIdx++
			row["id"] = attIdx
			ts.attachments++
			if opts.AttachmentBucket == "" || !off.Valid {
				break
			}
			seq, _ := row["record_seq"].(float64)
			file := unsafeName.ReplaceAllString(filepath.Base(name), "_")
			if file == "" || file == "_" {
				file = "attachment"
			}
			objectKey := fmt.Sprintf("%s%s/%d_%d_%s", opts.AttachmentDir, key, int64(seq), attIdx, file)
			if strings.ContainsAny(opts.AttachmentBucket+objectKey, `"\`) {
				return fmt.Errorf("attachment key %q cannot be written as a file pointer", objectKey)
			}
			pictures = append(pictures, cachedPicture{row: row, offset: off.Int64, length: n.Int64, key: objectKey})
			counts[table]++
			continue
		default:
			return fmt.Errorf("unknown cache row kind %q", kind)
		}
		b, err := json.Marshal(row)
		if err != nil {
			return err
		}
		if err := w.addRaw(table, b); err != nil {
			return err
		}
		counts[table]++
	}
	if err := rows.Err(); err != nil {
		return err
	}
	// Pictures last: decode each from its source range, put it in the cell's bucket, then write its row.
	table := opts.RunID + "_import_attachments"
	for _, p := range pictures {
		size, sum, err := putCachedPicture(w, opts.AttachmentBucket, p, open)
		if err != nil {
			return fmt.Errorf("attachment %q: %w", p.key, err)
		}
		// Decoded now, so the row reads as a full import's would: bytes, hash, not converted.
		p.row["byte_count"], p.row["decoded_hash"], p.row["stored_path"] = size, sum, p.key
		p.row["conversion_status"] = "not_attempted"
		b, err := json.Marshal(p.row)
		if err != nil {
			return err
		}
		ptr := fmt.Sprintf(`f"%s:/%s"`, opts.AttachmentBucket, p.key)
		if err := w.addRaw(table, append(b[:len(b)-1], []byte(`,"bucket_file":`+ptr+`}`)...)); err != nil {
			return err
		}
	}
	if err := w.flushAll(); err != nil {
		return err
	}
	for name, count := range counts {
		q := fmt.Sprintf("IF ((SELECT VALUE count() FROM %s GROUP ALL)[0] ?? 0) != %d { THROW %q };",
			name, count, "Published row count differs from the SMS cache: "+name)
		if err := w.exec(q); err != nil {
			return err
		}
	}
	return nil
}

// putCachedPicture decodes one payload from its source range into a temporary file and puts it in the bucket.
func putCachedPicture(w *surrealWriter, bucket string, p cachedPicture, open RangeOpener) (int64, string, error) {
	src, err := open(p.offset, p.length)
	if err != nil {
		return 0, "", err
	}
	defer src.Close()
	tmp, err := os.CreateTemp("", "sbv-picture-*.bin")
	if err != nil {
		return 0, "", err
	}
	defer os.Remove(tmp.Name())
	defer tmp.Close()
	h := sha256.New()
	size, err := io.Copy(io.MultiWriter(tmp, h), base64.NewDecoder(base64.StdEncoding, bufio.NewReader(src)))
	if err != nil {
		return 0, "", fmt.Errorf("decode: %w", err)
	}
	if err := tmp.Close(); err != nil {
		return 0, "", err
	}
	if err := w.publishAttachment(bucket, p.key, tmp.Name()); err != nil {
		return 0, "", err
	}
	return size, hex.EncodeToString(h.Sum(nil)), nil
}
