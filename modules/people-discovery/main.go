package main

import (
	"bufio"
	"context"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type workspace struct {
	mu  sync.Mutex
	in  io.WriteCloser
	out *bufio.Reader
}

func (s *workspace) call(ctx context.Context, op string, args any) (json.RawMessage, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if err := json.NewEncoder(s.in).Encode(map[string]any{"op": op, "args": args}); err != nil {
		return nil, errors.New("working store unavailable")
	}
	line, err := s.out.ReadBytes('\n')
	if err != nil {
		return nil, errors.New("working store unavailable")
	}
	var reply struct {
		Result json.RawMessage `json:"result"`
		Error  string          `json:"error"`
	}
	if err := json.Unmarshal(line, &reply); err != nil {
		return nil, errors.New("invalid working store response")
	}
	if reply.Error != "" {
		return nil, errors.New(reply.Error)
	}
	return reply.Result, nil
}

func sourceArguments(source LoadedSource) map[string]any {
	args := map[string]any{
		"path": source.Path, "sha256": source.SHA256, "size": source.Size,
		"loader": source.Loader, "pages": source.Pages,
	}
	if source.Width != 0 && source.Height != 0 {
		args["metadata"] = map[string]any{"width": source.Width, "height": source.Height}
	}
	if len(source.CSVHeaders) > 0 {
		args["metadata"] = map[string]any{"headers": source.CSVHeaders}
	}
	return args
}

func (s *workspace) ingest(ctx context.Context, source LoadedSource) error {
	raw, err := s.call(ctx, "ingest", sourceArguments(source))
	if err != nil {
		return err
	}
	var reply struct {
		Unchanged bool `json:"unchanged"`
	}
	if err := json.Unmarshal(raw, &reply); err != nil {
		return err
	}
	if reply.Unchanged {
		return ErrBatchUnchanged
	}
	return nil
}

type watchStatus struct {
	mu   sync.Mutex
	last map[string]any
}

func (w *watchStatus) report(result BatchResult, err error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	w.last = map[string]any{"enabled": true, "files": result.Files}
	if err != nil {
		w.last["error"] = "Watched folder scan failed"
	}
}

func run() error {
	tokenBytes, err := os.ReadFile(os.Getenv("PEOPLE_MCP_TOKEN_FILE"))
	token := strings.TrimSpace(string(tokenBytes))
	port := os.Getenv("PORT")
	if err != nil || len(token) < 32 || port == "" || !filepath.IsAbs(os.Getenv("PEOPLE_STORE_DIR")) {
		return errors.New("configure a private upstream token, assigned port and absolute working-store path")
	}
	python := os.Getenv("PEOPLE_PYTHON")
	if python == "" {
		python = ".venv/bin/python"
	}
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, syscall.SIGINT)
	defer stop()
	worker := exec.CommandContext(ctx, python, "store.py")
	worker.Stderr = os.Stderr
	in, err := worker.StdinPipe()
	if err != nil {
		return err
	}
	out, err := worker.StdoutPipe()
	if err != nil {
		return err
	}
	if err := worker.Start(); err != nil {
		return err
	}
	defer func() { stop(); _ = worker.Wait() }()
	s := &workspace{in: in, out: bufio.NewReader(out)}
	if _, err := s.call(ctx, "ready", struct{}{}); err != nil {
		return err
	}
	watchRoot := os.Getenv("PEOPLE_WATCH_DIR")
	watch := &watchStatus{last: map[string]any{"enabled": watchRoot != ""}}
	if watchRoot != "" {
		go watchMount(ctx, watchRoot, 15*time.Second, s.ingest, watch.report)
	}
	server := mcp.NewServer(&mcp.Implementation{Name: "people-discovery", Version: "0.1.0"}, nil)
	register(server, s, watch)
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return server }, &mcp.StreamableHTTPOptions{
		Stateless: true, JSONResponse: true, CrossOriginProtection: http.NewCrossOriginProtection(),
		DisableLocalhostProtection: true,
	})
	mux := http.NewServeMux()
	mux.Handle("/mcp", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if subtle.ConstantTimeCompare([]byte(r.Header.Get("Authorization")), []byte("Bearer "+token)) != 1 {
			w.Header().Set("WWW-Authenticate", "Bearer")
			http.Error(w, "Unauthorized", http.StatusUnauthorized)
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, 16<<20)
		// This bearer belongs to the existing owner-only upstream. Review
		// records use that authenticated identity, regardless of UI input.
		reviewContext := context.WithValue(r.Context(), reviewerKey{}, "people-discovery-owner")
		handler.ServeHTTP(w, r.WithContext(reviewContext))
	}))
	httpServer := &http.Server{Addr: "127.0.0.1:" + port, Handler: mux, ReadHeaderTimeout: 15 * time.Second}
	go func() {
		<-ctx.Done()
		_ = httpServer.Close()
	}()
	err = httpServer.ListenAndServe()
	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}
	return err
}

func main() {
	if err := run(); err != nil {
		log.Fatal(err)
	}
}
