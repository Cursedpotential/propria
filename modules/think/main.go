package main

import (
	"context"
	"crypto/subtle"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
	"tailscale.com/tsnet"
)

//go:embed skills/*/SKILL.md skills/think/methods.json skills/think/references
var skillFiles embed.FS

type store struct {
	mu      sync.Mutex
	request *json.Encoder
	reply   *json.Decoder
}

type storeReply struct {
	Result map[string]any `json:"result"`
	Error  string         `json:"error"`
}

func (s *store) call(operation string, input any) (map[string]any, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.request.Encode(map[string]any{"operation": operation, "input": input}); err != nil {
		return nil, fmt.Errorf("write database request: %w", err)
	}
	var reply storeReply
	if err := s.reply.Decode(&reply); err != nil {
		return nil, fmt.Errorf("read database reply: %w", err)
	}
	if reply.Error != "" {
		return nil, errors.New(reply.Error)
	}
	return reply.Result, nil
}

func addTool[T any](server *mcp.Server, s *store, code map[string]codeOperation, name, description string, readOnly bool) {
	registerCodeOperation[T](code, name, description)
	closedWorld := false
	mcp.AddTool(server, &mcp.Tool{
		Name:        name,
		Description: description,
		Annotations: &mcp.ToolAnnotations{ReadOnlyHint: readOnly, DestructiveHint: &closedWorld, OpenWorldHint: &closedWorld},
		Meta:        graphAppToolMeta(),
	}, func(ctx context.Context, _ *mcp.CallToolRequest, input T) (*mcp.CallToolResult, map[string]any, error) {
		if err := ctx.Err(); err != nil {
			return nil, nil, err
		}
		result, err := s.call(name, input)
		return nil, result, err
	})
}

type GraphReference struct {
	Graph string `json:"graph" jsonschema:"Graph ID returned by graph_create or graph_list"`
}

type EntryReference struct {
	GraphReference
	ID string `json:"id" jsonschema:"Document, memory, reasoning step or node ID"`
}

type TextEntry struct {
	GraphReference
	Title    string   `json:"title"`
	Text     string   `json:"text"`
	Source   string   `json:"source,omitempty" jsonschema:"Exact source URI or version reference"`
	Evidence []string `json:"evidence,omitempty" jsonschema:"IDs of supporting nodes in the same graph"`
}

type searchInput struct {
	GraphReference
	Query string `json:"query"`
	Limit int    `json:"limit,omitempty"`
}

type reasoningInput struct {
	Graph    string   `json:"graph,omitempty" jsonschema:"Run graph ID for an existing run; optional source graph ID for a start"`
	Title    string   `json:"title"`
	Text     string   `json:"text"`
	Source   string   `json:"source,omitempty"`
	Evidence []string `json:"evidence,omitempty"`
	Mode     string   `json:"mode,omitempty" jsonschema:"For start only: graph-of-thoughts, tree-of-thoughts, sequential-thinking, or react"`
	Kind    string   `json:"kind" jsonschema:"start, branch, action, observation, critique, revision, merge or conclusion"`
	Parents []string `json:"parents,omitempty" jsonschema:"Prior reasoning steps in the same graph"`
	Method  string   `json:"method,omitempty" jsonschema:"Exact selected method returned by think_methods"`
	Depth   string   `json:"depth,omitempty" jsonschema:"micro, focused, or full"`
}

var bundledSkills = map[string]string{
	"think":        "skills/think/SKILL.md",
	"reasoning":    "skills/reasoning/SKILL.md",
	"graph-memory": "skills/graph-memory/SKILL.md",
	"evidence":     "skills/evidence/SKILL.md",
	"corpus":       "skills/corpus/SKILL.md",
}

func methodCatalog() ([]map[string]string, error) {
	payload, err := skillFiles.ReadFile("skills/think/methods.json")
	if err != nil {
		return nil, err
	}
	var methods []map[string]string
	err = json.Unmarshal(payload, &methods)
	return methods, err
}

