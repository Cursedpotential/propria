// The Chats embedder uses the same registry and LiteLLM route as Workbench.
package chatshistory

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"gopkg.in/yaml.v3"
)

type embeddingConfig struct {
	Model             string            `yaml:"model"`
	Dimensions        int               `yaml:"dimensions"`
	AliasPrefix       string            `yaml:"litellm_alias_prefix"`
	Compatible        []string          `yaml:"compatible_stored_models"`
	Space             string            `yaml:"cache_identity_model"`
	InputTypes        map[string]string `yaml:"input_types"`
	InputParameter    string            `yaml:"input_parameter"`
	RequestDimensions bool              `yaml:"request_dimensions"`
}

type Embedder struct {
	settings embeddingConfig
	endpoint string
	key      string
	client   *http.Client
}

// LoadEmbedder accepts the project's mounted embedding.yaml and the configured
// LiteLLM base URL and credential, with no default model or provider endpoint.
func LoadEmbedder(registryPath, endpoint, apiKey string, client *http.Client) (*Embedder, error) {
	return loadEmbeddingProfile(registryPath, endpoint, apiKey, client, "embedding")
}

// LoadMessageEmbedder selects the independently configured human-message space.
func LoadMessageEmbedder(registryPath, endpoint, apiKey string, client *http.Client) (*Embedder, error) {
	return loadEmbeddingProfile(registryPath, endpoint, apiKey, client, "message_embedding")
}

func loadEmbeddingProfile(registryPath, endpoint, apiKey string, client *http.Client, profile string) (*Embedder, error) {
	raw, err := os.ReadFile(registryPath)
	if err != nil {
		return nil, err
	}
	var doc map[string]embeddingConfig
	if err := yaml.Unmarshal(raw, &doc); err != nil {
		return nil, err
	}
	cfg := doc[profile]
	if cfg.InputParameter == "" {
		cfg.InputParameter = "input_type"
	}
	if cfg.InputParameter != "input_type" && cfg.InputParameter != "task" {
		return nil, errors.New("unsupported embedding input-role field")
	}
	if cfg.Model == "" || cfg.Space == "" || cfg.AliasPrefix == "" || cfg.Dimensions < 1 ||
		cfg.InputTypes["passage"] == "" || cfg.InputTypes["query"] == "" || !cfg.accepts(cfg.Space) {
		return nil, errors.New("incomplete or incompatible embedding registry")
	}
	u, err := url.Parse(endpoint)
	if err != nil || u.Host == "" || (u.Scheme != "http" && u.Scheme != "https") ||
		u.User != nil || u.RawQuery != "" || u.Fragment != "" {
		return nil, errors.New("invalid LiteLLM embedding endpoint")
	}
	if client == nil {
		client = &http.Client{Timeout: 60 * time.Second}
	}
	return &Embedder{settings: cfg, endpoint: strings.TrimRight(endpoint, "/") + "/embeddings", key: apiKey, client: client}, nil
}

func (c embeddingConfig) accepts(model string) bool {
	if model == c.Model {
		return true
	}
	for _, retained := range c.Compatible {
		if model == retained {
			return true
		}
	}
	return false
}

func (e *Embedder) embed(ctx context.Context, side, input string) ([]float64, error) {
	vectors, err := e.embedBatch(ctx, side, []string{input})
	if err != nil {
		return nil, err
	}
	return vectors[0], nil
}

func (e *Embedder) embedBatch(ctx context.Context, side string, inputs []string) ([][]float64, error) {
	vectors, _, err := e.embedBatchWithUsage(ctx, side, inputs)
	return vectors, err
}

func (e *Embedder) embedBatchWithUsage(ctx context.Context, side string, inputs []string) ([][]float64, int, error) {
	parameter := e.settings.InputParameter
	if parameter == "" {
		parameter = "input_type"
	}
	payload := map[string]any{
		"model": e.settings.AliasPrefix + e.settings.Model,
		"input": inputs, parameter: e.settings.InputTypes[side],
	}
	if e.settings.RequestDimensions {
		payload["dimensions"] = e.settings.Dimensions
	}
	body, err := json.Marshal(payload)
	if err != nil {
		return nil, 0, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, e.endpoint, bytes.NewReader(body))
	if err != nil {
		return nil, 0, err
	}
	req.Header.Set("Content-Type", "application/json")
	if e.key != "" {
		req.Header.Set("Authorization", "Bearer "+e.key)
	}
	resp, err := e.client.Do(req)
	if err != nil {
		return nil, 0, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, 0, fmt.Errorf("LiteLLM embedding returned HTTP %d", resp.StatusCode)
	}
	var result struct {
		Data []struct {
			Index  int       `json:"index"`
			Vector []float64 `json:"embedding"`
		} `json:"data"`
		Usage struct {
			TotalTokens int `json:"total_tokens"`
		} `json:"usage"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 4<<20)).Decode(&result); err != nil {
		return nil, 0, errors.New("malformed embedding response")
	}
	if len(result.Data) != len(inputs) {
		return nil, 0, errors.New("embedding response count differs from request")
	}
	vectors := make([][]float64, len(inputs))
	for _, item := range result.Data {
		if item.Index < 0 || item.Index >= len(inputs) || vectors[item.Index] != nil ||
			len(item.Vector) != e.settings.Dimensions {
			return nil, 0, errors.New("embedding index or dimension differs from registry request")
		}
		nonzero := false
		for _, value := range item.Vector {
			if math.IsNaN(value) || math.IsInf(value, 0) {
				return nil, 0, errors.New("non-finite embedding")
			}
			nonzero = nonzero || value != 0
		}
		if !nonzero {
			return nil, 0, errors.New("zero vector has undefined cosine similarity")
		}
		vectors[item.Index] = item.Vector
	}
	return vectors, result.Usage.TotalTokens, nil
}
