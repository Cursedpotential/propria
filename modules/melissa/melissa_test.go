package main

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestCatalogLoaded23APIs(t *testing.T) {
	cat, err := LoadCatalog()
	if err != nil {
		t.Fatalf("LoadCatalog failed: %v", err)
	}
	if cat.APICount != 23 || len(cat.APIs) != 23 {
		t.Fatalf("expected 23 APIs, got api_count=%d len=%d", cat.APICount, len(cat.APIs))
	}
	if cat.OperationCount != 93 {
		t.Fatalf("expected 93 operations, got %d", cat.OperationCount)
	}
	if ref := cat.LookupOperation("smartmover-us.doSmartMoverGET"); ref == nil {
		t.Fatalf("expected smartmover-us.doSmartMoverGET to exist")
	}
	if api := cat.LookupAPI("us-business-coder"); api == nil {
		t.Fatalf("expected us-business-coder (Firmographic Data) to exist")
	}
}

func TestSearchFindsExpectedAPIs(t *testing.T) {
	cat, _ := LoadCatalog()
	hits := cat.Search("reverse geo", "", "", 5)
	if len(hits) == 0 || hits[0].APISlug != "reverse-geocoder" {
		t.Fatalf("expected reverse-geocoder hit first, got %+v", hits)
	}
}

func TestExecuteDryRunRedactsKey(t *testing.T) {
	cat, _ := LoadCatalog()
	cfg := &Config{
		DefaultLicense:   "super-secret-key",
		LicenseOverrides: map[string]string{},
		BaseURLOverrides: map[string]string{},
		Timeout:          5 * time.Second,
	}
	exec := NewExecutor(cat, cfg)
	res, err := exec.Execute(context.Background(), ExecuteRequest{
		OperationID: "smartmover-us.doSmartMoverGET",
		Params: map[string]any{
			"full": "Jane Doe",
			"id":   "caller-should-not-override",
		},
		DryRun: true,
	})
	if err != nil {
		t.Fatalf("dry run failed: %v", err)
	}
	if strings.Contains(res.PreviewURL, "super-secret-key") {
		t.Fatalf("license key leaked in preview URL: %s", res.PreviewURL)
	}
	if !strings.Contains(res.PreviewURL, "id=%3CREDACTED%3E") {
		t.Fatalf("expected redacted auth param in preview URL: %s", res.PreviewURL)
	}
}

func TestExecuteAgainstMockUpstream(t *testing.T) {
	var gotKey string
	var gotFull string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotKey = r.URL.Query().Get("id")
		gotFull = r.URL.Query().Get("full")
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"Version":"3.0","TransmissionResults":"XS01","Records":[{"Results":"AC01,AS01"}]}`))
	}))
	defer srv.Close()

	cat, _ := LoadCatalog()
	cfg := &Config{
		DefaultLicense:   "test-license-123",
		LicenseOverrides: map[string]string{},
		BaseURLOverrides: map[string]string{"smartmover-us": srv.URL},
		Timeout:          5 * time.Second,
	}
	exec := NewExecutor(cat, cfg)
	res, err := exec.Execute(context.Background(), ExecuteRequest{
		OperationID: "smartmover-us.doSmartMoverGET",
		Params:      map[string]any{"full": "Jane Doe", "id": "evil-override"},
	})
	if err != nil {
		t.Fatalf("execute failed: %v", err)
	}
	if gotKey != "test-license-123" {
		t.Fatalf("expected server-managed key, got %q", gotKey)
	}
	if gotFull != "Jane Doe" {
		t.Fatalf("expected full='Jane Doe', got %q", gotFull)
	}
	if res.StatusCode != 200 {
		t.Fatalf("expected HTTP 200, got %d", res.StatusCode)
	}
	if len(res.ResultCodes) != 3 {
		t.Fatalf("expected 3 extracted result codes, got %v", res.ResultCodes)
	}
}

func TestMCPToolsAndResources(t *testing.T) {
	cat, _ := LoadCatalog()
	cmds, _ := LoadCommands()
	cfg := &Config{
		DefaultLicense:   "",
		LicenseOverrides: map[string]string{},
		BaseURLOverrides: map[string]string{},
		Timeout:          5 * time.Second,
	}
	h := &MCPHandler{Catalog: cat, Commands: cmds, Executor: NewExecutor(cat, cfg)}

	callRPC := func(body string) rpcResponse {
		req := httptest.NewRequest(http.MethodPost, "/mcp", bytes.NewBufferString(body))
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)
		var resp rpcResponse
		if err := json.Unmarshal(rec.Body.Bytes(), &resp); err != nil {
			t.Fatalf("decode rpc: %v", err)
		}
		return resp
	}

	initResp := callRPC(`{"jsonrpc":"2.0","id":1,"method":"initialize"}`)
	if initResp.Error != nil {
		t.Fatalf("initialize error: %+v", initResp.Error)
	}
	listResp := callRPC(`{"jsonrpc":"2.0","id":2,"method":"tools/list"}`)
	if listResp.Error != nil {
		t.Fatalf("tools/list error: %+v", listResp.Error)
	}
	resResp := callRPC(`{"jsonrpc":"2.0","id":3,"method":"resources/read","params":{"uri":"melissa://skills/melissa/SKILL.md"}}`)
	if resResp.Error != nil {
		t.Fatalf("resources/read skill error: %+v", resResp.Error)
	}
	uiResp := callRPC(`{"jsonrpc":"2.0","id":4,"method":"resources/read","params":{"uri":"ui://melissa/workspace.html"}}`)
	if uiResp.Error != nil {
		t.Fatalf("resources/read ui error: %+v", uiResp.Error)
	}
	resListResp := callRPC(`{"jsonrpc":"2.0","id":5,"method":"resources/list"}`)
	if resListResp.Error != nil {
		t.Fatalf("resources/list error: %+v", resListResp.Error)
	}
	specResp := callRPC(`{"jsonrpc":"2.0","id":6,"method":"resources/read","params":{"uri":"melissa://specs/smartmover-us.yaml"}}`)
	if specResp.Error != nil {
		t.Fatalf("resources/read spec error: %+v", specResp.Error)
	}
	for _, api := range cat.APIs {
		if txt, err := ReadSpecYAML(api.Slug); err != nil || len(txt) < 100 {
			t.Fatalf("embedded spec missing or empty for %s: err=%v len=%d", api.Slug, err, len(txt))
		}
	}
}
