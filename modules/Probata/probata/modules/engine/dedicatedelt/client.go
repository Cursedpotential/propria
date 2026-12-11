// Package dedicatedelt transports retained extraction templates to the dedicated server.
package dedicatedelt

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"hash"
	"io"
	"net/http"
	"net/url"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/objectstores"
)

const MaxSourceBytes int64 = 256 << 20
const MaxOutputBytes int64 = 512 << 20
const MaxRows int64 = 1000000

// Client executes named retained templates, never arbitrary SQL.
// Inputs: configured endpoint and token. Outputs: verified streams.
// Effects: authenticated HTTP; choose inside Activities, never workflows.
type Client struct {
	URL, Token string
	HTTP       *http.Client
}

// FromEnv loads dedicated service configuration without network I/O.
// Inputs: PROPRIA_DUCKDB_ELT_URL and PROPRIA_DUCKDB_ELT_TOKEN_FILE. Output: client.
// Effects: token-file read; absent settings leave extraction explicitly unavailable.
func FromEnv() (*Client, error) {
	endpoint, tokenFile := strings.TrimSpace(os.Getenv("PROPRIA_DUCKDB_ELT_URL")), strings.TrimSpace(os.Getenv("PROPRIA_DUCKDB_ELT_TOKEN_FILE"))
	if endpoint == "" && tokenFile == "" {
		return nil, nil
	}
	parsed, err := url.Parse(endpoint)
	if err != nil || parsed.Host == "" || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.User != nil || parsed.RawQuery != "" || parsed.Fragment != "" {
		return nil, errors.New("invalid dedicated DuckDB endpoint")
	}
	token, err := os.ReadFile(tokenFile)
	if err != nil {
		return nil, fmt.Errorf("read dedicated DuckDB credential: %w", err)
	}
	if len(strings.TrimSpace(string(token))) < 32 {
		return nil, errors.New("dedicated DuckDB credential is too short")
	}
	return &Client{URL: strings.TrimRight(endpoint, "/"), Token: strings.TrimSpace(string(token)), HTTP: &http.Client{Timeout: 30 * time.Minute, CheckRedirect: func(*http.Request, []*http.Request) error {
		return errors.New("dedicated DuckDB redirects are forbidden")
	}}}, nil
}

// TemplateHash identifies retained SQL independently of checkout line endings.
// Input: exported SQL. Output: SHA256; effects: none. Choose for transport receipts.
func TemplateHash(sql string) string {
	sum := sha256.Sum256([]byte(strings.ReplaceAll(sql, "\r\n", "\n")))
	return hex.EncodeToString(sum[:])
}

// Stream validates full completion before returning EOF.
// Inputs: NDJSON and expected identities. Output: native JSON records.
// Effects: consumes the HTTP response; truncation never means success.
type Stream struct {
	decoder                *json.Decoder
	body                   io.ReadCloser
	source                 hash.Hash
	template, templateHash string
	count                  int64
	complete               bool
	output                 *io.LimitedReader
}
type frame struct {
	Record       json.RawMessage `json:"record"`
	Complete     *bool           `json:"complete"`
	Count        int64           `json:"count"`
	Version      string          `json:"duckdb_version"`
	Template     string          `json:"template"`
	TemplateHash string          `json:"template_sha256"`
	SourceHash   string          `json:"source_sha256"`
	Columns      []string        `json:"columns"`
}

// Extract streams exact original bytes to one pinned named template.
// Inputs: template/hash, original locator and original reader/length. Output: stream.
// Effects: HTTP request only; there is no PostgreSQL fallback.
func (c *Client) Extract(ctx context.Context, template, expectedHash, locator string, original io.Reader, size int64) (*Stream, error) {
	if c == nil || c.URL == "" || c.Token == "" {
		return nil, errors.New("dedicated DuckDB extraction is not configured")
	}
	if size <= 0 || size > MaxSourceBytes {
		return nil, fmt.Errorf("dedicated DuckDB source size %d exceeds supported bounds", size)
	}
	source := sha256.New()
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.URL+"/extract", io.TeeReader(io.LimitReader(original, size), source))
	if err != nil {
		return nil, err
	}
	req.ContentLength = size
	req.Header.Set("Authorization", "Bearer "+c.Token)
	req.Header.Set("X-Propria-Template", template)
	req.Header.Set("X-Propria-Source-Locator", locator)
	req.Header.Set("Content-Type", "application/octet-stream")
	if c.HTTP == nil {
		return nil, errors.New("dedicated DuckDB HTTP client is required")
	}
	response, err := c.HTTP.Do(req)
	if err != nil {
		return nil, fmt.Errorf("dedicated DuckDB request: %w", err)
	}
	if response.StatusCode != http.StatusOK {
		response.Body.Close()
		return nil, fmt.Errorf("dedicated DuckDB returned HTTP %d", response.StatusCode)
	}
	output := &io.LimitedReader{R: response.Body, N: MaxOutputBytes + 1}
	return &Stream{decoder: json.NewDecoder(output), body: response.Body, source: source, template: template, templateHash: expectedHash, output: output}, nil
}

