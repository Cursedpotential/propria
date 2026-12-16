package internal

// surreal_sink.go — the SurrealDB twin of engineSink (engine.go).
//
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21; owner orders 09:37-09:57 EST).
//
// The importer hands records, rejections and claims to ImportSink. surrealSink stages the selected
// threads in SQLite. Once extraction finishes, the publisher copies SBV's own row shapes to SurrealDB. The only thing added
// to a raw row is its identifier, the record id (the row index), index being the row's position in the run.
// Everything else about the run (source file, B2 address, selected threads, counts, backup metadata) goes in the
// one `run` row. No dedup, no device, no holder, no conversation_key: normalization adds those later.
//
// Layout: table = run. The run's SBV `messages` rows are the table named by the run_id; import_records, import_attachments and
// import_attachment_references rows (SBV shapes) sit in <run_id>_import_records etc. under the same index ids. One `run` row
// holds the run metadata. Tables are retained and never overwritten. A thread is selected by its conversation key (smsaddress.ConversationKey over the
// record's address, MMS addresses and the phone's own lines).

import (
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"

	"github.com/lowcarbdev/sbv/pkg/smsaddress"
)

const (
	surrealBatchRows  = 500
	surrealBatchBytes = 512 << 10 // under the server's HTTP body limit
)

// SurrealTarget is where the raw tables live.
type SurrealTarget struct {
	URL       string // http(s)://host:port
	Namespace string
	Database  string
	User      string
	Pass      string
}

// SurrealRunOptions describes one copy run.
type ArtifactWriter func(key, contentType string, body io.Reader, size int64) (string, error)

type SurrealRunOptions struct {
	RawTable   string // the one raw table a thread copy adds its rows to (PublishSMSThreads)
	RunID      string
	Format     string // "" = detect
	Filename   string
	B2Address  string
	FileSize   int64
	SourceHead string                 // the file's prolog and root start tag, verbatim (backup metadata)
	Threads    []string               // selected conversation keys
	Own        []string               // the phone's own normalized lines, used only to compute the key
	Extra      map[string]interface{} // more run-row fields
	// AttachmentBucket is the Surreal bucket (the cell's) each extracted attachment file is put into, at
	// <AttachmentDir><index>_<name>; the attachment row's bucket_file is the pointer f"<bucket>:/<key>". Empty = no file is put.
	AttachmentBucket string
	AttachmentDir    string
	ArtifactWriter   ArtifactWriter `json:"-"`
	DrivePrefix      string         `json:"-"`
}

// SurrealRunSummary is what the run row holds, returned to the caller.
type SurrealRunSummary struct {
	RunID          string         `json:"run_id"`
	Format         string         `json:"format"`
	Claimed        *int           `json:"claimed_count"`
	Encountered    int            `json:"encountered_count"`
	Selected       int            `json:"selected_count"`
	RowsAdded      int            `json:"rows_added"`
	AlreadyPresent int            `json:"rows_already_present"`
	RowCounts      map[string]int `json:"row_counts"`
	Started        time.Time      `json:"parse_started_at"`
	Finished       time.Time      `json:"parse_finished_at"`
	Error          string         `json:"error,omitempty"`
}

type surrealWriter struct {
	t       SurrealTarget
	client  *http.Client
	pending map[string][]json.RawMessage
	bytes   map[string]int
}

func (w *surrealWriter) exec(query string) error {
	req, err := http.NewRequest("POST", strings.TrimRight(w.t.URL, "/")+"/sql", strings.NewReader(query))
	if err != nil {
		return err
	}
	req.SetBasicAuth(w.t.User, w.t.Pass)
	req.Header.Set("Accept", "application/json")
	req.Header.Set("Surreal-NS", w.t.Namespace)
	req.Header.Set("Surreal-DB", w.t.Database)
	resp, err := w.client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	var results []struct {
		Status string          `json:"status"`
		Result json.RawMessage `json:"result"`
	}
	if err := json.Unmarshal(body, &results); err != nil {
		return fmt.Errorf("surreal %d: %s", resp.StatusCode, truncateString(string(body), 300))
	}
	for _, r := range results {
		if r.Status != "OK" {
			return fmt.Errorf("surreal: %s", truncateString(string(r.Result), 300))
		}
	}
	return nil
}

