package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"

	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"go.temporal.io/sdk/client"
)

// refusalDatabase and refusalTemporal expose only constructor interfaces; any transport call panics.
// Inputs: none. Outputs: unavailable transports. Effects: none; choose for pre-dispatch guard regressions.
type refusalDatabase struct{ platformpostgres.DB }
type refusalTemporal struct{ client.Client }

// TestAIReviewComposedRoutesRefuseBeforeTransport exercises production composition and real HTTP guards.
// Inputs: exact stage/list/decision routes, synthetic credential and refused requests. Outputs: guarded statuses.
// Effects: temporary token and in-memory requests only; any database or Temporal call fails the test.
// Choose to prove reachable routes preserve authentication, Dev fencing, actor/key and source-pin validation.
func TestAIReviewComposedRoutesRefuseBeforeTransport(t *testing.T) {
	t.Setenv("APPROVED_CONTEXT_GRAPH_ENABLED", "true")
	t.Setenv("PROFFER_INTERNAL_SERVICE_CIDRS", "")
	token := strings.Repeat("s", 32)
	path := filepath.Join(t.TempDir(), "service-token")
	if err := os.WriteFile(path, []byte(token), 0600); err != nil {
		t.Fatal(err)
	}
	extraction, err := entityExtractionHandler(refusalDatabase{}, refusalTemporal{}, "proffer-v1", path)
	if err != nil {
		t.Fatal(err)
	}
	fallback := http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(http.StatusTeapot) })
	routes, err := mountEntityExtractionRoutes(fallback, extraction)
	if err != nil {
		t.Fatal(err)
	}
	for _, endpoint := range []struct{ method, path string }{
		{"POST", "/reference-import/ai-candidates/stage"},
		{"GET", "/reference-import/ai-candidates"},
		{"POST", "/reference-import/ai-candidates/decision"},
	} {
		t.Run(endpoint.path, func(t *testing.T) {
			for _, tc := range []struct {
				name, peer, credential, mode, body string
				want                               int
			}{
				{"missing_token", "100.64.1.2:1234", "", "", "{}", http.StatusUnauthorized},
				{"untrusted_peer", "203.0.113.2:1234", token, "", "{}", http.StatusUnauthorized},
			} {
				t.Run(tc.name, func(t *testing.T) {
					r := httptest.NewRequest(endpoint.method, endpoint.path, strings.NewReader(tc.body))
					r.RemoteAddr = tc.peer
					r.Header.Set("Authorization", "Bearer "+tc.credential)
					w := httptest.NewRecorder()
					routes.ServeHTTP(w, r)
					if w.Code != tc.want {
						t.Fatalf("status=%d body=%s", w.Code, w.Body.String())
					}
				})
			}
			if endpoint.method == http.MethodGet {
				// A provider version is unverifiable by the retained local opener and must fail before SQL.
				r := httptest.NewRequest(endpoint.method, endpoint.path+"?version_id=unverifiable", nil)
				r.RemoteAddr = "100.64.1.2:1234"
				r.Header.Set("Authorization", "Bearer "+token)
				w := httptest.NewRecorder()
				routes.ServeHTTP(w, r)
				if w.Code != http.StatusUnprocessableEntity {
					t.Fatalf("source guard=%d %s", w.Code, w.Body.String())
				}
				return
			}
			for _, tc := range []struct {
				mode, body string
				want       int
			}{
				{"DEV", "{}", http.StatusConflict},
				{"LIVE", "{}", http.StatusUnauthorized},
				{"LIVE", "{", http.StatusBadRequest},
			} {
				r := httptest.NewRequest(endpoint.method, endpoint.path, strings.NewReader(tc.body))
				r.RemoteAddr = "100.64.1.2:1234"
				r.Header.Set("Authorization", "Bearer "+token)
				r.Header.Set("X-Propria-Operating-Mode", tc.mode)
				w := httptest.NewRecorder()
				routes.ServeHTTP(w, r)
				if w.Code != tc.want {
					t.Fatalf("guard=%d want=%d body=%s", w.Code, tc.want, w.Body.String())
				}
			}
		})
	}
}
