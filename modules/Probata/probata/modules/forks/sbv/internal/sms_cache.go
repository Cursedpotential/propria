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
	"bytes"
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
	"regexp"
	"sort"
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

// smsCacheBuild names what a cache file holds. Raise it whenever the rows a build writes change (parsing, attachment
// names, row shapes), so a cache from an older build is rebuilt instead of reused.
// 2 (2026-12-03): attachment file name from the part's cl, then name; a non-text/plain part without data is missing.
// 3 (2026-12-03): each attachment row carries part_index, the position of its part in the message.
// 4 (2026-12-24): normalize explicit *67 NANP dialing modifiers in derived thread keys; raw attributes/H2 unchanged.
const smsCacheBuild = "4"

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
		"own_lines": string(own), "build": smsCacheBuild, "claimed_count": claimed, "encountered_count": strconv.Itoa(sink.enc),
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

// SMSCacheSource returns the source a finished cache was built from, or "" when the cache was written by another
// build of this code (so the caller rebuilds it).
func SMSCacheSource(path string) (string, error) {
	db, meta, err := openSMSCache(path)
	if err != nil {
		return "", err
	}
	db.Close()
	if meta["build"] != smsCacheBuild {
		return "", nil
	}
	return meta["source"], nil
}

// MatchSMSCacheThreadKeys reads only the exact requested keys present in the cache.
func MatchSMSCacheThreadKeys(path string, keys []string) ([]string, error) {
	matched := make([]string, 0, len(keys))
	if len(keys) == 0 {
		return matched, nil
	}
	return readSMSCacheKeys(path, keys)
}

// SMSCacheThreadKeys enumerates keys without reading message or attachment bodies.
func SMSCacheThreadKeys(path string) ([]string, error) {
	return readSMSCacheKeys(path, nil)
}

func readSMSCacheKeys(path string, keys []string) ([]string, error) {
	matched := make([]string, 0, len(keys))
	db, _, err := openSMSCache(path)
	if err != nil {
		return nil, err
	}
	defer db.Close()
	args := make([]any, len(keys))
	for i, key := range keys {
		args[i] = key
	}
	query := "SELECT DISTINCT thread_key FROM cache_row WHERE kind = 'messages'"
	if len(keys) > 0 {
		query += " AND thread_key IN (" + strings.TrimSuffix(strings.Repeat("?,", len(keys)), ",") + ")"
	}
	rows, err := db.Query(query+" ORDER BY thread_key", args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var key string
		if err := rows.Scan(&key); err != nil {
			return nil, err
		}
		matched = append(matched, key)
	}
	return matched, rows.Err()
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
	var backup interface{}
	runErr := publishCachedThreads(db, w, opts, open, counts, tstats, &backup)
	finished := time.Now().UTC()

	var claimed *int
	if n, err := strconv.Atoi(meta["claimed_count"]); err == nil {
		claimed = &n
	}
	encountered, _ := strconv.Atoi(meta["encountered_count"])
	selected := counts[opts.RawTable]
	sum := &SurrealRunSummary{RunID: opts.RunID, Format: format, Claimed: claimed, Encountered: encountered,
		Selected: selected, RowsAdded: counts["added"], AlreadyPresent: counts["already_present"],
		RowCounts: counts, Started: started, Finished: finished}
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
	// The backup file's root element and header comment as written; one copy on the run, not on every row.
	run["backup"] = backup
	// The package folder inside the cell; a part's path is relative to it.
	run["package_dir"] = strings.TrimSuffix(opts.AttachmentDir, "attachments/")
	run["tables"] = []string{opts.RawTable}
	run["rows_added"], run["rows_already_present"] = counts["added"], counts["already_present"]
	delete(counts, "added")
	delete(counts, "already_present")
	run["attachment_count"] = counts["attachments"]
	delete(counts, "attachments")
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
	part   int // position of the picture's part among the message's parts
	seq    int64
	mime   interface{}
	name   interface{}
	offset int64
	length int64
	key    string
}

// cachedMessage is one message of a run being assembled from its cache rows: the raw row (the element's own
// attributes as written, plus addrs and parts) and its attachments and attachment references as arrays.
type cachedMessage struct {
	thread   string
	row      map[string]interface{}
	pictures []cachedPicture
}

var rawTableName = regexp.MustCompile(`^[a-z][a-z0-9_]*$`)

