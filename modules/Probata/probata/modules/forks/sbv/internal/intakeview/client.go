package intakeview

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"regexp"
	"strings"
	"time"

	"github.com/lowcarbdev/sbv/pkg/smsaddress"
)

// PinParams are the query parameters that select an Intake generation. They are the
// canonical context reader's own names (Intake investigation/context_reader.py).
var PinParams = [...]string{"unit_id", "occurrence_id", "version_id", "generation_id"}

// Pins are the exact Intake coordinates of one stored generation. UnitID is the
// Studio package. Every field is required; nothing is filled in or guessed.
type Pins struct {
	UnitID       string `json:"unit_id"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	GenerationID string `json:"generation_id"`
}

// ErrPartialPins says a request named some pins but not all four.
var ErrPartialPins = errors.New("an Intake source needs all four pins: unit_id, occurrence_id, version_id and generation_id")

// PinsFromQuery reads the four pins. Output: the pins, whether any pin was present,
// and an error when some but not all were given or a value is unbounded. A request
// with no pins at all is the viewer's own SQLite import (present == false).
func PinsFromQuery(q url.Values) (Pins, bool, error) {
	present := false
	values := make([]string, len(PinParams))
	for i, name := range PinParams {
		if _, ok := q[name]; ok {
			present = true
		}
		values[i] = q.Get(name)
	}
	if !present {
		return Pins{}, false, nil
	}
	for _, v := range values {
		if strings.TrimSpace(v) == "" {
			return Pins{}, true, ErrPartialPins
		}
		if len(v) > 512 || strings.ContainsAny(v, "\x00\r\n") {
			return Pins{}, true, errors.New("Intake pins must be bounded printable references")
		}
	}
	return Pins{values[0], values[1], values[2], values[3]}, true, nil
}

func (p Pins) query() url.Values {
	q := url.Values{}
	q.Set("unit_id", p.UnitID)
	q.Set("occurrence_id", p.OccurrenceID)
	q.Set("version_id", p.VersionID)
	q.Set("generation_id", p.GenerationID)
	return q
}

// UpstreamError is a non-2xx answer from the Platform API, kept with its status and
// detail so the viewer shows what Intake said instead of an empty page.
type UpstreamError struct {
	Status int
	Detail string
}

func (e *UpstreamError) Error() string {
	return fmt.Sprintf("Intake answered HTTP %d: %s", e.Status, e.Detail)
}

// Config is how the viewer reaches the Platform API's tailnet-open Intake routes.
// It uses the same header identity as the Go package-processing Activities
// (engine adapters/sbv/surreal_sink.go): X-Propria-Subject plus X-Propria-Matter-Id.
type Config struct {
	// BaseURL of the Platform API, for example http://<host>:<port> (no path, query or credentials).
	BaseURL string
	// MatterID is the approved case identity the reader scopes visibility by.
	MatterID string
	// Subjects are the subjects whose processing runs this viewer may open. Records
	// are read as the first; an attachment is streamed as the subject whose SurrealFS
	// home (subject_<sha256>) holds it, matched by hash, never guessed.
	Subjects []string
	// OwnLines are the phone's own normalized lines removed from conversation keys
	// (07 B0 $own). Empty means none are removed.
	OwnLines []string
}

// ConfigFromEnv reads PROPRIA_INTAKE_URL, PROPRIA_INTAKE_MATTER_ID,
// PROPRIA_INTAKE_SUBJECTS (comma-separated) and PROPRIA_INTAKE_OWN_LINES
// (comma-separated). Output: the config, or nil when PROPRIA_INTAKE_URL is unset
// (pinned requests then answer 503 naming the missing setting).
func ConfigFromEnv() *Config {
	base := strings.TrimSpace(os.Getenv("PROPRIA_INTAKE_URL"))
	if base == "" {
		return nil
	}
	return &Config{
		BaseURL:  base,
		MatterID: strings.TrimSpace(os.Getenv("PROPRIA_INTAKE_MATTER_ID")),
		Subjects: splitList(os.Getenv("PROPRIA_INTAKE_SUBJECTS")),
		OwnLines: normalizedLines(splitList(os.Getenv("PROPRIA_INTAKE_OWN_LINES"))),
	}
}

func splitList(value string) []string {
	out := []string{}
	for _, part := range strings.Split(value, ",") {
		if part = strings.TrimSpace(part); part != "" {
			out = append(out, part)
		}
	}
	return out
}

func normalizedLines(lines []string) []string {
	out := make([]string, 0, len(lines))
	for _, line := range lines {
		out = append(out, Party(line))
	}
	return out
}

// Client reads one Intake generation and its attachments over HTTP. It never opens
// a database: the Platform API owns authorization and storage.
type Client struct {
	cfg  Config
	http *http.Client
	// stream has no overall timeout: a long media stream is bounded by the viewer's request context.
	stream *http.Client
}

// NewClient validates the config without making a request.
func NewClient(cfg Config) (*Client, error) {
	u, err := url.Parse(cfg.BaseURL)
	if err != nil || u.Host == "" || (u.Scheme != "http" && u.Scheme != "https") || u.User != nil || u.RawQuery != "" || u.Fragment != "" || strings.Trim(u.Path, "/") != "" {
		return nil, errors.New("PROPRIA_INTAKE_URL must be an http(s) origin with no path, query or credentials")
	}
	if cfg.MatterID == "" {
		return nil, errors.New("PROPRIA_INTAKE_MATTER_ID is required to read Intake records")
	}
	if len(cfg.Subjects) == 0 {
		return nil, errors.New("PROPRIA_INTAKE_SUBJECTS is required to read Intake records")
	}
	cfg.BaseURL = strings.TrimRight(cfg.BaseURL, "/")
	noRedirect := func(*http.Request, []*http.Request) error { return errors.New("Intake redirects are refused") }
	return &Client{cfg: cfg,
		http:   &http.Client{Timeout: 2 * time.Minute, CheckRedirect: noRedirect},
		stream: &http.Client{CheckRedirect: noRedirect},
	}, nil
}

func (c *Client) request(ctx context.Context, subject, path string, q url.Values, header http.Header) (*http.Response, error) {
	return c.do(ctx, c.http, subject, path, q, header)
}

func (c *Client) do(ctx context.Context, client *http.Client, subject, path string, q url.Values, header http.Header) (*http.Response, error) {
	target := c.cfg.BaseURL + path
	if len(q) > 0 {
		target += "?" + q.Encode()
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, target, nil)
	if err != nil {
		return nil, err
	}
	for k, v := range header {
		req.Header[k] = v
	}
	req.Header.Set("X-Propria-Subject", subject)
	req.Header.Set("X-Propria-Matter-Id", c.cfg.MatterID)
	resp, err := client.Do(req)
	if err != nil {
		return nil, &UpstreamError{Status: http.StatusBadGateway, Detail: "the Platform API is unreachable"}
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		defer resp.Body.Close()
		return nil, &UpstreamError{Status: resp.StatusCode, Detail: detail(resp.Body)}
	}
	return resp, nil
}

func detail(body io.Reader) string {
	raw, _ := io.ReadAll(io.LimitReader(body, 4096))
	var parsed struct {
		Detail any `json:"detail"`
	}
	if json.Unmarshal(raw, &parsed) == nil && parsed.Detail != nil {
		if s, ok := parsed.Detail.(string); ok {
			return s
		}
		encoded, _ := json.Marshal(parsed.Detail)
		return string(encoded)
	}
	return strings.TrimSpace(string(raw))
}

// RecordsPage is the reader's answer for one page: the identity envelope plus records.
type RecordsPage struct {
	Selection struct {
		UnitID       string `json:"unit_id"`
		OccurrenceID string `json:"occurrence_id"`
		VersionID    string `json:"version_id"`
		GenerationID string `json:"generation_id"`
	} `json:"selection"`
	Source struct {
		MatterID          string  `json:"matter_id"`
		UnitID            string  `json:"unit_id"`
		OccurrenceID      string  `json:"occurrence_id"`
		VersionID         string  `json:"version_id"`
		SourceKind        string  `json:"source_kind"`
		ProviderVersionID *string `json:"provider_version_id"`
		SourceRef         string  `json:"source_ref"`
	} `json:"source"`
	Generation struct {
		GenerationID  string `json:"generation_id"`
		ParserID      string `json:"parser_id"`
		ParserVersion string `json:"parser_version"`
	} `json:"generation"`
	RecordView       string         `json:"record_view"`
	Items            []StoredRecord `json:"items"`
	NextAfterOrdinal *int64         `json:"next_after_ordinal"`
}

// StoredRecord is one Intake ContextRecord as the reader returns it.
type StoredRecord struct {
	NativeID      string               `json:"native_id"`
	Ordinal       int64                `json:"ordinal"`
	Kind          string               `json:"kind"`
	OccurredAt    *string              `json:"occurred_at"`
	SourcePos     string               `json:"source_pos"`
	Participants  []string             `json:"participants"`
	Address       string               `json:"address"`
	Box           string               `json:"box"`
	Addrs         []smsaddress.Address `json:"addrs"`
	ContactName   string               `json:"contact_name"`
	Subject       string               `json:"subject"`
	ThreadTitle   string               `json:"thread_title"`
	OriginalTitle string               `json:"original_title"`
	MMS           bool                 `json:"mms"`
	Attachments   []Attachment         `json:"attachments"`
	Native        struct {
		SBVRecord json.RawMessage `json:"sbv_record"`
	} `json:"native"`
}

// Directory reads a metadata-only page. A deployment mismatch must not fall back
// to retaining all message contents in the viewer.
func (c *Client) Directory(ctx context.Context, pins Pins, after int64) (*RecordsPage, error) {
	q := pins.query()
	q.Set("view", "sbv-directory")
	q.Set("after_ordinal", fmt.Sprint(after))
	q.Set("limit", "500")
	page, err := c.readRecords(ctx, pins, q)
	if err != nil {
		return nil, err
	}
	if page.RecordView != "sbv-directory" {
		return nil, &UpstreamError{Status: http.StatusBadGateway, Detail: "The source reader does not serve the SBV directory"}
	}
	return page, nil
}

// RecordsAt fetches only the messages on the visible page of an opened thread.
func (c *Client) RecordsAt(ctx context.Context, pins Pins, ordinals []int64) (*RecordsPage, error) {
	q := pins.query()
	for _, ordinal := range ordinals {
		q.Add("ordinal", fmt.Sprint(ordinal))
	}
	return c.readRecords(ctx, pins, q)
}

func (c *Client) readRecords(ctx context.Context, pins Pins, q url.Values) (*RecordsPage, error) {
	resp, err := c.request(ctx, c.cfg.Subjects[0], "/context/reader/records", q, nil)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	var page RecordsPage
	if err := json.NewDecoder(resp.Body).Decode(&page); err != nil {
		return nil, &UpstreamError{Status: http.StatusBadGateway, Detail: "the reader returned an unreadable records page"}
	}
	s := page.Selection
	if s.UnitID != pins.UnitID || s.OccurrenceID != pins.OccurrenceID || s.VersionID != pins.VersionID || s.GenerationID != pins.GenerationID ||
		page.Source.UnitID != pins.UnitID || page.Source.OccurrenceID != pins.OccurrenceID || page.Source.VersionID != pins.VersionID ||
		page.Generation.GenerationID != pins.GenerationID {
		return nil, &UpstreamError{Status: http.StatusConflict, Detail: "the reader echoed different pins than were requested"}
	}
	return &page, nil
}

// Manifest is the published attachment manifest (Intake investigation/attachments.py).
type Manifest struct {
	Status     string `json:"status"`
	SHA256     string `json:"sha256"`
	ByteCount  int64  `json:"byte_count"`
	Descriptor struct {
		Selection         map[string]string `json:"selection"`
		Kind              string            `json:"kind"`
		ParentNativeID    string            `json:"parent_native_id"`
		AttachmentOrdinal uint64            `json:"attachment_ordinal"`
		OriginalName      string            `json:"original_name"`
		MIME              string            `json:"mime"`
	} `json:"descriptor"`
}

var attachmentURI = regexp.MustCompile(`^surrealfs\+chunks:///home/([^/]+)/intake_attachments/([a-f0-9]{64})/manifest\.json$`)

// ErrNotStreamable says an attachment's locator is not one the authorized stream serves.
var ErrNotStreamable = errors.New("this attachment is not held in Intake's attachment store (only surrealfs_chunked locators are streamed)")

// subjectFor returns the configured subject whose SurrealFS home is actor.
func (c *Client) subjectFor(actor string) (string, bool) {
	for _, s := range c.cfg.Subjects {
		sum := sha256.Sum256([]byte(s))
		if "subject_"+hex.EncodeToString(sum[:]) == actor {
			return s, true
		}
	}
	return "", false
}

// OpenAttachment checks one record attachment against its published manifest and
// opens its byte stream (forwarding a single Range). The checks copy
// read_original_record (context_reader.py): ready status, sha256, kind,
// parent_native_id, attachment ordinal, and the selection plus matter.
func (c *Client) OpenAttachment(ctx context.Context, pins Pins, matterID string, rec *Record, att *Attachment, rangeHeader string) (*http.Response, *Manifest, error) {
	if att.Locator.StorageClass != "surrealfs_chunked" {
		return nil, nil, ErrNotStreamable
	}
	match := attachmentURI.FindStringSubmatch(att.Locator.URI)
	if match == nil {
		return nil, nil, ErrNotStreamable
	}
	subject, ok := c.subjectFor(match[1])
	if !ok {
		return nil, nil, &UpstreamError{Status: http.StatusForbidden, Detail: "this attachment is held in the SurrealFS home of a subject this viewer is not configured for (PROPRIA_INTAKE_SUBJECTS)"}
	}
	id := match[2]
	resp, err := c.request(ctx, subject, "/context/attachments/"+id, nil, nil)
	if err != nil {
		return nil, nil, err
	}
	var manifest Manifest
	decodeErr := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&manifest)
	resp.Body.Close()
	if decodeErr != nil {
		return nil, nil, &UpstreamError{Status: http.StatusBadGateway, Detail: "the attachment manifest is unreadable"}
	}
	want := map[string]string{"unit_id": pins.UnitID, "occurrence_id": pins.OccurrenceID, "version_id": pins.VersionID, "generation_id": pins.GenerationID, "matter_id": matterID}
	mismatch := manifest.Status != "ready" || manifest.SHA256 == "" || manifest.SHA256 != att.DigestSHA256 || manifest.SHA256 != att.Locator.ContentHash ||
		manifest.Descriptor.Kind != "attachment" || manifest.Descriptor.ParentNativeID != rec.NativeID ||
		manifest.Descriptor.AttachmentOrdinal != att.AttachmentOrdinal
	for k, v := range want {
		if manifest.Descriptor.Selection[k] != v {
			mismatch = true
		}
	}
	if mismatch {
		return nil, nil, &UpstreamError{Status: http.StatusConflict, Detail: "the attachment artifact does not match this record and selection"}
	}
	header := http.Header{}
	if rangeHeader != "" {
		header.Set("Range", rangeHeader)
	}
	stream, err := c.do(ctx, c.stream, subject, "/context/attachments/"+id+"/content", nil, header)
	if err != nil {
		return nil, nil, err
	}
	return stream, &manifest, nil
}

// GenerationKey is Intake's generation_key: sha256 of the canonical JSON
// [matter, occurrence, version, generation] (context/store.py _digest).
func GenerationKey(matterID string, pins Pins) string {
	return digest([]any{matterID, pins.OccurrenceID, pins.VersionID, pins.GenerationID})
}

// ContextRecordID is Intake's record id for one ordinal of a generation:
// context_record:<sha256 of ["record", generation_key, ordinal]> (context/store.py record_id).
func ContextRecordID(generationKey string, ordinal int64) string {
	return "context_record:" + digest([]any{"record", generationKey, ordinal})
}

// digest mirrors Intake's _digest: compact JSON, no HTML or ASCII escaping, then sha256.
func digest(value []any) string {
	var buf bytes.Buffer
	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(value)
	sum := sha256.Sum256(bytes.TrimRight(buf.Bytes(), "\n"))
	return hex.EncodeToString(sum[:])
}
