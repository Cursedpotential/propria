package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"
)

// Config holds strictly runtime-resolved configuration (zero hardcoded credentials or hosts).
type Config struct {
	ListenAddr       string
	DefaultLicense   string
	LicenseOverrides map[string]string
	BaseURLOverrides map[string]string
	Timeout          time.Duration
}

// LoadConfigFromEnv resolves all runtime settings from environment variables.
func LoadConfigFromEnv() (*Config, error) {
	port := strings.TrimSpace(os.Getenv("PORT"))
	if port == "" {
		port = "8080"
	}
	host := strings.TrimSpace(os.Getenv("HOST"))
	listen := host + ":" + port

	licOverrides := map[string]string{}
	if raw := strings.TrimSpace(os.Getenv("MELISSA_LICENSE_KEY_OVERRIDES_JSON")); raw != "" {
		if err := json.Unmarshal([]byte(raw), &licOverrides); err != nil {
			return nil, fmt.Errorf("invalid MELISSA_LICENSE_KEY_OVERRIDES_JSON: %w", err)
		}
	}

	urlOverrides := map[string]string{}
	if raw := strings.TrimSpace(os.Getenv("MELISSA_BASE_URL_OVERRIDES_JSON")); raw != nilString() && raw != "" {
		if err := json.Unmarshal([]byte(raw), &urlOverrides); err != nil {
			return nil, fmt.Errorf("invalid MELISSA_BASE_URL_OVERRIDES_JSON: %w", err)
		}
	}

	timeout := 30 * time.Second
	if raw := strings.TrimSpace(os.Getenv("MELISSA_TIMEOUT")); raw != "" {
		d, err := time.ParseDuration(raw)
		if err != nil {
			return nil, fmt.Errorf("invalid MELISSA_TIMEOUT: %w", err)
		}
		timeout = d
	}

	return &Config{
		ListenAddr:       listen,
		DefaultLicense:   strings.TrimSpace(os.Getenv("MELISSA_LICENSE_KEY")),
		LicenseOverrides: licOverrides,
		BaseURLOverrides: urlOverrides,
		Timeout:          timeout,
	}, nil
}

func nilString() string { return "" }

func (cfg *Config) licenseFor(slug string) string {
	if v, ok := cfg.LicenseOverrides[slug]; ok && strings.TrimSpace(v) != "" {
		return strings.TrimSpace(v)
	}
	return cfg.DefaultLicense
}

func (cfg *Config) baseURLFor(slug, catalogDefault string) string {
	if v, ok := cfg.BaseURLOverrides[slug]; ok && strings.TrimSpace(v) != "" {
		return strings.TrimRight(strings.TrimSpace(v), "/")
	}
	envKey := "MELISSA_BASE_URL_" + strings.ToUpper(strings.ReplaceAll(slug, "-", "_"))
	if v := strings.TrimSpace(os.Getenv(envKey)); v != "" {
		return strings.TrimRight(v, "/")
	}
	return strings.TrimRight(catalogDefault, "/")
}

// HasLicense reports whether a license key is configured for the given API slug.
func (cfg *Config) HasLicense(slug string) bool {
	return cfg.licenseFor(slug) != ""
}

// ExecuteRequest specifies one Melissa Cloud API invocation.
type ExecuteRequest struct {
	OperationID string         `json:"operation_id"`
	Params      map[string]any `json:"params,omitempty"`
	Body        any            `json:"body,omitempty"`
	DryRun      bool           `json:"dry_run,omitempty"`
}

// ExecuteResponse captures either a redacted dry-run preview or the live upstream response.
type ExecuteResponse struct {
	OperationID       string   `json:"operation_id"`
	APISlug           string   `json:"api_slug"`
	Method            string   `json:"method"`
	PreviewURL        string   `json:"preview_url"`
	DryRun            bool     `json:"dry_run"`
	LicenseConfigured bool     `json:"license_configured"`
	StatusCode        int      `json:"status_code,omitempty"`
	LatencyMS         int64    `json:"latency_ms,omitempty"`
	ResultCodes       []string `json:"result_codes,omitempty"`
	Data              any      `json:"data,omitempty"`
	RawBody           string   `json:"raw_body,omitempty"`
	Error             string   `json:"error,omitempty"`
}

// Executor builds and executes Melissa Cloud API requests from the OpenAPI catalog.
type Executor struct {
	Catalog *Catalog
	Config  *Config
	Client  *http.Client
}

// NewExecutor creates an Executor with the configured timeout.
func NewExecutor(cat *Catalog, cfg *Config) *Executor {
	return &Executor{
		Catalog: cat,
		Config:  cfg,
		Client:  &http.Client{Timeout: cfg.Timeout},
	}
}