// Next returns one native record or verified EOF.
// Input: cancellation context. Output: untouched record object; effects: reads response.
// Finalize the existing bundle only after verified EOF.
func (s *Stream) Next(ctx context.Context) (json.RawMessage, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if s.complete {
		return nil, io.EOF
	}
	var f frame
	if err := s.decoder.Decode(&f); err != nil {
		return nil, fmt.Errorf("dedicated DuckDB incomplete stream: %w", err)
	}
	if s.decoder.InputOffset() > MaxOutputBytes {
		return nil, errors.New("dedicated DuckDB output limit exceeded")
	}
	if len(f.Record) > 0 {
		if f.Complete != nil || string(f.Record) == "null" {
			return nil, errors.New("invalid dedicated DuckDB record frame")
		}
		var fields map[string]json.RawMessage
		if json.Unmarshal(f.Record, &fields) != nil || fields == nil {
			return nil, errors.New("dedicated DuckDB record is not an object")
		}
		for _, name := range []string{"stored_bytes", "native_fields", "native_metadata"} {
			if _, ok := fields[name]; !ok {
				return nil, fmt.Errorf("dedicated DuckDB record lacks %s", name)
			}
		}
		s.count++
		if s.count > MaxRows {
			return nil, errors.New("dedicated DuckDB row limit exceeded")
		}
		return f.Record, nil
	}
	if f.Complete == nil || !*f.Complete || f.Count != s.count || f.Version != "2.0.0" || f.Template != s.template || f.TemplateHash != s.templateHash || f.SourceHash != hex.EncodeToString(s.source.Sum(nil)) {
		return nil, errors.New("dedicated DuckDB completeness or provenance mismatch")
	}
	seen := map[string]bool{}
	for _, col := range f.Columns {
		if seen[col] {
			return nil, errors.New("duplicate dedicated DuckDB column")
		}
		seen[col] = true
	}
	for _, col := range []string{"stored_bytes", "native_fields", "native_metadata"} {
		if !seen[col] {
			return nil, fmt.Errorf("dedicated DuckDB terminal receipt lacks %s", col)
		}
	}
	var extra json.RawMessage
	if err := s.decoder.Decode(&extra); err != io.EOF {
		return nil, errors.New("dedicated DuckDB trailing data after completion")
	}
	if s.output != nil && s.output.N <= 0 {
		return nil, errors.New("dedicated DuckDB output limit exceeded")
	}
	s.complete = true
	return nil, io.EOF
}

// Close releases transport without claiming successful completion.
// Inputs: none. Output: close error; effects: closes response on every exit path.
func (s *Stream) Close() error { return s.body.Close() }

// LocatorStream validates a locator-mode extraction, where this side never saw the bytes.
// The server cannot hash a source it did not receive, so source_sha256 is expected to be
// null; what is verified instead is the template identity, the row count, the columns and
// the absence of staging on the extraction host.
type LocatorStream struct {
	decoder                *json.Decoder
	body                   io.ReadCloser
	template, templateHash string
	count                  int64
	complete               bool
	output                 *io.LimitedReader
}

