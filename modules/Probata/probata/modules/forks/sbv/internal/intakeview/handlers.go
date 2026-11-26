package intakeview

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/labstack/echo/v4"
)

// View serves the Intake source on the viewer's existing protected routes.
type View struct {
	client   *Client
	setupErr error
	cache    *cache
	store    AnalysisStore
	ownLines []string
}

// New builds the view. A nil or invalid config keeps the SQLite path working and makes
// every pinned request answer 503 with the reason.
func New(cfg *Config, store AnalysisStore) *View {
	v := &View{cache: newCache(), store: store}
	if cfg == nil {
		v.setupErr = errors.New("this viewer is not configured to read Intake (set PROPRIA_INTAKE_URL, PROPRIA_INTAKE_MATTER_ID and PROPRIA_INTAKE_SUBJECTS)")
		return v
	}
	v.client, v.setupErr = NewClient(*cfg)
	v.ownLines = cfg.OwnLines
	return v
}

// IntakeRoutes are the protected routes that serve a pinned request from Intake.
var IntakeRoutes = map[string]bool{
	"/api/conversations": true, "/api/messages": true, "/api/media": true, "/api/media-items": true,
	"/api/daterange": true, "/api/intake/generation": true, "/api/intake/selection": true,
	"/api/analysis/thread": true,
}

// RefusePinnedElsewhere refuses a pinned request to a route that has no Intake source,
// so it is never answered from the SQLite imports instead.
func RefusePinnedElsewhere(next echo.HandlerFunc) echo.HandlerFunc {
	return func(c echo.Context) error {
		if _, present, _ := PinsFromQuery(c.QueryParams()); present && !IntakeRoutes[c.Path()] {
			return c.JSON(http.StatusUnprocessableEntity, map[string]string{"error": "This view has no Intake source; open it without Intake pins"})
		}
		return next(c)
	}
}

// Or serves the request from Intake when it carries pins, otherwise from SQLite.
func (v *View) Or(sqlite, intake echo.HandlerFunc) echo.HandlerFunc {
	return func(c echo.Context) error {
		if _, present, _ := PinsFromQuery(c.QueryParams()); present {
			return intake(c)
		}
		return sqlite(c)
	}
}

func fail(c echo.Context, err error) error {
	var up *UpstreamError
	switch {
	case errors.As(err, &up):
		status := up.Status
		if status < 400 {
			status = http.StatusBadGateway
		}
		return c.JSON(status, map[string]string{"error": up.Detail})
	case errors.Is(err, ErrPartialPins):
		return c.JSON(http.StatusUnprocessableEntity, map[string]string{"error": err.Error()})
	}
	slog.Error("Intake source failed", "error", err)
	return c.JSON(http.StatusBadGateway, map[string]string{"error": err.Error()})
}

// generation resolves the pins and the fully read generation for a request.
func (v *View) generation(c echo.Context) (*Generation, error) {
	pins, present, err := PinsFromQuery(c.QueryParams())
	if err != nil {
		return nil, err
	}
	if !present {
		return nil, ErrPartialPins
	}
	if v.setupErr != nil {
		return nil, &UpstreamError{Status: http.StatusServiceUnavailable, Detail: v.setupErr.Error()}
	}
	return v.cache.get(c.Request().Context(), v.client, pins)
}

func dateFilter(c echo.Context) (*time.Time, *time.Time) {
	var start, end *time.Time
	if t, err := time.Parse(time.RFC3339, c.QueryParam("start")); err == nil {
		start = &t
	}
	if t, err := time.Parse(time.RFC3339, c.QueryParam("end")); err == nil {
		end = &t
	}
	return start, end
}

func inRange(r *Record, start, end *time.Time) bool {
	if r.OccurredAt == nil {
		return start == nil && end == nil
	}
	return (start == nil || !r.OccurredAt.Before(*start)) && (end == nil || !r.OccurredAt.After(*end))
}

// conversation is one row of GET /api/conversations, in the SQLite Conversation shape
// plus the Intake identity of the thread.
type conversation struct {
	Address         string    `json:"address"`
	ContactName     string    `json:"contact_name,omitempty"`
	LastMessage     string    `json:"last_message"`
	LastDate        time.Time `json:"last_date"`
	FirstDate       time.Time `json:"first_date"`
	MessageCount    int       `json:"message_count"`
	MMSCount        int       `json:"mms_count"`
	Type            string    `json:"type"`
	ConversationKey string    `json:"conversation_key"`
	ParticipantsRaw []string  `json:"participants_raw"`
	Source          string    `json:"source"`
}

