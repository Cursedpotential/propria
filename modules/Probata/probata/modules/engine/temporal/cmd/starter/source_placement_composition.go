package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"net/http"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/sdk/client"
)

// mountSourcePlacementRoutes adds shared placement to the existing authenticated starter and worker queue.
// Inputs: existing routes, optional service, mounted token/key and Temporal client/queue; outputs: composed routes.
// Effects: route construction only; explicit execute/recover starts one reference-only workflow, never Proffer.
func mountSourcePlacementRoutes(existing http.Handler, s *placement.Service, token string, key []byte, c client.Client, queue string) (http.Handler, error) {
	if existing == nil || c == nil || queue == "" {
		return nil, errors.New("source placement routes require existing routes and worker client")
	}
	execute := func(ctx context.Context, id string) error {
		hash := sha256.Sum256([]byte(id))
		_, err := c.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: "ordinary-source-placement-" + hex.EncodeToString(hash[:]), TaskQueue: queue, WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY}, placement.WorkflowName, placement.OperationRef{OperationID: id})
		var started *serviceerror.WorkflowExecutionAlreadyStarted
		if errors.As(err, &started) {
			return nil
		}
		if err != nil {
			return placement.ErrUnavailable
		}
		return nil
	}
	handler, err := runtimeapi.NewSourcePlacementHTTPHandler(s, token, key, execute)
	if err != nil {
		return nil, err
	}
	mux := http.NewServeMux()
	mux.Handle("/reference-import/placement/", handler.Routes())
	mux.Handle("/", existing)
	return mux, nil
}
