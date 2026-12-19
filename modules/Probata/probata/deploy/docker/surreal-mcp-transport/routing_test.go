package main

import (
	"context"
	"crypto/tls"
	"encoding/base64"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"
)

func TestMain(m *testing.M) {
	os.Setenv("SURREAL_MCP_TRANSPORT_TEST_INSECURE", "1")
	defer os.Unsetenv("SURREAL_MCP_TRANSPORT_TEST_INSECURE")
	os.Exit(m.Run())
}

// insecureTransport lets the reverse proxy talk to httptest TLSServer
// upstreams whose self-signed certificates cannot chain to system roots.
func insecureTransport() *http.Transport {
	return &http.Transport{TLSClientConfig: &tls.Config{InsecureSkipVerify: true}}
}

type capturedCall struct {
	Method string
	Path   string
	Host   string
	Header http.Header
	Body   string
}

type upstreamRecorder struct {
	mu    sync.Mutex
	calls []capturedCall
}

func (r *upstreamRecorder) record() http.HandlerFunc {
	return func(w http.ResponseWriter, req *http.Request) {
		body, _ := io.ReadAll(req.Body)
		r.mu.Lock()
		r.calls = append(r.calls, capturedCall{
			Method: req.Method,
			Path:   req.URL.Path,
			Host:   req.Host,
			Header: req.Header.Clone(),
			Body:   string(body),
		})
		r.mu.Unlock()
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"result":"ok"}`))
	}
}

func (r *upstreamRecorder) last() *capturedCall {
	r.mu.Lock()
	defer r.mu.Unlock()
	if len(r.calls) == 0 {
		return nil
	}
	return &r.calls[len(r.calls)-1]
}

// testTransportRegistry builds a registry of three instances whose upstreams
// are distinct httptest TLSServers, each recording the proxied request.
func testTransportRegistry(t *testing.T) (*Registry, []*httptest.Server, []*upstreamRecorder) {
	t.Helper()
	recorders := make([]*upstreamRecorder, 3)
	servers := make([]*httptest.Server, 3)
	names := []string{"primary", "cloud", "mem"}
	defaults := []struct {
		ns, db, ctx string
		kind        InstanceKind
	}{
		{"analysis", "main", "", KindDatabase},
		{"probata", "docs", "", KindCloud},
		{"", "", "shared-graph", KindMemory},
	}
	instances := make([]*Instance, 3)
	for i := range servers {
		recorders[i] = &upstreamRecorder{}
		servers[i] = httptest.NewTLSServer(recorders[i].record())
		instances[i] = &Instance{
			ID:            names[i],
			UpstreamURL:   servers[i].URL + "/mcp",
			DefaultNS:     defaults[i].ns,
			DefaultDB:     defaults[i].db,
			MemoryContext: defaults[i].ctx,
			Kind:          defaults[i].kind,
		}
	}
	reg := &Registry{byID: map[string]*Instance{}, list: instances}
	for _, inst := range instances {
		reg.byID[inst.ID] = inst
	}
	return reg, servers, recorders
}

func postMCP(t *testing.T, ts *httptest.Server, instanceID, vendor string) (*http.Response, error) {
	t.Helper()
	req := httptest.NewRequest(http.MethodPost, ts.URL+"/mcp", strings.NewReader(`{"jsonrpc":"2.0","method":"query"}`))
	req.RequestURI = ""
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set(vendorAuthorization, vendor)
	req.Header.Set(instanceSelectorHeader, instanceID)
	return ts.Client().Do(req)
}

func clearRequestURI(req *http.Request) { req.RequestURI = "" }

func TestMultiInstanceRouting(t *testing.T) {
	reg, servers, recorders := testTransportRegistry(t)
	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	cases := []struct {
		name     string
		instance string
		server   int
		wantNS   string
		wantDB   string
		wantCtx  string
		wantAuth string
	}{
		{"primary database instance", "primary", 0, "analysis", "main", "", "Bearer vendor-token"},
		{"cloud database instance", "cloud", 1, "probata", "docs", "", "Bearer vendor-token"},
		{"memory context instance", "mem", 2, "", "", "shared-graph", "Bearer vendor-token"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			resp, err := postMCP(t, ts, tc.instance, tc.wantAuth)
			if err != nil {
				t.Fatalf("request failed: %v", err)
			}
			defer resp.Body.Close()
			if resp.StatusCode != http.StatusOK {
				t.Fatalf("unexpected status %d", resp.StatusCode)
			}
			call := recorders[tc.server].last()
			if call == nil {
				t.Fatalf("upstream server %d received no call", tc.server)
			}
			if call.Path != "/mcp" {
				t.Errorf("upstream path = %q, want /mcp", call.Path)
			}
			if call.Host != strings.TrimPrefix(servers[tc.server].URL, "https://") {
				t.Errorf("upstream host = %q", call.Host)
			}
			if got := call.Header.Get("Authorization"); got != tc.wantAuth {
				t.Errorf("Authorization = %q, want %q", got, tc.wantAuth)
			}
			if got := call.Header.Get("Surreal-NS"); got != tc.wantNS {
				t.Errorf("Surreal-NS = %q, want %q", got, tc.wantNS)
			}
			if got := call.Header.Get("Surreal-DB"); got != tc.wantDB {
				t.Errorf("Surreal-DB = %q, want %q", got, tc.wantDB)
			}
			if got := call.Header.Get("X-Spectron-Context"); got != tc.wantCtx {
				t.Errorf("X-Spectron-Context = %q, want %q", got, tc.wantCtx)
			}
		})
	}
}

func TestUnknownInstanceRejected(t *testing.T) {
	reg, _, _ := testTransportRegistry(t)
	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	resp, err := postMCP(t, ts, "nope", "Bearer vendor-token")
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusNotFound {
		t.Errorf("unknown instance status = %d, want 404", resp.StatusCode)
	}
}

func TestMissingInstanceSelectorRejected(t *testing.T) {
	reg, _, _ := testTransportRegistry(t)
	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	req := httptest.NewRequest(http.MethodPost, ts.URL+"/mcp", nil)
	clearRequestURI(req)
	req.Header.Set("X-Propria-Surreal-Authorization", "Bearer vendor-token")
	resp, err := ts.Client().Do(req)
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusBadRequest {
		t.Errorf("missing selector status = %d, want 400", resp.StatusCode)
	}
}

func TestAnonymousRejected(t *testing.T) {
	reg, _, _ := testTransportRegistry(t)
	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	req := httptest.NewRequest(http.MethodPost, ts.URL+"/mcp", nil)
	clearRequestURI(req)
	req.Header.Set(instanceSelectorHeader, "primary")
	resp, err := ts.Client().Do(req)
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusUnauthorized {
		t.Errorf("anonymous status = %d, want 401", resp.StatusCode)
	}
}

func TestBasicExchangePerInstance(t *testing.T) {
	rec := &upstreamRecorder{}
	srv := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
		if req.URL.Path == "/rpc" {
			handleSignin(w, req)
			return
		}
		rec.record()(w, req)
	}))
	reg := &Registry{
		byID: map[string]*Instance{},
		list: []*Instance{{
			ID:          "primary",
			UpstreamURL: srv.URL,
			DefaultNS:   "analysis",
			DefaultDB:   "main",
			Kind:        KindDatabase,
		}},
	}
	reg.byID["primary"] = reg.list[0]

	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	req := httptest.NewRequest(http.MethodPost, ts.URL+"/mcp", nil)
	clearRequestURI(req)
	req.Header.Set("X-Propria-Surreal-Authorization", "Basic "+base64.StdEncoding.EncodeToString([]byte("alice:secret")))
	req.Header.Set(instanceSelectorHeader, "primary")
	resp, err := ts.Client().Do(req)
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	t.Logf("exchange response status=%d body=%s", resp.StatusCode, string(body))
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("status = %d, want 200", resp.StatusCode)
	}
	call := rec.last()
	if call == nil {
		t.Fatal("upstream received no call")
	}
	if got := call.Header.Get("Authorization"); got != "Bearer "+testJWT() {
		t.Errorf("Authorization = %q, want bearer exchanged for this instance", got)
	}
	if got := call.Header.Get("Surreal-NS"); got != "analysis" {
		t.Errorf("Surreal-NS = %q, want analysis", got)
	}
	if got := call.Header.Get("Surreal-DB"); got != "main" {
		t.Errorf("Surreal-DB = %q, want main", got)
	}
	signinMu.Lock()
	gotNS, gotDB := signinNS, signinDB
	signinMu.Unlock()
	if gotNS != "analysis" {
		t.Errorf("signin NS = %q, want analysis", gotNS)
	}
	if gotDB != "main" {
		t.Errorf("signin DB = %q, want main", gotDB)
	}
}

var (
	signinMu sync.Mutex
	signinNS string
	signinDB string
)

func handleSignin(w http.ResponseWriter, req *http.Request) {
	conn, err := websocket.Accept(w, req, &websocket.AcceptOptions{
		Subprotocols: []string{"json"},
	})
	if err != nil {
		http.Error(w, "websocket accept failed", http.StatusInternalServerError)
		return
	}
	defer conn.Close(websocket.StatusNormalClosure, "")
	ctx, cancel := context.WithTimeout(req.Context(), 5*time.Second)
	defer cancel()
	var signin struct {
		ID     int                 `json:"id"`
		Method string              `json:"method"`
		Params []map[string]string `json:"params"`
	}
	if err := wsjson.Read(ctx, conn, &signin); err != nil {
		return
	}
	params := map[string]string{}
	for _, p := range signin.Params {
		for k, v := range p {
			params[k] = v
		}
	}
	signinMu.Lock()
	signinNS = params["NS"]
	signinDB = params["DB"]
	signinMu.Unlock()
	reply := struct {
		ID     int    `json:"id"`
		Result string `json:"result"`
	}{ID: signin.ID, Result: testJWT()}
	_ = wsjson.Write(ctx, conn, reply)
}

// testJWT is a structurally valid JWT (header.payload.signature) whose payload
// carries a far-future exp, so the transport's token expiry check accepts it.
func testJWT() string {
	header := base64.RawURLEncoding.EncodeToString([]byte(`{"alg":"none"}`))
	payload := base64.RawURLEncoding.EncodeToString([]byte(`{"exp":9999999999}`))
	return header + "." + payload + ".sig"
}

func TestHealthz(t *testing.T) {
	reg, _, _ := testTransportRegistry(t)
	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	req := httptest.NewRequest(http.MethodGet, ts.URL+"/healthz", nil)
	clearRequestURI(req)
	resp, err := ts.Client().Do(req)
	if err != nil {
		t.Fatalf("request failed: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusNoContent {
		t.Errorf("healthz status = %d, want 204", resp.StatusCode)
	}
}

type discoveryResp struct {
	Instances []discoveryView `json:"instances"`
	Count     int             `json:"count"`
}

func TestDiscovery(t *testing.T) {
	reg, _, _ := testTransportRegistry(t)
	ts := httptest.NewServer(buildMux(reg, insecureTransport()))
	defer ts.Close()

	for _, op := range []string{opListInstances, opDiscover} {
		t.Run(op, func(t *testing.T) {
			req := httptest.NewRequest(http.MethodGet, ts.URL+"/mcp", nil)
			clearRequestURI(req)
			req.Header.Set("X-Propria-Surreal-Authorization", "Bearer vendor-token")
			req.Header.Set(instanceSelectorHeader, op)
			resp, err := ts.Client().Do(req)
			if err != nil {
				t.Fatalf("request failed: %v", err)
			}
			defer resp.Body.Close()
			if resp.StatusCode != http.StatusOK {
				t.Fatalf("status = %d, want 200", resp.StatusCode)
			}
			body, _ := io.ReadAll(resp.Body)
			var d discoveryResp
			if err := json.Unmarshal(body, &d); err != nil {
				t.Fatalf("decode discovery: %v", err)
			}
			if d.Count != 3 {
				t.Errorf("count = %d, want 3", d.Count)
			}
			ids := map[string]bool{}
			for _, inst := range d.Instances {
				ids[inst.ID] = true
				if inst.UpstreamURL == "" {
					t.Errorf("instance %q missing upstream_url", inst.ID)
				}
				if len(inst.Capabilities) == 0 {
					t.Errorf("instance %q missing capabilities", inst.ID)
				}
			}
			for _, want := range []string{"primary", "cloud", "mem"} {
				if !ids[want] {
					t.Errorf("discovery missing instance %q", want)
				}
			}
			primary := d.Instances[0]
			if primary.ID != "primary" || primary.DefaultNS != "analysis" || primary.DefaultDB != "main" {
				t.Errorf("primary view = %+v", primary)
			}
			mem := d.Instances[2]
			if mem.ID != "mem" || mem.MemoryContext != "shared-graph" {
				t.Errorf("memory view = %+v", mem)
			}
		})
	}
}
