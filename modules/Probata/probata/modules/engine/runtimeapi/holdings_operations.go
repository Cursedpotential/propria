// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29. Holdings producer transport.
package runtimeapi

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/netip"
	"net/url"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/Cursedpotential/probata/engine/holdingsops"
)

const holdingsOperationStatusBytes = 4 * holdingsops.MaxPayload
const holdingsOperationEventBatch = 8
const holdingsOperationCredentialMinBytes = 32
const holdingsOperationCredentialMaxBytes = 4096

var errHoldingsOperationAuthRequired = errors.New("holdings producer authentication required")

// HoldingsOperationPeerAdmission admits a direct socket peer for this Service's
// already-bound owner and producer. Composition must use an explicit trusted
// peer mapping, not the whole tailnet, forwarding headers or request fields.
// Inputs: request context and unmapped socket address; outputs: nil or a typed
// admission/dependency error. Effects: admission only; never provider dispatch.
type HoldingsOperationPeerAdmission func(context.Context, netip.Addr) error

// HoldingsOperationsHTTPHandler transports the existing durable producer unit.
// It does not construct authority, start workflows or expose worker publication writes.
type HoldingsOperationsHTTPHandler struct {
	service    *holdingsops.Service
	admit      HoldingsOperationPeerAdmission
	credential *holdingsOperationCredential
}

type holdingsOperationCredential struct {
	service *holdingsops.Service
	digest  [sha256.Size]byte
}

// Only successful credential verification creates this principal. Neither JSON
// nor a caller-provided context key can select a different Service authority.
type holdingsOperationPrincipalKey struct{}
type holdingsOperationPrincipal struct {
	service *holdingsops.Service
}

// NewHoldingsOperationsHTTPHandler binds one trusted Service and its explicit
// producer-peer admission policy. Inputs: configured dependencies; outputs:
// handler/error. Effects: none. It retains the dependency-only constructor for
// composition compatibility; its routes return unavailable until the credential
// factory below configures authentication. There is no peer-only admission path.
func NewHoldingsOperationsHTTPHandler(s *holdingsops.Service, admit HoldingsOperationPeerAdmission) (*HoldingsOperationsHTTPHandler, error) {
	if s == nil {
		return nil, holdingsops.ErrUnavailable
	}
	if admit == nil {
		return nil, holdingsops.ErrScope
	}
	return &HoldingsOperationsHTTPHandler{service: s, admit: admit}, nil
}

// NewAuthenticatedHoldingsOperationsHTTPHandler binds a dedicated producer
// credential to exactly this Service's trusted owner, producer and roots. The
// bootstrap must supply a token generated with at least 32 random bytes, encoded
// as a Bearer token; this boundary checks its length and syntax, not its entropy.
// Inputs: fixed Service, token bytes and explicit peer admission; outputs:
// handler/error. Effects: retains only a SHA256 digest, never the plaintext token.
// Loading, generation and rotation belong to bootstrap, not request handling.
func NewAuthenticatedHoldingsOperationsHTTPHandler(s *holdingsops.Service, credential []byte, admit HoldingsOperationPeerAdmission) (*HoldingsOperationsHTTPHandler, error) {
	h, err := NewHoldingsOperationsHTTPHandler(s, admit)
	if err != nil {
		return nil, err
	}
	if !holdingsOperationValidToken(credential) {
		return nil, holdingsops.ErrUnavailable
	}
	h.credential = &holdingsOperationCredential{service: s, digest: sha256.Sum256(credential)}
	return h, nil
}

// holdingsOperationValidToken accepts the ASCII Bearer token alphabet with
// terminal padding only. At least 32 non-padding bytes and a bounded total size
// are required; whitespace, commas and control characters are never credentials.
func holdingsOperationValidToken(token []byte) bool {
	if len(token) < holdingsOperationCredentialMinBytes || len(token) > holdingsOperationCredentialMaxBytes {
		return false
	}
	nonPadding := len(token)
	for i, character := range token {
		if character == '=' {
			if nonPadding == len(token) {
				nonPadding = i
			}
			continue
		}
		if nonPadding != len(token) {
			return false
		}
		if character >= 'a' && character <= 'z' || character >= 'A' && character <= 'Z' || character >= '0' && character <= '9' {
			continue
		}
		switch character {
		case '-', '.', '_', '~', '+', '/':
			continue
		default:
			return false
		}
	}
	return nonPadding >= holdingsOperationCredentialMinBytes
}

