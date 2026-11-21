package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).

import (
	"testing"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// TestStreamingIdentityParity pins the SBV streaming identity for SMS Backup & Restore XML. Intake's
// tests/test_sbv_context_identity.py pins the same string, so a one-sided change fails in CI, not as a live 409.
func TestStreamingIdentityParity(t *testing.T) {
	if got := StreamingParserIdentity("smsbackuprestore_xml"); got != "sbv_streaming:smsbackuprestore_xml:1.5.0" {
		t.Fatalf("identity = %q", got)
	}
	if got := StreamingParserID("smsbackuprestore_xml"); got != "sbv_streaming:smsbackuprestore_xml" {
		t.Fatalf("parser id = %q", got)
	}
}

// TestStreamingImporterIsTheOneTranslation proves every streaming format resolves to a parse-only importer that
// New accepts, call logs read through the SMS importer, and unlisted formats are refused.
func TestStreamingImporterIsTheOneTranslation(t *testing.T) {
	for _, format := range StreamingFormats() {
		importer, hint, err := StreamingImporter(format)
		if err != nil || hint == "" {
			t.Fatalf("%s: %q %q %v", format, importer, hint, err)
		}
		if _, err := parseonly.New(importer); err != nil {
			t.Fatalf("%s: parse-only importer %q refused: %v", format, importer, err)
		}
	}
	if importer, _, _ := StreamingImporter("callsbackuprestore_xml"); importer != "smsbackuprestore_xml" {
		t.Fatalf("calls importer = %q", importer)
	}
	for _, format := range []string{"csv", "ndjson", "chatgpt_official_json", "email_eml", ""} {
		if _, _, err := StreamingImporter(format); err == nil {
			t.Fatalf("%q accepted", format)
		}
	}
}
