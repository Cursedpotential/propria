package sbvsummary

// First page of an SMS Backup & Restore XML through SBV, for the raw message preview (sourcepreview). Owner,
// 2026-11-23 08:26: "As it is for the initial preview, it needs to not try and load all of it. ... One page of it or
// something." Byline: Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary).

import (
	"context"
	"errors"
	"io"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

const (
	// MaxPageMessages is the largest first page; DefaultPageMessages is used when the caller gives no limit.
	MaxPageMessages     = 50
	DefaultPageMessages = 25
	// MaxPageReadBytes stops a first page that has not reached its row limit (one huge MMS, or a run of rejects).
	MaxPageReadBytes int64 = 64 << 20
	MaxBodyBytes           = 4096
	MaxParticipants        = 8
	MaxAttachments         = 8
	maxIDBytes             = 32
)

// Attachment describes an MMS part without its payload: the payload is never decoded or returned.
type Attachment struct {
	ContentType  string `json:"content_type"`
	Name         string `json:"name,omitempty"`
	EncodedBytes int64  `json:"encoded_bytes,omitempty"`
}

// Message is one preview row. Kind is "sms", "mms", "call" or "rejected" (a record the importer could not accept;
// Body is then the reason). Direction is "incoming", "outgoing" or "unknown". ID is SBV's source position
// (element:N).
type Message struct {
	ID                string       `json:"id"`
	Kind              string       `json:"kind"`
	DateMS            *int64       `json:"date_ms"`
	Direction         string       `json:"direction"`
	Participants      []string     `json:"participants"`
	Body              string       `json:"body"`
	BodyTruncated     bool         `json:"body_truncated"`
	MetadataTruncated bool         `json:"metadata_truncated,omitempty"`
	Attachments       []Attachment `json:"attachments"`
}

// Page is a first page: the rows, the bytes SBV consumed and why reading stopped ("row_limit", "scan_byte_limit",
// or "" when the file ended first).
type Page struct {
	Messages         []Message
	BytesRead        int64
	TruncationReason string
}

var (
	errRowLimit  = errors.New("first page row limit reached")
	errByteLimit = errors.New("first page byte limit reached")
)

// limitedReader fails with errByteLimit once more than limit bytes have been read.
type limitedReader struct {
	r     io.Reader
	limit int64
	n     int64
}

func (l *limitedReader) Read(p []byte) (int, error) {
	if l.n >= l.limit {
		return 0, errByteLimit
	}
	if int64(len(p)) > l.limit-l.n {
		p = p[:l.limit-l.n]
	}
	n, err := l.r.Read(p)
	l.n += int64(n)
	return n, err
}

// FirstPage parses the first limit records of an SMS Backup & Restore XML with SBV and stops reading.
//
// Inputs: a context, the source reader, the registry format ID, the row limit (0 means DefaultPageMessages; at most
// MaxPageMessages), the byte cap (0 means MaxPageReadBytes) and a scratch directory ("" for the system temp
// directory). Output: the Page. Effects: reads the source only as far as the limit or the cap; returns no attachment
// bytes, stores nothing. Errors: ErrFormat, a parser error before the limit, or ctx.Err(). Choose it for the raw
// message preview; Summarize reads the whole file.
func FirstPage(ctx context.Context, source io.Reader, format string, limit int, maxBytes int64, scratch string) (Page, error) {
	if limit == 0 {
		limit = DefaultPageMessages
	}
	if limit < 0 || limit > MaxPageMessages {
		return Page{}, errors.New("the page limit must be between 1 and 50")
	}
	if maxBytes <= 0 {
		maxBytes = MaxPageReadBytes
	}
	if source == nil {
		return Page{}, errors.New("a source reader is required")
	}
	capped := &limitedReader{r: source, limit: maxBytes}
	in, err := open(capped, format)
	if err != nil {
		if errors.Is(err, errByteLimit) {
			return Page{}, ErrFormat
		}
		return Page{}, err
	}
	page := Page{Messages: []Message{}}
	emit := func(emitCtx context.Context, record parseonly.Record) error {
		if err := emitCtx.Err(); err != nil {
			return err
		}
		if record.Status == parseonly.StatusRejected && capped.n >= capped.limit {
			// The cap cut this record short; it is not a defect in the source.
			return errByteLimit
		}
		page.Messages = append(page.Messages, previewMessage(record))
		if len(page.Messages) >= limit {
			return errRowLimit
		}
		return nil
	}
	err = in.importer.ParseMetadata(ctx, in.buffered, scratch, emit)
	page.BytesRead = in.counter.n
	switch {
	case err == nil:
	case errors.Is(err, errRowLimit):
		page.TruncationReason = "row_limit"
	case errors.Is(err, errByteLimit):
		page.TruncationReason = "scan_byte_limit"
	default:
		if ctxErr := ctx.Err(); ctxErr != nil {
			return Page{}, ctxErr
		}
		return Page{}, err
	}
	return page, nil
}

// previewMessage maps one parse-only record to a preview row: identities without "self", the body clipped to
// MaxBodyBytes on a rune boundary, attachments as type/name/encoded size only.
func previewMessage(record parseonly.Record) Message {
	m := Message{ID: clipBytes(record.SourcePos, maxIDBytes), Direction: "unknown", Participants: []string{}, Attachments: []Attachment{}}
	if record.Status == parseonly.StatusRejected {
		m.Kind = "rejected"
		m.Body, m.BodyTruncated = clipBody(record.StatusReason)
		return m
	}
	m.Kind = recordKind(record)
	if record.OccurredAt != nil && !record.OccurredAt.IsZero() && record.OccurredAt.UnixMilli() >= 0 {
		ms := record.OccurredAt.UnixMilli()
		m.DateMS = &ms
	}
	m.Direction = direction(record, m.Kind)
	seen := map[string]bool{}
	for _, participant := range record.Participants {
		participant = strings.TrimSpace(participant)
		if participant == "" || participant == "self" || seen[participant] {
			continue
		}
		seen[participant] = true
		if len(m.Participants) == MaxParticipants {
			m.MetadataTruncated = true
			break
		}
		m.Participants = append(m.Participants, clipBytes(participant, maxFieldRunes))
	}
	m.Body, m.BodyTruncated = clipBody(record.Content)
	for _, attachment := range record.Attachments {
		if len(m.Attachments) == MaxAttachments {
			m.MetadataTruncated = true
			break
		}
		m.Attachments = append(m.Attachments, Attachment{ContentType: clipBytes(attachment.MIME, maxFieldRunes),
			Name: clipBytes(attachment.OriginalName, maxFieldRunes), EncodedBytes: attachment.EncodedBytes})
	}
	return m
}

// direction reads the source's own type attribute: SMS type and MMS msg_box 1 = received, 2 = sent; call type 1 =
// incoming, 2 = outgoing. Anything else (drafts, missed or rejected calls) is "unknown".
func direction(record parseonly.Record, kind string) string {
	value := ""
	switch v := record.Metadata["Type"].(type) {
	case string:
		value = v
	case float64:
		value = strconv.FormatFloat(v, 'f', -1, 64)
	}
	switch strings.TrimSpace(value) {
	case "1":
		return "incoming"
	case "2":
		return "outgoing"
	}
	if kind != "call" && record.Sender == "self" {
		return "outgoing"
	}
	return "unknown"
}

func clipBody(value string) (string, bool) {
	if len(value) <= MaxBodyBytes {
		return value, false
	}
	return clipBytes(value, MaxBodyBytes), true
}

// clipBytes cuts value to at most limit bytes without splitting a rune.
func clipBytes(value string, limit int) string {
	if len(value) <= limit {
		return value
	}
	cut := limit
	for cut > 0 && !utf8.RuneStart(value[cut]) {
		cut--
	}
	return value[:cut]
}
