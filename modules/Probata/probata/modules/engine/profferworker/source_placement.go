package profferworker

import (
	"context"
	"errors"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/proffer"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// SourcePlacementAdmissionActivities applies the shared exact gate before any new Proffer processing Activity.
// Inputs: optional configured service; outputs: named admission handler. Effects: read-only admission during invocation; choose a nil service to fail closed explicitly.
type SourcePlacementAdmissionActivities struct {
	Service proffer.SourcePlacementAdmission
}

// Admit checks the exact source URI against one selected completed receipt member.
// Inputs: compact source/proof refs; outputs: no payload, or actionable retry classification. Effects: shared backend catalog/provider reads only; choose before register_source_activity.
func (a SourcePlacementAdmissionActivities) Admit(ctx context.Context, in proffer.SourcePlacementAdmissionInput) error {
	e := proffer.RequirePlacedSource(ctx, a.Service, proffer.WorkflowInput{SourceRef: in.SourceRef, PlacementProof: in.Proof})
	if e == nil || errors.Is(e, placement.ErrUnavailable) || errors.Is(e, context.Canceled) || errors.Is(e, context.DeadlineExceeded) {
		return e
	}
	var b *placement.Blocker
	if errors.As(e, &b) {
		return temporal.NewNonRetryableApplicationError(b.Message, b.Code, e, b)
	}
	return temporal.NewNonRetryableApplicationError("Exact placement admission could not establish the selected source proof.", "source_placement_admission_failed", e)
}

// RegisterSourcePlacement always installs a fail-closed admission handler and optionally ordinary placement Activities/workflow.
// Inputs: existing worker registrar and optional service; outputs: named registrations. Effects: registry mutation only; choose without altering native AI v1 registrations.
func RegisterSourcePlacement(r placement.Registrar, s *placement.Service) {
	var gate proffer.SourcePlacementAdmission
	if s != nil {
		gate = s
	}
	a := SourcePlacementAdmissionActivities{Service: gate}
	r.RegisterActivityWithOptions(a.Admit, activity.RegisterOptions{Name: proffer.SourcePlacementAdmissionActivityName})
	if s != nil {
		placement.Register(r, s)
	}
}
