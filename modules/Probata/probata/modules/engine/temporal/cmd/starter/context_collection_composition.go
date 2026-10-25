package main

import (
	"net/http"

	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	platformtemporal "github.com/Cursedpotential/probata/engine/temporal"
	"go.temporal.io/sdk/client"
)

// mountContextCollectionRegistry composes optional collection/unit metadata on the established starter.
// Inputs: existing routes, platform pool, Temporal client/queue and mounted token. Outputs: combined routes.
// Effects: dependency construction and route registration only; no DDL or startup database mutation.
// Missing migration/least-privilege grants yield 503 on these routes while context ingestion remains available.
func mountContextCollectionRegistry(existing http.Handler, pool platformpostgres.DB, c client.Client, queue, token string) (http.Handler, error) {
	registry, e := platformpostgres.NewContextCollectionRegistry(pool)
	if e != nil {
		return nil, e
	}
	units, e := platformpostgres.NewContextCollectionUnits(pool)
	if e != nil {
		return nil, e
	}
	scopes, e := platformpostgres.NewCaseIdentityStore(pool)
	if e != nil {
		return nil, e
	}
	collections, e := runtimeapi.NewContextCollectionsHTTPHandler(registry, scopes, units, token)
	if e != nil {
		return nil, e
	}
	starter, e := platformtemporal.NewContextStarter(c, queue)
	if e != nil {
		return nil, e
	}
	documents, e := runtimeapi.NewContextDocumentUnitsHTTPHandler(collections, starter, units)
	if e != nil {
		return nil, e
	}
	mux := http.NewServeMux()
	mux.Handle("/reference-import/context/collections", collections.Routes())
	mux.Handle("/reference-import/context/collections/", collections.Routes())
	mux.Handle("/reference-import/context/document-units", documents.Routes())
	mux.Handle("/reference-import/context/document-units/", documents.Routes())
	mux.Handle("/", existing)
	return mux, nil
}
