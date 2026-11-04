// STUB: uncommitted dataset-processing work recovered 2026-11-04; does not compile against main
// (loadServiceToken missing, profferServiceAuth signature changed). Excluded from builds until
// finished; tracked in modules/Consignatio/docs/URGENT-TODO.md.
//go:build propria_wip_datasets

package main

import (
	"github.com/Cursedpotential/probata/engine/datasets"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"go.temporal.io/sdk/client"
	"net/http"
)

// mountDatasetRoutes binds actor-scoped dataset processing to the existing Temporal service.
// Inputs: existing routes, Temporal client, queue and service token path. Outputs: guarded routes.
// Effects: registers handlers; dispatch happens only on an authenticated request.
func mountDatasetRoutes(existing http.Handler, temporalClient client.Client, queue, token string) (http.Handler, error) {
	starter, err := datasets.NewClient(temporalClient, queue, "superindex")
	if err != nil {
		return nil, err
	}
	handler, err := runtimeapi.NewDatasetsHTTPHandler(starter, token)
	if err != nil {
		return nil, err
	}
	mux := http.NewServeMux()
	mux.Handle("/reference-import/datasets/", handler.Routes())
	mux.Handle("/", existing)
	return mux, nil
}
