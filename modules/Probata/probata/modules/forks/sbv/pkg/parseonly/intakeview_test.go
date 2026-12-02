package parseonly

// The viewer's Intake source, end to end, over the fork's own synthetic SMS Backup & Restore
// fixture (syntheticSMSBackup in sms_fields_test.go). The fixture is parsed by this package,
// each record is wrapped the way Intake stores it (sbv_context.py context_record), and an
// httptest server answers the Platform API's reader and attachment routes with those pages.
// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"strconv"
	"strings"
	"testing"

	"github.com/labstack/echo/v4"
	"github.com/lowcarbdev/sbv/internal/intakeview"
)

const (
	testSubject = "subject-test"
	testMatter  = "matter-test"
)

var testPins = intakeview.Pins{UnitID: "package-test", OccurrenceID: "occurrence-test", VersionID: "source-version-test", GenerationID: "generation-test"}

// surrealTestSink publishes artifacts the way the worker's Surreal sink names them:
// surrealfs+chunks:///home/subject_<sha256(subject)>/intake_attachments/<id>/manifest.json.
type surrealTestSink struct {
	*immutableTestSink
	actor     string
	artifacts map[string]Artifact
	bytes     map[string][]byte
}

func (s *surrealTestSink) Store(ctx context.Context, artifact Artifact) (ArtifactLocator, error) {
	data, err := os.ReadFile(artifact.StagedPath)
	if err != nil {
		return ArtifactLocator{}, err
	}
	digest := sha256Hex(data)
	id := sha256Hex([]byte(fmt.Sprintf("%s\x00%s\x00%d", artifact.Kind, artifact.ParentSourcePos, artifact.AttachmentOrdinal)))
	s.artifacts[id], s.bytes[id] = artifact, data
	return ArtifactLocator{StorageClass: "surrealfs_chunked", URI: "surrealfs+chunks:///home/" + s.actor + "/intake_attachments/" + id + "/manifest.json", ContentHash: digest}, nil
}

type fakeIntake struct {
	records      []map[string]any
	sink         *surrealTestSink
	pageSize     int
	corruptOwner bool
}

func (f *fakeIntake) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Header.Get("X-Propria-Matter-Id") != testMatter {
		http.Error(w, `{"detail":"Send the X-Propria-Matter-Id header"}`, http.StatusForbidden)
		return
	}
	q := r.URL.Query()
	switch {
	case r.URL.Path == "/context/reader/records":
		if q.Get("unit_id") != testPins.UnitID || q.Get("generation_id") != testPins.GenerationID {
			http.Error(w, `{"detail":"Exact source selection is unavailable in the active unit catalog"}`, http.StatusNotFound)
			return
		}
		after, _ := strconv.ParseInt(q.Get("after_ordinal"), 10, 64)
		page := []map[string]any{}
		var next any
		wanted := map[string]bool{}
		for _, o := range q["ordinal"] {
			wanted[o] = true
		}
		for _, rec := range f.records {
			if len(wanted) > 0 {
				if wanted[strconv.FormatInt(rec["ordinal"].(int64), 10)] {
					page = append(page, rec)
				}
				continue
			}
			if rec["ordinal"].(int64) <= after {
				continue
			}
			if len(page) == f.pageSize {
				next = page[len(page)-1]["ordinal"]
				break
			}
			page = append(page, rec)
		}
		_ = json.NewEncoder(w).Encode(map[string]any{
			"selection":  map[string]string{"unit_id": testPins.UnitID, "occurrence_id": testPins.OccurrenceID, "version_id": testPins.VersionID, "generation_id": testPins.GenerationID},
			"source":     map[string]any{"matter_id": testMatter, "unit_id": testPins.UnitID, "occurrence_id": testPins.OccurrenceID, "version_id": testPins.VersionID, "source_kind": "human_messaging", "provider_version_id": "b2-version-test"},
			"generation": map[string]any{"generation_id": testPins.GenerationID, "parser_id": "sbv_streaming:test", "parser_version": "1.5.0"},
			"items":      page, "next_after_ordinal": next, "record_view": q.Get("view"),
		})
	case strings.HasPrefix(r.URL.Path, "/context/attachments/"):
		sum := sha256.Sum256([]byte(r.Header.Get("X-Propria-Subject")))
		if "subject_"+hex.EncodeToString(sum[:]) != f.sink.actor {
			http.Error(w, `{"detail":"Attachment publication is unavailable"}`, http.StatusNotFound)
			return
		}
		id, content := strings.CutSuffix(strings.TrimPrefix(r.URL.Path, "/context/attachments/"), "/content")
		artifact, ok := f.sink.artifacts[id]
		if !ok {
			http.Error(w, `{"detail":"Attachment publication is unavailable"}`, http.StatusNotFound)
			return
		}
		data := f.sink.bytes[id]
		if content {
			w.Header().Set("Content-Type", artifact.MIME)
			w.Header().Set("Content-Security-Policy", "sandbox; default-src 'none'")
			w.Header().Set("Content-Disposition", "attachment; filename*=UTF-8''test.png")
			if r.Header.Get("Range") == "bytes=1-2" {
				w.Header().Set("Content-Range", fmt.Sprintf("bytes 1-2/%d", len(data)))
				w.WriteHeader(http.StatusPartialContent)
				_, _ = w.Write(data[1:3])
				return
			}
			_, _ = w.Write(data)
			return
		}
		parent := artifact.ParentSourcePos
		if f.corruptOwner {
			parent = "element:999"
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"status": "ready", "sha256": sha256Hex(data), "byte_count": len(data),
			"descriptor": map[string]any{"selection": map[string]string{"matter_id": testMatter, "unit_id": testPins.UnitID, "occurrence_id": testPins.OccurrenceID, "version_id": testPins.VersionID, "generation_id": testPins.GenerationID},
				"kind": string(artifact.Kind), "parent_native_id": parent, "attachment_ordinal": artifact.AttachmentOrdinal, "original_name": artifact.OriginalName, "mime": artifact.MIME}})
	default:
		http.NotFound(w, r)
	}
}