// holdingsOperationBearer admits exactly one header value, including when
// middleware supplies noncanonical header-key casing. The dedicated producer
// profile is one Bearer scheme, one space and one bounded token, never a list.
func holdingsOperationBearer(headers http.Header) ([]byte, bool) {
	var value string
	seen := false
	for key, values := range headers {
		if !strings.EqualFold(key, "Authorization") {
			continue
		}
		if seen || len(values) != 1 {
			return nil, false
		}
		value, seen = values[0], true
	}
	if !seen || len(value) < 7+holdingsOperationCredentialMinBytes || len(value) > 7+holdingsOperationCredentialMaxBytes {
		return nil, false
	}
	if !strings.EqualFold(value[:6], "Bearer") || value[6] != ' ' {
		return nil, false
	}
	token := []byte(value[7:])
	return token, holdingsOperationValidToken(token)
}

func (h *HoldingsOperationsHTTPHandler) authenticate(r *http.Request) (*http.Request, error) {
	if h == nil || h.service == nil || h.admit == nil || h.credential == nil || h.credential.service != h.service {
		return nil, holdingsops.ErrUnavailable
	}
	token, valid := holdingsOperationBearer(r.Header)
	if !valid {
		return nil, errHoldingsOperationAuthRequired
	}
	digest := sha256.Sum256(token)
	if subtle.ConstantTimeCompare(digest[:], h.credential.digest[:]) != 1 {
		return nil, errHoldingsOperationAuthRequired
	}
	principal := holdingsOperationPrincipal{service: h.service}
	ctx := context.WithValue(r.Context(), holdingsOperationPrincipalKey{}, principal)
	return r.WithContext(ctx), nil
}

func (h *HoldingsOperationsHTTPHandler) admitProducer(r *http.Request) error {
	principal, valid := r.Context().Value(holdingsOperationPrincipalKey{}).(holdingsOperationPrincipal)
	if !valid || principal.service != h.service {
		return errHoldingsOperationAuthRequired
	}
	peer, err := netip.ParseAddrPort(r.RemoteAddr)
	if err != nil || peer.Addr().Zone() != "" {
		return holdingsops.ErrScope
	}
	return h.admit(r.Context(), peer.Addr().Unmap())
}

// Routes places credential authentication and explicit producer-peer admission
// inside the existing socket-network boundary. Inputs: none; outputs:
// producer/recovery routes. Effects: route binding only; no effect dispatch.
func (h *HoldingsOperationsHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	for pattern, fn := range map[string]http.HandlerFunc{
		"POST /holdings/operations":                                h.reserve,
		"POST /holdings/operations/{operation_id}/claim":           h.claim,
		"POST /holdings/operations/{operation_id}/checkpoint":      h.checkpoint,
		"POST /holdings/operations/{operation_id}/complete":        h.complete,
		"GET /holdings/operations/{operation_id}":                  h.status,
		"GET /holdings/operations/by-client/{client_operation_id}": h.readByClient,
	} {
		mux.HandleFunc(pattern, profferServiceAuth("holdings operations service authorization required", func(w http.ResponseWriter, r *http.Request) {
			r, err := h.authenticate(r)
			if err != nil {
				h.respond(w, nil, err)
				return
			}
			if err := h.admitProducer(r); err != nil {
				h.respond(w, nil, err)
				return
			}
			fn(w, r)
		}))
	}
	return mux
}

// reserve commits immutable intent only; source bytes and caller authority are not inputs.
func (h *HoldingsOperationsHTTPHandler) reserve(w http.ResponseWriter, r *http.Request) {
	var in holdingsops.Intent
	if !h.decode(w, r, &in) {
		return
	}
	out, err := h.service.Reserve(r.Context(), in)
	h.respond(w, out, err)
}

