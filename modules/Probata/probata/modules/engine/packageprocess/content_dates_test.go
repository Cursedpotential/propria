package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task datesfix). Unit checks only: the rows below have the shape the live
// /context/records route answered for the chatgpt generation 875974539a31… (read 2026-11-16), with made-up values.
// They are not proof; the parent proves the proposal on the real generation after deploy.

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strconv"
	"strings"
	"testing"
)

// recordsServer serves the given rows as /context/records pages of `page` rows, checking the pins it is sent.
func recordsServer(t *testing.T, rows []map[string]any, page int) *httptest.Server {
	t.Helper()
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		q := r.URL.Query()
		if r.URL.Path != "/context/records" || q.Get("generation_id") != "gen" || q.Get("matter_id") != "m" || q.Get("occurrence_id") != "o" || q.Get("version_id") != "v" {
			http.Error(w, "wrong selection", http.StatusNotFound)
			return
		}
		after, _ := strconv.Atoi(q.Get("after_ordinal"))
		start := after + 1
		end := start + page
		if end > len(rows) {
			end = len(rows)
		}
		body := map[string]any{"items": rows[start:end], "next_after_ordinal": nil}
		if end < len(rows) {
			body["next_after_ordinal"] = end - 1
		}
		_ = json.NewEncoder(w).Encode(body)
	}))
}

func envelope(ordinal, index int, title string, created, updated any, id string) map[string]any {
	return map[string]any{"ordinal": ordinal, "kind": "duckdb.object", "occurred_at": nil, "content": nil,
		"locator": map[string]any{"native_metadata": map[string]any{"conversation_index": index,
			"stored_bytes_representation": envelopeRepresentation,
			"source_row":                  map[string]any{"title": title, "create_time": created, "update_time": updated, "conversation_id": id}}},
		"native": map[string]any{"fields": map[string]any{}}}
}

func message(ordinal, index int, occurred any, id string) map[string]any {
	return map[string]any{"ordinal": ordinal, "kind": "duckdb.message", "occurred_at": occurred, "content": "x",
		"locator": map[string]any{"native_metadata": map[string]any{"conversation_index": index,
			"stored_bytes_representation": "duckdb_canonical_native_mapping_slot_json", "source_row": map[string]any{"id": "n", "message": map[string]any{}}}},
		"native": map[string]any{"fields": map[string]any{"conversation_id": id}}}
}

func emptySlot(ordinal, index int) map[string]any {
	return map[string]any{"ordinal": ordinal, "kind": "duckdb.object", "occurred_at": nil,
		"locator": map[string]any{"native_metadata": map[string]any{"conversation_index": index,
			"stored_bytes_representation": "duckdb_canonical_native_mapping_slot_json", "source_row": map[string]any{"id": "client-created-root", "message": nil}}},
		"native": map[string]any{"fields": map[string]any{}}}
}

func chatRows() []map[string]any {
	// The JSON numbers stay exact through json.Number so the microseconds are those written.
	return []map[string]any{
		envelope(0, 0, "Custody notes", json.Number("1766103377.108157"), json.Number("1766258673.382622"), "c-0"),
		message(1, 0, "2025-12-19T00:34:18.307592Z", "c-0"),
		message(2, 0, "2025-12-20T19:20:00Z", "c-0"),
		message(3, 0, nil, "c-0"), // a system message without its own time stays undated
		emptySlot(4, 0),
		envelope(5, 1, "Earlier chat", json.Number("1765200301.877506"), nil, "c-1"),
		message(6, 1, "2025-12-08T13:25:10Z", "c-1"),
	}
}

