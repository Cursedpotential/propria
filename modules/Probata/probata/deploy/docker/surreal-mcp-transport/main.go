// Surreal MCP transport aggregates many SurrealDB instances behind one
// authenticated client-facing endpoint.
//
// Each request selects its instance with the X-Surreal-Instance header. The
// instance registry is loaded at startup from SURREAL_INSTANCES_FILE or
// SURREAL_INSTANCES_JSON; nothing (hosts, ports, namespaces, databases) is
// hardcoded. One transport instance serves database namespaces and Agent
// Memory contexts at the same time.
package main

import (
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"
)

const (
	vendorAuthorization    = "X-Propria-Surreal-Authorization"
	instanceSelectorHeader = "X-Surreal-Instance"
	opListInstances        = "list_instances"
	opDiscover             = "discover"
)

type instanceCtxKey struct{}

func main() {
	reg, err := LoadRegistry()
	if err != nil {
		log.Fatalf("failed to load instance registry: %v", err)
	}
	mux := buildMux(reg, http.DefaultTransport)

	listen := ":8080"
	if port := os.Getenv("PORT"); port != "" {
		number, err := strconv.Atoi(port)
		if err != nil || number < 1 || number > 65535 {
			log.Fatal("PORT must be a valid TCP port")
		}
		listen = "127.0.0.1:" + port
	}
	server := &http.Server{Addr: listen, Handler: mux, ReadHeaderTimeout: 5 * time.Second, IdleTimeout: 30 * time.Second}
	log.Fatal(server.ListenAndServe())
}