// claim returns the Service's committed dispatch permission without performing an effect.
func (h *HoldingsOperationsHTTPHandler) claim(w http.ResponseWriter, r *http.Request) {
	var in holdingsops.ClaimRequest
	if !h.decode(w, r, &in) {
		return
	}
	if err := holdingsOperationPathID(r, &in.OperationID); err != nil {
		h.respond(w, nil, err)
		return
	}
	out, err := h.service.Claim(r.Context(), in)
	h.respond(w, out, err)
}

// checkpoint commits the producer's bounded verified events and coverage.
func (h *HoldingsOperationsHTTPHandler) checkpoint(w http.ResponseWriter, r *http.Request) {
	var in holdingsops.CheckpointRequest
	if !h.decode(w, r, &in) {
		return
	}
	if err := holdingsOperationPathID(r, &in.OperationID); err != nil {
		h.respond(w, nil, err)
		return
	}
	out, err := h.service.Checkpoint(r.Context(), in)
	h.respond(w, out, err)
}

// complete records provider outcome independently of later publication progress.
func (h *HoldingsOperationsHTTPHandler) complete(w http.ResponseWriter, r *http.Request) {
	var in holdingsops.CompleteRequest
	if !h.decode(w, r, &in) {
		return
	}
	if err := holdingsOperationPathID(r, &in.OperationID); err != nil {
		h.respond(w, nil, err)
		return
	}
	out, err := h.service.Complete(r.Context(), in)
	h.respond(w, out, err)
}

// holdingsOperationPathID permits omission of the redundant body ID, never a conflict.
func holdingsOperationPathID(r *http.Request, bodyID *string) error {
	id := r.PathValue("operation_id")
	if *bodyID != "" && *bodyID != id {
		return holdingsops.ErrConflict
	}
	*bodyID = id
	return nil // The Service validates canonical, non-nil UUIDs before storage access.
}

// readByClient recovers frozen intent and the server operation ID after a lost
// reservation response. Authority is the same fixed Service scope, never an
// input. A lookup does not reserve, claim, retry an effect or refresh provider pins.
func (h *HoldingsOperationsHTTPHandler) readByClient(w http.ResponseWriter, r *http.Request) {
	if r.URL.RawQuery != "" {
		h.respond(w, nil, holdingsops.ErrInvalid)
		return
	}
	if !h.emptyBody(w, r) {
		return
	}
	out, err := h.service.ReadByClient(r.Context(), r.PathValue("client_operation_id"))
	h.respond(w, out, err)
}

type holdingsOperationNormalizationStatus struct {
	State  string `json:"state"`
	Digest string `json:"digest,omitempty"`
}

// This public view deliberately omits normalization.observations_json, which is
// the worker's retained canonical catalog payload, not a producer status field.
type holdingsOperationPublicationStatus struct {
	Revision      int64                                `json:"revision"`
	Normalization holdingsOperationNormalizationStatus `json:"normalization"`
	Import        *holdingsops.ImportReceipt           `json:"import,omitempty"`
	Projection    *holdingsops.ProjectionReceipt       `json:"projection,omitempty"`
	UpdatedAt     time.Time                            `json:"updated_at"`
}

type holdingsOperationEventStatus struct {
	OperationID string                             `json:"operation_id"`
	Fingerprint string                             `json:"fingerprint"`
	EventDigest string                             `json:"event_digest"`
	Event       holdingsops.Event                  `json:"event"`
	Publication holdingsOperationPublicationStatus `json:"publication"`
}

type holdingsOperationStatus struct {
	Operation         holdingsops.Operation          `json:"operation"`
	Events            []holdingsOperationEventStatus `json:"events"`
	NextAfterSequence *int64                         `json:"next_after_sequence"`
}

// status returns a bounded live page, not a cross-read atomic snapshot. Events
// are read first and the latest operation afterward; each publication retains
// its own revision. Pending publication never becomes provider failure/success.
func (h *HoldingsOperationsHTTPHandler) status(w http.ResponseWriter, r *http.Request) {
	after, limit, err := holdingsOperationStatusQuery(r)
	if err != nil {
		h.respond(w, nil, err)
		return
	}
	if !h.emptyBody(w, r) {
		return
	}
	id := r.PathValue("operation_id")
	events, err := h.statusEvents(r.Context(), id, after, limit)
	if err != nil {
		h.respond(w, nil, err)
		return
	}
	op, err := h.service.Read(r.Context(), id)
	if err != nil {
		h.respond(w, nil, err)
		return
	}
	cursor := after
	for _, event := range events {
		if event.Fingerprint != op.Fingerprint || event.Event.Sequence > op.LastEventSequence {
			h.respond(w, nil, holdingsops.ErrUnavailable)
			return
		}
		cursor = event.Event.Sequence
	}
	var next *int64
	if op.LastEventSequence > cursor {
		next = &cursor
	}
	h.respond(w, holdingsOperationStatus{Operation: op, Events: events, NextAfterSequence: next}, nil)
}

