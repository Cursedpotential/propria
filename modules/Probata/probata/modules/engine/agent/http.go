package agent

import (
	"context"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net"
	"net/http"
	"net/netip"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/historyagent"
	"github.com/Cursedpotential/probata/engine/tsnetlisten"
)

// Routes of the agent endpoint.
const (
	RunRoute     = "/v1/agent/run"
	ToolsRoute   = "/v1/agent/tools"
	OpenAPIRoute = "/v1/agent/openapi.json"
)

// requestBudget bounds one agent request (all of its model and tool calls).
const requestBudget = 10 * time.Minute

// Runner answers one instruction; *Executor is the production Runner.
type Runner interface {
	Run(ctx context.Context, instruction string) (Answer, error)
}

// Handler serves the agent endpoint: tailnet peers only, bearer token required.
type Handler struct {
	Runner  Runner
	Tools   []Tool
	Token   string
	History func(context.Context, historyagent.Request) (historyagent.Answer, error)
}

// NewHandler builds the endpoint handler.
// Inputs: the runner, the tool list (for the listing) and the bearer token file's path (PROFFER_AGENT_TOKEN_FILE).
// Outputs: the handler. Effects: one token file read.
func NewHandler(runner Runner, toolList []Tool, tokenFile string) (*Handler, error) {
	token, err := readSecretFile(TokenFileEnv, tokenFile)
	if err != nil {
		return nil, err
	}
	return &Handler{Runner: runner, Tools: toolList, Token: token}, nil
}

// ServeHTTP routes one request.
// POST /v1/agent/run {"instruction": "…"} → {"output", "steps": [{"tool", "input", "output"}]}: runs the agent once.
// GET /v1/agent/tools → [{"name", "description"}]: the tool list. GET /v1/agent/openapi.json: the OpenAPI document
// ContextForge registers. Every route refuses a peer outside the tailnet (403) and a missing or wrong bearer token
// (401). Effects: those of the agent's tools, for /run only.
func (h *Handler) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if !tailnetPeer(r.RemoteAddr) {
		writeJSON(w, http.StatusForbidden, map[string]string{"error": "tailnet peers only"})
		return
	}
	if !h.authorized(r) {
		w.Header().Set("WWW-Authenticate", "Bearer")
		writeJSON(w, http.StatusUnauthorized, map[string]string{"error": "bearer token required"})
		return
	}
	switch {
	case r.URL.Path == "/v1/agent/chats/run" && r.Method == http.MethodPost && h.History != nil:
		var request historyagent.Request
		d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64*1024))
		d.DisallowUnknownFields()
		if err := d.Decode(&request); err != nil || request.PackageID == "" || strings.TrimSpace(request.Instruction) == "" || request.Scope.Validate() != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "valid Package, question and knowledge perspective required"})
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), requestBudget)
		defer cancel()
		answer, err := h.History(ctx, request)
		if err != nil {
			writeJSON(w, http.StatusBadGateway, map[string]string{"error": "Chats source read or model call failed"})
			return
		}
		writeJSON(w, http.StatusOK, answer)
	case r.URL.Path == RunRoute && r.Method == http.MethodPost:
		h.run(w, r)
	case r.URL.Path == ToolsRoute && r.Method == http.MethodGet:
		listing := make([]map[string]string, 0, len(h.Tools))
		for _, tool := range h.Tools {
			listing = append(listing, map[string]string{"name": tool.Name(), "description": tool.Description()})
		}
		writeJSON(w, http.StatusOK, listing)
	case r.URL.Path == OpenAPIRoute && r.Method == http.MethodGet:
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(openAPIDocument))
	default:
		writeJSON(w, http.StatusNotFound, map[string]string{"error": "no such route"})
	}
}