// addRaw queues one row already rendered as a SurrealQL object.
// notePresentRows finds which of the messages' rows are already in the raw table and adds this run to each one's
// `runs`. Inputs: the table, the run id and the messages (row id = element hash). Output: the ids already present.
// Effects: one read and one update per 400 rows; nothing else in those rows changes.
func (w *surrealWriter) notePresentRows(table, run string, messages []*cachedMessage) (map[string]bool, error) {
	present := map[string]bool{}
	for start := 0; start < len(messages); start += 400 {
		end := start + 400
		if end > len(messages) {
			end = len(messages)
		}
		ids := make([]string, 0, end-start)
		for _, m := range messages[start:end] {
			ids = append(ids, fmt.Sprintf("type::record(%q, %q)", table, m.row["id"]))
		}
		list := "[" + strings.Join(ids, ",") + "]"
		found, err := w.query("RETURN (SELECT VALUE record::id(id) FROM " + list + ");")
		if err != nil {
			return nil, fmt.Errorf("read present rows of %s: %w", table, err)
		}
		var hashes []string
		if err := json.Unmarshal(found, &hashes); err != nil {
			return nil, fmt.Errorf("read present rows of %s: %w", table, err)
		}
		if len(hashes) == 0 {
			continue
		}
		had := make([]string, 0, len(hashes))
		for _, h := range hashes {
			present[h] = true
			had = append(had, fmt.Sprintf("type::record(%q, %q)", table, h))
		}
		if err := w.exec(fmt.Sprintf("UPDATE [%s] SET runs = array::union(runs ?? [], [%q]) RETURN NONE;",
			strings.Join(had, ","), run)); err != nil {
			return nil, fmt.Errorf("note run on present rows of %s: %w", table, err)
		}
	}
	return present, nil
}

// query runs one statement and returns its result.
func (w *surrealWriter) query(statement string) (json.RawMessage, error) {
	req, err := http.NewRequest("POST", strings.TrimRight(w.t.URL, "/")+"/sql", strings.NewReader(statement))
	if err != nil {
		return nil, err
	}
	req.SetBasicAuth(w.t.User, w.t.Pass)
	req.Header.Set("Accept", "application/json")
	req.Header.Set("Surreal-NS", w.t.Namespace)
	req.Header.Set("Surreal-DB", w.t.Database)
	resp, err := w.client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	var results []struct {
		Status string          `json:"status"`
		Result json.RawMessage `json:"result"`
	}
	if err := json.Unmarshal(body, &results); err != nil || len(results) == 0 {
		return nil, fmt.Errorf("surreal %d: %s", resp.StatusCode, truncateString(string(body), 300))
	}
	last := results[len(results)-1]
	if last.Status != "OK" {
		return nil, fmt.Errorf("surreal: %s", truncateString(string(last.Result), 300))
	}
	return last.Result, nil
}

func (w *surrealWriter) addRaw(table string, b []byte) error {
	if w.bytes[table]+len(b) > surrealBatchBytes {
		if err := w.flush(table); err != nil {
			return err
		}
	}
	w.pending[table] = append(w.pending[table], b)
	w.bytes[table] += len(b)
	if len(w.pending[table]) >= surrealBatchRows {
		return w.flush(table)
	}
	return nil
}

func (w *surrealWriter) flush(table string) error {
	rows := w.pending[table]
	if len(rows) == 0 {
		return nil
	}
	w.pending[table] = nil
	w.bytes[table] = 0
	var sb strings.Builder
	sb.WriteString("INSERT INTO " + table + " [")
	for i, r := range rows {
		if i > 0 {
			sb.WriteByte(',')
		}
		sb.Write(r)
	}
	sb.WriteString("];")
	return w.exec(sb.String())
}

func (w *surrealWriter) flushAll() error {
	for t := range w.pending {
		if err := w.flush(t); err != nil {
			return err
		}
	}
	return nil
}

