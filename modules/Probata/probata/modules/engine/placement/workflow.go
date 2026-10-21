package placement

import (
	"context"
	"errors"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// Temporal names keep ordinary placement separate from native AI v1 and existing Proffer workflows.
// Inputs: worker registration; outputs: stable workflow/activity names. Effects: none; choose explicit registrations instead of broad reflection registration.
const (
	WorkflowName         = "OrdinarySourcePlacementWorkflow"
	ResolveActivityName  = "ordinary_source_placement_resolve"
	CopyActivityName     = "ordinary_source_placement_copy_member"
	VerifyActivityName   = "ordinary_source_placement_verify_member"
	FinalizeActivityName = "ordinary_source_placement_finalize"
)

// Registrar is the SDK worker registration subset needed by ordinary placement.
// Inputs: workflow/Activity functions and names; outputs: registered handlers. Effects: worker configuration only; choose to reuse the existing worker without a second runtime.
type Registrar interface {
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register installs separately retried resolve/copy/verify/finalize handlers on an existing worker.
// Inputs: worker registry and configured service; outputs: named registrations. Effects: registry mutation, no provider I/O; choose optional composition beside existing native handlers.
func Register(r Registrar, s *Service) {
	a := &Activities{Service: s}
	r.RegisterWorkflowWithOptions(Workflow, workflow.RegisterOptions{Name: WorkflowName})
	r.RegisterActivityWithOptions(a.Resolve, activity.RegisterOptions{Name: ResolveActivityName})
	r.RegisterActivityWithOptions(a.Copy, activity.RegisterOptions{Name: CopyActivityName})
	r.RegisterActivityWithOptions(a.Verify, activity.RegisterOptions{Name: VerifyActivityName})
	r.RegisterActivityWithOptions(a.Finalize, activity.RegisterOptions{Name: FinalizeActivityName})
}

// Activities binds atomic service units to reference-only Temporal handlers.
// Inputs: configured service; outputs: Activity methods. Effects: injected I/O during invocation only; choose over orchestration inside an Activity.
type Activities struct{ Service *Service }

// Resolve loads the journal and returns bounded member references.
// Inputs: operation reference; outputs: resolution refs. Effects: catalog CAS; choose first in the placement workflow.
func (a *Activities) Resolve(ctx context.Context, in OperationRef) (Resolution, error) {
	v, e := a.Service.Resolve(ctx, in)
	return v, activityError(e)
}

// Copy reconciles or creates one operation-owned member and returns its durable reference.
// Inputs: operation/member IDs; outputs: identical reference. Effects: provider copy and catalog journal; choose independently from verification.
func (a *Activities) Copy(ctx context.Context, in MemberActivityRequest) (MemberActivityRequest, error) {
	_, e := a.Service.CopyMember(ctx, in)
	return in, activityError(e)
}

// Verify reads one exact retained version and returns its durable member reference.
// Inputs: operation/member IDs; outputs: identical reference. Effects: independent GET and journal CAS; choose after Copy.
func (a *Activities) Verify(ctx context.Context, in MemberActivityRequest) (MemberActivityRequest, error) {
	_, e := a.Service.VerifyMember(ctx, in)
	return in, activityError(e)
}

// Finalize commits complete proof and independently reads its catalog receipt back.
// Inputs: operation reference; outputs: bounded completion reference. Effects: catalog finalization/readback; choose after all required member verifications.
func (a *Activities) Finalize(ctx context.Context, in OperationRef) (Completion, error) {
	v, e := a.Service.Finalize(ctx, in)
	return v, activityError(e)
}

// Workflow sequences bounded ordinary-source placement units with durable operation/member references.
// Inputs: existing catalog operation ID; outputs: receipt reference. Effects: named Activities only; choose for normal background execution and cross-client recovery.
func Workflow(ctx workflow.Context, in OperationRef) (Completion, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 30 * time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, BackoffCoefficient: 2, MaximumInterval: time.Minute, MaximumAttempts: 5}})
	var resolution Resolution
	if e := workflow.ExecuteActivity(ctx, ResolveActivityName, in).Get(ctx, &resolution); e != nil {
		return Completion{}, e
	}
	for _, id := range resolution.MemberIDs {
		member := MemberActivityRequest{OperationID: in.OperationID, MemberID: id}
		if e := workflow.ExecuteActivity(ctx, CopyActivityName, member).Get(ctx, nil); e != nil {
			return Completion{}, e
		}
		if e := workflow.ExecuteActivity(ctx, VerifyActivityName, member).Get(ctx, nil); e != nil {
			return Completion{}, e
		}
	}
	var completion Completion
	e := workflow.ExecuteActivity(ctx, FinalizeActivityName, in).Get(ctx, &completion)
	return completion, e
}

// activityError preserves retryable outages and optimistic races while exposing permanent actionable blockers.
// Inputs: service error; outputs: Temporal retry classification. Effects: none; choose at Activity boundaries, never inside core service units.
func activityError(e error) error {
	if e == nil || errors.Is(e, ErrUnavailable) || errors.Is(e, context.Canceled) || errors.Is(e, context.DeadlineExceeded) {
		return e
	}
	var b *Blocker
	if errors.As(e, &b) {
		return temporal.NewNonRetryableApplicationError(b.Message, b.Code, e, b)
	}
	return e
}