// rawRowOwnFields are the raw row's fields that are not XML attributes of the element. An element attribute with
// one of these names would be overwritten, so publishing stops instead.
var rawRowOwnFields = map[string]bool{"id": true, "thread_key": true, "element": true, "addrs": true, "parts": true,
	"content_hash": true, "source": true, "attachment_references": true}

// attributeList returns the as-written attribute maps of a record's child elements (addr or part).
func attributeList(v interface{}) []interface{} {
	out := []interface{}{}
	items, _ := v.([]interface{})
	for _, item := range items {
		if m, ok := item.(map[string]interface{}); ok {
			if attrs, ok := m["Attributes"].(map[string]interface{}); ok {
				out = append(out, attrs)
			}
		}
	}
	return out
}

// fillRawRow sets one message's raw row from its import record (Matt 2026-12-03 12:22: the fields SBV parsed from
// the XML, each as its own column exactly as written, attributes, addresses and parts, with no reduced copy and no
// filler values). Inputs: the row being built and the cached import_records row. Effects: every attribute of the
// <sms>/<mms> element becomes a field under its own name with its value as written; an <mms> also gets addrs and
// parts (each child's attributes as written; a part's data is empty because the payload is the attachment file);
// source holds where the element sits in the file and its hashes. Returns the backup header of the record.
func fillRawRow(row, rec map[string]interface{}) (interface{}, error) {
	md, _ := rec["metadata"].(map[string]interface{})
	attrs, _ := md["Attributes"].(map[string]interface{})
	if len(attrs) == 0 {
		return nil, fmt.Errorf("record %v has no parsed attributes", rec["source_pos"])
	}
	for k, v := range attrs {
		if rawRowOwnFields[k] {
			return nil, fmt.Errorf("record %v has an attribute named %q, which the raw row uses itself", rec["source_pos"], k)
		}
		row[k] = v
	}
	_, hasAddrs := md["Addrs"]
	_, hasParts := md["Parts"]
	if hasAddrs || hasParts {
		row["addrs"] = attributeList(md["Addrs"])
		row["parts"] = attributeList(md["Parts"])
	}
	row["source"] = map[string]interface{}{"seq": rec["seq"], "pos": rec["source_pos"], "record_hash": rec["record_hash"],
		"record_hash_canon": rec["record_hash_canon"], "raw_size": rec["raw_size"]}
	return md["BackupRoot"], nil
}

// PutBucketFile writes one small file into a cell's bucket (the package's .PACK index files).
// Inputs: the SurrealDB target, the bucket (cell id), the key inside it and the bytes. Effects: one native PUT.
func PutBucketFile(t SurrealTarget, bucket, key string, data []byte) error {
	tmp, err := os.CreateTemp("", "sbv-pack-*.json")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name())
	if _, err := tmp.Write(data); err != nil {
		tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	w := &surrealWriter{t: t, client: &http.Client{Timeout: 5 * time.Minute}}
	return w.publishAttachment(bucket, key, tmp.Name())
}