type threadStats struct {
	messages, sms, mms, attachments int
	participants                    map[string]bool
}

type surrealSink struct {
	stage   *sql.Tx
	cache   bool   // SMS cache build (sms_cache.go): every thread, payloads referenced, rows into cache_row
	curKey  string // thread key of the record being staged
	runID   string
	format  string
	claimed *int
	own     []string
	enc     int // encounter order in the file (SBV's seq)
	idx     int // row position in this run
	attIdx  int
	refIdx  int
	tstats  map[string]*threadStats
	artDir  string
}

func (s *surrealSink) id(n int) int { return n }

// ReferenceAttachmentPayloads makes a cache build a PayloadReferencer: pictures stay in the source file.
func (s *surrealSink) ReferenceAttachmentPayloads() bool { return s.cache }

// table names the run's own table (the messages) or one of its companions: <run_id>, <run_id>_import_records, ...
func (s *surrealSink) table(base string) string {
	if base == "messages" {
		return s.runID
	}
	return s.runID + "_" + base
}

func (s *surrealSink) ImportID() int64 { return 0 }

func (s *surrealSink) ArtifactDir() (string, error) {
	if err := os.MkdirAll(s.artDir, 0700); err != nil {
		return "", err
	}
	return s.artDir, nil
}

func (s *surrealSink) Claim(n int) {
	if s.claimed == nil {
		s.claimed = new(int)
	}
	*s.claimed += n
}

func boolInt(b bool) int {
	if b {
		return 1
	}
	return 0
}

// threadOf returns the selected conversation key of the record, or "" when it is not selected.
func (s *surrealSink) threadOf(rec *SourceRecord) string {
	if rec.LegacyMessage == nil {
		return ""
	}
	m := rec.LegacyMessage
	if k := smsaddress.ConversationKey(m.Address, m.Addresses, s.own); s.cache {
		return k
	}
	return ""
}

