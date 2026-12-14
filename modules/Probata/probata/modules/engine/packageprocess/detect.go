package packageprocess

import (
	"bytes"
	"regexp"
	"strconv"

	"github.com/Cursedpotential/probata/engine/sourceformat"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// PrefixBytes is how much of a member the detection read fetches: the detector's own read limit plus one byte,
// so sourceformat.SignatureHead can tell a cut prefix from a whole file.
// This bounds detection only. It never limits extraction, which streams the whole member.
const PrefixBytes = sourceformat.ReadLimit + 1

// Detection is the orchestrator's decision about one member.
// Inputs: produced by DetectMember and ApplySourceKind. Outputs: the detected format, the route, the retained
// template and the human-readable reason. Effects: none. SBVFormat records what the SBV detector said, for
// transparency, even when the byte detector decided.
type Detection struct {
	DetectedFormat string `json:"detected_format"`
	Signature      string `json:"signature,omitempty"`
	SBVFormat      string `json:"sbv_format,omitempty"`
	Route          string `json:"route"`
	Template       string `json:"template,omitempty"`
	Reason         string `json:"reason,omitempty"`
	// NativeCount is the record count the format itself declares (the SMS XML root `count=` attribute), when it
	// declares one. It is nil otherwise; a derived length such as a messages array is never a native count.
	NativeCount *int `json:"native_count,omitempty"`
	// ArchiveMember identifies the native payload inside the unchanged pinned ZIP.
	// It is selected from actual member bytes, never the original filename.
	ArchiveMember      string `json:"archive_member,omitempty"`
	ArchiveMemberBytes int64  `json:"archive_member_bytes,omitempty"`
	// E1 registry detection only (empty from the legacy detect Activity). SourceKind is the kind an unregistered
	// member is registered with; SourceType and RegistryVersion come from the format registry.
	// Byline: Claude Code · Opus 5.5 · 2026-11-16.
	SourceKind      string `json:"source_kind,omitempty"`
	SourceType      string `json:"source_type,omitempty"`
	RegistryVersion string `json:"registry_version,omitempty"`
}

// smsRootCount reads the `count` attribute of the <smses> root element.
var smsRootCount = regexp.MustCompile(`(?s)<smses\b[^>]*?\bcount\s*=\s*["'](\d+)["']`)

// nativeCount extracts the record count a detected format declares about itself.
// Inputs: the detected format and the leading bytes. Outputs: the declared count, or nil when the format declares
// none or the attribute is outside the prefix. Effects: none. Only SMS Backup & Restore XML declares one.
func nativeCount(format string, head []byte) *int {
	if format != sourceformat.SMSBackupRestoreSMSXML {
		return nil
	}
	if len(head) > parseonly.DetectHeadBytes {
		head = head[:parseonly.DetectHeadBytes]
	}
	match := smsRootCount.FindSubmatch(head)
	if match == nil {
		return nil
	}
	n, err := strconv.Atoi(string(match[1]))
	if err != nil {
		return nil
	}
	return &n
}

// genericFormats are byte-detector results that are too general to refuse a more specific SBV answer.
var genericFormats = map[string]bool{"json": true, "xml": true, sourceformat.DocumentTXT: true}

// DetectMember decides format and route from a member's leading bytes, never from its name or declared format.
// Inputs: the leading bytes (up to PrefixBytes) and the member's name, which only hints the SBV detector.
// Outputs: a Detection with route, template and reason. Effects: none, no I/O. Choose it inside the detection
// Activity. The byte detector (sourceformat.Detect) decides first because the retained templates are keyed to
// it; the SBV detector (parseonly.DetectFormat) refines only a generic json, xml or text result, only when it
// gives the same answer from the bytes without the name, and must confirm SMS Backup XML before the sbv route is
// chosen.
func DetectMember(head []byte, name string) Detection {
	if len(bytes.TrimSpace(head)) == 0 {
		return finish(Detection{DetectedFormat: "empty", Signature: "zero_bytes_v1"})
	}
	if format, signature := detectMedia(head); format != "" {
		return finish(Detection{DetectedFormat: format, Signature: signature})
	}
	head = sourceformat.SignatureHead(head, sourceformat.ReadLimit)
	format, signature, err := sourceformat.Detect(head)
	if err != nil {
		return Detection{DetectedFormat: "binary", Route: RouteNeedsParser, Reason: "format detection failed: " + err.Error()}
	}
	sbvHead := head
	if len(sbvHead) > parseonly.DetectHeadBytes {
		sbvHead = sbvHead[:parseonly.DetectHeadBytes]
	}
	sbvFormat, _ := parseonly.DetectFormat(sbvHead, name)
	// The name is only a hint: SBV accepts some formats on the filename alone (any conversations*.json is
	// "ChatGPT"), so a refinement must also come back from the bytes with no name, or it is not taken.
	byteFormat, _ := parseonly.DetectFormat(sbvHead, "")
	if genericFormats[format] && sbvFormat != "" && sbvFormat != format && byteFormat == sbvFormat {
		if _, known := RouteFor(sbvFormat); known {
			format, signature = sbvFormat, "sbv_detect_format_v1"
		}
	}
	detection := Detection{DetectedFormat: format, Signature: signature, SBVFormat: sbvFormat, NativeCount: nativeCount(format, head)}
	if format == sourceformat.SMSBackupRestoreSMSXML && sbvFormat != parseonly.FormatSMSBackupXML {
		detection.Route = RouteNeedsParser
		detection.Reason = "the SBV detector does not confirm the SMS Backup grammar in the leading bytes"
		return detection
	}
	return finish(detection)
}

// finish attaches the table's route, template and note to a detection.
// Inputs: a detection with its format set. Outputs: the same detection with Route, Template and Reason.
// Effects: none. Choose it as the last step of every detection path so the table stays the only router.
func finish(d Detection) Detection {
	entry := routeForDetection(d.DetectedFormat, d.Signature)
	d.Route, d.Template = entry.Route, entry.Template
	if entry.Route == RouteDeferred || entry.Route == RouteNeedsParser {
		d.Reason = entry.Note
	}
	return d
}

// aiChatTemplates are the DuckDB templates that read AI conversation exports.
var aiChatTemplates = map[string]bool{"chatgpt_json_array": true, "claude_ai_export_json": true}

// ApplySourceKind downgrades a route the registered source cannot honestly take.
// Inputs: a Detection and the registered source kind (human_messaging, ai_conversation, document, ...).
// Outputs: the same Detection, or a needs_parser one with the reason. Effects: none. The SBV route needs a
// human_messaging source (its Activity refuses any other), and the DuckDB route for an ai_conversation source
// must use an AI-chat template (the Python extractor refuses the rest). Doing it here makes the member visible as
// needs_parser instead of failing three retries later.
func ApplySourceKind(d Detection, sourceKind string) Detection {
	switch {
	case d.Route == RouteSBV && sourceKind != "human_messaging":
		d.Route, d.Template = RouteNeedsParser, ""
		d.Reason = "the SBV route needs a human_messaging source; the registered source kind is " + quote(sourceKind)
	case d.Route == RouteDuckDB && sourceKind == "ai_conversation" && !aiChatTemplates[d.Template]:
		d.Route, d.Template = RouteNeedsParser, ""
		d.Reason = "an AI-conversation package member that is not a conversation export; the created-works Activity is not built yet"
	case d.Route == RoutePhotoMetadata && sourceKind != "image":
		d.Route = RouteNeedsParser
		d.Reason = "Photo metadata requires an image source"
	}
	return d
}

func quote(value string) string {
	if value == "" {
		return "empty"
	}
	return "\"" + value + "\""
}

// detectMedia recognises image, video and audio by magic bytes.
// Inputs: the leading bytes. Outputs: the media format (media_image, media_video, media_audio) and a signature
// id, or empty strings. Effects: none. Choose it before the text detectors, which see media as opaque binary.
func detectMedia(head []byte) (format, signature string) {
	has := func(offset int, magic string) bool {
		return len(head) >= offset+len(magic) && string(head[offset:offset+len(magic)]) == magic
	}
	switch {
	case has(0, "\xff\xd8\xff"):
		return "media_image", "jpeg_magic_v1"
	case has(0, "\x89PNG\r\n\x1a\n"):
		return "media_image", "png_magic_v1"
	case has(0, "GIF87a"), has(0, "GIF89a"):
		return "media_image", "gif_magic_v1"
	case has(0, "RIFF") && has(8, "WEBP"):
		return "media_image", "webp_magic_v1"
	case has(0, "II*\x00"), has(0, "MM\x00*"):
		return "media_image", "tiff_magic_v1"
	case has(0, "RIFF") && has(8, "WAVE"):
		return "media_audio", "wav_magic_v1"
	case has(0, "RIFF") && has(8, "AVI "):
		return "media_video", "avi_magic_v1"
	case has(0, "\x1a\x45\xdf\xa3"):
		return "media_video", "matroska_webm_magic_v1"
	case has(0, "OggS"), has(0, "fLaC"), has(0, "ID3"), has(0, "#!AMR"):
		return "media_audio", "audio_magic_v1"
	case has(0, "\xff\xfb"), has(0, "\xff\xf3"), has(0, "\xff\xf2"):
		// Layer III frame sync only; \xff\xfe is a UTF-16 byte order mark and must stay text.
		return "media_audio", "mpeg_audio_frame_v1"
	case has(4, "ftyp"):
		return mediaFromBrand(head)
	}
	return "", ""
}

// mediaFromBrand classifies an ISO base media file by its major brand.
// Inputs: bytes whose offset 4..8 is "ftyp". Outputs: media format and signature. Effects: none.
func mediaFromBrand(head []byte) (string, string) {
	if len(head) < 12 {
		return "media_video", "iso_bmff_ftyp_v1"
	}
	switch string(head[8:12]) {
	case "heic", "heix", "hevc", "hevx", "mif1", "msf1", "avif", "avis":
		return "media_image", "heif_avif_ftyp_v1"
	case "M4A ", "M4B ", "M4P ":
		return "media_audio", "m4a_ftyp_v1"
	}
	return "media_video", "iso_bmff_ftyp_v1"
}
