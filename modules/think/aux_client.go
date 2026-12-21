package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
)

// Auxiliary model client. All configuration resolves from runtime environment:
//   THINK_AUX_API_BASE   OpenAI-compatible base URL (e.g. LiteLLM / NVIDIA NIM)
//   THINK_AUX_API_KEY    bearer token for the auxiliary endpoint
//   THINK_AUX_API_KEY_FILE  runtime-mounted bearer token file
//   THINK_AUX_MODEL      primary model id
//   THINK_AUX_FALLBACK_MODEL model id used if the primary call fails
//
// Nothing here is hardcoded: no host, no model id, no credential. When the
// required env vars are unset the client reports a disabled state so that
// deterministic graph operations never require inference.

type auxMessage struct {
	Role    string `json:"role"`
	Content string `json:"content"`
}

type auxChatRequest struct {
	Model    string       `json:"model"`
	Messages []auxMessage `json:"messages"`
	Stream   bool         `json:"stream"`
}

type auxChatResponse struct {
	Model   string `json:"model"`
	Choices []struct {
		Message auxMessage `json:"message"`
	} `json:"choices"`
	Usage *struct {
		PromptTokens     int `json:"prompt_tokens"`
		CompletionTokens int `json:"completion_tokens"`
		TotalTokens      int `json:"total_tokens"`
	} `json:"usage"`
}

type auxClient struct {
	base     string
	key      string
	model    string
	fallback string
	enabled  bool
	http     *http.Client
}

type auxOutcome struct {
	Text             string
	Model            string
	FallbackUsed     bool
	PromptTokens     int
	CompletionTokens int
	TotalTokens      int
}

var (
	auxOnce   sync.Once
	auxGlobal *auxClient
)

// auxClientFromEnv lazily builds the shared auxiliary client from environment.
// It is safe to call from any goroutine.
func auxClientFromEnv() *auxClient {
	auxOnce.Do(func() {
		base := strings.TrimSpace(os.Getenv("THINK_AUX_API_BASE"))
		key := strings.TrimSpace(os.Getenv("THINK_AUX_API_KEY"))
		if key == "" {
			key, _ = secret("THINK_AUX_API_KEY_FILE")
		}
		model := strings.TrimSpace(os.Getenv("THINK_AUX_MODEL"))
		fallback := strings.TrimSpace(os.Getenv("THINK_AUX_FALLBACK_MODEL"))
		auxGlobal = &auxClient{
			base:     strings.TrimSuffix(base, "/"),
			key:      key,
			model:    model,
			fallback: fallback,
			http:     &http.Client{Timeout: 60 * time.Second},
		}
		auxGlobal.enabled = auxGlobal.base != "" && auxGlobal.key != "" &&
			(auxGlobal.model != "" || auxGlobal.fallback != "")
	})
	return auxGlobal
}

// chat sends a single user turn to the auxiliary model, trying the primary
// model then the fallback, and returns the chosen text, the model actually
// used, whether the fallback served the request, token usage and latency.
func (c *auxClient) chat(ctx context.Context, prompt string) (auxOutcome, time.Duration, bool, error) {
	if !c.enabled {
		return auxOutcome{}, 0, false, errors.New("auxiliary inference is disabled; set THINK_AUX_API_BASE, THINK_AUX_API_KEY and THINK_AUX_MODEL (optionally THINK_AUX_FALLBACK_MODEL)")
	}
	attempts := []string{c.model, c.fallback}
	seen := make(map[string]bool)
	var ordered []string
	for _, m := range attempts {
		if m == "" || seen[m] {
			continue
		}
		seen[m] = true
		ordered = append(ordered, m)
	}
	if len(ordered) == 0 {
		return auxOutcome{}, 0, false, errors.New("auxiliary inference is configured but no model id is set")
	}
	start := time.Now()
	var lastErr error
	for index, m := range ordered {
		out, callErr := c.call(ctx, m, prompt)
		if callErr == nil {
			if index > 0 {
				out.FallbackUsed = true
			}
			return out, time.Since(start), out.FallbackUsed, nil
		}
		lastErr = callErr
	}
	return auxOutcome{}, time.Since(start), false, lastErr
}

func (c *auxClient) call(ctx context.Context, model, prompt string) (auxOutcome, error) {
	body, err := json.Marshal(auxChatRequest{
		Model:    model,
		Messages: []auxMessage{{Role: "user", Content: prompt}},
		Stream:   false,
	})
	if err != nil {
		return auxOutcome{}, fmt.Errorf("marshal auxiliary request: %w", err)
	}
	req, err := http.NewRequestWithContext(ctx, "POST", c.base+"/chat/completions", bytes.NewReader(body))
	if err != nil {
		return auxOutcome{}, fmt.Errorf("build auxiliary request: %w", err)
	}
	req.Header.Set("Authorization", "Bearer "+c.key)
	req.Header.Set("Content-Type", "application/json")
	resp, err := c.http.Do(req)
	if err != nil {
		return auxOutcome{}, fmt.Errorf("auxiliary request to %s failed: %w", c.base, err)
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		return auxOutcome{}, fmt.Errorf("read auxiliary response: %w", err)
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return auxOutcome{}, fmt.Errorf("auxiliary request failed with status %d: %s", resp.StatusCode, strings.TrimSpace(string(raw)))
	}
	var parsed auxChatResponse
	if err := json.Unmarshal(raw, &parsed); err != nil {
		return auxOutcome{}, fmt.Errorf("decode auxiliary response: %w", err)
	}
	if len(parsed.Choices) == 0 || strings.TrimSpace(parsed.Choices[0].Message.Content) == "" {
		return auxOutcome{}, errors.New("auxiliary response contained no answer")
	}
	outcome := auxOutcome{Text: parsed.Choices[0].Message.Content, Model: parsed.Model}
	if parsed.Usage != nil {
		outcome.PromptTokens = parsed.Usage.PromptTokens
		outcome.CompletionTokens = parsed.Usage.CompletionTokens
		outcome.TotalTokens = parsed.Usage.TotalTokens
	}
	return outcome, nil
}