// Conversations lists every conversation of the generation, newest first.
func (v *View) Conversations(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	start, end := dateFilter(c)
	out := []conversation{}
	for key, t := range g.Threads {
		row := conversation{Address: key, ConversationKey: key, ContactName: t.ContactName, Type: "conversation",
			ParticipantsRaw: t.Participants, MMSCount: t.MMSCount, Source: "intake"}
		for _, r := range t.Records {
			if !inRange(r, start, end) {
				continue
			}
			row.MessageCount++
			if r.OccurredAt != nil {
				if row.FirstDate.IsZero() || r.OccurredAt.Before(row.FirstDate) {
					row.FirstDate = *r.OccurredAt
				}
				if !r.OccurredAt.Before(row.LastDate) {
					row.LastDate = *r.OccurredAt
				}
			}
		}
		if row.MessageCount > 0 {
			out = append(out, row)
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if !out[i].LastDate.Equal(out[j].LastDate) {
			return out[i].LastDate.After(out[j].LastDate)
		}
		return out[i].Address < out[j].Address
	})
	return c.JSON(http.StatusOK, out)
}

// attachmentView is one attachment as the thread shows it.
type attachmentView struct {
	MediaID           string `json:"media_id"`
	AttachmentOrdinal uint64 `json:"attachment_ordinal"`
	MIME              string `json:"mime"`
	OriginalName      string `json:"original_name"`
	ByteCount         int64  `json:"byte_count"`
	SHA256            string `json:"sha256"`
	StorageClass      string `json:"storage_class"`
	Streamable        bool   `json:"streamable"`
}

// message is the SQLite Message JSON shape (internal/models.go) plus every stored native
// field, so the viewer shows the stored record and not a reduced copy.
type message struct {
	ID          int64     `json:"id"`
	Address     string    `json:"address"`
	Body        string    `json:"body"`
	Type        int       `json:"type"`
	Date        time.Time `json:"date"`
	Read        bool      `json:"read"`
	Subject     string    `json:"subject,omitempty"`
	MediaType   string    `json:"media_type,omitempty"`
	ContactName string    `json:"contact_name,omitempty"`
	Sender      string    `json:"sender,omitempty"`
	Addresses   []string  `json:"addresses,omitempty"`

	Ordinal              int64            `json:"ordinal"`
	NativeID             string           `json:"native_id"`
	Status               string           `json:"status"`
	StatusReason         string           `json:"status_reason,omitempty"`
	Direction            string           `json:"direction"`
	Box                  string           `json:"box"`
	IsMMS                bool             `json:"is_mms"`
	Participants         []string         `json:"participants"`
	Recipients           []map[string]any `json:"recipients"`
	Metadata             map[string]any   `json:"metadata"`
	Attachments          []attachmentView `json:"attachments"`
	AttachmentFailures   []map[string]any `json:"attachment_failures"`
	AttachmentReferences []map[string]any `json:"attachment_references"`
	Occurrence           Occurrence       `json:"occurrence"`
	OccurredAtKnown      bool             `json:"occurred_at_known"`
}

type activityItem struct {
	Type        string    `json:"type"`
	Date        time.Time `json:"date"`
	Address     string    `json:"address"`
	ContactName string    `json:"contact_name,omitempty"`
	Message     *message  `json:"message"`
}

