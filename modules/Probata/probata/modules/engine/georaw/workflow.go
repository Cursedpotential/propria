package georaw

import (
	"errors"
	"fmt"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// Resource budgets bound individual operations/history, never source membership.
const (
	maxBatchesPerRun        = 128
	queueWaitBudget         = 2 * time.Minute
	shortOperationBudget    = 2 * time.Minute
	shortRetryBudget        = 15 * time.Minute
	streamOperationBudget   = 30 * time.Minute
	streamRetryBudget       = 2 * time.Hour
	streamHeartbeatBudget   = 45 * time.Second
	initialRetryInterval    = time.Second
	maximumRetryInterval    = 30 * time.Second
	maximumActivityAttempts = 3
)

func activityOptions(queue string, long bool) workflow.ActivityOptions {
	options := workflow.ActivityOptions{
		TaskQueue:              queue,
		ScheduleToStartTimeout: queueWaitBudget,
		StartToCloseTimeout:    shortOperationBudget,
		ScheduleToCloseTimeout: shortRetryBudget,
		WaitForCancellation:    true,
		RetryPolicy: &temporal.RetryPolicy{
			InitialInterval:    initialRetryInterval,
			BackoffCoefficient: 2,
			MaximumInterval:    maximumRetryInterval,
			MaximumAttempts:    maximumActivityAttempts,
		},
	}
	if long {
		options.StartToCloseTimeout = streamOperationBudget
		options.ScheduleToCloseTimeout = streamRetryBudget
		options.HeartbeatTimeout = streamHeartbeatBudget
	}
	return options
}

// Workflow inspects or flattens one explicitly selected immutable original.
// Inputs: existing numeric receipt and authorized inspect/ingest command reference.
// Outputs: compact raw-stage progress; source JSON, rows, artifacts and cursors stay external.
// Effects: independent Python Activities on the trusted server-configured queue
// Inspect ends inspected. Explicit ingest ends raw_verified; no derived job is started.
func Workflow(ctx workflow.Context, in Input) (Progress, error) {
	progress := Progress{IngestID: in.IngestID, Mode: in.Mode, State: "running", Stage: "resolving"}
	if err := workflow.SetQueryHandler(ctx, ProgressQuery, func() (Progress, error) {
		return progress.snapshot(), nil
	}); err != nil {
		return progress, err
	}
	if err := in.Validate(); err != nil {
		progress.State, progress.FailureCode = "failed", "invalid_command"
		return progress.snapshot(), temporal.NewNonRetryableApplicationError(err.Error(), "GeoRawCommand", err)
	}
	if workflow.GetInfo(ctx).WorkflowExecution.ID != WorkflowID(in.IngestID) {
		progress.State, progress.FailureCode = "failed", "workflow_identity_mismatch"
		return progress.snapshot(), temporal.NewNonRetryableApplicationError(
			"raw workflow ID must match its numeric receipt", "GeoRawCommand", nil)
	}

	request := ActivityRequest{Input: in}
	activityQueue := in.ActivityTaskQueue
	shortCtx := workflow.WithActivityOptions(ctx, activityOptions(activityQueue, false))
	longCtx := workflow.WithActivityOptions(ctx, activityOptions(activityQueue, true))
	fail := func(code string, cause error) (Progress, error) {
		progress.State, progress.FailureCode = "failed", code
		// A failed resolution returned no authorized fence. It may not alter a
		// receipt owned by somebody else. Resolve records its own safe failure.
		if request.LeaseRef == "" {
			return progress.snapshot(), cause
		}
		cleanupCtx, cancel := workflow.NewDisconnectedContext(ctx)
		defer cancel()
		cleanupCtx = workflow.WithActivityOptions(cleanupCtx, activityOptions(activityQueue, false))
		var finished CompleteResult
		finalizeErr := workflow.ExecuteActivity(cleanupCtx, CompleteReceiptActivity, CompleteRequest{
			ActivityRequest: request, Outcome: "failed", FailureCode: code,
		}).Get(cleanupCtx, &finished)
		if finalizeErr != nil {
			cause = errors.Join(cause, fmt.Errorf("raw failure receipt could not be saved: %w", finalizeErr))
		} else if finished.IngestID != in.IngestID || finished.Status != "failed" {
			cause = errors.Join(cause, errors.New("raw failure finalizer returned an incompatible receipt"))
		}
		return progress.snapshot(), cause
	}

	var resolved ResolveResult
	if err := workflow.ExecuteActivity(shortCtx, ResolveSourceActivity, request).Get(ctx, &resolved); err != nil {
		return fail("resolve_source_failed", err)
	}
	if err := validateResolved(in, resolved); err != nil {
		return fail("invalid_source_receipt", err)
	}
	progress.Rows, progress.Batches = resolved.Rows, resolved.Batches
	progress.ScannedBytes, progress.SizeBytes = resolved.ScannedBytes, resolved.SizeBytes
	progress.RowsTotal, progress.InspectionRef = resolved.RowsTotal, resolved.InspectionRef
	if resolved.Status == "complete" {
		if in.Mode == ModeInspect {
			progress.State, progress.Stage = "inspected", "inspected"
		} else {
			progress.State, progress.Stage = "raw_verified", "raw_verified"
		}
		return progress.snapshot(), nil
	}
	request.LeaseRef = resolved.LeaseRef

	progress.Stage = "hashing_original"
	var hashed HashResult
	if err := workflow.ExecuteActivity(longCtx, HashOriginalActivity, request).Get(ctx, &hashed); err != nil {
		return fail("hash_original_failed", err)
	}
	if hashed.IngestID != in.IngestID || !sha256Hex(hashed.SHA256) || hashed.SizeBytes != progress.SizeBytes {
		return fail("invalid_hash_receipt", errors.New("complete original hash changed source identity or size"))
	}
	progress.SHA256 = hashed.SHA256

	complete := func(outcome, state string) (Progress, error) {
		progress.Stage = "completing_receipt"
		var finished CompleteResult
		if err := workflow.ExecuteActivity(shortCtx, CompleteReceiptActivity, CompleteRequest{
			ActivityRequest: request, Outcome: outcome,
		}).Get(ctx, &finished); err != nil {
			return fail("complete_receipt_failed", err)
		}
		expected := "completed"
		if outcome == "inspected" {
			expected = "inspected"
		}
		if finished.IngestID != in.IngestID || finished.Status != expected ||
			finished.Rows != progress.Rows || finished.Batches != progress.Batches {
			return fail("invalid_completion_receipt", errors.New("final raw receipt changed verified counts or stage"))
		}
		progress.State, progress.Stage = state, state
		return progress.snapshot(), nil
	}

	if in.Mode == ModeInspect {
		progress.Stage = "inspecting_source"
		var inspected InspectResult
		if err := workflow.ExecuteActivity(longCtx, InspectSourceActivity, request).Get(ctx, &inspected); err != nil {
			return fail("inspect_source_failed", err)
		}
		if inspected.IngestID != in.IngestID || inspected.Status != "inspected" ||
			!boundedRef(inspected.InspectionRef) || inspected.SizeBytes != progress.SizeBytes ||
			(inspected.RowsTotal != nil && *inspected.RowsTotal < 0) ||
			progress.Rows != 0 || progress.Batches != 0 {
			return fail("invalid_inspection_receipt", errors.New("source inspection changed identity or claimed raw rows"))
		}
		progress.InspectionRef, progress.RowsTotal = inspected.InspectionRef, inspected.RowsTotal
		return complete("inspected", "inspected")
	}

	verify := func(batch BatchRef) (bool, error) {
		progress.Stage = "verifying_batch"
		var verified VerifyResult
		if err := workflow.ExecuteActivity(longCtx, VerifyBatchActivity, BatchRequest{
			ActivityRequest: request, Batch: batch,
		}).Get(ctx, &verified); err != nil {
			return false, err
		}
		if err := validateVerified(in, batch, progress, verified); err != nil {
			return false, err
		}
		progress.Rows, progress.Batches = verified.Rows, verified.Batches
		progress.ScannedBytes, progress.LastBatchID = verified.ScannedBytes, verified.BatchID
		if verified.RowsTotal != nil {
			progress.RowsTotal = verified.RowsTotal
		}
		if verified.Done {
			// EOF and full independent coverage establish the actual total. A
			// byte percentage or an older source's total never supplies it.
			total := verified.Rows
			progress.RowsTotal = &total
		}
		return verified.Done, nil
	}
	shouldContinue := func(batches int) bool {
		return batches >= maxBatchesPerRun || workflow.GetInfo(ctx).GetContinueAsNewSuggested()
	}

	batchesThisRun := 0
	// A write can finish immediately before a worker/network failure. Never
	// parse the next page until its saved pending batch has passed readback.
	if resolved.PendingBatch != nil {
		done, err := verify(*resolved.PendingBatch)
		if err != nil {
			return fail("verify_pending_batch_failed", err)
		}
		batchesThisRun++
		if done {
			return complete("success", "raw_verified")
		}
	}

	for {
		if shouldContinue(batchesThisRun) {
			progress.Stage = "continuing"
			// Resolve in the next run reconstructs the committed cursor/counts
			// and rotates the fenced lease. There are no in-flight Activities.
			return progress.snapshot(), workflow.NewContinueAsNewError(ctx, WorkflowName, in)
		}
		progress.Stage = "parsing_batch"
		var parsed ParseResult
		if err := workflow.ExecuteActivity(longCtx, ParseBatchActivity, request).Get(ctx, &parsed); err != nil {
			return fail("parse_batch_failed", err)
		}
		if parsed.IngestID != in.IngestID {
			return fail("invalid_parse_receipt", errors.New("parser returned another receipt"))
		}
		if parsed.Batch == nil {
			if !parsed.Done {
				return fail("invalid_parse_receipt", errors.New("parser returned neither an artifact nor established EOF"))
			}
			// The server finalizer independently requires full original coverage
			// and no pending rows/cursor; this is not a count-only completion.
			if progress.ScannedBytes != progress.SizeBytes ||
				(progress.RowsTotal != nil && progress.Rows != *progress.RowsTotal) {
				return fail("incomplete_raw_coverage", errors.New("EOF differs from complete original coverage or the actual row total"))
			}
			total := progress.Rows
			progress.RowsTotal = &total
			return complete("success", "raw_verified")
		}
		batch := *parsed.Batch
		if err := batch.validate(in.IngestID); err != nil {
			return fail("invalid_batch_artifact", err)
		}
		if batch.Done != parsed.Done || (progress.LastBatchID != 0 && batch.BatchID <= progress.LastBatchID) {
			return fail("invalid_batch_artifact", errors.New("parser changed EOF or repeated an already verified batch"))
		}
		progress.Stage = "persisting_batch"
		var persisted PersistResult
		if err := workflow.ExecuteActivity(shortCtx, PersistBatchActivity, BatchRequest{
			ActivityRequest: request, Batch: batch,
		}).Get(ctx, &persisted); err != nil {
			return fail("persist_batch_failed", err)
		}
		if persisted.IngestID != in.IngestID || persisted.Batch != batch {
			return fail("invalid_persist_receipt", errors.New("persistence changed the immutable parser artifact"))
		}
		done, err := verify(batch)
		if err != nil {
			return fail("verify_batch_failed", err)
		}
		batchesThisRun++
		if done {
			return complete("success", "raw_verified")
		}
	}
}
