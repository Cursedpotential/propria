// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package holdingsops

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"mime"
	"net"
	"net/http"
	"net/netip"
	"net/url"
	"strings"
	"time"
	"unicode/utf8"
)

// PublicationNormalizeRequest carries exact committed Go JSON, not source-file bytes.
type PublicationNormalizeRequest struct {
	OperationID string `json:"operation_id"`
	Fingerprint string `json:"fingerprint"`
	Action      string `json:"action"`
	EventDigest string `json:"event_digest"`
	EventJSON   string `json:"event_json"`
}
type PublicationImportRequest struct {
	OperationID   string        `json:"operation_id"`
	EventSequence int64         `json:"event_sequence"`
	EventDigest   string        `json:"event_digest"`
	Normalization Normalization `json:"normalization"`
}
type PublicationProjectRequest struct {
	PublicationImportRequest
	ImportReceipt ImportReceipt `json:"import_receipt"`
}

// PublicationPhaseClient exposes three independently checkpointed ELT units.
// Implementations receive no caller-supplied endpoint, credential, subject or root grant.
type PublicationPhaseClient interface {
	Normalize(context.Context, PublicationNormalizeRequest) (Normalization, error)
	Import(context.Context, PublicationImportRequest) (ImportReceipt, error)
	Project(context.Context, PublicationProjectRequest) (ProjectionReceipt, error)
}

// PublicationHTTPConfig is trusted composition, never an operation request.
// Credential supplies the dedicated publisher token; no credential is retained in a receipt.
// Client.Transport is nil or a standard *http.Transport; remote origins require
// HTTPS with normal certificate/hostname verification. Plain HTTP is restricted
// to a literal loopback endpoint whose shared network namespace bootstrap proved.
type PublicationHTTPConfig struct {
	Origin     string
	Client     *http.Client
	Credential func(context.Context) (string, error)
	Timeout    time.Duration
}
type PublicationHTTPClient struct {
	origin     string
	client     *http.Client
	credential func(context.Context) (string, error)
}

// PublicationFailure contains only a bounded known code, never a raw URL/body/dependency error.
type PublicationFailure struct {
	Code      string
	Retryable bool
}

func (e *PublicationFailure) Error() string { return "holdings publication: " + e.Code }
func (e *PublicationFailure) Unwrap() error {
	switch e.Code {
	case "auth_required", "forbidden":
		return ErrScope
	case "not_found":
		return ErrNotFound
	case "conflict", "identity_conflict", "ambiguous_identity", "stale_version":
		return ErrConflict
	case "invalid_event":
		return ErrInvalid
	case "unsupported_capability":
		return ErrUnsupportedCoverage
	default:
		return ErrUnavailable
	}
}

// NewPublicationHTTPClient fixes one configured origin and forbids redirect credential forwarding.
// Inputs: trusted HTTP transport and token provider. Effects: none; no network/file access.
func NewPublicationHTTPClient(cfg PublicationHTTPConfig) (*PublicationHTTPClient, error) {
	u, e := url.Parse(cfg.Origin)
	if e != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Host == "" || u.Hostname() == "" || u.User != nil ||
		u.Opaque != "" || u.RawQuery != "" || u.ForceQuery || u.Fragment != "" ||
		(u.Path != "" && u.Path != "/") || u.RawPath != "" || cfg.Client == nil || cfg.Credential == nil {
		return nil, ErrInvalid
	}
	transport, e := publicationHTTPTransport(cfg.Client.Transport, u)
	if e != nil {
		return nil, e
	}
	timeout := cfg.Timeout
	if timeout == 0 {
		timeout = 30 * time.Second
	}
	if timeout < time.Second || timeout > 90*time.Second {
		return nil, ErrInvalid
	}
	client := *cfg.Client
	client.Transport = transport
	client.Timeout = timeout
	client.Jar = nil
	client.CheckRedirect = func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }
	return &PublicationHTTPClient{origin: strings.TrimSuffix(u.String(), "/"), client: &client, credential: cfg.Credential}, nil
}

