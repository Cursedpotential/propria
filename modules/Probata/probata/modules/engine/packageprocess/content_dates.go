package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task datesfix). Matt, 2026-11-16 22:15–22:16, on AI chats: "to not even
// look at the file date for these types of things, for the AI chats, especially the export, the whole export, but to
// look at the individual chats." The file date stays recorded as provenance; the P1 proposal of an AI-chat file reads
// the dates inside the chats from its parsed records.

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"sort"
	"strconv"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
)

// maxListedConversations bounds the per-conversation list a P1 proposal carries in workflow state (a proposal rides in
// Temporal history and in every pending_reviews answer). When an export holds more, the list stops there and says so
// (ContentDates.ConversationsTruncated); the file-level range and counts always cover every conversation, and every
// conversation's own dates stay in its parsed records.
const maxListedConversations = 500

// contentPageSize is the page the Platform API's /context/records route allows at most.
const contentPageSize = 500

// envelopeRepresentation marks a ChatGPT conversation envelope row (chatgpt_json_array_v2): the conversation without its
// mapping, carrying title, create_time and update_time. Mapping slots without a message are a different representation.
const envelopeRepresentation = "duckdb_canonical_conversation_envelope_json"

// ConversationDates are one conversation's own dates, each from the chat itself, never from the file.
// CreatedAt/UpdatedAt are the conversation's create_time and update_time (UTC) with the native value kept beside them;
// FirstMessageAt/LastMessageAt are the earliest and latest message create_time. A message without its own time counts
// as undated and is never given the conversation's time.
type ConversationDates struct {
	ConversationIndex *int64 `json:"conversation_index"`
	ConversationID    string `json:"conversation_id,omitempty"`
	Title             string `json:"title,omitempty"`
	CreatedAt         string `json:"created_at,omitempty"`
	CreatedAtRaw      string `json:"created_at_raw,omitempty"`
	UpdatedAt         string `json:"updated_at,omitempty"`
	UpdatedAtRaw      string `json:"updated_at_raw,omitempty"`
	FirstMessageAt    string `json:"first_message_at,omitempty"`
	LastMessageAt     string `json:"last_message_at,omitempty"`
	DatedMessages     int    `json:"dated_messages"`
	UndatedMessages   int    `json:"undated_messages"`
}

// ContentDates is what the chats themselves say about when they happened, for one file: the file-level range and the
// per-conversation dates. It is the value of the P1 field content_dates and, without the list, the file's content
// range in progress (MemberProgress.ContentRange).
type ContentDates struct {
	FirstMessageAt         string              `json:"first_message_at,omitempty"`
	LastMessageAt          string              `json:"last_message_at,omitempty"`
	FirstConversationAt    string              `json:"first_conversation_created_at,omitempty"`
	LastConversationAt     string              `json:"last_conversation_updated_at,omitempty"`
	ConversationsTotal     int                 `json:"conversations_total"`
	DatedMessages          int                 `json:"dated_messages"`
	UndatedMessages        int                 `json:"undated_messages"`
	Conversations          []ConversationDates `json:"conversations,omitempty"`
	ConversationsTruncated bool                `json:"conversations_truncated,omitempty"`
	Source                 string              `json:"source"`
}

// ContentRange is the file-level summary of ContentDates that progress shows as the file's "when": the chats' own
// first and last message times, never the file date.
type ContentRange struct {
	FirstMessageAt     string `json:"first_message_at,omitempty"`
	LastMessageAt      string `json:"last_message_at,omitempty"`
	ConversationsTotal int    `json:"conversations_total"`
	DatedMessages      int    `json:"dated_messages"`
	UndatedMessages    int    `json:"undated_messages"`
}

// contentRow is the slice of one /context/records item the dates need; everything else in the row is skipped.
type contentRow struct {
	Kind       string  `json:"kind"`
	OccurredAt *string `json:"occurred_at"`
	Locator    struct {
		NativeMetadata struct {
			ConversationIndex *int64          `json:"conversation_index"`
			Representation    string          `json:"stored_bytes_representation"`
			SourceRow         json.RawMessage `json:"source_row"`
		} `json:"native_metadata"`
	} `json:"locator"`
	Native struct {
		Fields struct {
			ConversationID *string `json:"conversation_id"`
		} `json:"fields"`
	} `json:"native"`
}

// envelopeRow is the conversation envelope's own source row (the native conversation object without its mapping).
type envelopeRow struct {
	Title          *string         `json:"title"`
	CreateTime     json.RawMessage `json:"create_time"`
	UpdateTime     json.RawMessage `json:"update_time"`
	ConversationID *string         `json:"conversation_id"`
	ID             *string         `json:"id"`
}

// conversationAcc gathers one conversation's dates while the rows stream past.
type conversationAcc struct {
	out         ConversationDates
	first, last time.Time
}

