// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package main

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"

	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/jackc/pgx/v5"
)

// nativeUnavailableDB exercises the actual scope store's dependency refusal.
// Inputs: production transaction requests. Outputs: unavailable error; no fabricated rows.
// Effects: counts bounded read-only transactions; never connects to a database.
type nativeUnavailableDB struct {
	platformpostgres.DB
	reads int
}

// BeginTx rejects the controlled unavailable dependency and verifies the requested policy.
// Inputs: context/policy. Outputs: error, no rows. Effects: one counter increment only.
func (d *nativeUnavailableDB) BeginTx(_ context.Context, options pgx.TxOptions) (pgx.Tx, error) {
	if options.AccessMode != pgx.ReadOnly || options.IsoLevel != pgx.RepeatableRead {
		panic("metadata composition attempted a non-read transaction")
	}
	d.reads++
	return nil, errors.New("synthetic dependency unavailable")
}

// TestCuratedNativeReadCompatibility uses actual native and baseline Case scope composition.
// Inputs: synthetic service token and unavailable SQL boundary, with no workflow/root dependency.
// Outputs: route, authentication, explicit-mode and dependency-failure assertions.
// Effects: in-process requests and temporary token only; no HTTP server, DB or workflow I/O.
func TestCuratedNativeReadCompatibility(t *testing.T) {
	t.Setenv("PROFFER_INTERNAL_SERVICE_CIDRS", "")
	t.Setenv("NATIVE_EXTRACTION_CATALOG_ROOT", "")
	token := filepath.Join(t.TempDir(), "token")
	if err := os.WriteFile(token, []byte("curated-synthetic-token-not-a-secret"), 0600); err != nil {
		t.Fatal(err)
	}
	root := filepath.Join(t.TempDir(), "catalog-must-remain-absent")
	db := &nativeUnavailableDB{}
	legacyCalls := 0
	fallback := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { legacyCalls++; w.WriteHeader(202) })
	caseRoutes, err := caseIdentityHandler(db, token)
	if err != nil {
		t.Fatal(err)
	}
	baseline, err := mountCaseIdentityRoutes(fallback, caseRoutes)
	if err != nil {
		t.Fatal(err)
	}
	request := func(method, path string, authenticated bool) *http.Request {
		r := httptest.NewRequest(method, path, nil)
		r.RemoteAddr = "100.91.190.107:4444"
		if authenticated {
			r.Header.Set("Authorization", "Bearer curated-synthetic-token-not-a-secret")
			r.Header.Set("X-authentik-uid", "synthetic-owner")
			r.Header.Set("X-authentik-username", "synthetic-owner")
		}
		return r
	}
	for _, flag := range []string{"", "false", "true"} {
		t.Run("flag_"+flag, func(t *testing.T) {
			routes, err := mountContextNativeReads(baseline, db, token, func(key string) string {
				if key == "NATIVE_CONTEXT_READS_ENABLED" {
					return flag
				}
				t.Fatalf("metadata mount requested unrelated dependency %s", key)
				return ""
			})
			if err != nil {
				t.Fatal(err)
			}
			for _, tc := range []struct {
				method, path              string
				auth                      bool
				enabledWant, disabledWant int
			}{
				{"GET", "/case-identity/scope?mode=LIVE", true, 503, 503},
				{"GET", "/case-identity/scope?mode=LIVE", false, 401, 401},
				{"POST", "/reference-import/start", true, 202, 202},
				{"GET", "/reference-import/context/native-units/id/revisions/1?mode=LIVE", false, 401, 202},
				{"GET", "/reference-import/context/native-units/id/revisions/1", true, 422, 202},
				{"GET", "/reference-import/context/native-units/id/revisions/1?mode=LIVE", true, 503, 202},
				{"GET", "/reference-import/context/native-results/id/revisions/1/versions/version?mode=LIVE", true, 503, 202},
				{"POST", "/reference-import/context/native-units/id/revisions/1?mode=LIVE", true, 405, 202},
				{"GET", "/reference-import/context/native-units/unissued", true, 404, 202},
				{"POST", "/reference-import/context/native-extractions", true, 202, 202},
				{"POST", "/reference-import/context/collections", true, 202, 202},
				{"GET", "/reference-import/context/document-units/id/revisions/1", true, 202, 202},
			} {
				out := httptest.NewRecorder()
				routes.ServeHTTP(out, request(tc.method, tc.path, tc.auth))
				want := tc.disabledWant
				if flag == "true" {
					want = tc.enabledWant
				}
				if out.Code != want {
					t.Fatalf("%s %s: got %d want %d: %s", tc.method, tc.path, out.Code, want, out.Body)
				}
			}
		})
	}
	if db.reads != 5 {
		t.Fatalf("fresh scope reads=%d want 5", db.reads)
	}
	if legacyCalls == 0 {
		t.Fatal("baseline fallback was lost")
	}
	if _, err := os.Stat(root); !os.IsNotExist(err) {
		t.Fatalf("synthetic catalog root was touched: %v", err)
	}
}