// ExtractLocator runs one pinned named template against a source already reachable at an
// object-store locator, without transferring the source bytes.
// Inputs: template/hash, the locator the caller pinned, the catalog size, and the catalog
// sha256 when it has one. Output: a locator stream. Effects: one authenticated HTTP
// request; the extraction host reads the source itself, so nothing is staged on either
// side. The size and sha256 come from casevault.index.files, so the server can enforce
// the same byte bound and return the pinned digest without ever seeing the bytes.
// Choose this over Extract whenever the source is already at an s3:// or b2:// locator;
// Extract remains for callers whose bytes are only reachable through the worker.
func (c *Client) ExtractLocator(ctx context.Context, template, expectedHash, locator string, size int64, pinnedSHA256 string) (*LocatorStream, error) {
	if c == nil || c.URL == "" || c.Token == "" {
		return nil, errors.New("dedicated DuckDB extraction is not configured")
	}
	trimmed := strings.TrimSpace(locator)
	if !strings.HasPrefix(trimmed, "s3://") &&
		!strings.HasPrefix(trimmed, "b2://") &&
		!strings.HasPrefix(trimmed, "linode://") &&
		!strings.HasPrefix(trimmed, "gdrive://") &&
		!strings.HasPrefix(trimmed, objectstores.PrimaryScheme()+"://") {
		return nil, errors.New("locator extraction requires a supported object-store source locator")
	}
	if size <= 0 || size > MaxSourceBytes {
		return nil, fmt.Errorf("dedicated DuckDB source size %d exceeds supported bounds", size)
	}
	digest := strings.ToLower(strings.TrimSpace(pinnedSHA256))
	if digest != "" && (len(digest) != 64 || strings.TrimFunc(digest, func(r rune) bool {
		return (r >= '0' && r <= '9') || (r >= 'a' && r <= 'f')
	}) != "") {
		return nil, errors.New("pinned source sha256 must be 64 lowercase hex characters")
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.URL+"/extract", nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Authorization", "Bearer "+c.Token)
	req.Header.Set("X-Propria-Template", template)
	req.Header.Set("X-Propria-Source-Mode", "locator")
	req.Header.Set("X-Propria-Source-Locator", trimmed)
	req.Header.Set("X-Propria-Source-Size", strconv.FormatInt(size, 10))
	if digest != "" {
		req.Header.Set("X-Propria-Source-Sha256", digest)
	}
	req.Header.Set("Content-Type", "application/octet-stream")
	if c.HTTP == nil {
		return nil, errors.New("dedicated DuckDB HTTP client is required")
	}
	response, err := c.HTTP.Do(req)
	if err != nil {
		return nil, fmt.Errorf("dedicated DuckDB request: %w", err)
	}
	if response.StatusCode != http.StatusOK {
		response.Body.Close()
		return nil, fmt.Errorf("dedicated DuckDB returned HTTP %d", response.StatusCode)
	}
	output := &io.LimitedReader{R: response.Body, N: MaxOutputBytes + 1}
	return &LocatorStream{decoder: json.NewDecoder(output), body: response.Body, template: template, templateHash: expectedHash, output: output}, nil
}

// locatorFrame is the terminal receipt of a locator extraction.
type locatorFrame struct {
	Record       json.RawMessage `json:"record"`
	Complete     *bool           `json:"complete"`
	Count        int64           `json:"count"`
	Version      string          `json:"duckdb_version"`
	Template     string          `json:"template"`
	TemplateHash string          `json:"template_sha256"`
	Locator      string          `json:"source_locator"`
	Staged       *bool           `json:"source_staged"`
	Columns      []string        `json:"columns"`
}

// Next returns one native record or verified EOF.
// Inputs: cancellation context. Output: untouched record object; effects: reads response.
func (s *LocatorStream) Next(ctx context.Context) (json.RawMessage, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if s.complete {
		return nil, io.EOF
	}
	var f locatorFrame
	if err := s.decoder.Decode(&f); err != nil {
		return nil, fmt.Errorf("dedicated DuckDB incomplete stream: %w", err)
	}
	if s.decoder.InputOffset() > MaxOutputBytes {
		return nil, errors.New("dedicated DuckDB output limit exceeded")
	}
	if len(f.Record) > 0 {
		if f.Complete != nil || string(f.Record) == "null" {
			return nil, errors.New("invalid dedicated DuckDB record frame")
		}
		var fields map[string]json.RawMessage
		if json.Unmarshal(f.Record, &fields) != nil || fields == nil {
			return nil, errors.New("dedicated DuckDB record is not an object")
		}
		for _, name := range []string{"stored_bytes", "native_fields", "native_metadata"} {
			if _, ok := fields[name]; !ok {
				return nil, fmt.Errorf("dedicated DuckDB record lacks %s", name)
			}
		}
		s.count++
		if s.count > MaxRows {
			return nil, errors.New("dedicated DuckDB row limit exceeded")
		}
		return f.Record, nil
	}
	if f.Complete == nil || !*f.Complete || f.Count != s.count || f.Version != "2.0.0" ||
		f.Template != s.template || f.TemplateHash != s.templateHash {
		return nil, errors.New("dedicated DuckDB completeness or provenance mismatch")
	}
	if f.Staged == nil || *f.Staged {
		return nil, errors.New("dedicated DuckDB locator extraction reported server-side staging")
	}
	seen := map[string]bool{}
	for _, col := range f.Columns {
		if seen[col] {
			return nil, errors.New("duplicate dedicated DuckDB column")
		}
		seen[col] = true
	}
	for _, col := range []string{"stored_bytes", "native_fields", "native_metadata"} {
		if !seen[col] {
			return nil, fmt.Errorf("dedicated DuckDB terminal receipt lacks %s", col)
		}
	}
	var extra json.RawMessage
	if err := s.decoder.Decode(&extra); err != io.EOF {
		return nil, errors.New("dedicated DuckDB trailing data after completion")
	}
	if s.output != nil && s.output.N <= 0 {
		return nil, errors.New("dedicated DuckDB output limit exceeded")
	}
	s.complete = true
	return nil, io.EOF
}

// Close releases transport without claiming successful completion.
func (s *LocatorStream) Close() error { return s.body.Close() }
