// Package packageprocess is STEP 2 of the owner's intake pipeline: process one package.
//
// A package is the processing unit (ADR-0101 sections 1 and 2). PackageProcessWorkflow resolves its members,
// then runs one MemberExtractWorkflow child per member. Every step is its own Temporal Activity (ADR-0101
// section 10): the orchestrator, never the owner, picks the parser, template and schema. The single
// detected-format to route-and-template table lives in this file; nothing else decides a route.
package packageprocess

import (
	"fmt"

	"github.com/Cursedpotential/probata/engine/sourceformat"
)

// Routes a member can take after format detection. They are the only four values the progress contract carries.
const (
	// RouteSBV streams the member through the SBV parser for its format (Go Activity, then independent Python
	// verification). Every RouteSBV format is one sbvadapter.StreamingFormats() lists (routes_test.go checks it).
	RouteSBV = "sbv"
	// RouteDuckDB extracts text with a retained DuckDB template on the dedicated duckdb-elt service.
	RouteDuckDB = "duckdb"
	// RouteDeferred marks media and embedded material that the separate, not yet built, embedded-material Activity owns.
	RouteDeferred = "deferred_embedded_material"
	// RouteNeedsParser marks a detected or undetected format for which no parser route exists yet. It is a visible
	// status, never a silent skip.
	RouteNeedsParser = "needs_parser"
)

// RouteEntry maps one detected format to its route and, for the DuckDB route, the retained template name.
// Inputs: none (constant data). Outputs: one row of the routing table. Effects: none. Note explains the row for
// the progress card and for reviewers.
type RouteEntry struct {
	Format   string
	Route    string
	Template string
	Note     string
}

// sourceKinds maps a detected format to the source kind a container member is registered with. The kinds are the
// values of the Intake SourceVersion.source_kind Literal. A format that is absent (an unknown or future one) is a
// plain document; routes_test.go requires every routeTable format to be listed in its expected mapping.
var sourceKinds = map[string]string{
	// Human messaging exports: SMS Backup XML, Facebook Messenger and a messages transcript.
	"smsbackuprestore_sms_xml": "human_messaging",
	"facebook_messenger_json":  "human_messaging",
	"facebook_messenger_html":  "human_messaging",
	"messages_transcript":      "human_messaging",
	// Human messaging exports with no parser route yet. They are registered with their real kind now because a
	// SourceVersion is immutable; when a route lands they parse without a re-registration (ADR-0101 section 1).
	"smsbackuprestore_calls_xml": "human_messaging",
	"imessage_html":              "human_messaging",
	"imessage_txt":               "human_messaging",
	"google_voice_html":          "human_messaging",
	"google_chat_json":           "human_messaging",
	"email_eml":                  "human_messaging",
	"email_mbox":                 "human_messaging",
	// AI conversation exports: the two official chat exports with a retained AI-chat template, and the AI
	// created-work markdown exports, which belong to the AI conversation layer, not messaging.
	"chatgpt_official_json": "ai_conversation",
	"claude_ai_export_json": "ai_conversation",
	"chat_chatgpt_md":       "ai_conversation",
	"chat_claude_md":        "ai_conversation",
	"chat_gemini_md":        "ai_conversation",
	// Images only; there is no video or audio kind in the Literal, so those stay documents.
	"media_image": "image",
}

// SourceKindFor derives the source kind a container member is registered with from what was detected in its bytes.
// Inputs: a Detection. Outputs: one of ai_conversation, human_messaging, document or image. Effects: none. Choose it
// for a member that arrives unregistered: the kind is a function of the detected format only, never of a name, and
// every format that has no better kind is a document (csv, ndjson, html, text, video, audio, empty, pdf, docx,
// generic json/xml, archives and binaries). Messaging and AI formats without a parser route yet keep their real kind,
// because a registered SourceVersion is immutable. The detection is then re-checked with ApplySourceKind.
func SourceKindFor(d Detection) string {
	if kind, ok := sourceKinds[sourceformat.CanonicalFormatID(d.DetectedFormat)]; ok {
		return kind
	}
	return "document"
}

// UnroutedTemplate names a retained DuckDB template that is deliberately not reachable from detection.
// Inputs: none. Outputs: one exception row. Effects: none. The table test requires every retained template to
// appear either in a RouteEntry or here, with a reason.
type UnroutedTemplate struct {
	Template string
	Reason   string
}

