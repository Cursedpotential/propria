// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task fmtrename).
package sourceformat

import "strings"

// Registry format IDs renamed on 2026-11-22 under the owner's naming rule (OWNER-RULES 2026-11-21 01:08-01:19 and
// 2026-11-22 18:02): an export is <platform>_<export>_<format>, a standalone document is document_<type>. The AI
// Markdown IDs (ChatGPTMarkdown, ClaudeMarkdown, GeminiMarkdown) are in ai.go.
const (
	GoogleFiRecords      = "google_fi_records_tsv"
	GoogleFiHistory      = "google_fi_history_csv"
	GooglePhotosComments = "google_photos_comments_json"
)

const (
	SMSBackupRestoreSMSXML   = "smsbackuprestore_sms_xml"
	SMSBackupRestoreCallsXML = "smsbackuprestore_calls_xml"
	DocumentPDF              = "document_pdf"
	DocumentDOCX             = "document_docx"
	DocumentTXT              = "document_txt"
)

// legacyFormatIDs maps each format ID retired by the 2026-11-22 rename to its registry ID. Nothing emits the old
// IDs any more, but rows, package metadata and Temporal workflow histories stored before the rename still carry
// them, so a reader passes a stored ID through CanonicalFormatID before comparing it, and old generations stay
// readable. This is the one Go list of the old IDs; registry/formats.yaml lists the same pairs as aliases.
var legacyFormatIDs = map[string]string{
	"smsbackuprestore_xml":   SMSBackupRestoreSMSXML,
	"callsbackuprestore_xml": SMSBackupRestoreCallsXML,
	"pdf":                    DocumentPDF,
	"docx":                   DocumentDOCX,
	"text":                   DocumentTXT,
	"chatgpt_markdown":       ChatGPTMarkdown,
	"gemini_markdown":        GeminiMarkdown,
	"claude_markdown":        ClaudeMarkdown,
}

// CanonicalFormatID returns the registry format ID for a stored or detected one.
// Inputs: a format ID, possibly one stored before the 2026-11-22 rename. Outputs: the current registry ID (the input,
// trimmed, when it was not renamed). Effects: none. Use it only on values that are registry format IDs.
func CanonicalFormatID(id string) string {
	id = strings.TrimSpace(id)
	if current, ok := legacyFormatIDs[id]; ok {
		return current
	}
	return id
}

// FormatIDsStoredAs returns every ID a stored row may carry for one registry format: the ID itself first, then the
// retired ID it replaced, if any. Inputs: a current registry ID. Outputs: one or two IDs. Effects: none. Use it to
// build SQL IN lists over stored rows.
func FormatIDsStoredAs(id string) []string {
	id = strings.TrimSpace(id)
	ids := []string{id}
	for old, current := range legacyFormatIDs {
		if current == id {
			ids = append(ids, old)
		}
	}
	return ids
}
