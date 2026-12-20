package main

import (
	"embed"
	_ "embed"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
)

//go:embed skills/melissa/SKILL.md
var embeddedSkillMD string

//go:embed ui/dist/index.html
var embeddedUIHTML []byte

//go:embed specs/*.yaml
var embeddedSpecsFS embed.FS

// ReadSpecYAML returns the embedded raw OpenAPI YAML for the given API slug.
func ReadSpecYAML(slug string) (string, error) {
	clean := strings.TrimSuffix(strings.TrimSpace(slug), ".yaml")
	if clean == "" || strings.ContainsAny(clean, `/\..`) {
		return "", fmt.Errorf("invalid spec slug: %q", slug)
	}
	b, err := embeddedSpecsFS.ReadFile("specs/" + clean + ".yaml")
	if err != nil {
		return "", fmt.Errorf("spec not found for %q", clean)
	}
	return string(b), nil
}

const (
	mcpProtocolVersion = "2025-03-26"
	uiResourceURI      = "ui://melissa/workspace.html"
	skillResourceURI   = "melissa://skills/melissa/SKILL.md"
)

type rpcRequest struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      any             `json:"id,omitempty"`
	Method  string          `json:"method"`
	Params  json.RawMessage `json:"params,omitempty"`
}

type rpcResponse struct {
	JSONRPC string    `json:"jsonrpc"`
	ID      any       `json:"id,omitempty"`
	Result  any       `json:"result,omitempty"`
	Error   *rpcError `json:"error,omitempty"`
}

type rpcError struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
}

// MCPHandler serves Streamable HTTP JSON-RPC 2.0 MCP requests with a minimal Code Mode surface.
type MCPHandler struct {
	Catalog  *Catalog
	Commands []CommandSpec
	Executor *Executor
}

func (h *MCPHandler) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	var req rpcRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeRPC(w, rpcResponse{JSONRPC: "2.0", Error: &rpcError{Code: -32700, Message: "invalid JSON"}})
		return
	}

	switch req.Method {
	case "initialize":
		writeRPC(w, rpcResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result: map[string]any{
				"protocolVersion": mcpProtocolVersion,
				"serverInfo": map[string]any{
					"name":    "melissa-cloud-apis",
					"version": "1.0.0",
				},
				"capabilities": map[string]any{
					"tools":     map[string]any{"listChanged": false},
					"resources": map[string]any{"listChanged": false},
				},
			},
		})
	case "notifications/initialized":
		w.WriteHeader(http.StatusAccepted)
	case "tools/list":
		writeRPC(w, rpcResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result:  map[string]any{"tools": h.tools()},
		})
	case "tools/call":
		h.handleToolCall(w, r, req)
	case "resources/list":
		resources := []map[string]any{
			{
				"uri":         uiResourceURI,
				"name":        "Melissa Cloud API Workspace",
				"description": "Interactive dark-mode UI for searching, previewing, and executing all 17 Melissa Cloud APIs.",
				"mimeType":    "text/html;profile=mcp-app",
			},
			{
				"uri":         skillResourceURI,
				"name":        "Melissa Cloud API Entry-Point Skill",
				"description": "Discovery guide, Code Mode examples, slash commands, and capability map for all 17 Melissa APIs.",
				"mimeType":    "text/markdown",
			},
		}
		for _, api := range h.Catalog.APIs {
			resources = append(resources, map[string]any{
				"uri":         "melissa://specs/" + api.Slug + ".yaml",
				"name":        api.Title + " OpenAPI 3.0.3 Spec",
				"description": fmt.Sprintf("Full embedded OpenAPI YAML specification for %s (%d operations).", api.Title, api.OperationCount),
				"mimeType":    "application/yaml",
			})
		}
		writeRPC(w, rpcResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result:  map[string]any{"resources": resources},
		})
	case "resources/read":
		var params struct {
			URI string `json:"uri"`
		}
		if err := json.Unmarshal(req.Params, &params); err != nil {
			writeRPC(w, rpcResponse{JSONRPC: "2.0", ID: req.ID, Error: &rpcError{Code: -32602, Message: "invalid params"}})
			return
		}
		switch {
		case params.URI == uiResourceURI:
			writeRPC(w, rpcResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Result: map[string]any{
					"contents": []map[string]any{{
						"uri":      uiResourceURI,
						"mimeType": "text/html;profile=mcp-app",
						"text":     string(embeddedUIHTML),
					}},
				},
			})
		case params.URI == skillResourceURI:
			writeRPC(w, rpcResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Result: map[string]any{
					"contents": []map[string]any{{
						"uri":      skillResourceURI,
						"mimeType": "text/markdown",
						"text":     embeddedSkillMD,
					}},
				},
			})
		case strings.HasPrefix(params.URI, "melissa://specs/"):
			slug := strings.TrimPrefix(params.URI, "melissa://specs/")
			text, err := ReadSpecYAML(slug)
			if err != nil {
				writeRPC(w, rpcResponse{JSONRPC: "2.0", ID: req.ID, Error: &rpcError{Code: -32002, Message: err.Error()}})
				return
			}
			writeRPC(w, rpcResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Result: map[string]any{
					"contents": []map[string]any{{
						"uri":      params.URI,
						"mimeType": "application/yaml",
						"text":     text,
					}},
				},
			})
		default:
			writeRPC(w, rpcResponse{JSONRPC: "2.0", ID: req.ID, Error: &rpcError{Code: -32002, Message: "resource not found"}})
		}
	default:
		writeRPC(w, rpcResponse{JSONRPC: "2.0", ID: req.ID, Error: &rpcError{Code: -32601, Message: "method not found: " + req.Method}})
	}
}