// routeTable is the ONE checked name-mapping table: detected format -> route and DuckDB template name.
// Detected formats are the identifiers produced by sourceformat.Detect, the SBV parseonly.DetectFormat
// identifiers, and the media classes of detectMedia. Template names are the keys of
// postgres.DedicatedELTTemplates (checked by routes_test.go against the engine and against
// deploy/duckdb-elt/templates.json).
var routeTable = []RouteEntry{
	{Format: "smsbackuprestore_sms_xml", Route: RouteSBV, Note: "SMS Backup & Restore XML streams through the SBV parser (owner rule, ADR-0101 section 10)"},
	{Format: "csv", Route: RouteDuckDB, Template: "csv"},
	{Format: "ndjson", Route: RouteDuckDB, Template: "ndjson"},
	{Format: "chatgpt_official_json", Route: RouteDuckDB, Template: "chatgpt_json_array"},
	{Format: "claude_ai_export_json", Route: RouteDuckDB, Template: "claude_ai_export_json"},
	{Format: "messages_transcript", Route: RouteDuckDB, Template: "imessage_text"},
	{Format: "facebook_messenger_json", Route: RouteSBV, Note: "Messenger JSON retains exact native record bytes through SBV"},
	{Format: "facebook_messenger_html", Route: RouteSBV, Note: "Messenger HTML retains exact native record bytes through SBV"},
	{Format: "generic_html_document", Route: RouteDuckDB, Template: "generic_html_document"},
	{Format: "document_txt", Route: RouteDuckDB, Template: "plain_text_document"},

	{Format: "media_image", Route: RouteDeferred, Note: "image bytes; the embedded-material Activity is not built yet"},
	{Format: "media_video", Route: RouteDeferred, Note: "video bytes; the embedded-material Activity is not built yet"},
	{Format: "media_audio", Route: RouteDeferred, Note: "audio bytes; the embedded-material Activity is not built yet"},

	{Format: "smsbackuprestore_calls_xml", Route: RouteSBV, Note: "SMS Backup & Restore call log; handled by SBV SMS XML parser (same file format as smses)"},
	// Routed to SBV 2026-11-21 (Claude Code · Opus 5.5, task sbvroutes) after their completeness test passed:
	// superindex/sbv_completeness_test.go finds every source field of the fixture in the stored record.
	{Format: "imessage_html", Route: RouteSBV, Note: "iMessage HTML export streams through the SBV parser; every element, attribute and text is kept"},
	{Format: "imessage_txt", Route: RouteSBV, Note: "iMessage TXT export streams through the SBV parser; every source line is kept"},
	{Format: "google_voice_html", Route: RouteSBV, Note: "Google Voice HTML export streams through the SBV parser; every element, attribute and text is kept"},
	{Format: "google_chat_json", Route: RouteNeedsParser, Note: "the SBV Google Chat importer drops file-level fields outside the messages array (superindex/sbv_completeness_test.go)"},
	{Format: "chat_chatgpt_md", Route: RouteNeedsParser, Note: "AI created work; the created-works Activity is not built yet"},
	{Format: "chat_claude_md", Route: RouteNeedsParser, Note: "AI created work; the created-works Activity is not built yet"},
	{Format: "chat_gemini_md", Route: RouteNeedsParser, Note: "AI created work; the created-works Activity is not built yet"},
	{Format: "json", Route: RouteNeedsParser, Note: "JSON without a recognised export signature"},
	{Format: "xml", Route: RouteNeedsParser, Note: "XML without a recognised export root"},
	{Format: "document_pdf", Route: RouteNeedsParser, Note: "document parser (Docling) is not routed here yet"},
	{Format: "document_docx", Route: RouteNeedsParser, Note: "document parser is not routed here yet"},
	{Format: "archive", Route: RouteNeedsParser, Note: "nested archive; the container extract step owns archives (ADR-0101 section 5)"},
	{Format: "binary", Route: RouteNeedsParser, Note: "opaque binary content with no media or document signature"},
	{Format: "email_eml", Route: RouteNeedsParser, Note: "SBV email importers do not expose record bytes"},
	{Format: "email_mbox", Route: RouteNeedsParser, Note: "SBV email importers do not expose record bytes"},
	{Format: "empty", Route: RouteNeedsParser, Note: "the member has no bytes"},
}

// unroutedTemplates lists retained templates detection must never select, each with the reason.
var unroutedTemplates = []UnroutedTemplate{
	{Template: "sms_xml", Reason: "SMS XML is owned by the SBV streaming route; the DuckDB template is retained for the legacy structured-ELT path only"},
	{Template: "facebook_messenger_json", Reason: "Messenger JSON uses the lossless SBV streaming route for new package runs"},
	{Template: "facebook_messenger_html", Reason: "Messenger HTML uses the lossless SBV streaming route for new package runs"},
	{Template: "chatgpt_json_array_legacy", Reason: "explicit legacy-only template; the orchestrator never selects it automatically"},
}

// RouteTable returns a copy of the routing table.
// Inputs: none. Outputs: every RouteEntry. Effects: none. Choose it for tests and diagnostics; production code
// resolves one format through RouteFor.
func RouteTable() []RouteEntry {
	return append([]RouteEntry(nil), routeTable...)
}

// UnroutedTemplates returns a copy of the deliberately unrouted retained templates.
// Inputs: none. Outputs: the exception rows. Effects: none. Choose it for tests and diagnostics.
func UnroutedTemplates() []UnroutedTemplate {
	return append([]UnroutedTemplate(nil), unroutedTemplates...)
}

// RouteFor resolves a detected format to its table row; an unknown format becomes a needs_parser row.
// Inputs: a detected format identifier. Outputs: the RouteEntry, with ok=false when the format is not in the
// table. Effects: none. Choose it as the only way to turn a detection into a route.
func RouteFor(format string) (entry RouteEntry, ok bool) {
	// A format stored before the 2026-11-22 rename resolves to the row of its registry ID.
	current := sourceformat.CanonicalFormatID(format)
	for _, row := range routeTable {
		if row.Format == current {
			return row, true
		}
	}
	return RouteEntry{Format: format, Route: RouteNeedsParser, Note: fmt.Sprintf("no parser route for detected format %q", format)}, false
}

// routeForDetection refines the shared transcript format with its byte-detected grammar.
// Inputs: detected format and signature. Output: the retained route/template. Effects: none.
func routeForDetection(format, signature string) RouteEntry {
	entry, _ := RouteFor(format)
	if format == "messages_transcript" && signature == "bracketed_message_transcript_v1" {
		entry.Template = "bracketed_message_transcript_v1"
	}
	return entry
}