func TestContentDatesComeFromTheChatsNotTheFile(t *testing.T) {
	server := recordsServer(t, chatRows(), 2) // pages of 2 rows exercise the cursor
	defer server.Close()
	a := &Activities{ReviewAPIURL: server.URL, HTTP: server.Client()}
	in := MetadataProposalRequest{FileKey: "f1", PackageID: "pkg", SourceType: "ai_chat", MatterID: "m", OccurrenceID: "o", VersionID: "v", GenerationID: "gen"}
	proposal, err := a.ProposeFileMetadata(context.Background(), in)
	if err != nil {
		t.Fatal(err)
	}
	fields := map[string]ProposedField{}
	for _, field := range proposal.Fields {
		fields[field.Field] = field
	}
	if len(proposal.Fields) != 13 {
		t.Fatalf("ai_chat proposal has %d fields, want 12 + content_dates", len(proposal.Fields))
	}
	var dates ContentDates
	if err := json.Unmarshal(fields["content_dates"].Value, &dates); err != nil {
		t.Fatalf("content_dates %s: %v", fields["content_dates"].Value, err)
	}
	if dates.FirstMessageAt != "2025-12-08T13:25:10Z" || dates.LastMessageAt != "2025-12-20T19:20:00Z" || dates.ConversationsTotal != 2 ||
		dates.DatedMessages != 3 || dates.UndatedMessages != 1 || dates.ConversationsTruncated || len(dates.Conversations) != 2 {
		t.Fatalf("file-level dates %+v", dates)
	}
	first := dates.Conversations[0]
	if *first.ConversationIndex != 0 || first.ConversationID != "c-0" || first.Title != "Custody notes" ||
		first.CreatedAt != "2025-12-19T00:16:17.108157Z" || first.CreatedAtRaw != "1766103377.108157" || first.UpdatedAt != "2025-12-20T19:24:33.382622Z" ||
		first.FirstMessageAt != "2025-12-19T00:34:18.307592Z" || first.LastMessageAt != "2025-12-20T19:20:00Z" || first.DatedMessages != 2 || first.UndatedMessages != 1 {
		t.Fatalf("conversation 0 %+v", first)
	}
	second := dates.Conversations[1]
	if second.UpdatedAt != "" || second.FirstMessageAt != "2025-12-08T13:25:10Z" || second.LastMessageAt != second.FirstMessageAt {
		t.Fatalf("conversation 1 %+v", second)
	}
	if !strings.Contains(fields["content_dates"].Source, "generation gen") {
		t.Fatalf("content_dates source %q", fields["content_dates"].Source)
	}
	if string(fields["discovered_at"].Value) != `{"from":"2025-12-08T13:25:10Z","to":"2025-12-20T19:20:00Z"}` ||
		!strings.Contains(fields["discovered_at"].Source, "provisional") || !strings.Contains(fields["discovered_at"].Source, "not from the file date") {
		t.Fatalf("discovered_at %+v", fields["discovered_at"])
	}
	if !strings.Contains(fields["file_created_at"].Source, "provenance only") {
		t.Fatalf("file_created_at %+v", fields["file_created_at"])
	}
	if proposal.ContentRange == nil || proposal.ContentRange.FirstMessageAt != dates.FirstMessageAt || proposal.ContentRange.ConversationsTotal != 2 {
		t.Fatalf("content range %+v", proposal.ContentRange)
	}
}

func TestAIChatNeverFallsBackToTheFileDate(t *testing.T) {
	// No records route configured: content_dates and discovered_at stay null with the reason; the file date is not used.
	proposal, err := (&Activities{}).ProposeFileMetadata(context.Background(), MetadataProposalRequest{FileKey: "f1", PackageID: "pkg", SourceType: "ai_chat",
		MatterID: "m", OccurrenceID: "o", VersionID: "v", GenerationID: "gen"})
	if err != nil {
		t.Fatal(err)
	}
	for _, field := range proposal.Fields {
		switch field.Field {
		case "content_dates":
			if string(field.Value) != "null" || !strings.Contains(field.Source, ReviewAPIURLEnv) {
				t.Fatalf("content_dates %+v", field)
			}
		case "discovered_at":
			if string(field.Value) != "null" || !strings.Contains(field.Source, "not proposed from the file date") {
				t.Fatalf("discovered_at %+v", field)
			}
		}
	}
	if proposal.ContentRange != nil {
		t.Fatalf("content range without records: %+v", proposal.ContentRange)
	}
	// A failing route also leaves the values null with the reason; it never fails the file.
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { http.Error(w, "down", http.StatusServiceUnavailable) }))
	defer server.Close()
	proposal, err = (&Activities{ReviewAPIURL: server.URL}).ProposeFileMetadata(context.Background(), MetadataProposalRequest{FileKey: "f1", PackageID: "pkg",
		SourceType: "ai_chat", MatterID: "m", OccurrenceID: "o", VersionID: "v", GenerationID: "gen"})
	if err != nil {
		t.Fatal(err)
	}
	for _, field := range proposal.Fields {
		if field.Field == "content_dates" && (string(field.Value) != "null" || !strings.Contains(field.Source, "HTTP 503")) {
			t.Fatalf("content_dates on 503 %+v", field)
		}
	}
}

func TestConversationListIsBoundedAndSaysSo(t *testing.T) {
	acc := newContentAccumulator()
	for i := 0; i < maxListedConversations+3; i++ {
		index := int64(i)
		var row contentRow
		row.Kind = "duckdb.message"
		row.Locator.NativeMetadata.ConversationIndex = &index
		at := "2025-01-01T00:00:00Z"
		row.OccurredAt = &at
		acc.add(row)
	}
	out := acc.result()
	if out.ConversationsTotal != maxListedConversations+3 || len(out.Conversations) != maxListedConversations || !out.ConversationsTruncated || out.DatedMessages != maxListedConversations+3 {
		t.Fatalf("bounded list: total %d listed %d truncated %v", out.ConversationsTotal, len(out.Conversations), out.ConversationsTruncated)
	}
}

func TestNativeTimeKeepsTheDigits(t *testing.T) {
	for raw, want := range map[string]string{
		"1766103377.108157":      "2025-12-19T00:16:17.108157Z",
		"1766103377":             "2025-12-19T00:16:17Z",
		`"2025-12-19T00:16:17Z"`: "2025-12-19T00:16:17Z",
		"null":                   "",
		`"not a time"`:           "",
		"-5":                     "",
	} {
		at, _, ok := nativeTime(json.RawMessage(raw))
		got := ""
		if ok {
			got = formatTime(at)
		}
		if got != want {
			t.Fatalf("nativeTime(%s) = %q, want %q", raw, got, want)
		}
	}
}
