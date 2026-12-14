// Surreal MCP transport connects a private Tailscale service to one vendor endpoint.
package main

import (
	"errors"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strconv"
	"strings"
	"time"
)

const vendorAuthorization = "X-Propria-Surreal-Authorization"

func main() {
	raw := os.Getenv("SURREAL_MCP_UPSTREAM_URL")
	target, err := url.Parse(raw)
	if err != nil || target.Scheme != "https" || target.Hostname() == "" ||
		target.Path != "/mcp" || target.User != nil || target.RawQuery != "" || target.Fragment != "" {
		log.Fatal("SURREAL_MCP_UPSTREAM_URL must name an HTTPS /mcp endpoint")
	}

	namespace := os.Getenv("SURREAL_MCP_NAMESPACE")
	database := os.Getenv("SURREAL_MCP_DATABASE")
	memoryContext := os.Getenv("SURREAL_MCP_CONTEXT")
	if (namespace == "" || database == "") && memoryContext == "" {
		log.Fatal("configure a database namespace and database, or one Agent Memory context")
	}
	if memoryContext != "" && (namespace != "" || database != "") {
		log.Fatal("database and Agent Memory cannot share one transport instance")
	}
	dbAuth := databaseAuthorization{
		rpcURL:    (&url.URL{Scheme: "wss", Host: target.Host, Path: "/rpc"}).String(),
		namespace: namespace,
		database:  database,
	}

	proxy := &httputil.ReverseProxy{
		FlushInterval: -1,
		Rewrite: func(r *httputil.ProxyRequest) {
			r.Out.URL = &url.URL{Scheme: target.Scheme, Host: target.Host, Path: target.Path}
			r.Out.Host = target.Host
			r.Out.Header = make(http.Header)
			for _, name := range []string{"Accept", "Content-Type", "MCP-Protocol-Version", "Mcp-Session-Id", "Last-Event-ID"} {
				for _, value := range r.In.Header.Values(name) {
					r.Out.Header.Add(name, value)
				}
			}
			// ContextForge provides the vendor credential in its custom upstream auth header.
			// An incoming Logto or ContextForge Authorization header never crosses this boundary.
			r.Out.Header.Set("Authorization", r.In.Header.Get(vendorAuthorization))
			if memoryContext != "" {
				r.Out.Header.Set("X-Spectron-Context", memoryContext)
				return
			}
			r.Out.Header.Set("Surreal-NS", namespace)
			r.Out.Header.Set("Surreal-DB", database)
			r.Out.Header.Set("Surreal-Auth-NS", namespace)
			r.Out.Header.Set("Surreal-Auth-DB", database)
		},
		ErrorHandler: func(w http.ResponseWriter, _ *http.Request, _ error) {
			http.Error(w, "Surreal MCP upstream unavailable", http.StatusBadGateway)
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
		if len(values) != 1 || !validAuthorization(values[0], memoryContext != "") {
			http.Error(w, "vendor credential required", http.StatusUnauthorized)
			return
		}
		scheme, credential, _ := strings.Cut(values[0], " ")
		if strings.EqualFold(scheme, "Basic") {
			auth, err := dbAuth.exchange(r.Context(), credential)
			if errors.Is(err, errInvalidDatabaseCredential) {
				http.Error(w, "database credential rejected", http.StatusUnauthorized)
				return
			}
			if err != nil {
				http.Error(w, "database sign-in unavailable", http.StatusBadGateway)
				return
			}
			r.Header.Set(vendorAuthorization, auth)
		}
		proxy.ServeHTTP(w, r)
	})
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

func validAuthorization(s string, memory bool) bool {
	scheme, value, ok := strings.Cut(s, " ")
	return ok && strings.TrimSpace(value) != "" &&
		(strings.EqualFold(scheme, "Bearer") || (!memory && strings.EqualFold(scheme, "Basic")))
}