func toMessage(g *Generation, r *Record) *message {
	meta := r.Wire.Metadata
	code := metaString(meta, "Type")
	typeCode, _ := strconv.Atoi(code)
	_, isMMS := meta["Parts"]
	m := &message{
		ID: r.Ordinal, Address: r.Key, Body: r.Wire.Content, Type: typeCode,
		Read: metaString(meta, "Read") == "1", ContactName: metaString(meta, "ContactName"),
		Sender: r.Wire.Sender, Ordinal: r.Ordinal, NativeID: r.NativeID, Status: r.Wire.Status,
		StatusReason: r.Wire.StatusReason, Direction: Direction(code), Box: Box(code), IsMMS: isMMS,
		Participants: r.Wire.Participants, Recipients: r.Wire.Recipients, Metadata: meta,
		AttachmentFailures: r.Wire.AttachmentFailures, AttachmentReferences: r.Wire.AttachmentReferences,
		Occurrence: OccurrenceOf(g, r), Attachments: []attachmentView{}, OccurredAtKnown: r.OccurredAt != nil,
	}
	if g.isMessenger() {
		m.Direction, m.Box = "unknown", "other"
		m.Addresses = r.Wire.Participants
	}
	if s := metaString(meta, "Subject"); s != "" && s != "null" {
		m.Subject = s
	}
	if r.OccurredAt != nil {
		m.Date = *r.OccurredAt
	}
	for _, p := range strings.Split(metaString(meta, "Address"), "~") {
		if p != "" {
			m.Addresses = append(m.Addresses, p)
		}
	}
	for _, a := range r.Wire.Attachments {
		m.Attachments = append(m.Attachments, attachmentView{
			MediaID: mediaID(r.Ordinal, a.AttachmentOrdinal), AttachmentOrdinal: a.AttachmentOrdinal, MIME: a.MIME,
			OriginalName: a.OriginalName, ByteCount: a.ByteCount, SHA256: a.DigestSHA256,
			StorageClass: a.Locator.StorageClass, Streamable: a.Locator.StorageClass == "surrealfs_chunked",
		})
		if m.MediaType == "" && a.MIME != "application/smil" {
			m.MediaType = a.MIME
		}
	}
	return m
}

// Messages pages one conversation's messages in time order: {items, total}.
func (v *View) Messages(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	key := c.QueryParam("address")
	if key == "" {
		return c.JSON(http.StatusBadRequest, map[string]string{"error": "Address parameter required"})
	}
	if t := c.QueryParam("type"); t == "call" {
		return c.JSON(http.StatusUnprocessableEntity, map[string]string{"error": "Calls are not shown from an Intake source yet"})
	}
	thread := g.Thread(key)
	if thread == nil {
		return c.JSON(http.StatusNotFound, map[string]string{"error": "No conversation with this key in the selected generation"})
	}
	start, end := dateFilter(c)
	var matched []*Record
	for _, r := range thread.Records {
		if inRange(r, start, end) {
			matched = append(matched, r)
		}
	}
	limit, offset := 100, 0
	if n, err := strconv.Atoi(c.QueryParam("limit")); err == nil && n > 0 {
		limit = min(n, 500)
	}
	if n, err := strconv.Atoi(c.QueryParam("offset")); err == nil && n >= 0 {
		offset = n
	}
	items := []activityItem{}
	if offset >= len(matched) {
		return c.JSON(http.StatusOK, map[string]any{"items": items, "total": len(matched)})
	}
	visible := matched[offset : offset+min(limit, len(matched)-offset)]
	ordinals := make([]int64, 0, len(visible))
	for _, record := range visible {
		ordinals = append(ordinals, record.Ordinal)
	}
	page, err := v.client.RecordsAt(c.Request().Context(), g.Pins, ordinals)
	if err != nil {
		return fail(c, err)
	}
	wires := make(map[int64]wireRecord, len(page.Items))
	for _, item := range page.Items {
		var wire wireRecord
		if err := json.Unmarshal(item.Native.SBVRecord, &wire); err != nil {
			return fail(c, &UpstreamError{Status: http.StatusBadGateway, Detail: "The source reader returned an unreadable message"})
		}
		wires[item.Ordinal] = wire
	}
	for _, record := range visible {
		wire, ok := wires[record.Ordinal]
		if !ok {
			return fail(c, &UpstreamError{Status: http.StatusBadGateway, Detail: "A message page is missing a stored record"})
		}
		display := *record
		display.Wire = wire
		message := toMessage(g, &display)
		items = append(items, activityItem{
			Type: "message", Date: message.Date, Address: key, ContactName: message.ContactName, Message: message,
		})
	}
	return c.JSON(http.StatusOK, map[string]any{"items": items, "total": len(matched)})
}

