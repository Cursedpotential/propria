package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes: one parser identity for every SBV-routed format).

import (
	"fmt"
	"strings"

	"github.com/Cursedpotential/probata/engine/sourceformat"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// StreamingParserVersion is the default SBV streaming wire version. 1.5.0 is the
// full-attribute SMS Backup & Restore wire (Metadata.Attributes and BackupRoot). Bump it only together with
// PARSER_VERSION in Consignatio/Intake/backend/src/casebible_index/investigation/sbv_context.py: the identity feeds
// GenerationID, so a one-sided bump splits or collides generations.
const StreamingParserVersion = "1.5.0"

// StreamingSMSVersion retains raw MMS by original byte range and decoded parts by B2 version.
const StreamingSMSVersion = "1.6.0"

// StreamingHTMLVersion counts HTML void elements without swallowing subsequent messages.
const StreamingHTMLVersion = "1.7.0"

// streamingParserPrefix starts every SBV streaming parser ID; sbv_context.py validates the same scheme.
const streamingParserPrefix = "sbv_streaming:"

// streamingFormats lists the registry format IDs the SBV streaming route parses, each with the parse-only importer
// that reads it and the file name the SBV detector is asked to confirm it under. The detector's extension check is
// satisfied by this canonical name, never by the member's own name (detection belongs to Container Studio; the
// Extract Activity only confirms that the importer for the given format recognises the bytes). Call logs are read
// by the SMS Backup & Restore importer, which decodes <call> records. A format that is not listed has no SBV
// streaming route.
var streamingFormats = map[string]struct{ importer, hintName string }{
	"smsbackuprestore_sms_xml":   {parseonly.FormatSMSBackupXML, "source.xml"},
	"smsbackuprestore_calls_xml": {parseonly.FormatSMSBackupXML, "source.xml"},
	"imessage_txt":               {parseonly.FormatIMessageTXT, "source.txt"},
	"imessage_html":              {parseonly.FormatIMessageHTML, "source.html"},
	"google_voice_html":          {parseonly.FormatGoogleVoice, "source.html"},
	"textnow_html":               {parseonly.FormatTextNowHTML, "source.html"},
	"facebook_messenger_json":    {parseonly.FormatFacebookJSON, "message_1.json"},
	"facebook_messenger_html":    {parseonly.FormatFacebookHTML, "message_1.html"},
}

// StreamingParserID returns the SBV streaming parser ID of one registry format: sbv_streaming:<format>.
// Inputs: a registry format ID (for example smsbackuprestore_sms_xml). Outputs: the parser ID stored on the
// generation. Effects: none. It does not check the format; StreamingImporter does.
func StreamingParserID(format string) string {
	return streamingParserPrefix + strings.TrimSpace(format)
}

// StreamingParserIdentity returns the parser string an SBV member's GenerationID is hashed from:
// sbv_streaming:<format>:<StreamingParserVersion>. Inputs: a registry format ID. Outputs: the identity, for example
// sbv_streaming:smsbackuprestore_sms_xml:1.6.0. Effects: none. packageprocess/workflow.go, superindex/sbv_context.go and
// agent/tools.go all call it, so the three can never disagree.
func StreamingParserIdentity(format string) string {
	return StreamingParserID(format) + ":" + StreamingWireVersion(format)
}

// StreamingWireVersion keeps existing generations for other SBV importers readable.
func StreamingWireVersion(format string) string {
	switch strings.TrimSpace(format) {
	case "imessage_html", "google_voice_html", "textnow_html":
		return StreamingHTMLVersion
	case "smsbackuprestore_sms_xml":
		return StreamingSMSVersion
	}
	return StreamingParserVersion
}

// StreamingImporter resolves a registry format to the parse-only importer the SBV streaming route runs and the
// canonical file name its detector confirms the bytes under. Inputs: a registry format ID. Outputs: the parseonly
// format and hint name, or an error naming the format when it has no SBV streaming route. Effects: none. A format
// ID retired by the 2026-11-22 rename (carried by a run started before it) resolves to its registry ID's importer.
func StreamingImporter(format string) (importer, hintName string, err error) {
	entry, ok := streamingFormats[sourceformat.CanonicalFormatID(format)]
	if !ok {
		return "", "", fmt.Errorf("format %q has no SBV streaming route", format)
	}
	return entry.importer, entry.hintName, nil
}

// StreamingFormats returns the registry format IDs the SBV streaming route parses, for tests and diagnostics.
// Inputs: none. Outputs: the IDs in no particular order. Effects: none.
func StreamingFormats() []string {
	formats := make([]string, 0, len(streamingFormats))
	for format := range streamingFormats {
		formats = append(formats, format)
	}
	return formats
}
