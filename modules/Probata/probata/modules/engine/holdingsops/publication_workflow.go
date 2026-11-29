// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package holdingsops

import (
	"context"
	"errors"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	PublicationWorkflowName       = "HoldingsOperationPublicationWorkflow"
	PublicationWakeSignal         = "holdings_publication_committed"
	PublicationScanActivity       = "holdings_publication_scan"
	PublicationNormalizeActivity  = "holdings_publication_normalize"
	PublicationImportActivity     = "holdings_publication_import"
	PublicationProjectActivity    = "holdings_publication_project"
	PublicationTransientErrorType = "HoldingsPublicationTransient"
	publicationPermanentErrorType = "HoldingsPublicationBlocked"
)

type PublicationRunInput struct {
	Operation       PublicationOperationRef `json:"operation"`
	AfterSequence   int64                   `json:"after_sequence"`
	DispatchVersion int64                   `json:"dispatch_version"`
}
type PublicationWake struct {
	Operation       PublicationOperationRef `json:"operation"`
	DispatchVersion int64                   `json:"dispatch_version"`
}

// PublicationRunResult describes this publication pass, not the provider operation.
// A blocked pass is explicit durable output; normal polling must not restart it.
type PublicationRunResult struct {
	Operation       PublicationOperationRef `json:"operation"`
	State           string                  `json:"state"` // caught_up | blocked
	ThroughSequence int64                   `json:"through_sequence"`
	BlockedPhase    string                  `json:"blocked_phase,omitempty"`
	BlockedEvent    *PublicationEventRef    `json:"blocked_event,omitempty"`
	Code            string                  `json:"code,omitempty"`
}
type publicationProblem struct {
	Code string `json:"code"`
}