// readContentDates reads one AI-chat file's parsed generation and returns the dates inside its chats.
// Inputs: the proposal request (matter, occurrence, version and generation pins). Outputs: the ContentDates, or an
// error naming what could not be read. Effects: GETs of {PLATFORM_API_URL}/context/records, 500 rows a page, over the
// tailnet (the route the chunk plan reads; it serves draft generations), with a heartbeat per page when run as an
// Activity. Nothing is written. Choose it only from ProposeFileMetadata for ai_chat files.
func (a *Activities) readContentDates(ctx context.Context, in MetadataProposalRequest) (ContentDates, error) {
	acc := newContentAccumulator()
	if err := readMetadataRecords(ctx, a, in, acc.add); err != nil {
		return ContentDates{}, err
	}
	dates := acc.result()
	dates.Source = "the parsed records of generation " + in.GenerationID + ": each message's own create_time (occurred_at) and each " +
		"conversation's create_time and update_time from its envelope; the file date is not used (Matt 2026-11-16 22:15)"
	return dates, nil
}

// readMetadataRecords visits one exact draft generation in source order without retaining full records.
func readMetadataRecords[T any](ctx context.Context, a *Activities, in MetadataProposalRequest, visit func(T)) error {
	if a == nil {
		return fmt.Errorf("the parsed records cannot be read: no worker settings")
	}
	base := strings.TrimRight(strings.TrimSpace(a.ReviewAPIURL), "/")
	if base == "" {
		return fmt.Errorf("the parsed records cannot be read: set %s on the Go worker", ReviewAPIURLEnv)
	}
	if in.MatterID == "" || in.OccurrenceID == "" || in.VersionID == "" || in.GenerationID == "" {
		return fmt.Errorf("the file has no parsed generation pins (matter, occurrence, version, generation)")
	}
	client := a.HTTP
	if client == nil {
		client = &http.Client{Timeout: 2 * time.Minute}
	}
	after := int64(-1)
	for page := 0; ; page++ {
		query := url.Values{"matter_id": {in.MatterID}, "occurrence_id": {in.OccurrenceID}, "version_id": {in.VersionID},
			"generation_id": {in.GenerationID}, "after_ordinal": {strconv.FormatInt(after, 10)}, "limit": {strconv.Itoa(contentPageSize)}}
		request, err := http.NewRequestWithContext(ctx, http.MethodGet, base+"/context/records?"+query.Encode(), nil)
		if err != nil {
			return fmt.Errorf("records URL is invalid: %w", err)
		}
		response, err := client.Do(request)
		if err != nil {
			return fmt.Errorf("Platform API unreachable for /context/records: %w", err)
		}
		var body struct {
			Items            []T    `json:"items"`
			NextAfterOrdinal *int64 `json:"next_after_ordinal"`
		}
		status := response.StatusCode
		if status >= 200 && status < 300 {
			err = json.NewDecoder(response.Body).Decode(&body)
		}
		_, _ = io.Copy(io.Discard, response.Body)
		response.Body.Close()
		if status < 200 || status >= 300 {
			return fmt.Errorf("Platform API answered HTTP %d for /context/records", status)
		}
		if err != nil {
			return fmt.Errorf("/context/records answer is not a records page: %w", err)
		}
		for _, row := range body.Items {
			visit(row)
		}
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, fmt.Sprintf("metadata records: page %d, after ordinal %d", page, after))
		}
		if body.NextAfterOrdinal == nil {
			break
		}
		if *body.NextAfterOrdinal <= after {
			return fmt.Errorf("/context/records cursor did not advance (after %d, next %d)", after, *body.NextAfterOrdinal)
		}
		after = *body.NextAfterOrdinal
	}
	return nil
}

// contentAccumulator folds record rows into per-conversation dates, holding one small entry per conversation.
type contentAccumulator struct {
	byIndex     map[int64]*conversationAcc
	unindexed   *conversationAcc
	first, last time.Time
	firstConv   time.Time
	lastConv    time.Time
	dated       int
	undated     int
}

func newContentAccumulator() *contentAccumulator {
	return &contentAccumulator{byIndex: map[int64]*conversationAcc{}}
}

// conversation returns the entry for a conversation index (nil groups rows the template gave no index).
func (c *contentAccumulator) conversation(index *int64) *conversationAcc {
	if index == nil {
		if c.unindexed == nil {
			c.unindexed = &conversationAcc{}
		}
		return c.unindexed
	}
	entry, ok := c.byIndex[*index]
	if !ok {
		value := *index
		entry = &conversationAcc{out: ConversationDates{ConversationIndex: &value}}
		c.byIndex[*index] = entry
	}
	return entry
}

