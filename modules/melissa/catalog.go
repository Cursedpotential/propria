package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"sort"
	"strings"
)

//go:embed catalog/melissa_catalog.json
var embeddedCatalogJSON []byte

//go:embed catalog/commands.json
var embeddedCommandsJSON []byte

// Catalog holds all compiled Melissa Cloud API OpenAPI specs.
type Catalog struct {
	SourceRepo     string    `json:"source_repo"`
	APICount       int       `json:"api_count"`
	OperationCount int       `json:"operation_count"`
	APIs           []APISpec `json:"apis"`

	opByID    map[string]*OperationRef
	apiBySlug map[string]*APISpec
}

// APISpec describes one Melissa Cloud API product.
type APISpec struct {
	Slug             string          `json:"slug"`
	Title            string          `json:"title"`
	Category         string          `json:"category"`
	Description      string          `json:"description"`
	DefaultServerURL string          `json:"default_server_url"`
	Servers          []string        `json:"servers"`
	OpenAPIURL       string          `json:"openapi_url"`
	DocsURL          string          `json:"docs_url"`
	SpecURI          string          `json:"spec_uri,omitempty"`
	OperationCount   int             `json:"operation_count"`
	Operations       []OperationSpec `json:"operations"`
}

// OperationSpec describes one HTTP endpoint inside a Melissa Cloud API.
type OperationSpec struct {
	ID          string      `json:"id"`
	OperationID string      `json:"operation_id"`
	Method      string      `json:"method"`
	Path        string      `json:"path"`
	ServerURL   string      `json:"server_url"`
	Summary     string      `json:"summary"`
	Description string      `json:"description"`
	Tags        []string    `json:"tags"`
	HasBody            bool        `json:"has_body"`
	RequestBodySchema  any         `json:"request_body_schema,omitempty"`
	RequestBodyExample any         `json:"request_body_example,omitempty"`
	ResponseSchema     any         `json:"response_schema,omitempty"`
	Parameters         []ParamSpec `json:"parameters"`
}

// ParamSpec describes one query/path parameter.
type ParamSpec struct {
	Name        string   `json:"name"`
	In          string   `json:"in"`
	Required    bool     `json:"required"`
	IsAuth      bool     `json:"is_auth"`
	Type        string   `json:"type"`
	Enum        []any    `json:"enum,omitempty"`
	Default     any      `json:"default,omitempty"`
	Description string   `json:"description,omitempty"`
}

// OperationRef links an operation back to its parent API.
type OperationRef struct {
	API *APISpec
	Op  *OperationSpec
}

// CommandSpec defines a selective slash-command shortcut.
type CommandSpec struct {
	Command     string `json:"command"`
	Category    string `json:"category"`
	Description string `json:"description"`
	Action      string `json:"action"`
	APISlug     string `json:"api_slug,omitempty"`
}

// SearchHit is returned by melissa_search.
type SearchHit struct {
	ID          string   `json:"id"`
	APISlug     string   `json:"api_slug"`
	APITitle    string   `json:"api_title"`
	Category    string   `json:"category"`
	Method      string   `json:"method"`
	Path        string   `json:"path"`
	Summary     string   `json:"summary"`
	Description string   `json:"description,omitempty"`
	DocsURL     string   `json:"docs_url"`
	OpenAPIURL  string   `json:"openapi_url"`
	Score       int      `json:"score"`
	Params      []string `json:"params"`
}

// LoadCatalog parses the embedded OpenAPI catalog and indexes APIs and operations.
func LoadCatalog() (*Catalog, error) {
	var c Catalog
	if err := json.Unmarshal(embeddedCatalogJSON, &c); err != nil {
		return nil, fmt.Errorf("parse melissa catalog: %w", err)
	}
	c.opByID = make(map[string]*OperationRef, c.OperationCount)
	c.apiBySlug = make(map[string]*APISpec, c.APICount)
	for i := range c.APIs {
		api := &c.APIs[i]
		c.apiBySlug[strings.ToLower(api.Slug)] = api
		for j := range api.Operations {
			op := &api.Operations[j]
			c.opByID[strings.ToLower(op.ID)] = &OperationRef{API: api, Op: op}
		}
	}
	return &c, nil
}