func newMCP(s *store, graphUI []byte) *mcp.Server {
	server := mcp.NewServer(&mcp.Implementation{Name: "think", Version: "3.0.1"}, &mcp.ServerOptions{
		Instructions: "Use graph_open to view, search, or edit graphs in supported clients. Manual graphs and memory are hosted. Start a separate reasoning run with think_step; record explicit hypotheses, actions, observations and decision summaries. Use think_code_search to discover programmable graph operations.",
	})
	if len(graphUI) > 0 {
		addGraphApp(server, graphUI)
	}
	code := make(map[string]codeOperation)
	addTool[struct {
		Title string `json:"title"`
	}](server, s, code, "graph_create", "Create a new named graph and return its ID.", false)
	addTool[struct {
		Limit   int    `json:"limit,omitempty"`
		Storage string `json:"storage,omitempty" jsonschema:"Filter by hosted, run, or legacy storage"`
	}](server, s, code, "graph_list", "List persistent graphs.", true)
	addTool[struct {
		GraphReference
		Offset     int `json:"offset,omitempty" jsonschema:"Entry page offset from next_offset"`
		EdgeOffset int `json:"edge_offset,omitempty" jsonschema:"Edge page offset from next_edge_offset for the current entry page"`
	}](server, s, code, "graph_read", "Read a graph and its node and relationship pages.", true)
	addTool[TextEntry](server, s, code, "graph_write_node", "Write a node with optional linked supporting entries.", false)
	addTool[struct {
		EntryReference
		Title  string `json:"title"`
		Text   string `json:"text"`
		Source string `json:"source,omitempty"`
	}](server, s, code, "graph_revise_node", "Save a new revision of a graph entry, retaining the original and linking both versions.", false)
	addTool[GraphReference](server, s, code, "graph_export", "Copy a selected embedded run or legacy graph to the hosted Think namespace, preserving source links.", false)
	addTool[struct {
		GraphReference
		From     string `json:"from"`
		To       string `json:"to"`
		Relation string `json:"relation" jsonschema:"supports, contradicts, relates_to or revises"`
	}](server, s, code, "graph_link", "Relate two entries in the same graph.", false)
	addTool[searchInput](server, s, code, "graph_search", "Search entries in a named graph.", true)
	addTool[struct {
		EntryReference
		EdgeOffset int `json:"edge_offset,omitempty" jsonschema:"Pass the previous next_edge_offset to read more relationships"`
	}](server, s, code, "graph_read_node", "Read one entry and its neighboring relationships.", true)
	addTool[reasoningInput](server, s, code, "think_step", "Start or extend a Graph of Thoughts, Tree of Thoughts, Sequential Thinking, or ReAct run. Record branches, actions, observations, critiques, revisions, merges, and conclusions.", false)
	addTool[TextEntry](server, s, code, "memory_write", "Save a reusable finding and its evidence links in graph memory.", false)
	addTool[searchInput](server, s, code, "memory_recall", "Recall saved memories by text in one graph.", true)
	addTool[TextEntry](server, s, code, "document_write", "Save supplied UTF-8 document text under an exact source locator and return a content digest.", false)
	addTool[struct {
		EntryReference
		Start int `json:"start,omitempty" jsonschema:"First one-based line to read"`
		Limit int `json:"limit,omitempty" jsonschema:"Maximum lines to return"`
	}](server, s, code, "document_read", "Read a line-addressed passage from a stored document version.", true)
	addTool[searchInput](server, s, code, "document_search", "Find stored documents by text, title or source locator.", true)
	addTool[struct {
		GraphReference
		Items []struct {
			Kind     string `json:"kind" jsonschema:"message or event"`
			Title    string `json:"title"`
			Text     string `json:"text"`
			Source   string `json:"source" jsonschema:"Exact source message or event locator"`
			Version  string `json:"version" jsonschema:"Native version or source export identity"`
			Occurred string `json:"occurred,omitempty" jsonschema:"Source ISO 8601 date or timestamp"`
		} `json:"items"`
	}](server, s, code, "corpus_ingest", "Ingest a bounded batch of source-linked messages or events into a graph. Repeating a source version preserves identity.", false)
	addTool[struct {
		GraphReference
		Query  string `json:"query"`
		Kind   string `json:"kind,omitempty" jsonschema:"Optionally restrict to message, event or document"`
		Limit  int    `json:"limit,omitempty"`
		Offset int    `json:"offset,omitempty" jsonschema:"Pass the previous next_offset for the next ranked results page"`
	}](server, s, code, "corpus_search", "Search and rank source-linked messages, events and documents in one graph.", true)
	addTool[GraphReference](server, s, code, "corpus_coverage", "Count stored source records by kind in this graph so reasoning runs can report inspected coverage.", true)
	addTool[struct {
		GraphReference
		Run      string   `json:"run" jsonschema:"Original start step ID"`
		Summary  string   `json:"summary" jsonschema:"Compact objective, observations, unresolved questions and next queries"`
		Frontier []string `json:"frontier,omitempty" jsonschema:"Current reasoning step IDs"`
		Evidence []string `json:"evidence,omitempty" jsonschema:"Exact source or observation entry IDs"`
	}](server, s, code, "think_checkpoint", "Cache a compact run checkpoint with source and frontier IDs before context compaction.", false)
	addTool[struct {
		GraphReference
		Run string `json:"run" jsonschema:"Original start step ID"`
	}](server, s, code, "think_resume", "Restore the latest checkpoint and active reasoning branches for a run.", true)
	addCodeMode(server, s, code)

	mcp.AddTool(server, &mcp.Tool{Name: "think_methods", Description: "List selectable thinking methods, their descriptions and depth options.", Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true}, Meta: graphAppToolMeta()},
		func(_ context.Context, _ *mcp.CallToolRequest, input struct {
			Query string `json:"query,omitempty"`
		}) (*mcp.CallToolResult, map[string]any, error) {
			methods, err := methodCatalog()
			if err != nil {
				return nil, nil, err
			}
			matches := make([]map[string]string, 0)
			for _, method := range methods {
				if strings.Contains(strings.ToLower(method["id"]+" "+method["family"]+" "+method["description"]), strings.ToLower(input.Query)) {
					matches = append(matches, map[string]string{"id": method["id"], "family": method["family"], "description": method["description"]})
				}
			}
			return nil, map[string]any{"methods": matches, "depths": []string{"micro", "focused", "full"}}, nil
		})
	mcp.AddTool(server, &mcp.Tool{Name: "think_skill", Description: "Load a packaged skill or the full instructions for an exact thinking method or workflow from think_methods.", Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true}},
		func(_ context.Context, _ *mcp.CallToolRequest, input struct {
			Name string `json:"name"`
		}) (*mcp.CallToolResult, map[string]any, error) {
			file, ok := bundledSkills[input.Name]
			if !ok {
				methods, err := methodCatalog()
				if err != nil {
					return nil, nil, err
				}
				for _, method := range methods {
					if method["id"] == input.Name {
						file = method["path"]
						break
					}
				}
				if file == "" {
					return nil, nil, errors.New("unknown skill or method; use think_methods to find an exact ID")
				}
			}
			body, err := skillFiles.ReadFile(file)
			return nil, map[string]any{"name": input.Name, "instructions": string(body)}, err
		})
	return server
}

