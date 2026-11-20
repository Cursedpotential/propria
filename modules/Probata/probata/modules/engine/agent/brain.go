package agent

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
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
)

// Brain read kinds. Each is one existing read route of the Brain (modules/forks/inite-brain):
// fact GET /v1/facts/:id, provenance GET /v1/facts/:id/provenance, timeline GET /v1/entities/:id/timeline,
// connections GET /v1/entities/:id/connections, search POST /v1/search (a read; POST only because of its body).
const (
	BrainFact        = "fact"
	BrainProvenance  = "provenance"
	BrainTimeline    = "timeline"
	BrainConnections = "connections"
	BrainSearch      = "search"
)

// maxBrainAnswer caps one Brain answer. The answer enters Temporal history and the model's context, so it stays
// small; a larger answer is refused with a message asking for a narrower read.
const maxBrainAnswer = 64 * 1024

// BrainReadRequest is one read-only Brain read.
type BrainReadRequest struct {
	Kind  string `json:"kind"`
	ID    string `json:"id,omitempty"`
	Query string `json:"query,omitempty"`
	Limit int    `json:"limit,omitempty"`
	Since string `json:"since,omitempty"`
	Until string `json:"until,omitempty"`
}

// Validate refuses a read the Brain has no route for, or one missing its ID or query.
// Inputs: none. Outputs: an error naming the problem. Effects: none.
func (r BrainReadRequest) Validate() error {
	switch r.Kind {
	case BrainFact, BrainProvenance, BrainTimeline, BrainConnections:
		if strings.TrimSpace(r.ID) == "" || len(r.ID) > 256 || strings.ContainsAny(r.ID, "/?#") {
			return errors.New("a Brain " + r.Kind + " read needs one fact or entity id")
		}
	case BrainSearch:
		if strings.TrimSpace(r.Query) == "" || len(r.Query) > 2000 {
			return errors.New("a Brain search needs a query of 1-2000 characters")
		}
	default:
		return errors.New("unknown Brain read kind: " + r.Kind)
	}
	if r.Limit < 0 || r.Limit > 100 {
		return errors.New("limit must be 0-100")
	}
	return nil
}

// BrainReader performs the Brain's HTTP reads for agent_brain_read_activity.
type BrainReader struct {
	BaseURL string
	Key     string
	HTTP    *http.Client
}

// NewBrainReaderFromEnv builds the reader from BRAIN_BASE_URL and BRAIN_API_KEY_FILE.
// Inputs: an environment getter. Outputs: the reader, or nil and the reason when either is unset or invalid.
// Effects: one key-file read. A nil reader still registers: its Activity fails naming the missing setting.
func NewBrainReaderFromEnv(getenv func(string) string) (*BrainReader, error) {
	base := strings.TrimRight(strings.TrimSpace(getenv(BrainBaseURLEnv)), "/")
	parsed, err := url.Parse(base)
	if base == "" || err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" {
		return nil, fmt.Errorf("%s must be the Brain's http(s) origin", BrainBaseURLEnv)
	}
	key, err := readSecretFile(BrainKeyFileEnv, getenv(BrainKeyFileEnv))
	if err != nil {
		return nil, err
	}
	return &BrainReader{BaseURL: base, Key: key, HTTP: &http.Client{Timeout: time.Minute}}, nil
}

// Read is agent_brain_read_activity: one read-only Brain HTTP read.
// Inputs: a BrainReadRequest. Outputs: the Brain's JSON answer, at most 64 KiB. Effects: one HTTP GET (or the
// search POST) to the Brain; never a write, retract or forget route. Pick it through the brain_* tools only.
func (b *BrainReader) Read(ctx context.Context, request BrainReadRequest) (json.RawMessage, error) {
	if b == nil {
		return nil, temporal.NewNonRetryableApplicationError("Brain reads are not configured: set "+BrainBaseURLEnv+" and "+BrainKeyFileEnv+" on the worker", "AgentBrainUnconfigured", nil)
	}
	if err := request.Validate(); err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), "AgentBrainRequest", nil)
	}
	method, path, body := brainRoute(request)
	var reader io.Reader
	if body != nil {
		reader = bytes.NewReader(body)
	}
	httpRequest, err := http.NewRequestWithContext(ctx, method, b.BaseURL+path, reader)
	if err != nil {
		return nil, err
	}
	httpRequest.Header.Set("Authorization", "Bearer "+b.Key)
	httpRequest.Header.Set("Accept", "application/json")
	if body != nil {
		httpRequest.Header.Set("Content-Type", "application/json")
	}
	response, err := b.HTTP.Do(httpRequest)
	if err != nil {
		return nil, fmt.Errorf("Brain unreachable: %w", err)
	}
	defer response.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(response.Body, maxBrainAnswer+1))
	if err != nil {
		return nil, fmt.Errorf("Brain answer unreadable: %w", err)
	}
	if response.StatusCode >= 500 || response.StatusCode == http.StatusTooManyRequests {
		return nil, fmt.Errorf("Brain answered HTTP %d", response.StatusCode)
	}
	if response.StatusCode != http.StatusOK && response.StatusCode != http.StatusCreated {
		return nil, temporal.NewNonRetryableApplicationError(fmt.Sprintf("Brain answered HTTP %d: %s", response.StatusCode, truncate(string(raw), 300)), "AgentBrainRefused", nil)
	}
	if len(raw) > maxBrainAnswer {
		return nil, temporal.NewNonRetryableApplicationError("Brain answer is larger than 64 KiB; ask for a narrower read (smaller limit or a time range)", "AgentBrainTooLarge", nil)
	}
	if !json.Valid(raw) {
		return nil, temporal.NewNonRetryableApplicationError("Brain answer is not JSON", "AgentBrainAnswer", nil)
	}
	return json.RawMessage(raw), nil
}

// brainRoute maps a validated read to its method, path and body.
// Inputs: a validated request. Outputs: method, path with query, and the body (search only). Effects: none.
func brainRoute(request BrainReadRequest) (string, string, []byte) {
	id := url.PathEscape(request.ID)
	switch request.Kind {
	case BrainFact:
		return http.MethodGet, "/v1/facts/" + id, nil
	case BrainProvenance:
		return http.MethodGet, "/v1/facts/" + id + "/provenance", nil
	case BrainTimeline:
		query := url.Values{}
		if request.Since != "" {
			query.Set("since", request.Since)
		}
		if request.Until != "" {
			query.Set("until", request.Until)
		}
		path := "/v1/entities/" + id + "/timeline"
		if encoded := query.Encode(); encoded != "" {
			path += "?" + encoded
		}
		return http.MethodGet, path, nil
	case BrainConnections:
		return http.MethodGet, "/v1/entities/" + id + "/connections", nil
	default:
		payload := map[string]any{"query": request.Query}
		if request.Limit > 0 {
			payload["limit"] = request.Limit
		}
		body, _ := json.Marshal(payload)
		return http.MethodPost, "/v1/search", body
	}
}

// truncate shortens a message for an error.
func truncate(text string, n int) string {
	if len(text) <= n {
		return text
	}
	return text[:n] + "…"
}

// shortHash is the first 16 hex characters of a SHA-256, used in tool workflow IDs.
func shortHash(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:8])
}