// storedFixture parses the synthetic fixture and wraps each record as Intake stores it.
func storedFixture(t *testing.T) *fakeIntake {
	t.Helper()
	sum := sha256.Sum256([]byte(testSubject))
	sink := &surrealTestSink{immutableTestSink: newImmutableTestSink(t), actor: "subject_" + hex.EncodeToString(sum[:]), artifacts: map[string]Artifact{}, bytes: map[string][]byte{}}
	importer, err := New(FormatSMSBackupXML)
	if err != nil {
		t.Fatal(err)
	}
	f := &fakeIntake{sink: sink, pageSize: 1}
	if err := importer.ParseWithArtifacts(context.Background(), strings.NewReader(syntheticSMSBackup), testPins.VersionID, sink,
		func(_ context.Context, record Record) error {
			wire, err := json.Marshal(record)
			if err != nil {
				return err
			}
			var native map[string]any
			if err := json.Unmarshal(wire, &native); err != nil {
				return err
			}
			ordinal, err := strconv.ParseInt(strings.TrimPrefix(record.SourcePos, "element:"), 10, 64)
			if err != nil {
				return err
			}
			str := func(key string) string { v, _ := record.Metadata[key].(string); return v }
			_, isMMS := record.Metadata["Parts"]
			f.records = append(f.records, map[string]any{"native_id": record.SourcePos, "ordinal": ordinal, "kind": record.Kind,
				"source_pos": record.SourcePos, "participants": record.Participants, "address": str("Address"), "contact_name": str("ContactName"),
				"subject": str("Subject"), "box": str("Type"), "mms": isMMS, "addrs": record.Metadata["Addrs"], "attachments": native["Attachments"],
				"content": record.Content, "occurred_at": record.OccurredAt,
				"locator": map[string]any{"kind": "sbv_source_position", "source_pos": record.SourcePos},
				"native":  map[string]any{"sbv_record": native, "sbv_wire_json": string(wire)}})
			return nil
		}); err != nil {
		t.Fatal(err)
	}
	if len(f.records) != 2 {
		t.Fatalf("fixture should store 2 records, got %d", len(f.records))
	}
	return f
}

func newView(t *testing.T, f *fakeIntake, subjects ...string) (*intakeview.View, *httptest.Server) {
	t.Helper()
	srv := httptest.NewServer(f)
	t.Cleanup(srv.Close)
	if len(subjects) == 0 {
		subjects = []string{"another-subject", testSubject}
	}
	return intakeview.New(&intakeview.Config{BaseURL: srv.URL, MatterID: testMatter, Subjects: subjects}, intakeview.NotCreatedStore()), srv
}

func call(t *testing.T, path string, handler echo.HandlerFunc, method string, query url.Values, body string, header http.Header) *httptest.ResponseRecorder {
	t.Helper()
	e := echo.New()
	req := httptest.NewRequest(method, "/api"+path+"?"+query.Encode(), strings.NewReader(body))
	if body != "" {
		req.Header.Set("Content-Type", "application/json")
	}
	for k, v := range header {
		req.Header[k] = v
	}
	rec := httptest.NewRecorder()
	c := e.NewContext(req, rec)
	c.SetPath("/api" + path)
	if err := intakeview.RefusePinnedElsewhere(handler)(c); err != nil {
		t.Fatal(err)
	}
	return rec
}