func (s *surrealSink) Record(rec *SourceRecord) error {
	s.enc++
	key := s.threadOf(rec)
	if key == "" {
		return nil
	}
	s.curKey = key
	h2 := rec.PrecomputedH2
	if h2 == "" {
		h2 = HashRecordH2(rec.Raw)
	} else if decoded, err := hex.DecodeString(h2); err != nil || len(decoded) != 32 {
		return fmt.Errorf("invalid precomputed H2 for %s", rec.SourcePos)
	}
	kind := rec.Kind
	if kind == "" {
		kind = KindRow
	}
	canon := rec.RawCanon
	if canon == "" {
		canon = RecordHashCanonRawV1
	}
	s.idx++
	id := s.id(s.idx)

	m := rec.LegacyMessage
	recordType := 1
	if m.ContentType != "" {
		recordType = 2
	}
	ts := s.tstats[key]
	if ts == nil {
		ts = &threadStats{participants: map[string]bool{}}
		s.tstats[key] = ts
	}
	ts.messages++
	if recordType == 2 {
		ts.mms++
	} else {
		ts.sms++
	}
	ts.participants[m.Address] = true
	ts.attachments += len(rec.Attachments)
	var addresses interface{}
	if len(m.Addresses) > 0 {
		addresses = strings.Join(m.Addresses, ",")
	}
	if err := s.add(s.table("messages"), map[string]interface{}{
		"id": id, "record_type": recordType, "address": m.Address, "body": m.Body, "type": m.Type,
		"date": m.Date.Unix(), "read": boolInt(m.Read), "thread_id": m.ThreadID, "subject": m.Subject,
		"media_type": m.MediaType, "protocol": m.Protocol, "status": m.Status, "service_center": m.ServiceCenter,
		"sub_id": m.SubID, "contact_name": m.ContactName, "sender": m.Sender, "content_type": m.ContentType,
		"read_report": m.ReadReport, "read_status": m.ReadStatus, "message_id": m.MessageID,
		"message_size": m.MessageSize, "message_type": m.MessageType, "sim_slot": m.SimSlot,
		"addresses": addresses, "content_hash": h2,
	}); err != nil {
		return err
	}

	var occurredAt interface{}
	if rec.OccurredAt != nil {
		occurredAt = rec.OccurredAt.Unix()
	}
	// participants, recipients and metadata go in as arrays and objects, not JSON text (Matt Q9).
	native := func(v interface{}, empty bool) interface{} {
		if empty {
			return nil
		}
		return v
	}
	rawSize := rec.RawSize
	if rawSize == 0 {
		rawSize = int64(len(rec.Raw))
	}
	if err := s.add(s.table("import_records"), map[string]interface{}{
		"id": id, "seq": s.enc, "kind": kind, "format": s.format, "status": "accepted", "source_pos": rec.SourcePos,
		"record_hash": h2, "record_hash_canon": canon, "occurred_at": occurredAt,
		"participants": native(rec.Participants, len(rec.Participants) == 0), "sender": rec.Sender,
		"recipients": native(rec.Recipients, len(rec.Recipients) == 0), "content": rec.Content,
		"metadata": native(rec.Metadata, len(rec.Metadata) == 0), "legacy_row_id": s.idx, "raw_size": rawSize,
	}); err != nil {
		return err
	}
	for _, a := range rec.Attachments {
		stored := ""
		if a.ConversionStatus != AttachmentPayloadReferenced {
			var err error
			if stored, err = safeArtifactRelative(s.artDir, a.StoredPath); err != nil {
				return err
			}
		}
		derived := ""
		if a.DerivedPath != "" {
			var err error
			if derived, err = safeArtifactRelative(s.artDir, a.DerivedPath); err != nil {
				return err
			}
		}
		s.attIdx++
		row := map[string]interface{}{
			"record_seq": s.enc, "record_hash": h2, "original_name": a.OriginalName,
			"mime_type": a.MIME, "decoded_hash": a.DecodedHash, "byte_count": a.ByteCount,
			"conversion_status": a.ConversionStatus, "derived_path": derived, "derived_hash": a.DerivedHash,
			"derived_mime_type": a.DerivedMIME, "derived_byte_count": a.DerivedByteCount, "conversion_error": a.ConversionError,
		}
		row["stored_path"] = stored
		row["part_index"] = a.PartIndex
		if err := s.stageAttachment(s.attIdx, a, row); err != nil {
			return err
		}
	}
	for _, ref := range rec.AttachmentReferences {
		s.refIdx++
		if err := s.add(s.table("import_attachment_references"), map[string]interface{}{
			"id": s.id(s.refIdx), "record_seq": s.enc, "record_hash": h2, "kind": ref.Kind,
			"uri_original": ref.URIOriginal, "uri": ref.URI, "display_text": ref.DisplayText,
			"resolution_status": ref.ResolutionStatus, "safe_relative": boolInt(ref.SafeRelative),
			"source_reported_missing": boolInt(ref.SourceReportedMissing), "resolved_hash": ref.ResolvedHash,
		}); err != nil {
			return err
		}
	}
	return nil
}

var unsafeName = regexp.MustCompile(`[^A-Za-z0-9._-]+`)

// stageAttachment keeps the file and its native pointer together until publication.
func (s *surrealSink) stageAttachment(idx int, a AttachmentArtifact, row map[string]interface{}) error {
	row["id"] = idx
	b, err := json.Marshal(row)
	if err != nil {
		return err
	}
	_, err = s.stage.Exec(`INSERT INTO cache_row (thread_key, msg_no, kind, row_data, source_offset, encoded_len, original_name)
		VALUES (?, ?, 'import_attachments', ?, ?, ?, ?)`, s.curKey, s.idx, b, a.SourceOffset, a.EncodedByteCount, a.OriginalName)
	return err
}

// Rejections belong to no thread, so a thread copy leaves them out; they only advance the encounter count.
func (s *surrealSink) Reject(string, string, []byte, bool) error { s.enc++; return nil }

func (s *surrealSink) RejectHashed(string, string, string, string, int64) error { s.enc++; return nil }

func mustJSON(v interface{}) []byte {
	b, err := json.Marshal(v)
	if err != nil {
		panic(err)
	}
	return b
}
