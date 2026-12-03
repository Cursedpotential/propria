// Command mcp-runtime hosts our custom MCP servers in one container, on one
// tailnet name, without an image rebuild per server (Stele TASK-301).
//
// It reads servers.json from a persistent volume, runs each server as a child
// process, and serves each at /<name>/mcp on its tsnet listener:
//
//   - "stdio" servers are bridged to streamable HTTP with the go-sdk: the
//     runtime connects as a client over mcp.CommandTransport and mirrors the
//     server's tools onto an mcp.Server.
//   - "http" servers listen on their own loopback port and are reverse-proxied.
//
// Beside the servers it runs the toolbox: plain programs discovered from
// folders under the tools root (tools.go) and served as an OpenAPI face built
// with Huma (router.go) on every path the MCP servers do not use.
//
// No inbound auth inside the tailnet; OAuth, when needed, is Logto at the
// ContextForge edge. Adding a server = one entry in servers.json + restart.
// Adding a tool = one folder under the tools root + a rescan call.
//
// Byline: Claude Code · Opus 5.5 · 2026-12-02.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"log/slog"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/Cursedpotential/probata/engine/tsnetlisten"
)

const (
	// ConfigEnv names the servers.json path on the persistent volume.
	ConfigEnv = "MCP_RUNTIME_CONFIG"
	// PortEnv is the tailnet node port the runtime listens on.
	PortEnv = "MCP_RUNTIME_PORT"

	service      = tsnetlisten.ServiceName("mcp-runtime")
	restartDelay = 5 * time.Second
)

// Server is one entry in servers.json.
type Server struct {
	Name      string   `json:"name"`
	Transport string   `json:"transport"` // "stdio" or "http"
	Command   string   `json:"command"`
	Args      []string `json:"args"`
	Dir       string   `json:"dir,omitempty"`
	// Env lists the NAMES of variables passed through; values stay in Coolify.
	Env []string `json:"env,omitempty"`
	// Port and Path locate an http server on loopback (Path defaults to /mcp).
	Port int    `json:"port,omitempty"`
	Path string `json:"path,omitempty"`
}

func main() {
	if err := run(); err != nil {
		slog.Error("mcp runtime failed", "error", err.Error())
		os.Exit(1)
	}
}

func run() error {
	raw, err := os.ReadFile(os.Getenv(ConfigEnv))
	if err != nil {
		return fmt.Errorf("read %s: %w", ConfigEnv, err)
	}
	var cfg struct {
		Servers []Server `json:"servers"`
	}
	if err := json.Unmarshal(raw, &cfg); err != nil {
		return fmt.Errorf("parse servers config: %w", err)
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(http.StatusNoContent) })
	for _, s := range cfg.Servers {
		var h http.Handler
		switch s.Transport {
		case "stdio":
			h = stdioHandler(ctx, s)
		case "http":
			h, err = httpHandler(ctx, s)
		default:
			err = fmt.Errorf("unknown transport %q", s.Transport)
		}
		if err != nil {
			return fmt.Errorf("server %q: %w", s.Name, err)
		}
		mux.Handle("/"+s.Name+"/mcp", h)
		slog.Info("server configured", "name", s.Name, "transport", s.Transport)
	}

	tsCfg := tsnetlisten.FromEnv(service)
	tsCfg.TailscaleService = "-" // one plain tagged node; each server is a path on it
	tsCfg.Port, _ = strconv.Atoi(os.Getenv(PortEnv))
	tsCfg.Logf = log.Printf // tsnet registration problems show in the Coolify logs
	listener, node, err := tsnetlisten.ListenWith(ctx, tsCfg)
	if err != nil {
		return err
	}
	defer func() { _ = node.Close() }()

	runs, err := NewRunStore(RunsDir(os.Getenv(ConfigEnv)))
	if err != nil {
		return err
	}
	toolbox, err := NewRouter(ToolsRoot(), runs)
	if err != nil {
		return err
	}
	localClient, err := node.LocalClient()
	if err != nil {
		return fmt.Errorf("tailscale local client: %w", err)
	}
	// Required is false: the caller's login is recorded when tsnet knows it,
	// and a caller it cannot name is served as before (the MCP paths never
	// asked for identity).
	mux.Handle("/", &tsnetlisten.Identity{WhoIs: tsnetlisten.NewWhoIser(localClient), Next: toolbox})

	httpServer := &http.Server{Handler: mux, ReadHeaderTimeout: 15 * time.Second}
	go func() {
		<-ctx.Done()
		shutdown, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		defer cancel()
		_ = httpServer.Shutdown(shutdown)
	}()
	slog.Info("mcp runtime listening", "address", tsnetlisten.Describe(listener), "servers", len(cfg.Servers))
	if err := httpServer.Serve(listener); err != nil && !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}