func holdingsOperationStatusQuery(r *http.Request) (int64, int, error) {
	query, err := url.ParseQuery(r.URL.RawQuery)
	if err != nil {
		return 0, 0, holdingsops.ErrInvalid
	}
	after, limit := int64(0), 50
	for key, values := range query {
		if len(values) != 1 || values[0] == "" {
			return 0, 0, holdingsops.ErrInvalid
		}
		number, err := strconv.ParseInt(values[0], 10, 64)
		if err != nil {
			return 0, 0, holdingsops.ErrInvalid
		}
		switch key {
		case "after_sequence":
			if number < 0 {
				return 0, 0, holdingsops.ErrInvalid
			}
			after = number
		case "limit":
			if number < 1 || number > holdingsops.MaxEvents {
				return 0, 0, holdingsops.ErrInvalid
			}
			limit = int(number)
		default:
			return 0, 0, holdingsops.ErrInvalid
		}
	}
	return after, limit, nil
}

// statusEvents discards worker payloads after each small internal read, instead
// of retaining up to 256 normalization payloads while building a public page.
// A byte-full page advances only through included events. An individually
// oversized item returns unavailable, never an empty page with a stalled cursor.
func (h *HoldingsOperationsHTTPHandler) statusEvents(ctx context.Context, id string, after int64, limit int) ([]holdingsOperationEventStatus, error) {
	events := make([]holdingsOperationEventStatus, 0, min(limit, holdingsOperationEventBatch))
	// The immutable intent is bounded by MaxPayload; reserve room for it and
	// bounded operation progress/JSON framing before admitting event bytes.
	const eventBudget = holdingsOperationStatusBytes - holdingsops.MaxPayload - (64 << 10)
	used, cursor := 0, after
	for len(events) < limit {
		batchLimit := min(holdingsOperationEventBatch, limit-len(events))
		records, err := h.service.Events(ctx, id, cursor, batchLimit)
		if err != nil {
			return nil, err
		}
		if len(records) > batchLimit {
			return nil, holdingsops.ErrUnavailable
		}
		for _, record := range records {
			if record.OperationID != id || record.Event.Sequence <= cursor {
				return nil, holdingsops.ErrUnavailable
			}
			publication := holdingsOperationPublicationStatus{
				Revision:      record.Publication.Revision,
				Normalization: holdingsOperationNormalizationStatus{State: "pending"},
				Import:        record.Publication.Import, Projection: record.Publication.Projection,
				UpdatedAt: record.Publication.UpdatedAt,
			}
			if record.Publication.Normalization != nil {
				publication.Normalization = holdingsOperationNormalizationStatus{
					State: "committed", Digest: record.Publication.Normalization.Digest,
				}
			}
			event := holdingsOperationEventStatus{
				OperationID: record.OperationID, Fingerprint: record.Fingerprint,
				EventDigest: record.EventDigest, Event: record.Event, Publication: publication,
			}
			raw, err := json.Marshal(event)
			if err != nil || len(raw)+1 > eventBudget {
				return nil, holdingsops.ErrUnavailable
			}
			if used+len(raw)+1 > eventBudget {
				return events, nil
			}
			events = append(events, event)
			used += len(raw) + 1
			cursor = event.Event.Sequence
		}
		if len(records) < batchLimit {
			break
		}
	}
	return events, nil
}

func (h *HoldingsOperationsHTTPHandler) emptyBody(w http.ResponseWriter, r *http.Request) bool {
	if r.Body != nil {
		body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1))
		if err != nil || len(body) != 0 {
			h.respond(w, nil, holdingsops.ErrInvalid)
			return false
		}
	}
	return true
}