// publicationHTTPTransport validates the real TLS path rather than treating an
// HTTPS label as proof of verification. HTTPS may retain an existing tsnet raw
// dialer; TLS itself remains the standard verified transport handshake.
func publicationHTTPTransport(provided http.RoundTripper, origin *url.URL) (*http.Transport, error) {
	if provided == nil {
		provided = http.DefaultTransport
	}
	base, ok := provided.(*http.Transport)
	if !ok || base == nil {
		return nil, ErrInvalid
	}
	if base.DialTLS != nil || base.DialTLSContext != nil {
		return nil, ErrInvalid
	}
	if tls := base.TLSClientConfig; tls != nil {
		if tls.InsecureSkipVerify || (tls.ServerName != "" && !strings.EqualFold(tls.ServerName, origin.Hostname())) {
			return nil, ErrInvalid
		}
	}
	transport := base.Clone()
	transport.Proxy = nil // Dedicated publisher traffic never follows environment or custom proxies.
	if origin.Scheme == "http" {
		address, e := netip.ParseAddr(origin.Hostname())
		if e != nil || address.Zone() != "" || !address.Unmap().IsLoopback() {
			return nil, ErrInvalid
		}
		// DNS names (including localhost), proxy routes and custom forwarding
		// dialers cannot turn the loopback exception into a remote plaintext hop.
		transport.Dial = nil
		transport.DialContext = (&net.Dialer{Timeout: 30 * time.Second, KeepAlive: 30 * time.Second}).DialContext
	}
	return transport, nil
}
func (c *PublicationHTTPClient) Normalize(ctx context.Context, in PublicationNormalizeRequest) (Normalization, error) {
	var out Normalization
	e := c.post(ctx, "normalize", in, &out)
	return out, e
}
func (c *PublicationHTTPClient) Import(ctx context.Context, in PublicationImportRequest) (ImportReceipt, error) {
	var out ImportReceipt
	e := c.post(ctx, "import", in, &out)
	return out, e
}
func (c *PublicationHTTPClient) Project(ctx context.Context, in PublicationProjectRequest) (ProjectionReceipt, error) {
	var out ProjectionReceipt
	e := c.post(ctx, "project", in, &out)
	return out, e
}
func publicationCredentialValid(token string) bool {
	if len(token) == 0 || len(token)+len("Bearer ") > 4096 {
		return false
	}
	for _, ch := range []byte(token) {
		if ch <= 32 || ch >= 127 {
			return false
		}
	}
	return true
}

