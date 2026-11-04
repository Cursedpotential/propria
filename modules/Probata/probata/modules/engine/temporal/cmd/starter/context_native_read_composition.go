// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package main

import (
	"net/http"
	"strconv"
	"strings"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	platformtemporal "github.com/Cursedpotential/probata/engine/temporal"
	"go.temporal.io/sdk/client"
)

// mountContextNativeReads explicitly enables metadata GETs using existing pool/client/scope authority.
// Inputs: existing routes, shared dependencies, mounted token and deployment environment getter.
// Outputs: unchanged routes when disabled, or two native read prefixes; invalid enabled dependencies fail closed.
// Effects: construction/token validation only, no DDL/dispatch/root inference; document routes remain unchanged.
func mountContextNativeReads(existing http.Handler, pool platformpostgres.DB, c client.Client, queue, token string, getenv func(string) string) (http.Handler, error) {
	raw := strings.TrimSpace(getenv("NATIVE_CONTEXT_READS_ENABLED"))
	if raw == "" {
		return existing, nil
	}
	enabled, err := strconv.ParseBool(raw)
	if err != nil {
		return nil, collectionreview.ErrUnavailable
	}
	if !enabled {
		return existing, nil
	}
	reader, err := platformtemporal.NewContextStarter(c, queue)
	if err != nil {
		return nil, collectionreview.ErrUnavailable
	}
	native, err := platformpostgres.NewNativeReviewStore(pool, reader, strings.TrimSpace(getenv("NATIVE_EXTRACTION_CATALOG_ROOT")))
	if err != nil {
		return nil, collectionreview.ErrUnavailable
	}
	registry, err := platformpostgres.NewMixedContextCollectionRegistry(native)
	if err != nil {
		return nil, err
	}
	scopes, err := platformpostgres.NewCaseIdentityStore(pool)
	if err != nil {
		return nil, err
	}
	reads, err := runtimeapi.NewContextNativeReadsHTTPHandler(native, registry, scopes, token)
	if err != nil {
		return nil, err
	}
	mux := http.NewServeMux()
	mux.Handle("/reference-import/context/native-units/", reads.Routes())
	mux.Handle("/reference-import/context/native-results/", reads.Routes())
	mux.Handle("/", existing)
	return mux, nil
}
