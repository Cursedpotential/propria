package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

// TestStarterAssemblyRoutePrecedence preserves existing family ownership after the context viewer splice.
// Inputs: production mount functions and distinct transport markers. Outputs: exact route owners.
// Effects: in-memory routing only; use with the real handler authorization tests in runtimeapi.
func TestStarterAssemblyRoutePrecedence(t *testing.T) {
	marker := func(owner string) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { w.Header().Set("X-Owner", owner) })
	}
	routes := marker("existing")
	var err error
	for _, mount := range []struct {
		owner string
		apply func(http.Handler, http.Handler) (http.Handler, error)
	}{
		{"preview", mountPreviewRoutes},
		{"entity", mountEntityExtractionRoutes},
		{"conversation", mountConversationExtractionRoutes},
		{"atomic", mountAtomicToolRoutes},
		{"query", mountApprovedGraphQueryRoutes},
		{"walk", mountApprovedWalkRoutes},
		{"projections", mountApprovedGraphProjectionsRoutes},
	} {
		routes, err = mount.apply(routes, marker(mount.owner))
		if err != nil {
			t.Fatal(err)
		}
	}
	routes, err = mountNativeHumanContextRoutes(routes, marker("context"), marker("viewer"))
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct{ method, path, owner string }{
		{"POST", "/reference-import/start", "preview"},
		{"GET", "/reference-import/previews/actual/operator", "preview"},
		{"POST", "/reference-import/entities/extract", "entity"},
		{"POST", "/reference-import/ai-candidates/decision", "entity"},
		{"GET", "/reference-import/extractors", "conversation"},
		{"POST", "/reference-import/atomic-tools/actions", "atomic"},
		{"POST", "/reference-import/analysis/queries", "query"},
		{"POST", "/reference-import/analysis/walks", "walk"},
		{"GET", "/reference-import/analysis/projections", "projections"},
		{"POST", "/reference-import/context/sources", "context"},
		{"POST", "/reference-import/context/workflows/context-source:actual/document/resume", "context"},
		{"GET", "/reference-import/context/workflows/context-source:actual/document", "context"},
		{"GET", "/reference-import/context/previews/human-actual/content", "viewer"},
	} {
		t.Run(tc.method+tc.path, func(t *testing.T) {
			response := httptest.NewRecorder()
			routes.ServeHTTP(response, httptest.NewRequest(tc.method, tc.path, nil))
			if response.Header().Get("X-Owner") != tc.owner {
				t.Fatalf("owner=%q status=%d; want %q", response.Header().Get("X-Owner"), response.Code, tc.owner)
			}
		})
	}
}
