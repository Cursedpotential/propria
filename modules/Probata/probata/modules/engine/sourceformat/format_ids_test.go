// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task fmtrename).
package sourceformat

import (
	"slices"
	"testing"
)

// TestRetiredFormatIDsStayReadable pins the 2026-11-22 rename: every retired ID a stored row may carry resolves to
// its registry ID, current IDs and unrelated IDs pass through unchanged, and SQL lists carry both spellings.
func TestRetiredFormatIDsStayReadable(t *testing.T) {
	renamed := map[string]string{
		"smsbackuprestore_xml":   "smsbackuprestore_sms_xml",
		"callsbackuprestore_xml": "smsbackuprestore_calls_xml",
		"pdf":                    "document_pdf",
		"docx":                   "document_docx",
		"text":                   "document_txt",
		"chatgpt_markdown":       "chat_chatgpt_md",
		"gemini_markdown":        "chat_gemini_md",
		"claude_markdown":        "chat_claude_md",
	}
	for old, current := range renamed {
		if got := CanonicalFormatID(" " + old + " "); got != current {
			t.Fatalf("CanonicalFormatID(%q) = %q, want %q", old, got, current)
		}
		if got := CanonicalFormatID(current); got != current {
			t.Fatalf("CanonicalFormatID(%q) = %q, want it unchanged", current, got)
		}
		if got := FormatIDsStoredAs(current); !slices.Equal(got, []string{current, old}) {
			t.Fatalf("FormatIDsStoredAs(%q) = %v", current, got)
		}
	}
	if len(legacyFormatIDs) != len(renamed) {
		t.Fatalf("legacy map has %d entries, want exactly the %d ruled renames", len(legacyFormatIDs), len(renamed))
	}
	for _, unchanged := range []string{"csv", "json", "xml", "imessage_txt", "chatgpt", "claude", "plain_text"} {
		if got := CanonicalFormatID(unchanged); got != unchanged {
			t.Fatalf("CanonicalFormatID(%q) = %q", unchanged, got)
		}
		if got := FormatIDsStoredAs(unchanged); !slices.Equal(got, []string{unchanged}) {
			t.Fatalf("FormatIDsStoredAs(%q) = %v", unchanged, got)
		}
	}
}