func pinQuery(extra ...string) url.Values {
	q := url.Values{"unit_id": {testPins.UnitID}, "occurrence_id": {testPins.OccurrenceID}, "version_id": {testPins.VersionID}, "generation_id": {testPins.GenerationID}}
	for i := 0; i+1 < len(extra); i += 2 {
		q.Set(extra[i], extra[i+1])
	}
	return q
}

func TestIntakeViewOpensStoredConversation(t *testing.T) {
	f := storedFixture(t)
	view, _ := newView(t, f)

	rec := call(t, "/conversations", view.Conversations, http.MethodGet, pinQuery(), "", nil)
	var conversations []map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &conversations); err != nil || rec.Code != http.StatusOK {
		t.Fatalf("conversations %d %s", rec.Code, rec.Body)
	}
	if len(conversations) != 1 || conversations[0]["conversation_key"] != "+15550000001" || conversations[0]["message_count"] != float64(2) ||
		conversations[0]["mms_count"] != float64(1) || conversations[0]["contact_name"] != "Test Contact" {
		t.Fatalf("SMS and MMS with the same party share one conversation key: %v", conversations)
	}

	rec = call(t, "/messages", view.Messages, http.MethodGet, pinQuery("address", "+15550000001", "type", "conversation"), "", nil)
	var page struct {
		Items []struct {
			Message map[string]any `json:"message"`
		} `json:"items"`
		Total int `json:"total"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &page); err != nil || rec.Code != http.StatusOK || page.Total != 2 || len(page.Items) != 2 {
		t.Fatalf("messages %d %s", rec.Code, rec.Body)
	}
	sms, mms := page.Items[0].Message, page.Items[1].Message
	if sms["body"] != "synthetic sms & text" || sms["direction"] != "received" || sms["box"] != "received" || sms["sender"] != "+15550000001" || sms["is_mms"] != false {
		t.Fatalf("SMS fields: %v", sms)
	}
	attrs, _ := sms["metadata"].(map[string]any)["Attributes"].(map[string]any)
	if attrs["test_sms_column"] != "" || attrs["s_chat"] != "1" || attrs["date_sent"] != "946684799000" {
		t.Fatalf("every stored native attribute must reach the viewer: %v", attrs)
	}
	occurrence := sms["occurrence"].(map[string]any)
	if occurrence["source_pos"] != sms["native_id"] || occurrence["context_ordinal"] != sms["ordinal"] ||
		occurrence["context_record_id"] != intakeview.ContextRecordID(intakeview.GenerationKey(testMatter, testPins), int64(sms["ordinal"].(float64))) {
		t.Fatalf("occurrence pins: %v", occurrence)
	}
	attachments := mms["attachments"].([]any)
	var png map[string]any
	for _, a := range attachments {
		if a.(map[string]any)["mime"] == "image/png" {
			png = a.(map[string]any)
		}
	}
	if mms["is_mms"] != true || mms["direction"] != "received" || png == nil || png["streamable"] != true || mms["media_type"] != "image/png" {
		t.Fatalf("MMS fields: %v", mms)
	}

	limited := call(t, "/messages", view.Messages, http.MethodGet, pinQuery("address", "+15550000001", "limit", "1", "offset", "1"), "", nil)
	if !strings.Contains(limited.Body.String(), `"total":2`) || !strings.Contains(limited.Body.String(), "test.png") {
		t.Fatalf("offset paging must return the second message: %s", limited.Body)
	}

	media := call(t, "/media", view.Media, http.MethodGet, pinQuery("id", png["media_id"].(string)), "", nil)
	if media.Code != http.StatusOK || media.Body.String() != "image" || media.Header().Get("Content-Type") != "image/png" ||
		media.Header().Get("Content-Security-Policy") != "sandbox; default-src 'none'" || !strings.HasPrefix(media.Header().Get("Content-Disposition"), "attachment") {
		t.Fatalf("media %d %q %v", media.Code, media.Body, media.Header())
	}
	ranged := call(t, "/media", view.Media, http.MethodGet, pinQuery("id", png["media_id"].(string)), "", http.Header{"Range": {"bytes=1-2"}})
	if ranged.Code != http.StatusPartialContent || ranged.Body.String() != "ma" {
		t.Fatalf("range %d %q", ranged.Code, ranged.Body)
	}

	summary := call(t, "/intake/generation", view.GenerationSummary, http.MethodGet, pinQuery("record", strconv.FormatInt(int64(mms["ordinal"].(float64)), 10)), "", nil)
	if !strings.Contains(summary.Body.String(), `"records":2`) || !strings.Contains(summary.Body.String(), `"b2_version_id":"b2-version-test"`) ||
		!strings.Contains(summary.Body.String(), `"record_conversation_key":"+15550000001"`) {
		t.Fatalf("summary %s", summary.Body)
	}
	if rec := call(t, "/intake/generation", view.GenerationSummary, http.MethodGet, pinQuery("record", "999"), "", nil); rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), `"record_conversation_key":null`) {
		t.Fatalf("a record that is not a message names no conversation, got %d %s", rec.Code, rec.Body)
	}
}

func TestIntakeViewRefusesWhatItCannotProve(t *testing.T) {
	f := storedFixture(t)
	view, _ := newView(t, f)
	partial := pinQuery()
	partial.Del("generation_id")
	if rec := call(t, "/conversations", view.Or(func(echo.Context) error { t.Fatal("SQLite path used"); return nil }, view.Conversations), http.MethodGet, partial, "", nil); rec.Code != http.StatusUnprocessableEntity {
		t.Fatalf("partial pins must be refused, got %d", rec.Code)
	}
	if rec := call(t, "/search", func(echo.Context) error { t.Fatal("SQLite search served a pinned request"); return nil }, http.MethodGet, pinQuery(), "", nil); rec.Code != http.StatusUnprocessableEntity {
		t.Fatalf("pinned search must be refused, got %d", rec.Code)
	}
	wrong := pinQuery()
	wrong.Set("generation_id", "other-generation")
	if rec := call(t, "/conversations", view.Conversations, http.MethodGet, wrong, "", nil); rec.Code != http.StatusNotFound {
		t.Fatalf("an unknown generation must answer Intake's 404, got %d %s", rec.Code, rec.Body)
	}

	var mmsMedia string
	rec := call(t, "/media-items", view.MediaItems, http.MethodGet, pinQuery("address", "+15550000001"), "", nil)
	var items []map[string]any
	_ = json.Unmarshal(rec.Body.Bytes(), &items)
	if len(items) != 1 {
		t.Fatalf("media items %s", rec.Body)
	}
	mmsMedia = items[0]["id"].(string)

	otherView, _ := newView(t, f, "another-subject")
	if rec := call(t, "/media", otherView.Media, http.MethodGet, pinQuery("id", mmsMedia), "", nil); rec.Code != http.StatusForbidden {
		t.Fatalf("an attachment in an unconfigured subject's home must be refused, got %d", rec.Code)
	}
	f.corruptOwner = true
	if rec := call(t, "/media", view.Media, http.MethodGet, pinQuery("id", mmsMedia), "", nil); rec.Code != http.StatusConflict {
		t.Fatalf("a manifest for another record must be refused, got %d", rec.Code)
	}
}

func TestSendToAnalysisRecordsNothingUntilTheStoreExists(t *testing.T) {
	f := storedFixture(t)
	view, _ := newView(t, f)
	body := `{"conversations":[{"conversation_key":"+15550000001","verdict":"select"}]}`
	rec := call(t, "/intake/selection", view.SubmitSelection, http.MethodPost, pinQuery(), body, nil)
	var answer struct {
		State     string                         `json:"state"`
		Decisions []intakeview.SelectionDecision `json:"decisions"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &answer); err != nil || rec.Code != http.StatusServiceUnavailable || answer.State != "selection_store_not_created" {
		t.Fatalf("send %d %s", rec.Code, rec.Body)
	}
	d := answer.Decisions[0]
	if d.Verdict != intakeview.VerdictSelect || d.Surface != intakeview.SurfaceSBVPreview || d.TargetField != intakeview.TargetFieldSelection ||
		d.Anchor.PackageID != testPins.UnitID || d.Anchor.Generation != testPins.GenerationID || d.Anchor.Conversation != "+15550000001" ||
		d.Anchor.GenerationKey != intakeview.GenerationKey(testMatter, testPins) || d.Anchor.B2VersionID == nil || *d.Anchor.B2VersionID != "b2-version-test" ||
		!strings.HasPrefix(d.RequestKey, "sbv_preview:") || d.DecidedBy != "matt" {
		t.Fatalf("decision envelope: %+v", d)
	}
	if rec := call(t, "/intake/selection", view.SubmitSelection, http.MethodPost, pinQuery(), `{"conversations":[{"conversation_key":"+15559999999","verdict":"select"}]}`, nil); rec.Code != http.StatusNotFound {
		t.Fatalf("an unknown conversation must be refused, got %d", rec.Code)
	}
	if rec := call(t, "/analysis/thread", view.AnalysisThread, http.MethodGet, pinQuery("address", "+15550000001"), "", nil); rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), `"state":"not_in_analysis"`) {
		t.Fatalf("analysis copy %d %s", rec.Code, rec.Body)
	}
}