// Execute performs either a redacted preview (dry_run=true) or a live upstream call.
func (e *Executor) Execute(ctx context.Context, req ExecuteRequest) (*ExecuteResponse, error) {
	ref := e.Catalog.LookupOperation(req.OperationID)
	if ref == nil {
		return nil, fmt.Errorf("unknown operation_id: %q (use melissa_search to discover valid IDs)", req.OperationID)
	}
	baseURL := e.Config.baseURLFor(ref.API.Slug, ref.Op.ServerURL)
	if baseURL == "" {
		baseURL = e.Config.baseURLFor(ref.API.Slug, ref.API.DefaultServerURL)
	}
	if baseURL == "" {
		return nil, fmt.Errorf("no server URL configured for %s", ref.API.Slug)
	}

	resolvedPath := ref.Op.Path
	queryVals := url.Values{}
	previewQueryVals := url.Values{}

	// Map known path parameters and copy non-auth query params.
	pathParamSet := map[string]bool{}
	authParamName := ""
	for _, p := range ref.Op.Parameters {
		if p.IsAuth && authParamName == "" {
			authParamName = p.Name
		}
		if p.In == "path" {
			pathParamSet[p.Name] = true
		}
	}

	for k, v := range req.Params {
		if v == nil {
			continue
		}
		s := strings.TrimSpace(fmt.Sprint(v))
		if s == "" {
			continue
		}
		// Never allow callers to override the server-managed license key via params.
		if strings.EqualFold(k, "id") || strings.EqualFold(k, "licensekey") || strings.EqualFold(k, "license_key") || strings.EqualFold(k, "customerid") {
			continue
		}
		if pathParamSet[k] || strings.Contains(resolvedPath, "{"+k+"}") {
			resolvedPath = strings.ReplaceAll(resolvedPath, "{"+k+"}", url.PathEscape(s))
			continue
		}
		queryVals.Set(k, s)
		previewQueryVals.Set(k, s)
	}

	lic := e.Config.licenseFor(ref.API.Slug)
	hasLic := lic != ""
	if authParamName != "" {
		if hasLic {
			queryVals.Set(authParamName, lic)
			previewQueryVals.Set(authParamName, "<REDACTED>")
		} else {
			previewQueryVals.Set(authParamName, "<MISSING_MELISSA_LICENSE_KEY>")
		}
	}

	fullURL := baseURL + resolvedPath
	if encoded := queryVals.Encode(); encoded != "" {
		fullURL += "?" + encoded
	}
	previewURL := baseURL + resolvedPath
	if encoded := previewQueryVals.Encode(); encoded != "" {
		previewURL += "?" + encoded
	}

	resp := &ExecuteResponse{
		OperationID:       ref.Op.ID,
		APISlug:           ref.API.Slug,
		Method:            ref.Op.Method,
		PreviewURL:        previewURL,
		DryRun:            req.DryRun,
		LicenseConfigured: hasLic,
	}
	if req.DryRun {
		return resp, nil
	}
	if authParamName != "" && !hasLic {
		return resp, errors.New("MELISSA_LICENSE_KEY is not configured on the server; use dry_run=true to preview the request")
	}

	var bodyReader io.Reader
	if req.Body != nil && (ref.Op.Method == http.MethodPost || ref.Op.Method == http.MethodPut || ref.Op.Method == http.MethodPatch) {
		bodyMap, isMap := req.Body.(map[string]any)
		if isMap && hasLic {
			// Inject CustomerId / TransmissionReference only if omitted and spec uses body auth.
			if _, ok := bodyMap["CustomerId"]; !ok {
				if _, ok2 := bodyMap["CustomerID"]; !ok2 && authParamName == "" {
					bodyMap["CustomerId"] = lic
				}
			}
		}
		buf, err := json.Marshal(req.Body)
		if err != nil {
			return resp, fmt.Errorf("marshal request body: %w", err)
		}
		bodyReader = bytes.NewReader(buf)
	}

	httpReq, err := http.NewRequestWithContext(ctx, ref.Op.Method, fullURL, bodyReader)
	if err != nil {
		return resp, fmt.Errorf("build request: %w", err)
	}
	httpReq.Header.Set("Accept", "application/json")
	if bodyReader != nil {
		httpReq.Header.Set("Content-Type", "application/json")
	}

	start := time.Now()
	httpResp, err := e.Client.Do(httpReq)
	resp.LatencyMS = time.Since(start).Milliseconds()
	if err != nil {
		resp.Error = err.Error()
		return resp, fmt.Errorf("melissa upstream request failed: %w", err)
	}
	defer httpResp.Body.Close()

	resp.StatusCode = httpResp.StatusCode
	raw, err := io.ReadAll(io.LimitReader(httpResp.Body, 4<<20))
	if err != nil {
		return resp, fmt.Errorf("read melissa response: %w", err)
	}

	var parsed any
	if err := json.Unmarshal(raw, &parsed); err == nil {
		resp.Data = parsed
		resp.ResultCodes = extractResultCodes(parsed)
	} else {
		resp.RawBody = string(raw)
	}
	return resp, nil
}

// extractResultCodes pulls Melissa comma-delimited Results/TransmissionResults codes for quick summary display.
func extractResultCodes(v any) []string {
	seen := map[string]bool{}
	var out []string
	addCodes := func(s string) {
		for _, tok := range strings.Split(s, ",") {
			code := strings.TrimSpace(tok)
			if code != "" && !seen[code] {
				seen[code] = true
				out = append(out, code)
			}
		}
	}
	var walk func(any)
	walk = func(node any) {
		switch x := node.(type) {
		case map[string]any:
			for k, val := range x {
				if (k == "Results" || k == "TransmissionResults" || k == "ResultCode") && val != nil {
					if s, ok := val.(string); ok {
						addCodes(s)
					}
				} else {
					walk(val)
				}
			}
		case []any:
			for _, item := range x {
				walk(item)
			}
		}
	}
	walk(v)
	return out
}
