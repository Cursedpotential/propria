package main

import (
	"context"
	"crypto/subtle"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"strconv"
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

func registerStoreOperation[T any](s *store, operations map[string]codeOperation, name, description string, readOnly bool) {
	registerCodeOperation[T](operations, name, description, readOnly, func(arguments map[string]any) (map[string]any, error) {
		return s.call(name, arguments)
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
	Graph                   string   `json:"graph,omitempty" jsonschema:"Run graph ID for an existing run; optional source graph ID for a start"`
	Title                   string   `json:"title"`
	Text                    string   `json:"text"`
	Source                  string   `json:"source,omitempty"`
	Evidence                []string `json:"evidence,omitempty"`
	Mode                    string   `json:"mode,omitempty" jsonschema:"For start only: graph-of-thoughts, tree-of-thoughts, sequential-thinking, or react"`
	Kind                    string   `json:"kind" jsonschema:"start, thought, branch, action, observation, critique, revision, merge or conclusion"`
	Parents                 []string `json:"parents,omitempty" jsonschema:"Prior reasoning steps in the same graph"`
	Method                  string   `json:"method,omitempty" jsonschema:"Exact selected method returned by think_methods"`
	Depth                   string   `json:"depth,omitempty" jsonschema:"adaptive, micro, focused, or full"`
	EstimatedSteps          int      `json:"estimated_steps,omitempty"`
	Branch                  string   `json:"branch,omitempty"`
	Structure               string   `json:"structure,omitempty" jsonschema:"Run topology: chain, sequential, tree, forest, dag, network, or cognitive_orchestration"`
	ThinkingModes           []string `json:"thinking_modes,omitempty"`
	Techniques              []string `json:"techniques,omitempty"`
	ReactEnabled            *bool    `json:"react_enabled,omitempty"`
	SequentialOrchestration *bool    `json:"sequential_orchestration,omitempty"`
	ManualLock              *bool    `json:"manual_lock,omitempty"`
	Objective               string   `json:"objective,omitempty"`
	Deliverable             string   `json:"deliverable,omitempty"`
	Constraints             []string `json:"constraints,omitempty"`
	SuccessCriteria         []string `json:"success_criteria,omitempty"`
	Subtasks                []struct {
		ID           string   `json:"id,omitempty"`
		Title        string   `json:"title"`
		Status       string   `json:"status,omitempty"`
		Dependencies []string `json:"dependencies,omitempty"`
		Revision     int      `json:"revision,omitempty"`
		Verification string   `json:"verification,omitempty"`
	} `json:"subtasks,omitempty"`
	Todos []struct {
		ID     string `json:"id" jsonschema:"Stable item ID within the run"`
		Title  string `json:"title,omitempty" jsonschema:"Required for new items"`
		Status string `json:"status" jsonschema:"open, done, or cancelled"`
	} `json:"todos,omitempty"`
	Attempt *struct {
		Outcome string `json:"outcome" jsonschema:"succeeded, failed, or blocked"`
		RetryOf string `json:"retry_of,omitempty" jsonschema:"Step ID of the failed or blocked attempt being retried"`
	} `json:"attempt,omitempty"`
	Assessment *struct {
		Score       *float64 `json:"score,omitempty"`
		Disposition string   `json:"disposition,omitempty"`
	} `json:"assessment,omitempty"`
	Action *struct {
		Operation string `json:"operation"`
		Query     string `json:"query,omitempty"`
		Kind      string `json:"kind,omitempty"`
		Limit     int    `json:"limit,omitempty"`
		Offset    int    `json:"offset,omitempty"`
		ID        string `json:"id,omitempty"`
		Start     int    `json:"start,omitempty"`
	} `json:"action,omitempty"`
}

var bundledSkills = map[string]string{
	"thinking-model-router": "skills/thinking-model-router/SKILL.md",
	"think":                 "skills/think/SKILL.md",
	"reasoning":             "skills/reasoning/SKILL.md",
	"graph-memory":          "skills/graph-memory/SKILL.md",
	"evidence":              "skills/evidence/SKILL.md",
	"corpus":                "skills/corpus/SKILL.md",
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
	server := mcp.NewServer(&mcp.Implementation{Name: "think", Version: "3.1.0"}, &mcp.ServerOptions{
		Instructions: "When asked to use Unified Thinking, honor explicitly named methods. Otherwise load thinking-model-router, choose the structure for the task, and load reasoning and the selected method via think_skill. Use graph-thinking to compare alternatives and sequential thinking for ordered dependencies. Start the run before evaluating, call graph_open with its ID, and record verifiable checks as work happens. Resume an existing run before continuing it. Use think_code_search and think_code_execute for operations.",
	})
	if len(graphUI) > 0 {
		addGraphApp(server, graphUI)
	}
	code := make(map[string]codeOperation)
	registerStoreOperation[struct {
		Title string `json:"title"`
	}](s, code, "graph_create", "Create a new named graph and return its ID.", false)
	registerStoreOperation[struct {
		Limit   int    `json:"limit,omitempty"`
		Storage string `json:"storage,omitempty" jsonschema:"Filter by hosted, run, or legacy storage"`
	}](s, code, "graph_list", "List persistent graphs.", true)
	registerStoreOperation[struct {
		GraphReference
		Offset     int `json:"offset,omitempty" jsonschema:"Entry page offset from next_offset"`
		EdgeOffset int `json:"edge_offset,omitempty" jsonschema:"Edge page offset from next_edge_offset for the current entry page"`
	}](s, code, "graph_read", "Read a graph and its node and relationship pages.", true)
	registerStoreOperation[TextEntry](s, code, "graph_write_node", "Write a node with optional linked supporting entries.", false)
	registerStoreOperation[struct {
		EntryReference
		Title  string `json:"title"`
		Text   string `json:"text"`
		Source string `json:"source,omitempty"`
	}](s, code, "graph_revise_node", "Save a new revision of a graph entry, retaining the original and linking both versions.", false)
	registerStoreOperation[GraphReference](s, code, "graph_export", "Copy a selected embedded run or legacy graph to the hosted Think namespace, preserving source links.", false)
	registerStoreOperation[struct {
		GraphReference
		From     string `json:"from"`
		To       string `json:"to"`
		Relation string `json:"relation" jsonschema:"supports, contradicts, relates_to or revises"`
	}](s, code, "graph_link", "Relate two entries in the same graph.", false)
	registerStoreOperation[searchInput](s, code, "graph_search", "Search entries in a named graph.", true)
	registerStoreOperation[struct {
		EntryReference
		EdgeOffset int `json:"edge_offset,omitempty" jsonschema:"Pass the previous next_edge_offset to read more relationships"`
	}](s, code, "graph_read_node", "Read one entry and its neighboring relationships.", true)
	registerStoreOperation[reasoningInput](s, code, "think_step", "For decisions start graph-thinking in graph-of-thoughts mode, call graph_open directly, follow process.decision.next and process.allowed. Test each option before merging. Also supports Tree of Thoughts, Sequential Thinking and ReAct.", false)
	registerStoreOperation[TextEntry](s, code, "memory_write", "Save a reusable finding and its evidence links in graph memory.", false)
	registerStoreOperation[searchInput](s, code, "memory_recall", "Recall saved memories by text in one graph.", true)
	registerStoreOperation[TextEntry](s, code, "document_write", "Save supplied UTF-8 document text under an exact source locator and return a content digest.", false)
	registerStoreOperation[struct {
		EntryReference
		Start int `json:"start,omitempty" jsonschema:"First one-based line to read"`
		Limit int `json:"limit,omitempty" jsonschema:"Maximum lines to return"`
	}](s, code, "document_read", "Read a line-addressed passage from a stored document version.", true)
	registerStoreOperation[searchInput](s, code, "document_search", "Find stored documents by text, title or source locator.", true)
	registerStoreOperation[struct {
		GraphReference
		Items []struct {
			Kind     string `json:"kind" jsonschema:"message or event"`
			Title    string `json:"title"`
			Text     string `json:"text"`
			Source   string `json:"source" jsonschema:"Exact source message or event locator"`
			Version  string `json:"version" jsonschema:"Native version or source export identity"`
			Occurred string `json:"occurred,omitempty" jsonschema:"Source ISO 8601 date or timestamp"`
		} `json:"items"`
	}](s, code, "corpus_ingest", "Ingest a bounded batch of source-linked messages or events into a graph. Repeating a source version preserves identity.", false)
	registerStoreOperation[struct {
		GraphReference
		Query  string `json:"query"`
		Kind   string `json:"kind,omitempty" jsonschema:"Optionally restrict to message, event or document"`
		Limit  int    `json:"limit,omitempty"`
		Offset int    `json:"offset,omitempty" jsonschema:"Pass the previous next_offset for the next ranked results page"`
	}](s, code, "corpus_search", "Search and rank source-linked messages, events and documents in one graph.", true)
	registerStoreOperation[GraphReference](s, code, "corpus_coverage", "Count stored source records by kind in this graph so reasoning runs can report inspected coverage.", true)
	registerStoreOperation[struct {
		GraphReference
		Run      string   `json:"run" jsonschema:"Original start step ID"`
		Summary  string   `json:"summary" jsonschema:"Compact objective, observations, unresolved questions and next queries"`
		Frontier []string `json:"frontier,omitempty" jsonschema:"Current reasoning step IDs"`
		Evidence []string `json:"evidence,omitempty" jsonschema:"Exact source or observation entry IDs"`
	}](s, code, "think_checkpoint", "Cache a compact run checkpoint with source and frontier IDs before context compaction.", false)
	registerStoreOperation[struct {
		GraphReference
		Run     string `json:"run,omitempty" jsonschema:"Original start step ID, defaults to the reasoning graph ID for embedded runs"`
		Compact bool   `json:"compact,omitempty" jsonschema:"Return only the run status, next steps, and checkpoint or conclusion summary"`
	}](s, code, "think_resume", "Resume or reopen a run with its current work, latest checkpoint and any saved conclusion.", true)
	addSkillOperations(code)
	addAuxOperation(code)
	registerOrchestrationOperations(s, code)
	addOperationTools(server, code)
	addCodeMode(server, code)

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
	hostname, _ := configuration("TSNET_HOSTNAME")
	state, _ := configuration("TSNET_STATE_DIR")
	tag, _ := configuration("TSNET_TAG")
	tsnetConfigured := err == nil
	if err != nil {
		// Staged deployment without Tailscale: continue with a regular
		// HTTP listener on the configured port.
		log.Printf("Think running in staged mode (no Tailscale config): %v", err)
	}
	var authKey string
	if tsnetConfigured {
		authKey, err = secret("TSNET_AUTHKEY_FILE")
		if err != nil {
			return err
		}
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

	var serviceListener net.Listener
	var serviceHost string
	if tsnetConfigured {
		node := &tsnet.Server{Hostname: hostname, Dir: state, AuthKey: authKey, AdvertiseTags: []string{tag}}
		defer node.Close()
		listener, err := node.ListenService(service, tsnet.ServiceModeHTTP{HTTPS: true, Port: 443})
		if err != nil {
			return fmt.Errorf("tsnet listen: %w", err)
		}
		defer listener.Close()
		serviceListener = listener
		serviceHost = strings.TrimSuffix(listener.FQDN, ".")
	}

	mcpServer := newMCP(databaseStore, graphUI)
	handler := mcp.NewStreamableHTTPHandler(func(_ *http.Request) *mcp.Server { return mcpServer }, &mcp.StreamableHTTPOptions{
		Stateless:                  true,
		JSONResponse:               true,
		DisableLocalhostProtection: true,
		CrossOriginProtection:      http.NewCrossOriginProtection(),
	})

	mux := http.NewServeMux()
	// Unauthenticated health endpoint.
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	})
	// Serve the bundled graph UI at the root.
	if len(graphUI) > 0 {
		mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "text/html; charset=utf-8")
			w.Write(graphUI)
		})
	}
	// Authenticated MCP endpoint.
	mcpHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if serviceListener != nil {
			if !strings.EqualFold(r.Host, serviceHost) && !strings.EqualFold(r.Host, serviceHost+":443") {
				http.Error(w, "Forbidden: invalid Think service host", http.StatusForbidden)
				return
			}
		}
		presented := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
		if subtle.ConstantTimeCompare([]byte(presented), []byte(upstreamToken)) != 1 || !strings.HasPrefix(r.Header.Get("Authorization"), "Bearer ") {
			http.Error(w, "Unauthorized", http.StatusUnauthorized)
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, 8<<20)
		handler.ServeHTTP(w, r)
	})
	mux.Handle("GET /mcp", mcpHandler)
	mux.Handle("POST /mcp", mcpHandler)
	mux.Handle("DELETE /mcp", mcpHandler)

	serve := func(l net.Listener) error {
		server := &http.Server{Handler: mux, ReadHeaderTimeout: 10 * time.Second}
		go func() {
			<-ctx.Done()
			shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
			defer cancel()
			server.Shutdown(shutdown)
		}()
		return server.Serve(l)
	}

	var wg sync.WaitGroup
	errCh := make(chan error, 1)

	// Shared runtimes already have a TCP listener. Preserve the private
	// Tailscale-only service unless an additional port is explicit.
	port := os.Getenv("PORT")
	if port == "" && !tsnetConfigured {
		port = "8080"
	}
	if port != "" {
		number, err := strconv.Atoi(port)
		if err != nil || number < 1 || number > 65535 {
			return fmt.Errorf("PORT must be a valid TCP port")
		}
		listenAddr := ":" + port
		regularListener, err := net.Listen("tcp", listenAddr)
		if err != nil {
			return fmt.Errorf("listen on %s: %w", listenAddr, err)
		}
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := serve(regularListener); !errors.Is(err, http.ErrServerClosed) {
				log.Printf("Think HTTP listener on %s stopped: %v", listenAddr, err)
				select {
				case errCh <- err:
				default:
				}
			}
		}()
		log.Printf("Think listening on %s", listenAddr)
	}

	if serviceListener != nil {
		log.Printf("Think MCP listening on Tailscale Service %s", service)
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := serve(serviceListener); !errors.Is(err, http.ErrServerClosed) {
				log.Printf("Think Tailscale listener stopped: %v", err)
				select {
				case errCh <- err:
				default:
				}
			}
		}()
	}

	<-ctx.Done()
	wg.Wait()
	select {
	case err := <-errCh:
		return err
	default:
		return nil
	}
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := run(ctx); err != nil {
		log.Fatal(err)
	}
}