func (c *PublicationHTTPClient) post(ctx context.Context, phase string, value any, out any) error {
	if c == nil || c.client == nil || c.credential == nil {
		return &PublicationFailure{"unavailable", false}
	}
	if phase != "normalize" && phase != "import" && phase != "project" {
		return ErrInvalid
	}
	raw, e := json.Marshal(value)
	if e != nil || len(raw) == 0 || len(raw) > MaxPayload {
		return &PublicationFailure{"invalid_event", false}
	}
	token, e := c.credential(ctx)
	if e != nil {
		if errors.Is(e, context.Canceled) || errors.Is(e, context.DeadlineExceeded) {
			return e
		}
		if errors.Is(e, ErrScope) {
			return &PublicationFailure{"forbidden", false}
		}
		return &PublicationFailure{"unavailable", true}
	}
	if !publicationCredentialValid(token) {
		return &PublicationFailure{"auth_required", false}
	}
	req, e := http.NewRequestWithContext(ctx, http.MethodPost, c.origin+"/v1/holdings/publication/"+phase, bytes.NewReader(raw))
	if e != nil {
		return &PublicationFailure{"unavailable", false}
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept", "application/json")
	req.Header.Set("Authorization", "Bearer "+token)
	req.ContentLength = int64(len(raw)) // A single known length; the ELT contract rejects chunked requests.
	response, e := c.client.Do(req)
	if e != nil {
		if ctx.Err() != nil {
			return ctx.Err()
		}
		return &PublicationFailure{"unavailable", true}
	}
	defer response.Body.Close()
	if response.ContentLength > MaxPayload {
		return &PublicationFailure{"unavailable", true}
	}
	body, e := io.ReadAll(io.LimitReader(response.Body, MaxPayload+1))
	if e != nil || len(body) > MaxPayload {
		return &PublicationFailure{"unavailable", true}
	}
	contentType, _, e := mime.ParseMediaType(response.Header.Get("Content-Type"))
	isJSON := e == nil && contentType == "application/json"
	if response.StatusCode != http.StatusOK {
		return publicationHTTPFailure(response.StatusCode, body, isJSON)
	}
	if !isJSON || publicationDecode(body, out) != nil {
		return &PublicationFailure{"unavailable", true}
	}
	return nil
}

func publicationHTTPFailure(status int, body []byte, isJSON bool) error {
	defaultRetry := status >= 500 || status == http.StatusRequestTimeout || status == http.StatusTooManyRequests
	var failure struct {
		Code string `json:"code"`
	}
	if isJSON && publicationDecode(body, &failure) == nil {
		switch {
		case status == 401 && failure.Code == "auth_required":
			return &PublicationFailure{failure.Code, false}
		case status == 403 && failure.Code == "forbidden":
			return &PublicationFailure{failure.Code, false}
		case status == 404 && failure.Code == "not_found":
			return &PublicationFailure{failure.Code, false}
		case status == 409 && (failure.Code == "conflict" || failure.Code == "identity_conflict" || failure.Code == "ambiguous_identity" || failure.Code == "stale_version"):
			return &PublicationFailure{failure.Code, false}
		case status == 422 && failure.Code == "invalid_event":
			return &PublicationFailure{failure.Code, false}
		case status == 501 && failure.Code == "unsupported_capability":
			return &PublicationFailure{failure.Code, false}
		case status == 408 && failure.Code == "request_timeout":
			return &PublicationFailure{failure.Code, true}
		case status == 503 && (failure.Code == "unavailable" || failure.Code == "incomplete_index"):
			return &PublicationFailure{failure.Code, true}
		}
	}
	// In particular, an HTML 404 from a disabled/unknown route is configuration failure,
	// never a claim that a provider object or a catalog observation is absent.
	if status == 401 {
		return &PublicationFailure{"auth_required", false}
	}
	if status == 403 {
		return &PublicationFailure{"forbidden", false}
	}
	return &PublicationFailure{"unavailable", defaultRetry}
}

// publicationDecode accepts one duplicate-free UTF-8 JSON value with bounded nesting.
// Typed decode then rejects unknown response fields and preserves observations_json verbatim.
func publicationDecode(raw []byte, out any) error {
	if len(raw) == 0 || len(raw) > MaxPayload || !utf8.Valid(raw) {
		return ErrInvalid
	}
	scan := json.NewDecoder(bytes.NewReader(raw))
	scan.UseNumber()
	var value func(int) error
	value = func(depth int) error {
		if depth > 32 {
			return ErrInvalid
		}
		token, e := scan.Token()
		if e != nil {
			return ErrInvalid
		}
		delim, isDelim := token.(json.Delim)
		if !isDelim {
			return nil
		}
		switch delim {
		case '{':
			keys := map[string]bool{}
			for scan.More() {
				key, e := scan.Token()
				if e != nil {
					return ErrInvalid
				}
				name, ok := key.(string)
				if !ok || keys[strings.ToLower(name)] {
					return ErrInvalid
				}
				keys[strings.ToLower(name)] = true
				if e := value(depth + 1); e != nil {
					return e
				}
			}
			end, e := scan.Token()
			if e != nil || end != json.Delim('}') {
				return ErrInvalid
			}
		case '[':
			for scan.More() {
				if e := value(depth + 1); e != nil {
					return e
				}
			}
			end, e := scan.Token()
			if e != nil || end != json.Delim(']') {
				return ErrInvalid
			}
		default:
			return ErrInvalid
		}
		return nil
	}
	if e := value(0); e != nil {
		return e
	}
	if _, e := scan.Token(); e != io.EOF {
		return ErrInvalid
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if e := decoder.Decode(out); e != nil {
		return ErrInvalid
	}
	if e := decoder.Decode(new(any)); e != io.EOF {
		return ErrInvalid
	}
	return nil
}