// MediaItems lists a conversation's image and video attachments, newest first.
func (v *View) MediaItems(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	thread := g.Thread(c.QueryParam("address"))
	if thread == nil {
		return c.JSON(http.StatusOK, []any{})
	}
	start, end := dateFilter(c)
	type mediaItem struct {
		ID          string    `json:"id"`
		Address     string    `json:"address"`
		Body        string    `json:"body"`
		Date        time.Time `json:"date"`
		ContactName string    `json:"contact_name,omitempty"`
		MediaType   string    `json:"media_type"`
	}
	out := []mediaItem{}
	for i := len(thread.Records) - 1; i >= 0; i-- {
		r := thread.Records[i]
		if !inRange(r, start, end) {
			continue
		}
		m := toMessage(g, r)
		for _, a := range m.Attachments {
			if a.Streamable && (strings.HasPrefix(a.MIME, "image/") || strings.HasPrefix(a.MIME, "video/")) {
				out = append(out, mediaItem{ID: a.MediaID, Address: r.Key, Body: m.Body, Date: m.Date, ContactName: m.ContactName, MediaType: a.MIME})
			}
		}
	}
	return c.JSON(http.StatusOK, out)
}

// Media streams one attachment ("<ordinal>.<attachment ordinal>") through Intake's
// authorized attachment stream after checking its manifest against the record.
func (v *View) Media(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	ordinal, attachmentOrdinal, ok := parseMediaID(c.QueryParam("id"))
	if !ok {
		return c.JSON(http.StatusBadRequest, map[string]string{"error": "Media id must be <record ordinal>.<attachment ordinal>"})
	}
	rec := g.Record(ordinal)
	if rec == nil {
		return c.JSON(http.StatusNotFound, map[string]string{"error": "No message record with this ordinal in the selected generation"})
	}
	var att *Attachment
	for i := range rec.Wire.Attachments {
		if rec.Wire.Attachments[i].AttachmentOrdinal == attachmentOrdinal {
			att = &rec.Wire.Attachments[i]
		}
	}
	if att == nil {
		return c.JSON(http.StatusNotFound, map[string]string{"error": "This record has no attachment with that ordinal"})
	}
	resp, manifest, err := v.client.OpenAttachment(c.Request().Context(), g.Pins, g.MatterID, rec, att, c.Request().Header.Get("Range"))
	if errors.Is(err, ErrNotStreamable) {
		return c.JSON(http.StatusNotFound, map[string]string{"error": err.Error(), "storage_class": att.Locator.StorageClass})
	}
	if err != nil {
		return fail(c, err)
	}
	defer resp.Body.Close()
	h := c.Response().Header()
	// Keep Intake's sandbox CSP and attachment disposition, so an active part (SVG, HTML)
	// opened on its own never runs on the viewer's origin.
	for _, name := range []string{"Content-Length", "Content-Range", "Accept-Ranges", "ETag", "Content-Security-Policy", "Content-Disposition"} {
		if value := resp.Header.Get(name); value != "" {
			h.Set(name, value)
		}
	}
	h.Set("Content-Type", resp.Header.Get("Content-Type"))
	h.Set("Cache-Control", "private, no-store")
	h.Set("X-Content-Type-Options", "nosniff")
	h.Set("X-Intake-Attachment-SHA256", manifest.SHA256)
	c.Response().WriteHeader(resp.StatusCode)
	_, err = io.Copy(c.Response(), resp.Body)
	return err
}

// DateRange answers the generation's first and last message times.
func (v *View) DateRange(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	var first, last *time.Time
	for _, t := range g.Threads {
		for _, r := range t.Records {
			if r.OccurredAt == nil {
				continue
			}
			if first == nil || r.OccurredAt.Before(*first) {
				first = r.OccurredAt
			}
			if last == nil || r.OccurredAt.After(*last) {
				last = r.OccurredAt
			}
		}
	}
	return c.JSON(http.StatusOK, map[string]any{"min_date": first, "max_date": last})
}