func (h *MCPHandler) tools() []map[string]any {
	return []map[string]any{
		{
			"name":        "melissa_search",
			"description": "Search all 17 Melissa Cloud APIs (77 operations), exact operation schemas, docs links, and slash commands. Pass exact operation_id to retrieve its full parameter schema before calling melissa_execute.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"query":        map[string]any{"type": "string", "description": "Natural-language search query (e.g. 'smartmover', 'reverse geo', 'property owner', 'email')"},
					"operation_id": map[string]any{"type": "string", "description": "Exact operation ID (e.g. 'smartmover-us.doSmartMoverGET') to return full typed parameter schema"},
					"api_slug":     map[string]any{"type": "string", "description": "Optional API slug filter (e.g. 'property', 'personator-consumer', 'global-phone')"},
					"category":     map[string]any{"type": "string", "description": "Optional category filter"},
					"limit":        map[string]any{"type": "integer", "default": 20},
				},
			},
		},
		{
			"name":        "melissa_execute",
			"description": "Execute any discovered Melissa Cloud API operation using the server-managed MELISSA_LICENSE_KEY. Set dry_run=true to preview the redacted request URL and parameters without consuming API credits.",
			"inputSchema": map[string]any{
				"type":     "object",
				"required": []string{"operation_id"},
				"properties": map[string]any{
					"operation_id": map[string]any{"type": "string", "description": "Exact operation ID from melissa_search (e.g. 'smartmover-us.doSmartMoverGET')"},
					"params":       map[string]any{"type": "object", "description": "Query/path parameters (license key is injected server-side)"},
					"body":         map[string]any{"type": "object", "description": "Optional JSON request body for POST operations"},
					"dry_run":      map[string]any{"type": "boolean", "default": false, "description": "Preview the redacted request URL without calling Melissa or spending credits"},
				},
			},
		},
		{
			"name":        "melissa_open_workspace",
			"description": "Open the interactive Melissa Cloud API workspace UI (ui://melissa/workspace.html) covering all 17 APIs, dynamic schema forms, request preview, slash commands, and result code summary.",
			"inputSchema": map[string]any{
				"type": "object",
				"properties": map[string]any{
					"api_slug": map[string]any{"type": "string", "description": "Optional initial API slug to focus"},
				},
			},
			"_meta": map[string]any{
				"ui": map[string]any{
					"resourceUri": uiResourceURI,
				},
			},
		},
	}
}

