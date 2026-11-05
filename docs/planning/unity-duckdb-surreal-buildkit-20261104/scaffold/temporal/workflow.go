// Package catalogingest is an inert handoff for the existing Go/Temporal engine.
package catalogingest

import (
	"errors"

	"go.temporal.io/sdk/workflow"
)

// RunRef carries durable references instead of source bytes in workflow history.
type RunRef struct {
	RunID              string
	MembershipRevision string
}

// Completion carries receipt references only after real independent readback.
type Completion struct {
	BatchID              string
	ProjectionReceiptRef string
}

// Workflow will coordinate catalog discovery, normalization, and projection.
// Inputs: durable run/membership refs. Outputs: verified completion refs.
// Effects: none in this scaffold; future effects occur only through registered Activities.
// Choose this bounded workflow for an authorized export revision, not an entire corpus.
func Workflow(ctx workflow.Context, in RunRef) (Completion, error) {
	// TODO(codex) [B2]: bind named Activities on the existing worker, with paging/heartbeats.
	// TODO(codex) [B3]: schedule Surreal projection and independent source-link readback.
	// Physical placement remains the existing separately scoped placement workflow.
	return Completion{}, errors.New("scaffold only: catalog ingest Activities are not registered")
}