// decode accepts one bounded UTF-8 JSON object, with no unknown fields,
// duplicate/case-colliding keys, excessive nesting or trailing JSON values.
func (h *HoldingsOperationsHTTPHandler) decode(w http.ResponseWriter, r *http.Request, out any) bool {
	if r.Body == nil || r.URL.RawQuery != "" {
		h.respond(w, nil, holdingsops.ErrInvalid)
		return false
	}
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, holdingsops.MaxPayload))
	raw = bytes.TrimSpace(raw)
	if err != nil || !utf8.Valid(raw) || len(raw) == 0 || raw[0] != '{' {
		h.respond(w, nil, holdingsops.ErrInvalid)
		return false
	}
	keys := json.NewDecoder(bytes.NewReader(raw))
	if holdingsOperationJSONValue(keys, 0) != nil {
		h.respond(w, nil, holdingsops.ErrInvalid)
		return false
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if decoder.Decode(out) != nil || decoder.Decode(&struct{}{}) != io.EOF {
		h.respond(w, nil, holdingsops.ErrInvalid)
		return false
	}
	return true
}

func holdingsOperationJSONValue(decoder *json.Decoder, depth int) error {
	if depth > 32 {
		return holdingsops.ErrInvalid
	}
	token, err := decoder.Token()
	if err != nil {
		return holdingsops.ErrInvalid
	}
	delimiter, container := token.(json.Delim)
	if !container {
		return nil
	}
	var end json.Delim
	switch delimiter {
	case '{':
		end = '}'
		keys := map[string]struct{}{}
		for decoder.More() {
			token, err := decoder.Token()
			key, ok := token.(string)
			if err != nil || !ok {
				return holdingsops.ErrInvalid
			}
			// Every admitted model field has an ASCII JSON tag. Reject Unicode
			// key aliases; source names and other string values remain Unicode.
			for _, character := range key {
				if character > 127 {
					return holdingsops.ErrInvalid
				}
			}
			key = strings.ToLower(key)
			if _, exists := keys[key]; exists {
				return holdingsops.ErrInvalid
			}
			keys[key] = struct{}{}
			if err := holdingsOperationJSONValue(decoder, depth+1); err != nil {
				return err
			}
		}
	case '[':
		end = ']'
		for decoder.More() {
			if err := holdingsOperationJSONValue(decoder, depth+1); err != nil {
				return err
			}
		}
	default:
		return holdingsops.ErrInvalid
	}
	close, err := decoder.Token()
	if err != nil || close != end {
		return holdingsops.ErrInvalid
	}
	return nil
}

// respond preserves typed producer errors and bounds complete successful JSON
// before writing headers. Raw dependency errors or credential references never
// become response text. The outer network gate retains its existing 401 shape.
func (h *HoldingsOperationsHTTPHandler) respond(w http.ResponseWriter, value any, err error) {
	if err == nil {
		raw, marshalErr := json.Marshal(value)
		if marshalErr == nil && len(raw)+1 <= holdingsOperationStatusBytes {
			previewJSON(w, http.StatusOK, json.RawMessage(raw))
			return
		}
		err = holdingsops.ErrUnavailable
	}
	status, code := http.StatusServiceUnavailable, "unavailable"
	switch {
	case errors.Is(err, errHoldingsOperationAuthRequired):
		status, code = http.StatusUnauthorized, "auth_required"
		w.Header().Set("WWW-Authenticate", "Bearer")
	case errors.Is(err, holdingsops.ErrInvalid):
		status, code = http.StatusUnprocessableEntity, "invalid_request"
	case errors.Is(err, holdingsops.ErrScope):
		status, code = http.StatusForbidden, "forbidden"
	case errors.Is(err, holdingsops.ErrNotFound):
		status, code = http.StatusNotFound, "not_found"
	case errors.Is(err, holdingsops.ErrConflict):
		status, code = http.StatusConflict, "conflict"
	case errors.Is(err, holdingsops.ErrUnsupportedCoverage):
		status, code = http.StatusNotImplemented, "unsupported_capability"
	}
	previewJSON(w, status, map[string]string{"code": code})
}