// buildMux assembles the aggregated endpoint: health, discovery and per-instance
// MCP proxying. transport is injected so tests can point the reverse proxy at
// local httptest servers; production uses http.DefaultTransport.
func buildMux(reg *Registry, transport http.RoundTripper) *http.ServeMux {
	// One short-lived bearer cache per database-bound instance, bound to its
	// own namespace/database and RPC endpoint. Agent Memory instances have
	// no database authorizer.
	authors := make(map[string]*databaseAuthorization, len(reg.List()))
	for _, inst := range reg.List() {
		if inst.IsDatabaseKind() {
			authors[inst.ID] = &databaseAuthorization{
				rpcURL:    rpcURLFor(inst),
				namespace: inst.DefaultNS,
				database:  inst.DefaultDB,
			}
		}
	}

	proxy := &httputil.ReverseProxy{
		FlushInterval: -1,
		Transport:     transport,
		ErrorHandler: func(w http.ResponseWriter, _ *http.Request, _ error) {
			http.Error(w, "Surreal MCP upstream unavailable", http.StatusBadGateway)
		},
		Rewrite: func(r *httputil.ProxyRequest) {
			inst := instanceFromRequest(r.In)
			target, err := url.Parse(inst.UpstreamURL)
			if err != nil {
				return
			}
			r.Out.URL = target
			r.Out.Host = target.Host
			r.Out.Header = make(http.Header)
			for _, name := range []string{"Accept", "Content-Type", "MCP-Protocol-Version", "Mcp-Session-Id", "Last-Event-ID"} {
				for _, value := range r.In.Header.Values(name) {
					r.Out.Header.Add(name, value)
				}
			}
			// Per-request namespace/database headers override the instance's
			// registered defaults; otherwise the registered defaults apply.
			if ns := r.In.Header.Get("Surreal-NS"); ns != "" {
				r.Out.Header.Set("Surreal-NS", ns)
			} else if inst.DefaultNS != "" {
				r.Out.Header.Set("Surreal-NS", inst.DefaultNS)
			}
			if db := r.In.Header.Get("Surreal-DB"); db != "" {
				r.Out.Header.Set("Surreal-DB", db)
			} else if inst.DefaultDB != "" {
				r.Out.Header.Set("Surreal-DB", inst.DefaultDB)
			}
			if ns := r.In.Header.Get("Surreal-Auth-NS"); ns != "" {
				r.Out.Header.Set("Surreal-Auth-NS", ns)
			} else if inst.DefaultNS != "" {
				r.Out.Header.Set("Surreal-Auth-NS", inst.DefaultNS)
			}
			if db := r.In.Header.Get("Surreal-Auth-DB"); db != "" {
				r.Out.Header.Set("Surreal-Auth-DB", db)
			} else if inst.DefaultDB != "" {
				r.Out.Header.Set("Surreal-Auth-DB", inst.DefaultDB)
			}
			if inst.IsMemoryKind() {
				r.Out.Header.Set("X-Spectron-Context", inst.MemoryContext)
			}
			// ContextForge provides the vendor credential in its custom
			// upstream auth header. An incoming Logto or ContextForge
			// Authorization header never crosses this boundary.
			r.Out.Header.Set("Authorization", r.In.Header.Get(vendorAuthorization))
		},
	}

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("/mcp", func(w http.ResponseWriter, r *http.Request) {
		switch r.Method {
		case http.MethodGet, http.MethodPost, http.MethodDelete:
		default:
			w.Header().Set("Allow", "GET, POST, DELETE")
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		values := r.Header.Values(vendorAuthorization)
		if len(values) != 1 || !validAuthorization(values[0], false) {
			http.Error(w, "vendor credential required", http.StatusUnauthorized)
			return
		}
		scheme, credential, _ := strings.Cut(values[0], " ")

		ids := r.Header.Values(instanceSelectorHeader)
		switch len(ids) {
		case 0:
			http.Error(w, "surreal instance selector required: header "+instanceSelectorHeader, http.StatusBadRequest)
			return
		case 1:
		default:
			http.Error(w, "exactly one surreal instance selector required: header "+instanceSelectorHeader, http.StatusBadRequest)
			return
		}
		id := ids[0]

		switch id {
		case opListInstances, opDiscover:
			serveDiscovery(w, reg, id == opDiscover)
			return
		}

		inst, ok := reg.Get(id)
		if !ok {
			http.Error(w, "unknown surreal instance: "+id, http.StatusNotFound)
			return
		}

		// Basic database credentials are exchanged for a bearer token bound to
		// this instance's namespace/database before the request crosses the
		// vendor boundary.
		if strings.EqualFold(scheme, "Basic") {
			auth, ok := authors[inst.ID]
			if !ok {
				http.Error(w, "instance does not accept database credentials: "+id, http.StatusUnauthorized)
				return
			}
			exchanged, err := auth.exchange(r.Context(), credential)
			if errors.Is(err, errInvalidDatabaseCredential) {
				http.Error(w, "database credential rejected", http.StatusUnauthorized)
				return
			}
			if err != nil {
				http.Error(w, "database sign-in unavailable", http.StatusBadGateway)
				return
			}
			r.Header.Set(vendorAuthorization, exchanged)
		}

		ctx := context.WithValue(r.Context(), instanceCtxKey{}, inst)
		proxy.ServeHTTP(w, r.WithContext(ctx))
	})

	return mux
}

func instanceFromRequest(r *http.Request) *Instance {
	inst, _ := r.Context().Value(instanceCtxKey{}).(*Instance)
	return inst
}

func rpcURLFor(inst *Instance) string {
	u, _ := url.Parse(inst.UpstreamURL)
	return (&url.URL{Scheme: "wss", Host: u.Host, Path: "/rpc"}).String()
}

// capabilitiesFor describes what an instance kind can serve through the
// aggregated endpoint.
func capabilitiesFor(inst *Instance) []string {
	switch inst.Kind {
	case KindDatabase:
		return []string{"query", "write", "schema", "graph", "signin"}
	case KindCloud:
		return []string{"query", "write"}
	case KindMemory:
		return []string{"recall", "graph"}
	case KindWorkspace:
		return []string{"query", "write", "schema"}
	}
	return nil
}

func nsList(ns string) []string {
	if ns == "" {
		return nil
	}
	return []string{ns}
}

func dbList(db string) []string {
	if db == "" {
		return nil
	}
	return []string{db}
}

type liveInfo struct {
	Namespaces []string `json:"namespaces,omitempty"`
	Databases  []string `json:"databases,omitempty"`
	Error      string   `json:"error,omitempty"`
}

// fetchLiveInfo best-effort probes each registered instance over its RPC
// WebSocket with INFO FOR NS / INFO FOR DB. Unauthenticated probes are
// typically rejected by SurrealDB, so any error is recorded alongside the
// registered namespace/database scopes; discovery never fails because of it.
func fetchLiveInfo(inst *Instance) liveInfo {
	info := liveInfo{
		Namespaces: nsList(inst.DefaultNS),
		Databases:  dbList(inst.DefaultDB),
	}
	if inst.IsMemoryKind() {
		return info
	}
	u, err := url.Parse(inst.UpstreamURL)
	if err != nil {
		info.Error = err.Error()
		return info
	}
	rpc := &url.URL{Scheme: "wss", Host: u.Host, Path: "/rpc"}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	conn, _, err := websocket.Dial(ctx, rpc.String(), &websocket.DialOptions{
		Subprotocols: []string{"json"},
		HTTPClient: &http.Client{
			CheckRedirect: func(*http.Request, []*http.Request) error {
				return http.ErrUseLastResponse
			},
			Transport: &http.Transport{
				TLSClientConfig: &tls.Config{
					InsecureSkipVerify: os.Getenv("SURREAL_MCP_TRANSPORT_TEST_INSECURE") != "",
				},
			},
		},
	})
	if err != nil {
		info.Error = err.Error()
		return info
	}
	defer conn.CloseNow()
	write := func(id int, sql string) error {
		return wsjson.Write(ctx, conn, map[string]any{
			"id":     id,
			"method": "query",
			"params": []any{sql},
		})
	}
	read := func(id int) (json.RawMessage, error) {
		var reply struct {
			ID     int             `json:"id"`
			Result string          `json:"result"`
			Error  json.RawMessage `json:"error"`
		}
		if err := wsjson.Read(ctx, conn, &reply); err != nil {
			return nil, err
		}
		if reply.ID != id {
			return nil, errors.New("unexpected reply id")
		}
		return reply.Error, nil
	}
	for i, sql := range []string{"INFO FOR NS", "INFO FOR DB"} {
		if err := write(i+1, sql); err != nil {
			if info.Error == "" {
				info.Error = err.Error()
			}
			continue
		}
		errMsg, err := read(i + 1)
		if err != nil {
			if info.Error == "" {
				info.Error = err.Error()
			}
			continue
		}
		if len(errMsg) != 0 {
			if info.Error == "" {
				info.Error = string(errMsg)
			}
			continue
		}
	}
	return info
}

func validAuthorization(s string, memory bool) bool {
	scheme, value, ok := strings.Cut(s, " ")
	return ok && strings.TrimSpace(value) != "" &&
		(strings.EqualFold(scheme, "Bearer") || (!memory && strings.EqualFold(scheme, "Basic")))
}

type discoveryView struct {
	ID            string   `json:"id"`
	Kind          string   `json:"kind"`
	UpstreamURL   string   `json:"upstream_url"`
	DefaultNS     string   `json:"default_ns,omitempty"`
	DefaultDB     string   `json:"default_db,omitempty"`
	MemoryContext string   `json:"memory_context,omitempty"`
	Capabilities  []string `json:"capabilities,omitempty"`
	Live          liveInfo `json:"live,omitempty"`
}

func serveDiscovery(w http.ResponseWriter, reg *Registry, live bool) {
	views := make([]discoveryView, 0, len(reg.List()))
	for _, inst := range reg.List() {
		view := discoveryView{
			ID:            inst.ID,
			Kind:          string(inst.Kind),
			UpstreamURL:   inst.UpstreamURL,
			DefaultNS:     inst.DefaultNS,
			DefaultDB:     inst.DefaultDB,
			MemoryContext: inst.MemoryContext,
			Capabilities:  capabilitiesFor(inst),
			Live: liveInfo{
				Namespaces: nsList(inst.DefaultNS),
				Databases:  dbList(inst.DefaultDB),
			},
		}
		if live {
			if probe := fetchLiveInfo(inst); probe.Error != "" {
				view.Live.Error = probe.Error
			}
		}
		views = append(views, view)
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	_ = json.NewEncoder(w).Encode(map[string]any{
		"instances": views,
		"count":     len(views),
	})
}