// add folds one record row. Messages count as dated only with their own parseable occurred_at; conversation envelopes
// give the conversation's identity, title, create_time and update_time. Other rows (mapping slots without a message)
// only make their conversation known.
func (c *contentAccumulator) add(row contentRow) {
	meta := row.Locator.NativeMetadata
	entry := c.conversation(meta.ConversationIndex)
	switch {
	case meta.Representation == envelopeRepresentation:
		var envelope envelopeRow
		if json.Unmarshal(meta.SourceRow, &envelope) != nil {
			return
		}
		if envelope.Title != nil {
			entry.out.Title = *envelope.Title
		}
		if envelope.ConversationID != nil {
			entry.out.ConversationID = *envelope.ConversationID
		} else if envelope.ID != nil {
			entry.out.ConversationID = *envelope.ID
		}
		if at, raw, ok := nativeTime(envelope.CreateTime); ok {
			entry.out.CreatedAt, entry.out.CreatedAtRaw = at.Format(time.RFC3339Nano), raw
			if c.firstConv.IsZero() || at.Before(c.firstConv) {
				c.firstConv = at
			}
		}
		if at, raw, ok := nativeTime(envelope.UpdateTime); ok {
			entry.out.UpdatedAt, entry.out.UpdatedAtRaw = at.Format(time.RFC3339Nano), raw
			if at.After(c.lastConv) {
				c.lastConv = at
			}
		}
	case strings.HasSuffix(row.Kind, ".message") || row.Kind == "message":
		if entry.out.ConversationID == "" && row.Native.Fields.ConversationID != nil {
			entry.out.ConversationID = *row.Native.Fields.ConversationID
		}
		at, ok := isoTime(row.OccurredAt)
		if !ok {
			entry.out.UndatedMessages++
			c.undated++
			return
		}
		entry.out.DatedMessages++
		c.dated++
		if entry.first.IsZero() || at.Before(entry.first) {
			entry.first = at
		}
		if at.After(entry.last) {
			entry.last = at
		}
		if c.first.IsZero() || at.Before(c.first) {
			c.first = at
		}
		if at.After(c.last) {
			c.last = at
		}
	}
}

// result returns the file's ContentDates, conversations in index order (rows without an index last), the list bounded
// by maxListedConversations with the cut said in ConversationsTruncated.
func (c *contentAccumulator) result() ContentDates {
	indexes := make([]int64, 0, len(c.byIndex))
	for index := range c.byIndex {
		indexes = append(indexes, index)
	}
	sort.Slice(indexes, func(i, j int) bool { return indexes[i] < indexes[j] })
	entries := make([]*conversationAcc, 0, len(indexes)+1)
	for _, index := range indexes {
		entries = append(entries, c.byIndex[index])
	}
	if c.unindexed != nil {
		entries = append(entries, c.unindexed)
	}
	out := ContentDates{ConversationsTotal: len(entries), DatedMessages: c.dated, UndatedMessages: c.undated}
	out.FirstMessageAt, out.LastMessageAt = formatTime(c.first), formatTime(c.last)
	out.FirstConversationAt, out.LastConversationAt = formatTime(c.firstConv), formatTime(c.lastConv)
	for i, entry := range entries {
		if i == maxListedConversations {
			out.ConversationsTruncated = true
			break
		}
		conversation := entry.out
		conversation.FirstMessageAt, conversation.LastMessageAt = formatTime(entry.first), formatTime(entry.last)
		out.Conversations = append(out.Conversations, conversation)
	}
	return out
}

// Range is the file-level summary progress shows.
func (d ContentDates) Range() *ContentRange {
	return &ContentRange{FirstMessageAt: d.FirstMessageAt, LastMessageAt: d.LastMessageAt, ConversationsTotal: d.ConversationsTotal,
		DatedMessages: d.DatedMessages, UndatedMessages: d.UndatedMessages}
}

func formatTime(at time.Time) string {
	if at.IsZero() {
		return ""
	}
	return at.UTC().Format(time.RFC3339Nano)
}

// isoTime parses a record's occurred_at (ISO 8601 with an offset, as the context store returns it).
func isoTime(value *string) (time.Time, bool) {
	if value == nil || strings.TrimSpace(*value) == "" {
		return time.Time{}, false
	}
	at, err := time.Parse(time.RFC3339Nano, strings.TrimSpace(*value))
	if err != nil {
		return time.Time{}, false
	}
	return at.UTC(), true
}

// nativeTime reads a conversation's native create_time or update_time: a Unix epoch number (ChatGPT writes seconds
// with a fraction) or an ISO 8601 text with an offset. Outputs: the UTC time, the native value as written, and false
// for null, absent or unreadable values (which stay unknown). The fraction is read from the digits, not through a
// float, so microseconds are kept exactly.
func nativeTime(raw json.RawMessage) (time.Time, string, bool) {
	text := strings.TrimSpace(string(raw))
	if text == "" || text == "null" {
		return time.Time{}, "", false
	}
	if strings.HasPrefix(text, `"`) {
		var value string
		if json.Unmarshal(raw, &value) != nil {
			return time.Time{}, "", false
		}
		at, ok := isoTime(&value)
		return at, value, ok
	}
	whole, fraction, _ := strings.Cut(text, ".")
	seconds, err := strconv.ParseInt(whole, 10, 64)
	if err != nil || seconds < 0 {
		return time.Time{}, "", false
	}
	nanos := int64(0)
	if fraction != "" {
		if len(fraction) > 9 {
			fraction = fraction[:9]
		}
		fraction += strings.Repeat("0", 9-len(fraction))
		if nanos, err = strconv.ParseInt(fraction, 10, 64); err != nil {
			return time.Time{}, "", false
		}
	}
	return time.Unix(seconds, nanos).UTC(), text, true
}
