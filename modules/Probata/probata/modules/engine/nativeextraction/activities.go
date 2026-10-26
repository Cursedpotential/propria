package nativeextraction

import (
	"context"
	"errors"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

const AssociateActivityName = "native_extraction_associate_v1"
const VerifyActivityName = "native_extraction_verify_v1"

// VerifyRequest selects registered metadata using trusted server scope.
// Inputs: scope and exact result selector. Outputs: read command. Effects: none; no arbitrary file read authority.
type VerifyRequest struct {
	Scope     collectionreview.Scope           `json:"scope"`
	Selection collectionreview.ResultSelection `json:"selection"`
}

// Activities binds private worker dependencies without serializing resolved observations.
// Inputs: configured worker and independent inspector. Outputs: two Activity methods. Effects: none at construction.
type Activities struct {
	Worker    *Worker
	Inspector ResultInspector
}

// Associate publishes, independently inspects and associates one exact native group.
// Inputs: trusted reference-only request. Outputs: compact receipt after SQL acknowledgment.
// Effects: immutable file publication before SQL; retry preserves the request while Temporal tracks attempts separately.
// Choose for new optional analysis or recovery of an uncertain acknowledgment; never for cold verification alone.
func (a *Activities) Associate(ctx context.Context, in Request) (Receipt, error) {
	if a == nil || a.Worker == nil || a.Inspector == nil {
		return Receipt{}, safeActivityError(collectionreview.ErrUnavailable)
	}
	r, err := a.Worker.Register(ctx, in, a.Inspector)
	if err != nil {
		return Receipt{}, safeActivityError(err)
	}
	return r, nil
}

// Verify reopens registered bytes and source authority without invoking extraction.
// Inputs: trusted scope/exact registered selector. Outputs: compact receipt only after cold verification.
// Effects: scoped metadata and file reads; missing bytes leave the association intact. Choose for reopen/readback.
func (a *Activities) Verify(ctx context.Context, in VerifyRequest) (Receipt, error) {
	if a == nil || a.Worker == nil || a.Inspector == nil {
		return Receipt{}, safeActivityError(collectionreview.ErrUnavailable)
	}
	r, err := a.Worker.VerifyRegistered(ctx, in.Scope, in.Selection, a.Inspector)
	if err != nil {
		return Receipt{}, safeActivityError(err)
	}
	return r, nil
}

// safeActivityError removes arbitrary dependency text and nested causes from history.
// Inputs: private error. Outputs: fixed Temporal failure code. Effects: none; unknown commit acknowledgments remain retryable.
func safeActivityError(err error) error {
	if errors.Is(err, context.Canceled) {
		return temporal.NewCanceledError()
	}
	for _, known := range []struct {
		err  error
		code string
	}{
		{collectionreview.ErrInvalid, "native_request_invalid"},
		{collectionreview.ErrConflict, "native_reference_conflict"},
		{collectionreview.ErrNotFound, "native_reference_not_found"},
		{caseidentity.ErrDevWrite, "native_dev_isolation_unavailable"},
	} {
		if errors.Is(err, known.err) {
			return temporal.NewNonRetryableApplicationError(known.code, known.code, nil)
		}
	}
	return temporal.NewApplicationError("native_operation_unavailable", "native_operation_unavailable")
}

// RegisterActivities installs exactly the configured native methods on an existing worker.
// Inputs: registrar and nonnil group. Outputs: named registrations. Effects: registry mutation only; absent group disables both.
func RegisterActivities(r interface {
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}, a *Activities) {
	if a == nil {
		return
	}
	r.RegisterActivityWithOptions(a.Associate, activity.RegisterOptions{Name: AssociateActivityName})
	r.RegisterActivityWithOptions(a.Verify, activity.RegisterOptions{Name: VerifyActivityName})
}
