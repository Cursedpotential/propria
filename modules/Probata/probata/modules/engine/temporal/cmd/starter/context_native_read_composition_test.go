// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

// TestNativeReadComposition preserves existing document routes when optional reads are disabled.
// Inputs: existing HTTP stack and absent/false/invalid settings. Outputs: identity and refusal assertions.
// Effects: synthetic HTTP only; enabled database routes are exercised against isolated PostgreSQL separately.
func TestNativeReadComposition(t *testing.T) {
	existing := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(204) })
	for _, value := range []string{"", "false"} {
		got, err := mountContextNativeReads(existing, nil, nil, "", "", func(string) string { return value })
		if err != nil {
			t.Fatal(err)
		}
		out := httptest.NewRecorder()
		got.ServeHTTP(out, httptest.NewRequest("GET", "/reference-import/context/document-units/existing/revisions/1", nil))
		if out.Code != 204 {
			t.Fatalf("document route changed: %d", out.Code)
		}
	}
	for _, value := range []string{"invalid", "true"} {
		if _, err := mountContextNativeReads(existing, nil, nil, "", "", func(string) string { return value }); err == nil {
			t.Fatalf("invalid enabled composition admitted: %s", value)
		}
	}
}