// PublicationRegistrar is the same explicit SDK registration subset used by placement.
type PublicationRegistrar interface {
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// RegisterPublication configures the existing worker; it starts no workflow or I/O.
func RegisterPublication(r PublicationRegistrar, worker *PublicationWorker) error {
	if r == nil || worker == nil {
		return ErrInvalid
	}
	a := &publicationTemporalActivities{worker: worker}
	r.RegisterWorkflowWithOptions(PublicationWorkflow, workflow.RegisterOptions{Name: PublicationWorkflowName})
	r.RegisterActivityWithOptions(a.Scan, activity.RegisterOptions{Name: PublicationScanActivity})
	r.RegisterActivityWithOptions(a.Normalize, activity.RegisterOptions{Name: PublicationNormalizeActivity})
	r.RegisterActivityWithOptions(a.Import, activity.RegisterOptions{Name: PublicationImportActivity})
	r.RegisterActivityWithOptions(a.Project, activity.RegisterOptions{Name: PublicationProjectActivity})
	return nil
}

type publicationTemporalActivities struct{ worker *PublicationWorker }

func (a *publicationTemporalActivities) Scan(ctx context.Context, in PublicationScanRequest) (PublicationPage, error) {
	out, e := a.worker.Scan(ctx, in)
	return out, publicationActivityError(e)
}
func (a *publicationTemporalActivities) Normalize(ctx context.Context, in PublicationEventRef) (PublicationEventRef, error) {
	out, e := a.worker.Normalize(ctx, in)
	return out, publicationActivityError(e)
}
func (a *publicationTemporalActivities) Import(ctx context.Context, in PublicationEventRef) (PublicationEventRef, error) {
	out, e := a.worker.Import(ctx, in)
	return out, publicationActivityError(e)
}
func (a *publicationTemporalActivities) Project(ctx context.Context, in PublicationEventRef) (PublicationEventRef, error) {
	out, e := a.worker.Project(ctx, in)
	return out, publicationActivityError(e)
}
func publicationClassification(e error) (string, bool) {
	var failure *PublicationFailure
	if errors.As(e, &failure) {
		return failure.Code, failure.Retryable
	}
	switch {
	case errors.Is(e, ErrInvalid):
		return "invalid_event", false
	case errors.Is(e, ErrScope):
		return "forbidden", false
	case errors.Is(e, ErrNotFound):
		return "not_found", false
	case errors.Is(e, ErrConflict):
		return "conflict", false
	case errors.Is(e, ErrUnsupportedCoverage):
		return "unsupported_capability", false
	default:
		return "unavailable", true
	}
}
func publicationActivityError(e error) error {
	if e == nil || errors.Is(e, context.Canceled) {
		return e
	}
	code, retryable := publicationClassification(e)
	if retryable {
		return temporal.NewApplicationError("publication dependency unavailable", PublicationTransientErrorType, publicationProblem{Code: code})
	}
	return temporal.NewNonRetryableApplicationError("publication requires reconciliation", publicationPermanentErrorType, nil, publicationProblem{Code: code})
}
func publicationWorkflowFailure(in PublicationRunInput, cursor int64, phase string, ref *PublicationEventRef, e error) (PublicationRunResult, error) {
	if temporal.IsCanceledError(e) {
		return PublicationRunResult{}, e
	}
	var application *temporal.ApplicationError
	if errors.As(e, &application) && application.Type() == publicationPermanentErrorType {
		problem := publicationProblem{Code: "unavailable"}
		if application.HasDetails() {
			if application.Details(&problem) != nil || !codePattern.MatchString(problem.Code) {
				problem.Code = "unavailable"
			}
		}
		return PublicationRunResult{Operation: in.Operation, State: "blocked", ThroughSequence: cursor, BlockedPhase: phase, BlockedEvent: ref, Code: problem.Code}, nil
	}
	// No raw dependency error is placed into workflow history.
	return PublicationRunResult{}, temporal.NewApplicationError("publication dependency unavailable", PublicationTransientErrorType)
}

// PublicationWorkflow orchestrates only references to committed events.
// Activities independently reload/save all event and normalization metadata in PostgreSQL.
// No provider mutation, source bytes, normalized bodies or credentials enter its history.
func PublicationWorkflow(ctx workflow.Context, in PublicationRunInput) (PublicationRunResult, error) {
	if !validPublicationOperation(in.Operation) || in.AfterSequence < 0 || in.DispatchVersion < 1 {
		return PublicationRunResult{Operation: in.Operation, State: "blocked", BlockedPhase: "scan", Code: "invalid_event"}, nil
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout:    2 * time.Minute,
		ScheduleToCloseTimeout: 10 * time.Minute,
		RetryPolicy:            &temporal.RetryPolicy{InitialInterval: 2 * time.Second, BackoffCoefficient: 2, MaximumInterval: 30 * time.Second, MaximumAttempts: 5},
	})
	wakeups := workflow.GetSignalChannel(ctx, PublicationWakeSignal)
	seenVersion := in.DispatchVersion
	drain := func() bool {
		changed := false
		var wake PublicationWake
		for wakeups.ReceiveAsync(&wake) {
			if wake.Operation == in.Operation && wake.DispatchVersion > seenVersion {
				seenVersion = wake.DispatchVersion
				changed = true
			}
		}
		return changed
	}
	cursor, pages := in.AfterSequence, 0
	for {
		drain()
		var page PublicationPage
		e := workflow.ExecuteActivity(ctx, PublicationScanActivity, PublicationScanRequest{Operation: in.Operation, AfterSequence: cursor}).Get(ctx, &page)
		if e != nil {
			return publicationWorkflowFailure(in, cursor, "scan", nil, e)
		}
		if page.ThroughSequence < cursor || page.ThroughSequence > page.LastEventSequence || len(page.Events) > PublicationPageSize {
			return PublicationRunResult{Operation: in.Operation, State: "blocked", ThroughSequence: cursor, BlockedPhase: "scan", Code: "invalid_event"}, nil
		}
		for _, ref := range page.Events {
			if ref.Operation != in.Operation || ref.Sequence <= cursor || ref.Sequence > page.ThroughSequence {
				return PublicationRunResult{Operation: in.Operation, State: "blocked", ThroughSequence: cursor, BlockedPhase: "scan", Code: "invalid_event"}, nil
			}
			for _, phase := range []struct{ name, activity string }{
				{"normalize", PublicationNormalizeActivity}, {"import", PublicationImportActivity}, {"project", PublicationProjectActivity},
			} {
				if e := workflow.ExecuteActivity(ctx, phase.activity, ref).Get(ctx, nil); e != nil {
					event := ref
					return publicationWorkflowFailure(in, cursor, phase.name, &event, e)
				}
			}
		}
		cursor = page.ThroughSequence
		pages++
		changed := drain()
		if cursor >= page.LastEventSequence && !changed {
			return PublicationRunResult{Operation: in.Operation, State: "caught_up", ThroughSequence: cursor}, nil
		}
		if pages >= 8 {
			// A fresh run scans the durable rows after this completed cursor, so an
			// in-flight wake signal cannot be the sole record of outstanding work.
			next := PublicationRunInput{Operation: in.Operation, AfterSequence: cursor, DispatchVersion: seenVersion}
			return PublicationRunResult{}, workflow.NewContinueAsNewError(ctx, PublicationWorkflowName, next)
		}
	}
}