// LoadCommands parses the embedded slash commands manifest.
func LoadCommands() ([]CommandSpec, error) {
	var cmds []CommandSpec
	if err := json.Unmarshal(embeddedCommandsJSON, &cmds); err != nil {
		return nil, fmt.Errorf("parse commands manifest: %w", err)
	}
	return cmds, nil
}

// LookupOperation finds an operation by exact ID (case-insensitive) or returns nil.
func (c *Catalog) LookupOperation(id string) *OperationRef {
	return c.opByID[strings.ToLower(strings.TrimSpace(id))]
}

// LookupAPI finds an API by slug (case-insensitive) or returns nil.
func (c *Catalog) LookupAPI(slug string) *APISpec {
	return c.apiBySlug[strings.ToLower(strings.TrimSpace(slug))]
}

// Search matches operations by query text, optional API slug, and optional category.
func (c *Catalog) Search(query, apiSlug, category string, limit int) []SearchHit {
	q := strings.ToLower(strings.TrimSpace(query))
	terms := strings.Fields(q)
	slugFilter := strings.ToLower(strings.TrimSpace(apiSlug))
	catFilter := strings.ToLower(strings.TrimSpace(category))
	if limit <= 0 || limit > 100 {
		limit = 20
	}

	hits := make([]SearchHit, 0)
	for i := range c.APIs {
		api := &c.APIs[i]
		if slugFilter != "" && strings.ToLower(api.Slug) != slugFilter {
			continue
		}
		if catFilter != "" && !strings.Contains(strings.ToLower(api.Category), catFilter) {
			continue
		}
		for j := range api.Operations {
			op := &api.Operations[j]
			score := scoreOperation(api, op, q, terms)
			if len(terms) > 0 && score == 0 {
				continue
			}
			pNames := make([]string, 0, len(op.Parameters))
			for _, p := range op.Parameters {
				if !p.IsAuth {
					pNames = append(pNames, p.Name)
				}
			}
			hits = append(hits, SearchHit{
				ID:          op.ID,
				APISlug:     api.Slug,
				APITitle:    api.Title,
				Category:    api.Category,
				Method:      op.Method,
				Path:        op.Path,
				Summary:     op.Summary,
				Description: op.Description,
				DocsURL:     api.DocsURL,
				OpenAPIURL:  api.OpenAPIURL,
				Score:       score,
				Params:      pNames,
			})
		}
	}

	sort.Slice(hits, func(i, j int) bool {
		if hits[i].Score != hits[j].Score {
			return hits[i].Score > hits[j].Score
		}
		return hits[i].ID < hits[j].ID
	})
	if len(hits) > limit {
		hits = hits[:limit]
	}
	return hits
}

func scoreOperation(api *APISpec, op *OperationSpec, fullQuery string, terms []string) int {
	if len(terms) == 0 {
		return 1
	}
	idLow := strings.ToLower(op.ID)
	slugLow := strings.ToLower(api.Slug)
	titleLow := strings.ToLower(api.Title)
	catLow := strings.ToLower(api.Category)
	sumLow := strings.ToLower(op.Summary)
	descLow := strings.ToLower(op.Description)
	pathLow := strings.ToLower(op.Path)

	score := 0
	if idLow == fullQuery {
		score += 100
	}
	for _, t := range terms {
		matched := false
		if strings.Contains(idLow, t) {
			score += 18
			matched = true
		}
		if strings.Contains(slugLow, t) || strings.Contains(titleLow, t) {
			score += 14
			matched = true
		}
		if strings.Contains(sumLow, t) {
			score += 10
			matched = true
		}
		if strings.Contains(pathLow, t) || strings.Contains(catLow, t) {
			score += 6
			matched = true
		}
		if strings.Contains(descLow, t) {
			score += 3
			matched = true
		}
		for _, p := range op.Parameters {
			if strings.Contains(strings.ToLower(p.Name), t) {
				score += 4
				matched = true
				break
			}
		}
		if !matched {
			return 0
		}
	}
	return score
}
