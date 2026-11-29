// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package holdingsops

import (
	"context"
	"errors"
	"time"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/api/workflowservice/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
)

// PublicationDispatchStore is additive to the published Store contract. Recovery
// uses existing publication_pending rows; no new operation/model/schema state.
type PublicationDispatchStore interface {
	PendingOutbox(context.Context, string, int) ([]DispatchRef, error)
	PendingPublications(context.Context, string, int) ([]DispatchRef, error)
	PublicationDispatchHistory(context.Context, Scope, string) (PublicationDispatchHistory, error)
	MarkDispatched(context.Context, DispatchRef, string) error
}

// PublicationDispatchHistory reads existing retained admission/checkpoint evidence.
// It is internal composition state, not a producer wire field or a new journal.
type PublicationDispatchHistory struct {
	WorkflowID           string
	DispatchAcknowledged bool
	PublicationStarted   bool
}
type PublicationTemporalClient interface {
	DescribeWorkflowExecution(context.Context, string, string) (*workflowservice.DescribeWorkflowExecutionResponse, error)
	GetWorkflow(context.Context, string, string) client.WorkflowRun
	SignalWorkflow(context.Context, string, string, string, interface{}) error
	SignalWithStartWorkflow(context.Context, string, string, interface{}, client.StartWorkflowOptions, interface{}, ...interface{}) (client.WorkflowRun, error)
}
type PublicationDispatchConfig struct {
	TaskQueue       string
	RecoveryBackoff time.Duration
	Clock           func() time.Time
}
type PublicationDispatcher struct {
	store    PublicationDispatchStore
	client   PublicationTemporalClient
	services map[Scope]*Service
	queue    string
	backoff  time.Duration
	now      func() time.Time
	gate     chan struct{}
}
type PublicationDispatchOutcome struct {
	OperationID  string `json:"operation_id"`
	WorkflowID   string `json:"workflow_id,omitempty"`
	State        string `json:"state"` // accepted | running | blocked | deferred | unavailable
	Code         string `json:"code,omitempty"`
	BlockedPhase string `json:"blocked_phase,omitempty"`
}
type PublicationRecoveryPage struct {
	Outcomes             []PublicationDispatchOutcome `json:"outcomes"`
	NextAfterOperationID string                       `json:"next_after_operation_id,omitempty"`
}

// NewPublicationDispatcher accepts the existing Temporal client/pool-bound store
// and fixed producer Services. The starter does not need an ELT writer credential.
// It opens no listener, creates no worker and starts no polling goroutine.
func NewPublicationDispatcher(store PublicationDispatchStore, temporalClient PublicationTemporalClient, services []*Service, cfg PublicationDispatchConfig) (*PublicationDispatcher, error) {
	if store == nil || temporalClient == nil || !validText(cfg.TaskQueue, 256) {
		return nil, ErrInvalid
	}
	if len(services) == 0 || len(services) > 256 {
		return nil, ErrScope
	}
	bound := map[Scope]*Service{}
	for _, service := range services {
		if service == nil {
			return nil, ErrUnavailable
		}
		scope := service.authority.scope
		if scope.Owner == "" || scope.Producer == "" {
			return nil, ErrScope
		}
		if _, exists := bound[scope]; exists {
			return nil, ErrConflict
		}
		bound[scope] = service
	}
	if cfg.RecoveryBackoff == 0 {
		cfg.RecoveryBackoff = time.Minute
	}
	if cfg.RecoveryBackoff < 5*time.Second || cfg.RecoveryBackoff > time.Hour {
		return nil, ErrInvalid
	}
	if cfg.Clock == nil {
		cfg.Clock = time.Now
	}
	return &PublicationDispatcher{store: store, client: temporalClient, services: bound, queue: cfg.TaskQueue, backoff: cfg.RecoveryBackoff, now: cfg.Clock, gate: make(chan struct{}, 1)}, nil
}