func (h *MCPHandler) handleToolCall(w http.ResponseWriter, r *http.Request, req rpcRequest) {
	var params struct {
		Name      string          `json:"name"`
		Arguments json.RawMessage `json:"arguments"`
	}
	if err := json.Unmarshal(req.Params, &params); err != nil {
		writeRPC(w, rpcResponse{JSONRPC: "2.0", ID: req.ID, Error: &rpcError{Code: -32602, Message: "invalid tool call params"}})
		return
	}

	switch params.Name {
	case "melissa_search":
		var args struct {
			Query       string `json:"query"`
			OperationID string `json:"operation_id"`
			APISlug     string `json:"api_slug"`
			Category    string `json:"category"`
			Limit       int    `json:"limit"`
		}
		_ = json.Unmarshal(params.Arguments, &args)
		if id := strings.TrimSpace(args.OperationID); id != "" {
			ref := h.Catalog.LookupOperation(id)
			if ref == nil {
				writeToolText(w, req.ID, map[string]any{"error": fmt.Sprintf("unknown operation_id: %q", id)}, true)
				return
			}
			writeToolText(w, req.ID, map[string]any{
				"api":                ref.API.Slug,
				"title":              ref.API.Title,
				"docs_url":           ref.API.DocsURL,
				"openapi_url":        ref.API.OpenAPIURL,
				"license_configured": h.Executor.Config.HasLicense(ref.API.Slug),
				"operation":          ref.Op,
			}, false)
			return
		}
		hits := h.Catalog.Search(args.Query, args.APISlug, args.Category, args.Limit)
		writeToolText(w, req.ID, map[string]any{
			"api_count":       h.Catalog.APICount,
			"operation_count": h.Catalog.OperationCount,
			"hits":            hits,
			"commands":        h.Commands,
		}, false)

	case "melissa_execute":
		var execReq ExecuteRequest
		if err := json.Unmarshal(params.Arguments, &execReq); err != nil {
			writeToolText(w, req.ID, map[string]any{"error": "invalid arguments: " + err.Error()}, true)
			return
		}
		res, err := h.Executor.Execute(r.Context(), execReq)
		if err != nil {
			payload := map[string]any{"error": err.Error()}
			if res != nil {
				payload["preview"] = res
			}
			writeToolText(w, req.ID, payload, true)
			return
		}
		writeToolText(w, req.ID, res, false)

	case "melissa_open_workspace":
		var args struct {
			APISlug string `json:"api_slug"`
		}
		_ = json.Unmarshal(params.Arguments, &args)
		writeRPC(w, rpcResponse{
			JSONRPC: "2.0",
			ID:      req.ID,
			Result: map[string]any{
				"content": []map[string]any{{
					"type": "text",
					"text": fmt.Sprintf("Opened Melissa Cloud API Workspace (%d APIs, %d operations). Focus: %s", h.Catalog.APICount, h.Catalog.OperationCount, args.APISlug),
				}},
				"structuredContent": map[string]any{
					"ui_uri":          uiResourceURI,
					"api_slug":        args.APISlug,
					"api_count":       h.Catalog.APICount,
					"operation_count": h.Catalog.OperationCount,
				},
			},
		})
	default:
		writeToolText(w, req.ID, map[string]any{"error": "unknown tool: " + params.Name}, true)
	}
}

func writeToolText(w http.ResponseWriter, id any, payload any, isErr bool) {
	b, _ := json.MarshalIndent(payload, "", "  ")
	writeRPC(w, rpcResponse{
		JSONRPC: "2.0",
		ID:      id,
		Result: map[string]any{
			"content": []map[string]any{{
				"type": "text",
				"text": string(b),
			}},
			"structuredContent": payload,
			"isError":           isErr,
		},
	})
}

func writeRPC(w http.ResponseWriter, resp rpcResponse) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(resp)
}
