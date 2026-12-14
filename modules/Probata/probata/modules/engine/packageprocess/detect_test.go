package packageprocess

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const chatGPTExport = `[{"title":"T","conversation_id":"c1","mapping":{"n1":{"message":{"author":{"role":"user"},"content":{"content_type":"text","parts":["hi"]}}}}}]`

func claudeExport(t *testing.T) []byte {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join("..", "sourceformat", "testdata", "claude-array.json"))
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

// TestDetectMemberChoosesTheRouteFromBytesOnly checks one fixture per route-defining format.
func TestDetectMemberChoosesTheRouteFromBytesOnly(t *testing.T) {
	cases := []struct {
		name, content, hint string
		format, route, tmpl string
	}{
		{"sms xml", "<?xml version='1.0' encoding='UTF-8'?>\n<smses count=\"1\"><sms address=\"+1\" date=\"1\" type=\"1\" body=\"x\"/></smses>", "sms-2026.xml", "smsbackuprestore_sms_xml", RouteSBV, ""},
		{"call log xml", "<?xml version='1.0'?><calls count=\"1\"><call number=\"1\"/></calls>", "calls.xml", "smsbackuprestore_calls_xml", RouteSBV, ""},
		{"other xml", "<?xml version='1.0'?><config><a/></config>", "x.xml", "xml", RouteNeedsParser, ""},
		{"chatgpt export", chatGPTExport, "conversations.json", "chatgpt_official_json", RouteDuckDB, "chatgpt_json_array"},
		{"ndjson", "{\"a\":1}\n{\"a\":2}\n", "rows.txt", "ndjson", RouteDuckDB, "ndjson"},
		{"csv", "a,b,c\n1,2,3\n4,5,6\n", "data", "csv", RouteDuckDB, "csv"},
		{"transcript", "[2026-01-01 10:00 AM] Alice:\nhello\n\n[2026-01-01 10:05 AM] Bob:\nhi\n", "t.txt", "messages_transcript", RouteDuckDB, "bracketed_message_transcript_v1"},
		{"plain text", "Just some notes about a day.\nSecond line.\n", "notes.bin", "document_txt", RouteDuckDB, "plain_text_document"},
		{"generic html", "<html><body><p>hello</p></body></html>", "page.html", "generic_html_document", RouteDuckDB, "generic_html_document"},
		{"unrecognised json", `{"hello":"world"}`, "users.json", "json", RouteNeedsParser, ""},
		{"generic json named like a chat export", `{"hello":"world"}`, "conversations.json", "json", RouteNeedsParser, ""},
		{"generic json array named like a chat export", `[{"hello":"world"}]`, "my-conversations.json", "json", RouteNeedsParser, ""},
		{"pdf", "%PDF-1.7\n1 0 obj", "a.pdf", "document_pdf", RouteNeedsParser, ""},
		{"zip", "PK\x03\x04rest", "a.zip", "archive", RouteNeedsParser, ""},
		{"opaque binary", "\x00\x01\x02\xfe\xfd\x00binary", "blob", "binary", RouteNeedsParser, ""},
		{"empty", "   \n", "e.txt", "empty", RouteNeedsParser, ""},
		{"jpeg", "\xff\xd8\xff\xe0\x00\x10JFIF", "a.dat", "media_image", RoutePhotoMetadata, ""},
		{"png", "\x89PNG\r\n\x1a\n\x00\x00", "a.dat", "media_image", RoutePhotoMetadata, ""},
		{"heic", "\x00\x00\x00\x18ftypheic\x00\x00", "a.dat", "media_image", RoutePhotoMetadata, ""},
		{"mp4", "\x00\x00\x00\x18ftypisom\x00\x00", "a.dat", "media_video", RouteDeferred, ""},
		{"m4a", "\x00\x00\x00\x18ftypM4A \x00\x00", "a.dat", "media_audio", RouteDeferred, ""},
		{"amr voicemail", "#!AMR\n\x3c\x00", "a.dat", "media_audio", RouteDeferred, ""},
		{"utf-16 text is not audio", "\xff\xfeh\x00i\x00", "a.txt", "binary", RouteNeedsParser, ""},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			got := DetectMember([]byte(c.content), c.hint)
			if got.DetectedFormat != c.format || got.Route != c.route || got.Template != c.tmpl {
				t.Fatalf("DetectMember = %+v, want format %q route %q template %q", got, c.format, c.route, c.tmpl)
			}
			if (c.route == RouteNeedsParser || c.route == RouteDeferred) && got.Reason == "" {
				t.Fatalf("%s must carry a visible reason: %+v", c.route, got)
			}
		})
	}
}

// TestDetectMemberClaudeExportAndNameIndependence proves a name never decides the parser.
func TestDetectMemberClaudeExportAndNameIndependence(t *testing.T) {
	export := claudeExport(t)
	for _, name := range []string{"conversations.json", "photo.jpg", "notes.csv", ""} {
		got := DetectMember(export, name)
		if got.DetectedFormat != "claude_ai_export_json" || got.Route != RouteDuckDB || got.Template != "claude_ai_export_json" {
			t.Fatalf("name %q changed the decision: %+v", name, got)
		}
	}
}