// run handles POST /v1/agent/run.
func (h *Handler) run(w http.ResponseWriter, r *http.Request) {
	var body struct {
		Instruction string `json:"instruction"`
	}
	decoder := json.NewDecoder(io.LimitReader(r.Body, 64*1024))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&body); err != nil || strings.TrimSpace(body.Instruction) == "" {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": `body must be {"instruction": "…"}`})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), requestBudget)
	defer cancel()
	answer, err := h.Runner.Run(ctx, body.Instruction)
	if err != nil {
		slog.Warn("agent request failed", "error", err)
		status := http.StatusBadGateway
		if errors.Is(err, context.DeadlineExceeded) {
			status = http.StatusGatewayTimeout
		}
		writeJSON(w, status, map[string]string{"error": err.Error()})
		return
	}
	writeJSON(w, http.StatusOK, answer)
}

// authorized compares the bearer token in constant time.
func (h *Handler) authorized(r *http.Request) bool {
	given, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	return ok && h.Token != "" && subtle.ConstantTimeCompare([]byte(strings.TrimSpace(given)), []byte(h.Token)) == 1
}

// tailnetPeer reports whether the direct peer is a tailnet address. Forwarding headers are never trusted here:
// this listener is host-bound, not a tsnet listener.
func tailnetPeer(remoteAddr string) bool {
	host, _, err := net.SplitHostPort(remoteAddr)
	if err != nil {
		host = remoteAddr
	}
	addr, err := netip.ParseAddr(host)
	return err == nil && tsnetlisten.IsTailnetAddr(addr)
}

// writeJSON writes one JSON answer.
func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(value)
}

// Serve runs the agent endpoint on address until ctx ends.
// Inputs: the bind address (ListenAddress) and the handler. Outputs: nil on a clean stop, or the listen error.
// Effects: one TCP listener; shut down gracefully when ctx is cancelled.
func Serve(ctx context.Context, address string, handler http.Handler) error {
	server := &http.Server{Addr: address, Handler: handler, ReadHeaderTimeout: 10 * time.Second, WriteTimeout: requestBudget + time.Minute}
	go func() {
		<-ctx.Done()
		shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		_ = server.Shutdown(shutdown)
	}()
	slog.Info("agent endpoint listening", "address", address, "routes", []string{RunRoute, ToolsRoute, OpenAPIRoute})
	if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}

// openAPIDocument describes the endpoint for ContextForge registration.
const openAPIDocument = `{
  "openapi": "3.1.0",
  "info": {"title": "Propria engine agent", "version": "1.0.0",
    "description": "The langchaingo agent inside proffer-worker. It starts and watches package runs and lists what waits on Matt. It never sends a review decision, creates a container, changes membership or commits."},
  "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}},
  "security": [{"bearer": []}],
  "paths": {
    "/v1/agent/run": {"post": {
      "operationId": "agent_run",
      "summary": "Runs the agent once on an instruction.",
      "requestBody": {"required": true, "content": {"application/json": {"schema": {
        "type": "object", "additionalProperties": false, "required": ["instruction"],
        "properties": {"instruction": {"type": "string", "maxLength": 60000}}}}}},
      "responses": {
        "200": {"description": "The agent's answer and the tool calls it made.", "content": {"application/json": {"schema": {
          "type": "object", "properties": {
            "output": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "object", "properties": {
              "tool": {"type": "string"}, "input": {"type": "string"}, "output": {"type": "string"}}}}}}}}},
        "400": {"description": "Body is not {\"instruction\": \"…\"}."},
        "401": {"description": "Bearer token missing or wrong."},
        "403": {"description": "Peer is not on the tailnet."},
        "502": {"description": "The model or a tool failed."},
        "504": {"description": "The request ran out of time."}}}},
    "/v1/agent/tools": {"get": {
      "operationId": "agent_tools",
      "summary": "Lists the agent's tools with their descriptions.",
      "responses": {"200": {"description": "The tools.", "content": {"application/json": {"schema": {
        "type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "description": {"type": "string"}}}}}}}}}}
  }
}`