// publishCachedThreads writes the selected threads into the run's ONE raw table (Matt 2026-12-03 01:37: "Raw table.
// Whole fucking export. All of the selected threads."): one row per message, id = its index in the run, holding the
// element's own attributes as written (fillRawRow), element (sms or mms), thread_key, content_hash and
// `attachment_references`. A part whose data was decoded carries path, bytes and sha256 (Matt 2026-12-03 12:33:
// "Path on the part ... BUILT FROM THE CL"). Messages
// without pictures are written first; pictures come last (each decoded from its source range into
// <package>/attachments/<thread>/), and a message with pictures is written once its files are in the bucket. Then the
// package's .PACK/selected.json and .PACK/attachments.json are written.
func publishCachedThreads(db *sql.DB, w *surrealWriter, opts SurrealRunOptions, open RangeOpener,
	counts map[string]int, tstats map[string]*threadStats, backup *interface{}) error {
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
	// The caller selects the holder's raw table. Exports for that holder share row identities.
	table := opts.RawTable
	if !rawTableName.MatchString(table) {
		return fmt.Errorf("raw table name %q is not a plain table name", table)
	}
	var messages []*cachedMessage
	byNo := map[int]*cachedMessage{}
	for rows.Next() {
		var key, kind string
		var msgNo int
		var data []byte
		var off, n sql.NullInt64
		var name sql.NullString
		if err := rows.Scan(&key, &msgNo, &kind, &data, &off, &n, &name); err != nil {
			return err
		}
		var row map[string]interface{}
		if err := json.Unmarshal(data, &row); err != nil {
			return err
		}
		delete(row, "id")
		m := byNo[msgNo]
		if m == nil {
			m = &cachedMessage{thread: key, row: map[string]interface{}{"id": len(messages) + 1, "thread_key": key,
				"attachment_references": []interface{}{}}}
			byNo[msgNo] = m
			messages = append(messages, m)
		}
		ts := tstats[key]
		if ts == nil {
			ts = &threadStats{participants: map[string]bool{}}
			tstats[key] = ts
		}
		switch kind {
		case "messages":
			// SBV's reduced message row is read only for the counts and the record hash; it is not copied.
			m.row["content_hash"] = row["content_hash"]
			ts.messages++
			if rt, _ := row["record_type"].(float64); rt == 2 {
				ts.mms++
				m.row["element"] = "mms"
			} else {
				ts.sms++
				m.row["element"] = "sms"
			}
			if a, _ := row["address"].(string); a != "" {
				ts.participants[a] = true
			}
		case "import_records":
			root, err := fillRawRow(m.row, row)
			if err != nil {
				return err
			}
			if *backup == nil {
				*backup = root
			}
		case "import_attachment_references":
			m.row["attachment_references"] = append(m.row["attachment_references"].([]interface{}), row)
		case "import_attachments":
			ts.attachments++
			counts["attachments"]++
			if opts.AttachmentBucket == "" || !off.Valid {
				break // no bucket to put files in: the parts stay without a path
			}
			seq, _ := row["record_seq"].(float64)
			part, ok := row["part_index"].(float64)
			if !ok {
				return fmt.Errorf("attachment of record %d has no part position; rebuild the SMS cache", int64(seq))
			}
			file := unsafeName.ReplaceAllString(filepath.Base(name.String), "_")
			if file == "" || file == "_" {
				file = "attachment"
			}
			// <package>/attachments/<thread>/<record seq>_<part position>_<the part's cl>
			objectKey := fmt.Sprintf("%s%s/%d_%d_%s", opts.AttachmentDir, unsafeName.ReplaceAllString(key, "_"),
				int64(seq), int(part), file)
			if strings.ContainsAny(opts.AttachmentBucket+objectKey, `"\`) {
				return fmt.Errorf("attachment key %q cannot be written as a file pointer", objectKey)
			}
			m.pictures = append(m.pictures, cachedPicture{part: int(part), seq: int64(seq), mime: row["mime_type"],
				name: row["original_name"], offset: off.Int64, length: n.Int64, key: objectKey})
		default:
			return fmt.Errorf("unknown cache row kind %q", kind)
		}
	}
	if err := rows.Err(); err != nil {
		return err
	}
	// One row per message. A message an earlier export already brought is the same row: it is not written again and
	// its pictures are not extracted again; this run is added to its `runs` (Matt 2026-12-03 12:45: "Skip it, but note it. The row stays once, keeps the run that first brought it,
	// and gains the new run id in a list of every export that contained it.").
	//
	// A message is identified by the other party's number and its original timestamp (Matt 2026-12-03 14:43: "just use
	// the epoch time (unix milisecond) and the other party number"), with its direction, so the same message in a later
	// backup is the same row whatever else that backup wrote differently (a contact name saved since). Google Messages
	// stores one MMS as several <mms> elements with one timestamp (its text in one, its picture in another, or one
	// element per picture of a batch): those are one message, so their parts are added to the one row's parts (Matt
	// 15:07: "do it as an array !!! they are the same fucking message!!!" / "add part to the mms and your done"). Each
	// part keeps the id and hash of the element it came from. An SMS has no parts, so its text is part of its identity.
	byID := map[string]*cachedMessage{}
	merged := messages[:0]
	for _, m := range messages {
		hash, _ := m.row["content_hash"].(string)
		element, _ := m.row["element"].(string)
		date, _ := m.row["date"].(string)
		if hash == "" || date == "" {
			return fmt.Errorf("a message of thread %q has no element hash or no date", m.thread)
		}
		id := rawMessageID(element, m.thread, date, m.row)
		recordID := m.row["_id"]
		if s, _ := recordID.(string); s == "" {
			recordID = m.row["m_id"]
		}
		parts, _ := m.row["parts"].([]interface{})
		for _, p := range parts {
			if part, ok := p.(map[string]interface{}); ok {
				part["record_id"], part["record_hash"] = recordID, hash
			}
		}
		base := byID[id]
		if base == nil {
			m.row["id"], m.row["run"], m.row["runs"] = id, opts.RunID, []string{opts.RunID}
			m.row["record_hashes"] = []interface{}{hash}
			byID[id] = m
			merged = append(merged, m)
			continue
		}
		hashes := base.row["record_hashes"].([]interface{})
		repeated := false
		for _, h := range hashes {
			repeated = repeated || h == hash
		}
		if repeated {
			continue // the same element twice in one backup
		}
		base.row["record_hashes"] = append(hashes, hash)
		baseParts, _ := base.row["parts"].([]interface{})
		for _, p := range m.pictures {
			p.part += len(baseParts)
			base.pictures = append(base.pictures, p)
		}
		base.row["parts"] = append(baseParts, parts...)
		base.row["attachment_references"] = append(base.row["attachment_references"].([]interface{}),
			m.row["attachment_references"].([]interface{})...)
	}
	messages = merged
	present, err := w.notePresentRows(table, opts.RunID, messages)
	if err != nil {
		return err
	}
	counts[table] = len(messages)
	counts["already_present"] = len(present)
	// The exact selected identities are already stored and notePresentRows
	// recorded their provenance. Preserve the original Package media manifests.
	if len(present) == len(messages) {
		return verifyRunRows(w, table, opts.RunID, len(messages))
	}
	addRow := func(m *cachedMessage) error {
		b, err := json.Marshal(m.row)
		if err != nil {
			return err
		}
		counts["added"]++
		return w.addRaw(table, b)
	}
	fresh := messages[:0:0]
	for _, m := range messages {
		if !present[m.row["id"].(string)] {
			fresh = append(fresh, m)
		}
	}
	messages = fresh
	// Messages without pictures first.
	for _, m := range messages {
		if len(m.pictures) == 0 {
			if err := addRow(m); err != nil {
				return err
			}
		}
	}
	if err := w.flushAll(); err != nil {
		return err
	}
	// Pictures last: decode each from its source range, put it in the cell's bucket, set its path on its own part,
	// then write its message's row. A path is relative to the package folder: attachments/<thread>/<file>.
	packageDir := strings.TrimSuffix(opts.AttachmentDir, "attachments/")
	index := []map[string]interface{}{}
	for _, m := range messages {
		if len(m.pictures) == 0 {
			continue
		}
		for _, p := range m.pictures {
			size, sum, version, err := putCachedPicture(w, opts, p, open)
			if err != nil {
				return fmt.Errorf("attachment %q: %w", p.key, err)
			}
			parts, _ := m.row["parts"].([]interface{})
			if p.part < 0 || p.part >= len(parts) {
				return fmt.Errorf("attachment %q names part %d of a message with %d parts", p.key, p.part, len(parts))
			}
			entry, _ := parts[p.part].(map[string]interface{})
			rel := strings.TrimPrefix(p.key, packageDir)
			entry["path"], entry["bytes"], entry["sha256"] = rel, size, sum
			indexed := map[string]interface{}{"thread_key": m.thread, "message": m.row["id"],
				"record_seq": p.seq, "part": p.part, "path": rel, "cl": p.name, "ct": p.mime, "bytes": size, "sha256": sum}
			if version != "" {
				entry["drive_key"], entry["drive_version_id"] = opts.DrivePrefix+"/"+rel, version
				indexed["drive_key"], indexed["drive_version_id"] = entry["drive_key"], version
			}
			index = append(index, indexed)
		}
		if err := addRow(m); err != nil {
			return err
		}
	}
	if err := w.flushAll(); err != nil {
		return err
	}
	if err := verifyRunRows(w, table, opts.RunID, counts[table]); err != nil {
		return err
	}
	if opts.AttachmentBucket == "" {
		return nil
	}
	// The package's own record of this export, beside its manifest.
	pack := strings.TrimSuffix(opts.AttachmentDir, "attachments/") + ".PACK/"
	threads := []map[string]interface{}{}
	for _, key := range opts.Threads {
		if ts := tstats[key]; ts != nil {
			threads = append(threads, map[string]interface{}{"thread_key": key, "messages": ts.messages, "sms": ts.sms,
				"mms": ts.mms, "attachments": ts.attachments})
		}
	}
	selected := map[string]interface{}{"schema": "propria.sms-selected/v1", "run_id": opts.RunID, "raw_table": table,
		"database": w.t.Namespace + "/" + w.t.Database, "source_file_name": opts.Filename, "source_b2_address": opts.B2Address,
		"selected_threads": opts.Threads, "threads": threads, "messages": counts[table], "attachments": len(index),
		"written_at": time.Now().UTC().Format(time.RFC3339)}
	for k, v := range opts.Extra {
		selected[k] = v
	}
	if err := writePackageJSON(w.t, opts.AttachmentBucket, pack+"selected.json", mustJSON(selected), opts.ArtifactWriter); err != nil {
		return fmt.Errorf("write %sselected.json: %w", pack, err)
	}
	attachments := map[string]interface{}{"schema": "propria.sms-attachments/v1", "run_id": opts.RunID,
		"attachment_count": len(index), "attachments": index}
	if err := writePackageJSON(w.t, opts.AttachmentBucket, pack+"attachments.json", mustJSON(attachments), opts.ArtifactWriter); err != nil {
		return fmt.Errorf("write %sattachments.json: %w", pack, err)
	}
	return nil
}

// putCachedPicture decodes one payload from its source range into a temporary file and puts it in the bucket.
func verifyRunRows(w *surrealWriter, table, run string, count int) error {
	return w.exec(fmt.Sprintf("IF ((SELECT VALUE count() FROM %s WHERE runs CONTAINS %q GROUP ALL)[0] ?? 0) != %d { THROW %q };",
		table, run, count, "Rows of this run in "+table+" differ from the SMS cache"))
}

func putCachedPicture(w *surrealWriter, opts SurrealRunOptions, p cachedPicture, open RangeOpener) (int64, string, string, error) {
	src, err := open(p.offset, p.length)
	if err != nil {
		return 0, "", "", err
	}
	defer src.Close()
	tmp, err := os.CreateTemp("", "sbv-picture-*.bin")
	if err != nil {
		return 0, "", "", err
	}
	defer os.Remove(tmp.Name())
	defer tmp.Close()
	h := sha256.New()
	size, err := io.Copy(io.MultiWriter(tmp, h), base64.NewDecoder(base64.StdEncoding, bufio.NewReader(src)))
	if err != nil {
		return 0, "", "", fmt.Errorf("decode: %w", err)
	}
	digest := hex.EncodeToString(h.Sum(nil))
	if opts.ArtifactWriter != nil {
		if _, err := tmp.Seek(0, io.SeekStart); err != nil {
			return 0, "", "", err
		}
		mime, _ := p.mime.(string)
		if mime == "" {
			mime = "application/octet-stream"
		}
		version, err := opts.ArtifactWriter(p.key, mime, tmp, size)
		return size, digest, version, err
	}
	if err := tmp.Close(); err != nil {
		return 0, "", "", err
	}
	if err := w.publishAttachment(opts.AttachmentBucket, p.key, tmp.Name()); err != nil {
		return 0, "", "", err
	}
	return size, digest, "", nil
}

func writePackageJSON(t SurrealTarget, bucket, key string, data []byte, writer ArtifactWriter) error {
	if writer == nil {
		return PutBucketFile(t, bucket, key, data)
	}
	_, err := writer(key, "application/json", bytes.NewReader(data), int64(len(data)))
	return err
}

// WriteSMSThreadIndex writes a cache's thread list, largest thread first, as <package>/.PACK/threads.json in the
// cell's bucket: what a later reader lists threads from. Inputs: the cache path, the SurrealDB target, the bucket (cell
// id) and the package folder inside it. Output: the thread count. Effects: one native PUT.
func WriteSMSThreadIndex(cachePath string, t SurrealTarget, bucket, packageDir string, writer ArtifactWriter) (int, error) {
	threads, err := ReadSMSThreads(cachePath)
	if err != nil {
		return 0, err
	}
	sort.SliceStable(threads, func(i, j int) bool { return threads[i].Messages > threads[j].Messages })
	db, meta, err := openSMSCache(cachePath)
	if err != nil {
		return 0, err
	}
	db.Close()
	doc := map[string]interface{}{"schema": "propria.sms-threads/v1", "source": meta["source"], "format": meta["format"],
		"claimed_count": meta["claimed_count"], "encountered_count": meta["encountered_count"],
		"record_count": meta["record_count"], "own_lines": json.RawMessage(meta["own_lines"]), "built_at": meta["built_at"],
		"thread_count": len(threads), "threads": threads}
	key := strings.TrimSuffix(packageDir, "/") + "/.PACK/threads.json"
	if err := writePackageJSON(t, bucket, key, mustJSON(doc), writer); err != nil {
		return 0, fmt.Errorf("write %s: %w", key, err)
	}
	return len(threads), nil
}
