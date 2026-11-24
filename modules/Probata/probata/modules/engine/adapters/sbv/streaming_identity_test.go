package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).

import (
	"testing"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// TestStreamingIdentityParity pins the SBV streaming identity for SMS Backup & Restore XML. Intake's
// tests/test_sbv_context_identity.py pins the same string, so a one-sided change fails in CI, not as a live 409.
func TestStreamingIdentityParity(t *testing.T) {
	if got := StreamingParserIdentity("smsbackuprestore_sms_xml"); got != "sbv_streaming:smsbackuprestore_sms_xml:1.6.0" {
		t.Fatalf("identity = %q", got)
	}
	if got := StreamingParserID("smsbackuprestore_sms_xml"); got != "sbv_streaming:smsbackuprestore_sms_xml" {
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
	if importer, _, _ := StreamingImporter("smsbackuprestore_calls_xml"); importer != "smsbackuprestore_sms_xml" {
		t.Fatalf("calls importer = %q", importer)
	}
	for _, format := range []string{"csv", "ndjson", "chatgpt_official_json", "email_eml", ""} {
		if _, _, err := StreamingImporter(format); err == nil {
			t.Fatalf("%q accepted", format)
		}
	}
}

// TestRetiredStreamingFormatsKeepTheirGenerations proves a run started before the 2026-11-22 rename still resolves
// its importer, while its identity, which feeds GenerationID, stays exactly what it stored.
func TestRetiredStreamingFormatsKeepTheirGenerations(t *testing.T) {
	for old, current := range map[string]string{"smsbackuprestore_xml": "smsbackuprestore_sms_xml", "callsbackuprestore_xml": "smsbackuprestore_calls_xml"} {
		got, _, err := StreamingImporter(old)
		want, _, _ := StreamingImporter(current)
		if err != nil || got != want {
			t.Fatalf("%s: importer %q %v, want %q", old, got, err, want)
		}
		if identity := StreamingParserIdentity(old); identity != "sbv_streaming:"+old+":1.5.0" {
			t.Fatalf("%s: stored identity changed to %q", old, identity)
		}
	}
}