// PublicationWorkflowID is stable for one trusted operation and does not expose
// owner/producer text in the identifier. Reuse never authorizes a provider effect.
func PublicationWorkflowID(ref PublicationOperationRef) (string, error) {
	if !validPublicationOperation(ref) {
		return "", ErrInvalid
	}
	digest, e := HashJSON(struct {
		Version     string
		OperationID string
		Scope       Scope
	}{ContractVersion, ref.OperationID, ref.Scope})
	if e != nil {
		return "", e
	}
	return "holdings-publication-" + digest, nil
}

// DispatchPending keyset-pages the producer outbox. Every examined row advances
// traversal, including a blocked or unreadable row; its durable flag stays intact.
// Query/context failures are page-global and retain the last examined cursor.
func (d *PublicationDispatcher) DispatchPending(parent context.Context, afterOperationID string, limit int) (PublicationRecoveryPage, error) {
	if d == nil {
		return PublicationRecoveryPage{}, ErrUnavailable
	}
	ctx, cancel := context.WithTimeout(parent, 30*time.Second)
	defer cancel()
	refs, e := d.store.PendingOutbox(ctx, afterOperationID, limit)
	if e != nil {
		return PublicationRecoveryPage{NextAfterOperationID: afterOperationID}, e
	}
	return d.dispatchPage(ctx, refs, afterOperationID, limit, false)
}

// RecoverPending scans durable event rows independently of dispatch flags.
// The caller retains the keyset cursor across bounded polling calls, then starts
// a fresh pass at "". Blocked rows cannot starve later rows in the same pass.
func (d *PublicationDispatcher) RecoverPending(parent context.Context, afterOperationID string, limit int) (PublicationRecoveryPage, error) {
	if d == nil {
		return PublicationRecoveryPage{}, ErrUnavailable
	}
	ctx, cancel := context.WithTimeout(parent, 30*time.Second)
	defer cancel()
	refs, e := d.store.PendingPublications(ctx, afterOperationID, limit)
	if e != nil {
		return PublicationRecoveryPage{NextAfterOperationID: afterOperationID}, e
	}
	return d.dispatchPage(ctx, refs, afterOperationID, limit, true)
}

func (d *PublicationDispatcher) dispatchPage(ctx context.Context, refs []DispatchRef, afterOperationID string, limit int, recovery bool) (PublicationRecoveryPage, error) {
	page := PublicationRecoveryPage{Outcomes: []PublicationDispatchOutcome{}, NextAfterOperationID: afterOperationID}
	for _, ref := range refs {
		if ctx.Err() != nil {
			return page, ctx.Err()
		}
		result := d.dispatch(ctx, ref, recovery, false)
		// A cancelled scan has not established a per-row outcome to advance past.
		// An ordinary per-row unavailable does not imply the whole dependency is down.
		if ctx.Err() != nil && result.State == "unavailable" {
			return page, ctx.Err()
		}
		page.Outcomes = append(page.Outcomes, result)
		page.NextAfterOperationID = ref.OperationID
	}
	if ctx.Err() != nil {
		return page, ctx.Err()
	}
	if len(refs) < limit {
		page.NextAfterOperationID = ""
	}
	return page, nil
}

// RecoverOperation is an explicit trusted repair action after an underlying
// validation/auth/scope issue or intentional cancellation has been resolved.
// It is not exposed by the producer HTTP adapter and cannot run a provider action.
func (d *PublicationDispatcher) RecoverOperation(ctx context.Context, ref PublicationOperationRef) (PublicationDispatchOutcome, error) {
	if d == nil {
		return PublicationDispatchOutcome{}, ErrUnavailable
	}
	if !validPublicationOperation(ref) {
		return PublicationDispatchOutcome{}, ErrInvalid
	}
	service, found := d.services[ref.Scope]
	if !found {
		return PublicationDispatchOutcome{}, ErrScope
	}
	op, e := service.Read(ctx, ref.OperationID)
	if e != nil {
		return PublicationDispatchOutcome{}, e
	}
	if op.Scope != ref.Scope || op.Fingerprint != ref.Fingerprint || op.DispatchVersion < 1 {
		return PublicationDispatchOutcome{}, ErrConflict
	}
	return d.dispatch(ctx, DispatchRef{OperationID: op.OperationID, Scope: op.Scope, DispatchVersion: op.DispatchVersion}, false, true), nil
}

