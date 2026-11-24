// Package sourcepreview shows the first page of a raw SMS Backup & Restore backup without ingesting or retaining
// source content. The page is read by SBV's streaming parser (engine/sbvsummary.FirstPage), which stops reading
// after the requested number of messages.
//
// Owner, 2026-11-23 08:22-08:23: "Why aren't we using the fucking SPV parser? Why isn't that also the preview engine?
// Because that is fucking memory safe." / "They were supposed to be the preview engine and everything". The
// hand-written lexical scanner (scanner.go, with its resumable cursor) was removed by Claude Code · Opus 5.5 ·
// 2026-11-23 (task sbvsummary); a preview is now page one only.
package sourcepreview

import (
	"errors"

	"github.com/Cursedpotential/probata/engine/sbvsummary"
)

const (
	MaxRows = sbvsummary.MaxPageMessages
	// MaxScanBytes is the byte window Provider.Open serves (batch unit entrypoint reads).
	MaxScanBytes int64 = 1 << 20
	// MaxReadBytes bounds how far one preview page may read before it stops (one huge MMS, a run of rejects).
	MaxReadBytes    = sbvsummary.MaxPageReadBytes
	MaxBodyBytes    = sbvsummary.MaxBodyBytes
	MaxPayloadBytes = 512 << 10
	MaxParticipants = sbvsummary.MaxParticipants
	MaxAttachments  = sbvsummary.MaxAttachments
)

var (
	ErrInvalid     = errors.New("source_preview_invalid")
	ErrChanged     = errors.New("source_preview_source_changed")
	ErrUnavailable = errors.New("source_preview_unavailable")
	ErrExpired     = errors.New("source_preview_expired")
	ErrCapacity    = errors.New("source_preview_capacity")
)

// Request pins one source version and asks for its first Limit messages. Cursor is kept on the wire for older
// callers; there is only one page, so any non-empty cursor is answered as expired.
type Request struct {
	SourceRef    string `json:"source_ref"`
	ExpectedETag string `json:"expected_etag"`
	VersionID    string `json:"version_id,omitempty"`
	Cursor       string `json:"cursor,omitempty"`
	Limit        int    `json:"limit,omitempty"`
}
type Source struct {
	SourceRef  string `json:"source_ref"`
	ETag       string `json:"etag"`
	VersionID  string `json:"version_id,omitempty"`
	ByteLength int64  `json:"byte_length"`
}

// Attachment and Message are SBV's preview rows (sbvsummary): kind sms, mms, call or rejected; no payload bytes.
type Attachment = sbvsummary.Attachment
type Message = sbvsummary.Message

// Page is one preview page. NextCursor is always empty (page one only). ScannedBytes is what SBV read before it
// stopped; TruncationReason is "row_limit", "scan_byte_limit" or "" when the file ended first.
type Page struct {
	PageID           string    `json:"page_id"`
	Status           string    `json:"status"`
	Source           Source    `json:"source"`
	Messages         []Message `json:"messages"`
	NextCursor       string    `json:"next_cursor,omitempty"`
	ScannedBytes     int64     `json:"scanned_bytes"`
	TruncationReason string    `json:"truncation_reason,omitempty"`
	PreviewOnly      bool      `json:"preview_only"`
}

// Task is fetched privately by the Activity.
type Task struct {
	Request Request `json:"request"`
}

// Completion transfers a bounded page through the authenticated callback only.
type Completion struct {
	Page      Page   `json:"page"`
	ErrorCode string `json:"error_code,omitempty"`
}

// Receipt is the only Activity output retained in Temporal history.
type Receipt struct {
	PageID       string `json:"page_id"`
	Rows         int    `json:"rows"`
	ScannedBytes int64  `json:"scanned_bytes"`
}