// TestDetectMemberUsesTheSBVDetectorOnlyToRefineGenericResults checks the refinement and the SMS confirmation.
func TestDetectMemberUsesTheSBVDetectorOnlyToRefineGenericResults(t *testing.T) {
	// A Facebook Messenger-looking JSON is decided by the byte detector, whatever SBV says.
	messenger := `{"participants":[{"name":"A"}],"messages":[{"sender_name":"A","timestamp_ms":1,"content":"x"}]}`
	if got := DetectMember([]byte(messenger), "message_1.json"); got.DetectedFormat != "facebook_messenger_json" || got.Route != RouteSBV {
		t.Fatalf("messenger: %+v", got)
	}
	// SMS root without the SBV importer's confirmation is not streamed.
	got := DetectMember([]byte("<smses count=\"1\">"), "x.xml")
	if got.DetectedFormat != "smsbackuprestore_sms_xml" {
		t.Fatalf("expected the byte detector's SMS decision, got %+v", got)
	}
	if got.Route == RouteSBV && got.SBVFormat != "smsbackuprestore_sms_xml" {
		t.Fatalf("sbv route chosen without SBV confirmation: %+v", got)
	}
}

// TestDetectMemberLargeFirstConversationStillDetected shows detection reads a long prefix, not a few KiB.
func TestDetectMemberLargeFirstConversationStillDetected(t *testing.T) {
	big := `[{"uuid":"c1","name":"Big","chat_messages":[{"uuid":"m1","sender":"human","text":"` + strings.Repeat("x", 1<<20) + `"}]}]`
	if got := DetectMember([]byte(big), ""); got.DetectedFormat != "claude_ai_export_json" || got.Route != RouteDuckDB {
		t.Fatalf("a first conversation of about 1 MiB must still be detected: %+v", got)
	}
}

// TestApplySourceKindMakesImpossibleRoutesVisible checks the two downgrades.
func TestApplySourceKindMakesImpossibleRoutesVisible(t *testing.T) {
	sms := Detection{DetectedFormat: "smsbackuprestore_sms_xml", Route: RouteSBV}
	if got := ApplySourceKind(sms, "human_messaging"); got.Route != RouteSBV {
		t.Fatalf("human_messaging SMS must stay sbv: %+v", got)
	}
	if got := ApplySourceKind(sms, "document"); got.Route != RouteNeedsParser || got.Reason == "" {
		t.Fatalf("SMS in a non human_messaging source must be needs_parser: %+v", got)
	}
	text := Detection{DetectedFormat: "document_txt", Route: RouteDuckDB, Template: "plain_text_document"}
	if got := ApplySourceKind(text, "ai_conversation"); got.Route != RouteNeedsParser || got.Template != "" {
		t.Fatalf("plain text in an AI package must be needs_parser: %+v", got)
	}
	chat := Detection{DetectedFormat: "chatgpt_official_json", Route: RouteDuckDB, Template: "chatgpt_json_array"}
	if got := ApplySourceKind(chat, "ai_conversation"); got.Route != RouteDuckDB {
		t.Fatalf("an AI chat export in an AI package must stay duckdb: %+v", got)
	}
	if got := ApplySourceKind(text, "document"); got.Route != RouteDuckDB {
		t.Fatalf("plain text in a document package must stay duckdb: %+v", got)
	}
}

// TestEveryDetectedFormatHasARouteRow runs the byte detector's whole vocabulary through the table.
func TestEveryDetectedFormatHasARouteRow(t *testing.T) {
	for _, format := range []string{"document_pdf", "document_docx", "archive", "imessage_html", "facebook_messenger_html", "generic_html_document",
		"smsbackuprestore_sms_xml", "smsbackuprestore_calls_xml", "xml", "chatgpt_official_json", "claude_ai_export_json",
		"facebook_messenger_json", "ndjson", "binary", "document_txt", "chat_chatgpt_md", "chat_claude_md", "chat_gemini_md",
		"messages_transcript", "json", "csv", "media_image", "media_video", "media_audio", "empty"} {
		if _, ok := RouteFor(format); !ok {
			t.Errorf("detected format %q has no route table row", format)
		}
	}
}

// TestDetectMemberNativeCountOnlyWhereTheFormatDeclaresOne checks the SMS root count and its absence elsewhere.
func TestDetectMemberNativeCountOnlyWhereTheFormatDeclaresOne(t *testing.T) {
	sms := DetectMember([]byte("<?xml version='1.0' encoding='UTF-8'?>\n<smses count=\"1234\" backup_set=\"x\"><sms address=\"+1\" date=\"1\" type=\"1\" body=\"x\"/></smses>"), "sms.xml")
	if sms.NativeCount == nil || *sms.NativeCount != 1234 {
		t.Fatalf("SMS root count: %+v", sms)
	}
	messenger := `{"participants":[{"name":"A"}],"messages":[{"sender_name":"A","timestamp_ms":1,"content":"x"}]}`
	if got := DetectMember([]byte(messenger), ""); got.NativeCount != nil {
		t.Fatalf("a messages array length is not a native count: %+v", got)
	}
	if got := DetectMember([]byte(chatGPTExport), ""); got.NativeCount != nil {
		t.Fatalf("no native count expected: %+v", got)
	}
}