func publicationDispatchError(out PublicationDispatchOutcome, e error) PublicationDispatchOutcome {
	code, retryable := publicationClassification(e)
	out.State, out.Code = "blocked", code
	if retryable {
		out.State = "unavailable"
	}
	return out
}

func (d *PublicationDispatcher) dispatch(parent context.Context, pending DispatchRef, recovery, force bool) PublicationDispatchOutcome {
	out := PublicationDispatchOutcome{OperationID: pending.OperationID}
	// One instance serializes normal dispatch, automatic recovery and trusted repair.
	// Cross-process ownership remains the existing starter's composition responsibility.
	if d.gate == nil {
		return publicationDispatchError(out, ErrUnavailable)
	}
	select {
	case d.gate <- struct{}{}:
		defer func() { <-d.gate }()
	case <-parent.Done():
		return publicationDispatchError(out, parent.Err())
	}
	if parent.Err() != nil {
		return publicationDispatchError(out, parent.Err())
	}
	ctx, cancel := context.WithTimeout(parent, 15*time.Second)
	defer cancel()
	service, found := d.services[pending.Scope]
	if !found {
		return publicationDispatchError(out, ErrScope)
	}
	op, e := service.Read(ctx, pending.OperationID)
	if e != nil {
		return publicationDispatchError(out, e)
	}
	if op.Scope != pending.Scope || pending.DispatchVersion < 1 || pending.DispatchVersion > op.DispatchVersion {
		return publicationDispatchError(out, ErrConflict)
	}
	ref := PublicationOperationRef{OperationID: op.OperationID, Fingerprint: op.Fingerprint, Scope: op.Scope}
	out.WorkflowID, e = PublicationWorkflowID(ref)
	if e != nil {
		return publicationDispatchError(out, e)
	}

	description, e := d.client.DescribeWorkflowExecution(ctx, out.WorkflowID, "")
	var missing *serviceerror.NotFound
	if e != nil && !errors.As(e, &missing) {
		return publicationDispatchError(out, ErrUnavailable)
	}
	if errors.As(e, &missing) {
		// Temporal may have removed a deliberately stopped/blocked execution after
		// retention. Its absence cannot erase a durable prior dispatch/checkpoint.
		history, readErr := d.store.PublicationDispatchHistory(ctx, pending.Scope, op.OperationID)
		if readErr != nil {
			return publicationDispatchError(out, readErr)
		}
		if history.WorkflowID != "" && history.WorkflowID != out.WorkflowID {
			return publicationDispatchError(out, ErrConflict)
		}
		if !force && (history.WorkflowID != "" || history.DispatchAcknowledged || history.PublicationStarted) {
			out.State, out.Code = "blocked", "workflow_history_unavailable"
			return out
		}
		// No retained evidence means an unacknowledged dispatch, not proof that
		// Temporal never accepted an earlier request. An accepted start whose reply
		// and every checkpoint were lost cannot be distinguished with existing rows.
	}
	if e == nil {
		if description == nil || description.WorkflowExecutionInfo == nil {
			return publicationDispatchError(out, ErrUnavailable)
		}
		info := description.WorkflowExecutionInfo
		if info.Execution == nil || info.Execution.WorkflowId != out.WorkflowID || info.Execution.RunId == "" ||
			info.Type == nil || info.Type.Name != PublicationWorkflowName {
			return publicationDispatchError(out, ErrConflict)
		}
		switch info.Status {
		case enums.WORKFLOW_EXECUTION_STATUS_RUNNING:
			if recovery && !force {
				out.State = "running" // Temporal already owns worker/process restart recovery.
				return out
			}
			// Target this running run, so an intentional cancellation racing this
			// call is not silently converted into a new execution.
			e = d.client.SignalWorkflow(ctx, out.WorkflowID, info.Execution.RunId, PublicationWakeSignal, PublicationWake{Operation: ref, DispatchVersion: pending.DispatchVersion})
			if e != nil {
				return publicationDispatchError(out, ErrUnavailable)
			}
			return d.acknowledge(ctx, pending, out)
		case enums.WORKFLOW_EXECUTION_STATUS_COMPLETED:
			var prior PublicationRunResult
			e = d.client.GetWorkflow(ctx, out.WorkflowID, info.Execution.RunId).GetWithOptions(ctx, &prior, client.WorkflowRunGetOptions{DisableFollowingRuns: true})
			if e != nil {
				return publicationDispatchError(out, ErrUnavailable)
			}
			if prior.Operation != ref {
				return publicationDispatchError(out, ErrConflict)
			}
			if prior.State == "blocked" && !force {
				if !codePattern.MatchString(prior.Code) {
					return publicationDispatchError(out, ErrUnavailable)
				}
				out.State, out.Code, out.BlockedPhase = "blocked", prior.Code, prior.BlockedPhase
				return out
			}
			if prior.State != "caught_up" && prior.State != "blocked" {
				return publicationDispatchError(out, ErrUnavailable)
			}
		case enums.WORKFLOW_EXECUTION_STATUS_CANCELED, enums.WORKFLOW_EXECUTION_STATUS_TERMINATED:
			if !force {
				out.State, out.Code = "blocked", "workflow_stopped"
				return out
			}
		case enums.WORKFLOW_EXECUTION_STATUS_FAILED:
			if !force {
				failure := d.client.GetWorkflow(ctx, out.WorkflowID, info.Execution.RunId).GetWithOptions(ctx, nil, client.WorkflowRunGetOptions{DisableFollowingRuns: true})
				var application *temporal.ApplicationError
				if !errors.As(failure, &application) || application.Type() != PublicationTransientErrorType || application.NonRetryable() {
					out.State, out.Code = "blocked", "workflow_failed"
					return out
				}
				if info.CloseTime == nil {
					return publicationDispatchError(out, ErrUnavailable)
				}
				if d.now().Before(info.CloseTime.AsTime().Add(d.backoff)) {
					out.State, out.Code = "deferred", "recovery_backoff"
					return out
				}
			}
		case enums.WORKFLOW_EXECUTION_STATUS_TIMED_OUT:
			if !force {
				if info.CloseTime == nil {
					return publicationDispatchError(out, ErrUnavailable)
				}
				if d.now().Before(info.CloseTime.AsTime().Add(d.backoff)) {
					out.State, out.Code = "deferred", "recovery_backoff"
					return out
				}
			}
		case enums.WORKFLOW_EXECUTION_STATUS_CONTINUED_AS_NEW:
			out.State, out.Code = "deferred", "continued_as_new"
			return out
		default:
			return publicationDispatchError(out, ErrUnavailable)
		}
	}

	// Atomic signal-or-start with a stable ID prevents parallel publication runs.
	// AllowDuplicate deliberately permits later committed events after a caught-up run.
	run, e := d.client.SignalWithStartWorkflow(ctx, out.WorkflowID, PublicationWakeSignal,
		PublicationWake{Operation: ref, DispatchVersion: pending.DispatchVersion},
		client.StartWorkflowOptions{
			ID: out.WorkflowID, TaskQueue: d.queue,
			WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
			WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
			RetryPolicy:              &temporal.RetryPolicy{InitialInterval: 5 * time.Second, BackoffCoefficient: 2, MaximumInterval: time.Minute, MaximumAttempts: 3},
		},
		PublicationWorkflowName, PublicationRunInput{Operation: ref, AfterSequence: 0, DispatchVersion: pending.DispatchVersion})
	if e != nil || run == nil || run.GetID() != out.WorkflowID || run.GetRunID() == "" {
		return publicationDispatchError(out, ErrUnavailable)
	}
	return d.acknowledge(ctx, pending, out)
}

func (d *PublicationDispatcher) acknowledge(ctx context.Context, pending DispatchRef, out PublicationDispatchOutcome) PublicationDispatchOutcome {
	// This is always after Temporal accepted delivery. A newer committed version
	// defeats the CAS and remains pending; event publication flags are never cleared here.
	e := d.store.MarkDispatched(ctx, pending, out.WorkflowID)
	if e != nil {
		if errors.Is(e, ErrConflict) {
			out.State, out.Code = "accepted", "newer_dispatch_pending"
			return out
		}
		return publicationDispatchError(out, e)
	}
	out.State, out.Code = "accepted", ""
	return out
}