// command builds the child process with only the variables the entry names.
func command(ctx context.Context, s Server) *exec.Cmd {
	cmd := exec.CommandContext(ctx, s.Command, s.Args...)
	cmd.Dir = s.Dir
	cmd.Stderr = os.Stderr
	cmd.Env = []string{"PATH=" + os.Getenv("PATH"), "HOME=" + os.Getenv("HOME")}
	for _, name := range s.Env {
		cmd.Env = append(cmd.Env, name+"="+os.Getenv(name))
	}
	return cmd
}

// stdioHandler keeps a client session to the stdio server (restarting it when
// it exits) and serves its tools over streamable HTTP.
func stdioHandler(ctx context.Context, s Server) http.Handler {
	mirror := mcp.NewServer(&mcp.Implementation{Name: s.Name}, nil)
	client := mcp.NewClient(&mcp.Implementation{Name: "mcp-runtime"}, nil)
	go func() {
		for ctx.Err() == nil {
			if err := bridge(ctx, client, mirror, s); err != nil {
				slog.Warn("stdio server stopped", "name", s.Name, "error", err.Error())
			}
			select {
			case <-ctx.Done():
			case <-time.After(restartDelay):
			}
		}
	}()
	return mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return mirror }, nil)
}

func bridge(ctx context.Context, client *mcp.Client, mirror *mcp.Server, s Server) error {
	session, err := client.Connect(ctx, &mcp.CommandTransport{Command: command(ctx, s)}, nil)
	if err != nil {
		return err
	}
	defer func() { _ = session.Close() }()
	var names []string
	for tool, err := range session.Tools(ctx, nil) {
		if err != nil {
			return err
		}
		mirror.AddTool(tool, func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
			return session.CallTool(ctx, &mcp.CallToolParams{Name: req.Params.Name, Arguments: req.Params.Arguments})
		})
		names = append(names, tool.Name)
	}
	slog.Info("stdio server ready", "name", s.Name, "tools", len(names))
	err = session.Wait()
	mirror.RemoveTools(names...)
	return err
}

// httpHandler supervises an http server and proxies /<name>/mcp to it.
func httpHandler(ctx context.Context, s Server) (http.Handler, error) {
	if s.Port <= 0 {
		return nil, errors.New("http server needs a port")
	}
	path := s.Path
	if path == "" {
		path = "/mcp"
	}
	target := &url.URL{Scheme: "http", Host: "127.0.0.1:" + strconv.Itoa(s.Port), Path: path}
	go func() {
		for ctx.Err() == nil {
			cmd := command(ctx, s)
			cmd.Stdout = os.Stderr
			cmd.Env = append(cmd.Env, "PORT="+strconv.Itoa(s.Port))
			err := cmd.Run()
			slog.Warn("http server stopped", "name", s.Name, "error", fmt.Sprint(err))
			select {
			case <-ctx.Done():
			case <-time.After(restartDelay):
			}
		}
	}()
	return &httputil.ReverseProxy{
		FlushInterval: -1,
		Rewrite: func(r *httputil.ProxyRequest) {
			r.Out.URL.Scheme, r.Out.URL.Host, r.Out.URL.Path, r.Out.URL.RawPath = target.Scheme, target.Host, target.Path, ""
			r.Out.Host = target.Host
		},
		ErrorHandler: func(w http.ResponseWriter, _ *http.Request, err error) {
			http.Error(w, strings.TrimSpace("upstream unavailable: "+err.Error()), http.StatusBadGateway)
		},
	}, nil
}
