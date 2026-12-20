package main

import (
	"encoding/json"
	"log"
	"net/http"
	"time"
)

func main() {
	cfg, err := LoadConfigFromEnv()
	if err != nil {
		log.Fatalf("config error: %v", err)
	}
	cat, err := LoadCatalog()
	if err != nil {
		log.Fatalf("catalog error: %v", err)
	}
	cmds, err := LoadCommands()
	if err != nil {
		log.Fatalf("commands error: %v", err)
	}
	exec := NewExecutor(cat, cfg)
	mcpHandler := &MCPHandler{
		Catalog:  cat,
		Commands: cmds,
		Executor: exec,
	}

	mux := http.NewServeMux()
	mux.Handle("/mcp", mcpHandler)
	mux.Handle("/mcp/", mcpHandler)

	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{
			"status":             "ok",
			"api_count":          cat.APICount,
			"operation_count":    cat.OperationCount,
			"license_configured": cfg.DefaultLicense != "",
		})
	})

	mux.HandleFunc("/api/catalog", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{
			"source_repo":        cat.SourceRepo,
			"api_count":          cat.APICount,
			"operation_count":    cat.OperationCount,
			"license_configured": cfg.DefaultLicense != "",
			"apis":               cat.APIs,
		})
	})

	mux.HandleFunc("/api/commands", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(cmds)
	})

	mux.HandleFunc("/api/specs/", func(w http.ResponseWriter, r *http.Request) {
		slug := r.URL.Path[len("/api/specs/"):]
		text, err := ReadSpecYAML(slug)
		if err != nil {
			writeJSON(w, http.StatusNotFound, map[string]any{"error": err.Error()})
			return
		}
		w.Header().Set("Content-Type", "application/yaml; charset=utf-8")
		_, _ = w.Write([]byte(text))
	})

	mux.HandleFunc("/api/execute", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		var req ExecuteRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]any{"error": err.Error()})
			return
		}
		res, err := exec.Execute(r.Context(), req)
		if err != nil {
			status := http.StatusBadRequest
			if res != nil && res.StatusCode >= 400 {
				status = res.StatusCode
			}
			writeJSON(w, status, map[string]any{"error": err.Error(), "result": res})
			return
		}
		writeJSON(w, http.StatusOK, res)
	})

	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" && r.URL.Path != "/index.html" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_, _ = w.Write(embeddedUIHTML)
	})

	srv := &http.Server{
		Addr:              cfg.ListenAddr,
		Handler:           mux,
		ReadHeaderTimeout: 10 * time.Second,
	}
	log.Printf("melissa-mcp listening on %s (%d APIs, %d operations, license_configured=%t)",
		cfg.ListenAddr, cat.APICount, cat.OperationCount, cfg.DefaultLicense != "")
	log.Fatal(srv.ListenAndServe())
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(payload)
}
