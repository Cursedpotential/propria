package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1, E1-ENGINE-DESIGN.md §2i: one message record for every parser).

import (
	"encoding/json"
	"fmt"
	"strings"
	"time"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// MessageRecordSchema is the schema ID of MessageRecord. Its JSON Schema is
// modules/Probata/probata/registry/schemas/canonical_message.v1.schema.json, next to formats.yaml.
const MessageRecordSchema = "canonical_message.v1"

// MessageRecord is the one message shape that SBV records and DuckDB rows both map into, so the SBV viewer, the
// primary preview of every messaging source (Matt, 2026-11-15 23:54), reads one shape whichever parser ran.
// Inputs: MessageFromSBV or MessageFromDuckDB. Outputs: JSON per canonical_message.v1. Effects: none.
// It carries what the parser read and nothing more: no named person, no device holder, no first/second party and
// no became-known date. Those are labels (B4) proposed and approved at P1, never parser output. Native keeps the
// parser's complete original row, so nothing the parser read is lost.
type MessageRecord struct {
	SchemaVersion  string              `json:"schema_version"`
	SourceFormat   string              `json:"source_format"`
	Parser         string              `json:"parser"`
	NativeID       string              `json:"native_id"`
	Ordinal        int64               `json:"ordinal"`
	Kind           string              `json:"kind"`
	Status         string              `json:"status"`
	StatusReason   string              `json:"status_reason,omitempty"`
	ConversationID string              `json:"conversation_id,omitempty"`
	Sender         string              `json:"sender,omitempty"`
	Recipients     []string            `json:"recipients,omitempty"`
	Participants   []string            `json:"participants,omitempty"`
	SpeakerRole    string              `json:"speaker_role,omitempty"`
	Body           *string             `json:"body"`
	OccurredAt     *time.Time          `json:"occurred_at"`
	RawTime        string              `json:"raw_time,omitempty"`
	Attachments    []MessageAttachment `json:"attachments"`
	Native         json.RawMessage     `json:"native"`
}

// MessageAttachment is one attachment of a message. RelativePath is relative to the source file's own folder
// (for MMS: attachments/<part file name>, shared by every XML in the package folder, E1 §2i). VersionID is the B2 version
// the sink wrote, so a later reader can pin to it. Missing marks a part the source
// itself names but carries no bytes for.
type MessageAttachment struct {
	Ordinal      uint64 `json:"ordinal"`
	Name         string `json:"name,omitempty"`
	MIME         string `json:"mime,omitempty"`
	ByteCount    int64  `json:"byte_count,omitempty"`
	SHA256       string `json:"sha256,omitempty"`
	RelativePath string `json:"relative_path,omitempty"`
	VersionID    string `json:"version_id,omitempty"`
	URI          string `json:"uri,omitempty"`
	Missing      bool   `json:"missing,omitempty"`
}

// RelativePathFunc answers where one stored part sits relative to the source file's folder (BesideSourceSink.RelativePath).
type RelativePathFunc func(parentPos string, ordinal uint64) (string, bool)

// MessageFromSBV maps one SBV parse-only record into the message record.
// Inputs: the registry format ID, the record's ordinal, the record and (optionally) the sink's relative-path answer.
// Outputs: the MessageRecord. Effects: none. Kind is "call" for a call record, "message" for sms and mms, and the
// SBV kind otherwise; the full SBV record is kept in Native.
func MessageFromSBV(format string, ordinal int64, record parseonly.Record, relative RelativePathFunc) (MessageRecord, error) {
	native, err := json.Marshal(record)
	if err != nil {
		return MessageRecord{}, fmt.Errorf("encode SBV record: %w", err)
	}
	kind := strings.ToLower(strings.TrimSpace(record.Kind))
	switch kind {
	case "sms", "mms", "message":
		kind = "message"
	case "":
		kind = "other"
	}
	out := MessageRecord{SchemaVersion: MessageRecordSchema, SourceFormat: format, Parser: "sbv", NativeID: record.SourcePos, Ordinal: ordinal, Kind: kind,
		Status: string(record.Status), StatusReason: record.StatusReason, Sender: record.Sender, Participants: record.Participants,
		OccurredAt: record.OccurredAt, Attachments: []MessageAttachment{}, Native: native}
	if record.Status != parseonly.StatusRejected || record.Content != "" {
		body := record.Content
		out.Body = &body
	}
	for _, recipient := range record.Recipients {
		if identity := strings.TrimSpace(recipient.Identity); identity != "" {
			out.Recipients = append(out.Recipients, identity)
		}
	}
	for _, attachment := range record.Attachments {
		entry := MessageAttachment{Ordinal: attachment.AttachmentOrdinal, Name: attachment.OriginalName, MIME: attachment.MIME, ByteCount: attachment.ByteCount,
			SHA256: attachment.DigestSHA256, URI: attachment.Locator.URI, VersionID: attachment.Locator.VersionID}
		if relative != nil {
			entry.RelativePath, _ = relative(attachment.ParentSourcePos, attachment.AttachmentOrdinal)
		}
		if entry.RelativePath == "" {
			entry.RelativePath = attachment.Locator.RelativePath
		}
		out.Attachments = append(out.Attachments, entry)
	}
	for _, reference := range record.AttachmentReferences {
		if reference.SourceReportedMissing {
			out.Attachments = append(out.Attachments, MessageAttachment{Ordinal: uint64(len(out.Attachments)), Name: reference.URIOriginal, Missing: true})
		}
	}
	return out, nil
}

// DuckDBContextRow is the context record the DuckDB route publishes (Intake investigation/duckdb_context.py
// context_record): native ID, ordinal, kind ("duckdb.<record_kind>"), content, role, raw and parsed time and the
// native row with its fields.
type DuckDBContextRow struct {
	NativeID   string          `json:"native_id"`
	Ordinal    int64           `json:"ordinal"`
	Kind       string          `json:"kind"`
	Content    *string         `json:"content"`
	Role       *string         `json:"role"`
	RawTime    *string         `json:"raw_time"`
	OccurredAt *time.Time      `json:"occurred_at"`
	Native     json.RawMessage `json:"native"`
}

// MessageFromDuckDB maps one DuckDB context row into the message record.
// Inputs: the registry format ID and the row. Outputs: the MessageRecord. Effects: none. Sender, recipients,
// participants, conversation ID and attachment names are read from the row's native fields when the template emits
// them (sender, recipients, participants, conversation_id or thread_id, attachments); nothing is guessed. AI-chat
// rows carry their role as SpeakerRole; an assistant turn is never a person.
func MessageFromDuckDB(format string, row DuckDBContextRow) (MessageRecord, error) {
	out := MessageRecord{SchemaVersion: MessageRecordSchema, SourceFormat: format, Parser: "duckdb", NativeID: row.NativeID, Ordinal: row.Ordinal,
		Kind: strings.TrimPrefix(row.Kind, "duckdb."), Status: "parsed", Body: row.Content, OccurredAt: row.OccurredAt, Attachments: []MessageAttachment{}, Native: row.Native}
	if row.Role != nil {
		out.SpeakerRole = *row.Role
	}
	if row.RawTime != nil {
		out.RawTime = *row.RawTime
	}
	var native struct {
		Fields map[string]json.RawMessage `json:"fields"`
	}
	if len(row.Native) > 0 {
		if err := json.Unmarshal(row.Native, &native); err != nil {
			return MessageRecord{}, fmt.Errorf("DuckDB row %s has unreadable native fields: %w", row.NativeID, err)
		}
	}
	text := func(key string) string {
		var value string
		_ = json.Unmarshal(native.Fields[key], &value)
		return value
	}
	list := func(key string) []string {
		var values []string
		_ = json.Unmarshal(native.Fields[key], &values)
		return values
	}
	out.Sender, out.Recipients, out.Participants = text("sender"), list("recipients"), list("participants")
	if out.ConversationID = text("conversation_id"); out.ConversationID == "" {
		out.ConversationID = text("thread_id")
	}
	for index, name := range list("attachments") {
		// The template's attachment path is relative to the export root, not to the file's folder (D2 receipt), so it
		// stays a name here; resolving it to a relative_path is the viewer-feed step's job.
		out.Attachments = append(out.Attachments, MessageAttachment{Ordinal: uint64(index), Name: name})
	}
	if out.Kind == "" {
		out.Kind = "other"
	}
	return out, nil
}