// GenerationSummary answers what the pinned generation holds, including every record
// that is not a message (calls, rejected and malformed records), so nothing is hidden.
func (v *View) GenerationSummary(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	messages := 0
	for _, t := range g.Threads {
		messages += len(t.Records)
	}
	// record=<ordinal> (a Workbench deep link to one stored record) names its conversation;
	// a record that is not a message (call, rejected, malformed) names none
	var recordKey *string
	if raw := c.QueryParam("record"); raw != "" {
		ordinal, err := strconv.ParseInt(raw, 10, 64)
		if err != nil {
			return c.JSON(http.StatusBadRequest, map[string]string{"error": "record must be a record ordinal"})
		}
		if r := g.Record(ordinal); r != nil {
			recordKey = &r.Key
		}
	}
	keyRule, ownLines := ConversationKeyRule, v.ownLines
	if g.isMessenger() {
		keyRule, ownLines = "messenger-adopted-thread-v1", []string{}
	}
	return c.JSON(http.StatusOK, map[string]any{
		"pins": g.Pins, "matter_id": g.MatterID, "generation_key": g.GenerationKey, "b2_version_id": g.B2VersionID,
		"source_kind": g.SourceKind, "source_name": g.SourceName, "parser_id": g.ParserID, "parser_version": g.ParserVersion,
		"records": g.Records, "kinds": g.KindCounts, "messages": messages, "conversations": len(g.Threads),
		"conversation_key_rule": keyRule, "own_lines": ownLines, "record_conversation_key": recordKey,
	})
}

// selectionRequest is the send: whole conversations, each with select or noise.
type selectionRequest struct {
	Conversations []struct {
		Key     string `json:"conversation_key"`
		Verdict string `json:"verdict"`
	} `json:"conversations"`
	Reason string `json:"reason"`
}

// SubmitSelection records Matt's whole-conversation selection for Analysis. It copies
// no rows. Until analysis/main exists the store answers that it is not created.
func (v *View) SubmitSelection(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	var req selectionRequest
	if err := c.Bind(&req); err != nil || len(req.Conversations) == 0 {
		return c.JSON(http.StatusBadRequest, map[string]string{"error": "Send at least one conversation_key with verdict select or noise"})
	}
	submission := make([]byte, 16)
	if _, err := rand.Read(submission); err != nil {
		return fail(c, err)
	}
	id := hex.EncodeToString(submission)
	decisions := make([]SelectionDecision, 0, len(req.Conversations))
	for _, conv := range req.Conversations {
		if conv.Verdict != VerdictSelect && conv.Verdict != VerdictNoise {
			return c.JSON(http.StatusBadRequest, map[string]string{"error": "verdict must be select or noise"})
		}
		if g.Thread(conv.Key) == nil {
			return c.JSON(http.StatusNotFound, map[string]string{"error": "No conversation with key " + strconv.Quote(conv.Key) + " in the selected generation"})
		}
		decisions = append(decisions, decisionFor(g, conv.Key, conv.Verdict, id, req.Reason, v.ownLines))
	}
	if err := v.store.Submit(c.Request().Context(), decisions); err != nil {
		if errors.Is(err, ErrSelectionStoreNotCreated) {
			return c.JSON(http.StatusServiceUnavailable, map[string]any{"state": "selection_store_not_created", "error": err.Error(), "decisions": decisions})
		}
		return fail(c, err)
	}
	return c.JSON(http.StatusOK, map[string]any{"state": "recorded", "decisions": decisions})
}

// Selections reads the stored selection of this generation's conversations.
func (v *View) Selections(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	decisions, err := v.store.Selections(c.Request().Context(), g.Pins)
	if errors.Is(err, ErrSelectionStoreNotCreated) {
		return c.JSON(http.StatusOK, map[string]any{"state": "selection_store_not_created", "error": err.Error(), "decisions": []SelectionDecision{}})
	}
	if err != nil {
		return fail(c, err)
	}
	return c.JSON(http.StatusOK, map[string]any{"state": "stored", "decisions": decisions})
}

// AnalysisThread answers the Analysis copy of one conversation, keyed by the same pins.
func (v *View) AnalysisThread(c echo.Context) error {
	g, err := v.generation(c)
	if err != nil {
		return fail(c, err)
	}
	key := c.QueryParam("address")
	if g.Thread(key) == nil {
		return c.JSON(http.StatusNotFound, map[string]string{"error": "No conversation with this key in the selected generation"})
	}
	thread, err := v.store.Thread(c.Request().Context(), g.Pins, key)
	if err != nil {
		return fail(c, err)
	}
	return c.JSON(http.StatusOK, thread)
}