func configuration(name string) (string, error) {
	value := strings.TrimSpace(os.Getenv(name))
	if value == "" {
		return "", fmt.Errorf("%s is required", name)
	}
	return value, nil
}

func secret(name string) (string, error) {
	file, err := configuration(name)
	if err != nil {
		return "", err
	}
	body, err := os.ReadFile(file)
	if err != nil {
		return "", err
	}
	value := strings.TrimSpace(string(body))
	if value == "" {
		return "", fmt.Errorf("%s refers to an empty file", name)
	}
	return value, nil
}

func run(ctx context.Context) error {
	service, err := configuration("TSNET_SERVICE")
	if err != nil {
		return err
	}
	hostname, err := configuration("TSNET_HOSTNAME")
	if err != nil {
		return err
	}
	state, err := configuration("TSNET_STATE_DIR")
	if err != nil {
		return err
	}
	tag, err := configuration("TSNET_TAG")
	if err != nil {
		return err
	}
	authKey, err := secret("TSNET_AUTHKEY_FILE")
	if err != nil {
		return err
	}
	upstreamToken, err := secret("THINK_UPSTREAM_TOKEN_FILE")
	if err != nil {
		return err
	}
	database, err := configuration("THINK_DATABASE_PATH")
	if err != nil {
		return err
	}
	var graphUI []byte
	if path := os.Getenv("THINK_UI_PATH"); path != "" {
		graphUI, err = os.ReadFile(path)
		if err != nil {
			return fmt.Errorf("read Think graph UI: %w", err)
		}
	}

	child := exec.CommandContext(ctx, "python", "-u", "store.py", database)
	child.Env = []string{"PATH=" + os.Getenv("PATH"), "PYTHONUNBUFFERED=1"}
	for _, name := range []string{
		"THINK_HOSTED_URL", "THINK_HOSTED_NS", "THINK_HOSTED_DB", "THINK_HOSTED_USER",
		"THINK_HOSTED_PASSWORD_FILE", "THINK_HOSTED_TOKEN_FILE",
	} {
		if value, ok := os.LookupEnv(name); ok {
			child.Env = append(child.Env, name+"="+value)
		}
	}
	child.Stderr = os.Stderr
	stdin, err := child.StdinPipe()
	if err != nil {
		return err
	}
	stdout, err := child.StdoutPipe()
	if err != nil {
		return err
	}
	if err := child.Start(); err != nil {
		return err
	}
	defer func() { stdin.Close(); child.Wait() }()
	databaseStore := &store{request: json.NewEncoder(stdin), reply: json.NewDecoder(stdout)}
	if _, err := databaseStore.call("ready", struct{}{}); err != nil {
		return err
	}

	node := &tsnet.Server{Hostname: hostname, Dir: state, AuthKey: authKey, AdvertiseTags: []string{tag}}
	defer node.Close()
	listener, err := node.ListenService(service, tsnet.ServiceModeHTTP{HTTPS: true, Port: 443})
	if err != nil {
		return err
	}
	defer listener.Close()
	log.Printf("Think MCP listening on Tailscale Service %s", service)
	mcpServer := newMCP(databaseStore, graphUI)
	// tsnet reports the service listener as loopback. Enforce the actual
	// advertised hostname here instead of the SDK's localhost-only check.
	serviceHost := strings.TrimSuffix(listener.FQDN, ".")
	handler := mcp.NewStreamableHTTPHandler(func(_ *http.Request) *mcp.Server { return mcpServer }, &mcp.StreamableHTTPOptions{
		Stateless:                  true,
		JSONResponse:               true,
		DisableLocalhostProtection: true,
		CrossOriginProtection:      http.NewCrossOriginProtection(),
	})
	mux := http.NewServeMux()
	mux.Handle("/mcp", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !strings.EqualFold(r.Host, serviceHost) && !strings.EqualFold(r.Host, serviceHost+":443") {
			http.Error(w, "Forbidden: invalid Think service host", http.StatusForbidden)
			return
		}
		presented := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
		if subtle.ConstantTimeCompare([]byte(presented), []byte(upstreamToken)) != 1 || !strings.HasPrefix(r.Header.Get("Authorization"), "Bearer ") {
			http.Error(w, "Unauthorized", http.StatusUnauthorized)
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, 8<<20)
		handler.ServeHTTP(w, r)
	}))
	server := &http.Server{Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	go func() {
		<-ctx.Done()
		shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		server.Shutdown(shutdown)
	}()
	if err := server.Serve(listener); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := run(ctx); err != nil {
		log.Fatal(err)
	}
}
