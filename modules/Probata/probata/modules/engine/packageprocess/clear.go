package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task runclear). Matt, 2026-11-21 01:21: "Clear failed runs on each fail
// until we fucking figure this out. Once we go live, then it needs to be a clean slate."
//
// PackageRunClearWorkflow is the one clear operation for a package run: it stops the run when it is still open
// (cancel_request, then terminate), waits until the run and its /member/N children are closed, deletes what the run
// left as DRAFT through the Python step package_run_clear_step (server/temporal/package_run_clear.py) and records the
// counts in Container Studio's cs_audit (record_container_studio_run_cleared). PackageCleanSlateWorkflow is the go-live
// clean slate over every run. While PROPRIA_CLEAR_FAILED_RUNS is on (the default until go-live), packageProcessReviews
// starts the clear on itself when it closes in any state but completed.

import (
	"context"
	"errors"
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/api/workflowservice/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"

	"github.com/Cursedpotential/probata/engine/caseidentity"
)

// Names of the clear operation. The Platform API's clear route and the agent's clear_run tool start the workflows by
// these names (server/review/clear_routes.py; agent/tools.go).
const (
	PackageRunClearWorkflowName   = "package_run_clear_workflow"
	PackageCleanSlateWorkflowName = "package_clean_slate_workflow"
	RunClearInspectActivityName   = "package_run_clear_inspect_activity"
	RunClearStopActivityName      = "package_run_clear_stop_activity"
	CleanSlateListActivityName    = "package_clean_slate_list_activity"
	// RunClearStepName is the Python step that counts or deletes the drafts (PythonSteps).
	RunClearStepName = "package_run_clear_step"
	// RunClearedAuditActivityName is studioproposal.RunClearedActivity (named here so this package does not import it).
	RunClearedAuditActivityName = "record_container_studio_run_cleared"
	// ClearFailedRunsEnv switches the automatic clear of a run that closed in any state but completed. It is read when
	// the clear runs, never pinned at a run's start; unset means on (Matt 2026-11-21: until go-live). Set it to off at
	// go-live.
	ClearFailedRunsEnv = "PROPRIA_CLEAR_FAILED_RUNS"
	// RunClearWorkflowIDPrefix names the clear of one run: the prefix and the run's workflow ID, so the automatic and
	// a manual clear of one run are the same workflow and never run twice at once.
	RunClearWorkflowIDPrefix = "package-run-clear-"
	// clearFailedChangeID is the GetVersion marker of the automatic clear in packageProcessReviews.
	clearFailedChangeID = "clear-failed-runs"
)

// Closed states of a run as the clear sees them: the run's own package state when Temporal closed it as Completed,
// otherwise Temporal's status in lower case (failed, canceled, terminated, timed_out).
var (
	// toolClearable are the states the agent's clear_run tool may clear: failed or cancelled runs only.
	toolClearable = map[string]bool{StateFailed: true, StateCancelled: true, "canceled": true, "terminated": true, "timed_out": true}
	// clearWait bounds each wait for a run to close after a cancel_request or a terminate.
	clearWait = 2 * time.Minute
)

// RunClearWorkflowID is the workflow ID of the clear of one package run (dry runs get their own, reusable ID).
// Inputs: the run's workflow ID and whether it is a dry run. Outputs: the ID. Effects: none.
func RunClearWorkflowID(runID string, dryRun bool) string {
	if dryRun {
		return RunClearWorkflowIDPrefix + "dry-" + runID
	}
	return RunClearWorkflowIDPrefix + runID
}

// ClearFailedRunsOn reports whether the automatic clear is switched on: anything but off, false, 0 or no is on.
// Inputs: the variable's value. Outputs: the switch. Effects: none.
func ClearFailedRunsOn(value string) bool {
	switch strings.ToLower(strings.TrimSpace(value)) {
	case "off", "false", "0", "no":
		return false
	}
	return true
}

// ClearRequest is the clear workflow's input.
// WorkflowID is the package run (package-process-...). DryRun counts and deletes nothing. AllowOpen lets the clear
// stop a run that is still open or that closed in any state but completed: only Matt's owner-checked route sets it;
// the agent's clear_run tool never does, so the tool clears only failed or cancelled runs. Auto is the run's own
// clear at its close: it waits for the run to close instead of stopping it and does nothing while
// PROPRIA_CLEAR_FAILED_RUNS is off. Actor and Reason go to the audit line.
type ClearRequest struct {
	WorkflowID string `json:"workflow_id"`
	DryRun     bool   `json:"dry_run"`
	AllowOpen  bool   `json:"allow_open,omitempty"`
	Auto       bool   `json:"auto,omitempty"`
	Actor      string `json:"actor"`
	Reason     string `json:"reason,omitempty"`
}

// ClearFile is one file of the run whose drafts the step looks at.
type ClearFile struct {
	FileKey      string `json:"file_key"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	GenerationID string `json:"generation_id"`
}

// ClearInspection is what the inspect Activity found about the run.
// Status is the run's closed state (see the package comment) or running; Open is true while Temporal has it running.
// Protected lists the generation IDs another open package run names, which the clear must keep. FlagOn is
// PROPRIA_CLEAR_FAILED_RUNS as the worker reads it now.
type ClearInspection struct {
	WorkflowID    string      `json:"workflow_id"`
	Status        string      `json:"status"`
	Open          bool        `json:"open"`
	PackageID     string      `json:"package_id"`
	MatterID      string      `json:"matter_id"`
	PlatformStore string      `json:"platform_store"`
	Files         []ClearFile `json:"files"`
	Protected     []string    `json:"protected_generation_ids"`
	FlagOn        bool        `json:"flag_on"`
	// Members is how many /member/N children the run has (its progress members), so the clear can wait for each.
	Members int `json:"members"`
}

// StopRequest asks the stop Activity to end one open run: WaitOnly waits for it to close by itself (the automatic
// clear, started by the run as it returns); otherwise it sends cancel_request and then terminates.
type StopRequest struct {
	WorkflowID string `json:"workflow_id"`
	Reason     string `json:"reason"`
	WaitOnly   bool   `json:"wait_only,omitempty"`
	// Members is the run's member count: the stop waits until each /member/N child is closed (or unknown to Temporal).
	Members int `json:"members,omitempty"`
}

// StopResult says how the run ended: closed_by_itself, cancelled, terminated or already_closed.
type StopResult struct {
	Outcome string `json:"outcome"`
}

// ClearStepRequest is the Python step's input (server/temporal/package_run_clear.py validate()).
type ClearStepRequest struct {
	Mode          string      `json:"mode"`
	DryRun        bool        `json:"dry_run"`
	PlatformStore string      `json:"platform_store"`
	MatterID      string      `json:"matter_id"`
	WorkflowID    string      `json:"workflow_id,omitempty"`
	PackageID     string      `json:"package_id,omitempty"`
	Files         []ClearFile `json:"files,omitempty"`
	Protected     []string    `json:"protected_generation_ids"`
}

// ClearResult is the clear workflow's answer: Outcome is cleared, dry_run, refused or skipped (Reason says why);
// Step is the Python step's answer (tables: counts by table; kept: what was left and why); Audit is the cs_audit
// write's answer (or AuditError).
type ClearResult struct {
	WorkflowID string          `json:"workflow_id"`
	PackageID  string          `json:"package_id,omitempty"`
	RunStatus  string          `json:"run_status,omitempty"`
	Outcome    string          `json:"outcome"`
	Reason     string          `json:"reason,omitempty"`
	Stopped    string          `json:"stopped,omitempty"`
	Step       map[string]any  `json:"step,omitempty"`
	Audit      map[string]any  `json:"audit,omitempty"`
	AuditError string          `json:"audit_error,omitempty"`
	Inspection ClearInspection `json:"-"`
}

// clearGate decides whether a clear may go on. Inputs: the request and the inspection. Outputs: "" to go on, or the
// reason it is refused or skipped, and which. Effects: none.
func clearGate(in ClearRequest, found ClearInspection) (outcome, reason string) {
	switch {
	case in.Auto && !found.FlagOn:
		return "skipped", ClearFailedRunsEnv + " is off: failed runs are kept"
	case found.Status == StateCompleted:
		return "refused", "the run completed; a completed run is not cleared (the go-live clean slate covers it)"
	case in.Auto:
		return "", ""
	case in.AllowOpen:
		return "", ""
	case found.Open:
		return "refused", "the run is still open; clear_run clears only failed or cancelled runs (Matt's clear route can stop a waiting run)"
	case !toolClearable[found.Status]:
		return "refused", "the run closed as " + found.Status + "; clear_run clears only failed or cancelled runs"
	}
	return "", ""
}

// clearActivityOptions bounds the inspect and audit Activities; the step and the stop get longer budgets.
var clearActivityOptions = workflow.ActivityOptions{StartToCloseTimeout: 5 * time.Minute, HeartbeatTimeout: time.Minute,
	RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 5,
		NonRetryableErrorTypes: []string{"RunClearInvalid", "RunClearNotFound", "PackageRunClearInvalid", "PackageRunClearUnconfigured"}}}

// PackageRunClearWorkflow clears what one package run left as DRAFT (the clear operation; Matt 2026-11-21 01:21).
// Inputs: a ClearRequest. Outputs: a ClearResult. Effects: package_run_clear_inspect_activity (describe, progress,
// start input, other open runs); unless refused or a dry run, package_run_clear_stop_activity (an open run gets
// cancel_request, then terminate; the automatic clear only waits), a second inspection, package_run_clear_step
// (one SurrealDB transaction deleting the run's unpublished context_record, context_generation and package_chunk_plan
// rows, keeping every generation a catalog version publishes or another open run names; and the run's
// intake.package_process_receipt row) and record_container_studio_run_cleared (one cs_audit line with the counts by
// table). A dry run counts with the same step and deletes nothing. Never touches originals, published data,
// context_source, Container Studio membership or Matt's stored decisions. Idempotent: a second clear finds nothing
// and deletes nothing. Gates (clearGate): a completed run is never cleared; without AllowOpen only failed or cancelled
// runs; the automatic clear does nothing while PROPRIA_CLEAR_FAILED_RUNS is off. Start it with RunClearWorkflowID.
func PackageRunClearWorkflow(ctx workflow.Context, in ClearRequest) (ClearResult, error) {
	result := ClearResult{WorkflowID: in.WorkflowID}
	if !packageRunID(in.WorkflowID) || strings.TrimSpace(in.Actor) == "" || len(in.Actor) > 512 {
		return result, temporal.NewNonRetryableApplicationError("a clear needs a package run's workflow ID and an actor", "RunClearInvalid", nil)
	}
	actx := workflow.WithActivityOptions(ctx, clearActivityOptions)
	var found ClearInspection
	if err := workflow.ExecuteActivity(actx, RunClearInspectActivityName, in.WorkflowID).Get(ctx, &found); err != nil {
		return result, err
	}
	result.PackageID, result.RunStatus = found.PackageID, found.Status
	if outcome, reason := clearGate(in, found); outcome != "" {
		result.Outcome, result.Reason = outcome, reason
		return result, nil
	}
	if !in.DryRun {
		// Also for a closed run: the stop then only waits until its /member/N children are closed, so no step of the
		// run writes after the delete.
		reason := strings.TrimSpace("cleared by " + in.Actor + ": " + in.Reason)
		stopCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 3*clearWait + time.Minute, HeartbeatTimeout: time.Minute,
			RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 3, NonRetryableErrorTypes: []string{"RunClearInvalid"}}})
		var stopped StopResult
		if err := workflow.ExecuteActivity(stopCtx, RunClearStopActivityName, StopRequest{WorkflowID: in.WorkflowID, Reason: reason, WaitOnly: in.Auto, Members: found.Members}).Get(ctx, &stopped); err != nil {
			return result, err
		}
		result.Stopped = stopped.Outcome
		// Read again once closed: the run's last files and the other open runs as they are now.
		if err := workflow.ExecuteActivity(actx, RunClearInspectActivityName, in.WorkflowID).Get(ctx, &found); err != nil {
			return result, err
		}
		result.RunStatus = found.Status
	}
	stepCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 5,
			NonRetryableErrorTypes: []string{"PackageRunClearInvalid", "PackageRunClearUnconfigured"}}})
	step := ClearStepRequest{Mode: "run", DryRun: in.DryRun, PlatformStore: found.PlatformStore, MatterID: found.MatterID, WorkflowID: in.WorkflowID,
		PackageID: found.PackageID, Files: found.Files, Protected: append([]string{}, found.Protected...)}
	if err := workflow.ExecuteActivity(stepCtx, RunClearStepName, step).Get(ctx, &result.Step); err != nil {
		return result, err
	}
	if in.DryRun {
		result.Outcome = "dry_run"
		return result, nil
	}
	result.Outcome = "cleared"
	audit := map[string]any{"package_id": found.PackageID, "workflow_id": in.WorkflowID, "actor": in.Actor,
		"result": map[string]any{"run_status": found.Status, "auto": in.Auto, "reason": in.Reason, "stopped": result.Stopped,
			"tables": result.Step["tables"], "kept": result.Step["kept"], "generations": result.Step["generations"]}}
	if err := workflow.ExecuteActivity(actx, RunClearedAuditActivityName, audit).Get(ctx, &result.Audit); err != nil {
		// The delete stands; the missing audit line is named, never hidden.
		result.AuditError = failureMessage(err)
	}
	return result, nil
}

// CleanSlateRequest is the clean slate's input. DryRun is a pointer so that an empty request ({}) is a dry run: the
// real clean slate needs dry_run: false, sent only on Matt's go.
type CleanSlateRequest struct {
	DryRun *bool  `json:"dry_run,omitempty"`
	Actor  string `json:"actor"`
	Reason string `json:"reason,omitempty"`
}

// CleanSlateResult lists the open runs (stopped on a real run) and the step's counts by table.
type CleanSlateResult struct {
	DryRun   bool           `json:"dry_run"`
	OpenRuns []string       `json:"open_runs"`
	Stopped  map[string]any `json:"stopped,omitempty"`
	Step     map[string]any `json:"step"`
}

// PackageCleanSlateWorkflow is the go-live clean slate: every package run and its drafts (Matt 2026-11-21 01:21,
// "Once we go live, then it needs to be a clean slate").
// Inputs: CleanSlateRequest; without dry_run: false it is a dry run. Outputs: CleanSlateResult (open runs; counts by
// table: context_record, context_generation, package_chunk_plan, package_chunk_plan_orphaned,
// package_process_receipt; kept: published generations and Matt's decisions). Effects: a dry run only reads (the
// open-run list and the step's SELECTs). The real one terminates every open package run (cancel_request, then
// terminate), then the step deletes every unpublished generation with its records and chunk plans, every chunk plan
// of no published generation and every receipt. Published generations, originals, context_source, membership and
// decisions stay. Not run by any schedule or agent tool: only on Matt's go.
func PackageCleanSlateWorkflow(ctx workflow.Context, in CleanSlateRequest) (CleanSlateResult, error) {
	dry := in.DryRun == nil || *in.DryRun
	result := CleanSlateResult{DryRun: dry, OpenRuns: []string{}}
	if strings.TrimSpace(in.Actor) == "" {
		return result, temporal.NewNonRetryableApplicationError("the clean slate needs an actor", "RunClearInvalid", nil)
	}
	actx := workflow.WithActivityOptions(ctx, clearActivityOptions)
	var listed CleanSlateList
	if err := workflow.ExecuteActivity(actx, CleanSlateListActivityName, struct{}{}).Get(ctx, &listed); err != nil {
		return result, err
	}
	result.OpenRuns = append(result.OpenRuns, listed.OpenRuns...)
	if !dry {
		result.Stopped = map[string]any{}
		stopCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 3*clearWait + time.Minute, HeartbeatTimeout: time.Minute,
			RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 3}})
		for _, run := range listed.OpenRuns {
			var stopped StopResult
			if err := workflow.ExecuteActivity(stopCtx, RunClearStopActivityName, StopRequest{WorkflowID: run, Reason: "go-live clean slate by " + in.Actor}).Get(ctx, &stopped); err != nil {
				return result, err
			}
			result.Stopped[run] = stopped.Outcome
		}
	}
	stepCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat,
		RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 3, NonRetryableErrorTypes: []string{"PackageRunClearInvalid", "PackageRunClearUnconfigured"}}})
	step := ClearStepRequest{Mode: "clean_slate", DryRun: dry, PlatformStore: listed.PlatformStore, MatterID: listed.MatterID, Protected: []string{}}
	if err := workflow.ExecuteActivity(stepCtx, RunClearStepName, step).Get(ctx, &result.Step); err != nil {
		return result, err
	}
	return result, nil
}

// startAutoClear starts the run's own clear as an abandoned child when the run closes in any state but completed.
// Inputs: the (possibly disconnected) workflow context and the final state. Outputs: none. Effects: one child start
// (package_run_clear_workflow, Auto, ID RunClearWorkflowID); a clear of this run already running (a manual one) is
// left as it is. The child waits for this run to close and does nothing while PROPRIA_CLEAR_FAILED_RUNS is off.
func startAutoClear(ctx workflow.Context, state string) {
	if state == StateCompleted {
		return
	}
	runID := workflow.GetInfo(ctx).WorkflowExecution.ID
	childCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
		WorkflowID:            RunClearWorkflowID(runID, false),
		ParentClosePolicy:     enumspb.PARENT_CLOSE_POLICY_ABANDON,
		WorkflowIDReusePolicy: enumspb.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
	})
	child := workflow.ExecuteChildWorkflow(childCtx, PackageRunClearWorkflowName,
		ClearRequest{WorkflowID: runID, Auto: true, Actor: "system:" + runID, Reason: "run closed as " + state})
	_ = child.GetChildWorkflowExecution().Get(ctx, nil)
}

// packageRunID reports whether an ID is a package run's workflow ID (package-process-<64 hex>).
func packageRunID(id string) bool {
	const prefix = "package-process-"
	if !strings.HasPrefix(id, prefix) || len(id) != len(prefix)+64 {
		return false
	}
	for _, c := range id[len(prefix):] {
		if !(c >= '0' && c <= '9' || c >= 'a' && c <= 'f') {
			return false
		}
	}
	return true
}

// runClient is the part of the Temporal client the clear Activities use (client.Client satisfies it).
type runClient interface {
	DescribeWorkflowExecution(ctx context.Context, workflowID, runID string) (*workflowservice.DescribeWorkflowExecutionResponse, error)
	QueryWorkflow(ctx context.Context, workflowID, runID, queryType string, args ...interface{}) (converter.EncodedValue, error)
	GetWorkflowHistory(ctx context.Context, workflowID, runID string, isLongPoll bool, filterType enumspb.HistoryEventFilterType) client.HistoryEventIterator
	ListWorkflow(ctx context.Context, request *workflowservice.ListWorkflowExecutionsRequest) (*workflowservice.ListWorkflowExecutionsResponse, error)
	SignalWorkflow(ctx context.Context, workflowID, runID, signalName string, arg interface{}) error
	TerminateWorkflow(ctx context.Context, workflowID, runID, reason string, details ...interface{}) error
}

// ClearActivities holds the clear's Temporal-side Activities. Client is nil in production (the worker's own client,
// activity.GetClient, is used); Getenv reads PROPRIA_CLEAR_FAILED_RUNS (os.Getenv when nil); PlatformStore is the
// worker's PLATFORM_STORE for runs whose progress names none; Poll is the close-wait interval (5s when zero).
type ClearActivities struct {
	Client        runClient
	Getenv        func(string) string
	PlatformStore string
	Poll          time.Duration
}

// client returns the Temporal client: the injected one, else the worker's own.
func (a *ClearActivities) client(ctx context.Context) runClient {
	if a != nil && a.Client != nil {
		return a.Client
	}
	return activity.GetClient(ctx)
}

// flagOn reads PROPRIA_CLEAR_FAILED_RUNS now (never pinned at a run's start).
func (a *ClearActivities) flagOn() bool {
	getenv := os.Getenv
	if a != nil && a.Getenv != nil {
		getenv = a.Getenv
	}
	return ClearFailedRunsOn(getenv(ClearFailedRunsEnv))
}

// runStatus is a run's state for the clear: running while open; for a run Temporal closed as Completed its own package
// state (closed_unknown when its progress has none); otherwise Temporal's status in lower case.
func runStatus(status enumspb.WorkflowExecutionStatus, progress Progress) string {
	switch status {
	case enumspb.WORKFLOW_EXECUTION_STATUS_RUNNING:
		return StateRunning
	case enumspb.WORKFLOW_EXECUTION_STATUS_COMPLETED:
		if progress.State == "" || progress.State == StateRunning {
			return "closed_unknown"
		}
		return progress.State
	case enumspb.WORKFLOW_EXECUTION_STATUS_TIMED_OUT:
		return "timed_out"
	}
	return strings.ToLower(strings.TrimPrefix(status.String(), "WORKFLOW_EXECUTION_STATUS_"))
}

// Inspect reads one package run for its clear (Activity package_run_clear_inspect_activity).
// Inputs: the run's workflow ID. Outputs: ClearInspection. Effects: Temporal reads only: describe, the progress query
// (served by replay for a closed run), the start event's ProcessRequest (package and matter) and, for every other open
// PackageProcessWorkflow, its progress query (the generations it names are protected). A run that cannot be read is an
// error, never an empty answer: the clear must not delete what it cannot account for.
func (a *ClearActivities) Inspect(ctx context.Context, workflowID string) (ClearInspection, error) {
	found := ClearInspection{WorkflowID: workflowID, FlagOn: a.flagOn(), Files: []ClearFile{}, Protected: []string{}}
	if !packageRunID(workflowID) {
		return found, temporal.NewNonRetryableApplicationError("not a package run's workflow ID", "RunClearInvalid", nil)
	}
	c := a.client(ctx)
	described, err := c.DescribeWorkflowExecution(ctx, workflowID, "")
	if err != nil {
		var notFound *serviceerror.NotFound
		if errors.As(err, &notFound) {
			return found, temporal.NewNonRetryableApplicationError("no such package run (or Temporal no longer keeps it): "+workflowID, "RunClearNotFound", nil)
		}
		return found, err
	}
	start, err := startRequest(ctx, c, workflowID)
	if err != nil {
		return found, err
	}
	progress, err := runProgress(ctx, c, workflowID)
	if err != nil {
		return found, err
	}
	status := described.GetWorkflowExecutionInfo().GetStatus()
	found.Status, found.Open = runStatus(status, progress), status == enumspb.WORKFLOW_EXECUTION_STATUS_RUNNING
	found.PackageID, found.MatterID, found.PlatformStore = start.PackageID, start.MatterID, progress.PlatformStore
	if progress.PackageID != "" && progress.PackageID != start.PackageID {
		return found, temporal.NewNonRetryableApplicationError("the run's progress names another package than its start", "RunClearInvalid", nil)
	}
	if found.PlatformStore == "" && a != nil {
		found.PlatformStore = a.PlatformStore
	}
	if found.PlatformStore == "" {
		return found, temporal.NewNonRetryableApplicationError("the run names no platform store and PLATFORM_STORE is not set on the worker", "RunClearInvalid", nil)
	}
	found.Members = len(progress.Members)
	for _, m := range progress.Members {
		if m.GenerationID != "" {
			found.Files = append(found.Files, ClearFile{FileKey: m.FileKey, OccurrenceID: m.OccurrenceID, VersionID: m.VersionID, GenerationID: m.GenerationID})
		}
	}
	found.Protected, err = otherOpenGenerations(ctx, c, workflowID)
	return found, err
}

// startRequest decodes the run's ProcessRequest from its start event.
func startRequest(ctx context.Context, c runClient, workflowID string) (ProcessRequest, error) {
	var request ProcessRequest
	events := c.GetWorkflowHistory(ctx, workflowID, "", false, enumspb.HISTORY_EVENT_FILTER_TYPE_ALL_EVENT)
	if !events.HasNext() {
		return request, fmt.Errorf("history of %s is empty", workflowID)
	}
	first, err := events.Next()
	if err != nil {
		return request, fmt.Errorf("history of %s: %w", workflowID, err)
	}
	attributes := first.GetWorkflowExecutionStartedEventAttributes()
	if attributes == nil || attributes.GetInput() == nil {
		return request, temporal.NewNonRetryableApplicationError("the run's start event carries no request", "RunClearInvalid", nil)
	}
	if err := converter.GetDefaultDataConverter().FromPayloads(attributes.GetInput(), &request); err != nil {
		return request, temporal.NewNonRetryableApplicationError("the run's start request is unreadable: "+err.Error(), "RunClearInvalid", nil)
	}
	if request.PackageID == "" || request.MatterID == "" {
		return request, temporal.NewNonRetryableApplicationError("the run's start request names no package or matter", "RunClearInvalid", nil)
	}
	return request, nil
}

// runProgress reads one run's progress query.
func runProgress(ctx context.Context, c runClient, workflowID string) (Progress, error) {
	var progress Progress
	value, err := c.QueryWorkflow(ctx, workflowID, "", ProgressQuery)
	if err != nil {
		return progress, fmt.Errorf("query %s progress: %w", workflowID, err)
	}
	if err := value.Get(&progress); err != nil {
		return progress, fmt.Errorf("progress of %s unreadable: %w", workflowID, err)
	}
	return progress, nil
}

// openPackageRuns lists every open PackageProcessWorkflow (all pages).
func openPackageRuns(ctx context.Context, c runClient) ([]string, error) {
	query := "WorkflowType = '" + PackageProcessWorkflowName + "' AND ExecutionStatus = 'Running'"
	var runs []string
	var token []byte
	for {
		page, err := c.ListWorkflow(ctx, &workflowservice.ListWorkflowExecutionsRequest{Query: query, PageSize: 200, NextPageToken: token})
		if err != nil {
			return nil, fmt.Errorf("list open package runs: %w", err)
		}
		for _, execution := range page.GetExecutions() {
			runs = append(runs, execution.GetExecution().GetWorkflowId())
		}
		token = page.GetNextPageToken()
		if len(token) == 0 {
			return runs, nil
		}
	}
}

// otherOpenGenerations returns the generation IDs every other open package run names.
func otherOpenGenerations(ctx context.Context, c runClient, workflowID string) ([]string, error) {
	runs, err := openPackageRuns(ctx, c)
	if err != nil {
		return nil, err
	}
	seen := map[string]bool{}
	protected := []string{}
	for _, run := range runs {
		if run == workflowID {
			continue
		}
		progress, err := runProgress(ctx, c, run)
		if err != nil {
			return nil, err
		}
		for _, m := range progress.Members {
			if m.GenerationID != "" && !seen[m.GenerationID] {
				seen[m.GenerationID] = true
				protected = append(protected, m.GenerationID)
			}
		}
	}
	return protected, nil
}

// Stop ends one open package run for its clear (Activity package_run_clear_stop_activity).
// Inputs: StopRequest. Outputs: StopResult (already_closed, closed_by_itself, cancelled or terminated). Effects: with
// WaitOnly only describe calls until the run closes (an error after the wait); otherwise one cancel_request signal
// (the engine's own cancel: the run ends as cancelled and publishes nothing further), describe calls for up to two
// minutes and, if still open, one terminate; then it waits for the run's /member/N children to close. Heartbeats
// throughout.
func (a *ClearActivities) Stop(ctx context.Context, in StopRequest) (StopResult, error) {
	if !packageRunID(in.WorkflowID) {
		return StopResult{}, temporal.NewNonRetryableApplicationError("not a package run's workflow ID", "RunClearInvalid", nil)
	}
	c := a.client(ctx)
	poll := 5 * time.Second
	if a != nil && a.Poll > 0 {
		poll = a.Poll
	}
	open, err := runOpen(ctx, c, in.WorkflowID)
	if err != nil {
		return StopResult{}, err
	}
	if !open {
		return StopResult{Outcome: "already_closed"}, waitChildren(ctx, c, in.WorkflowID, in.Members, poll)
	}
	outcome := "closed_by_itself"
	if !in.WaitOnly {
		outcome = "cancelled"
		if err := c.SignalWorkflow(ctx, in.WorkflowID, "", CancelRequestSignal, map[string]any{"reason": in.Reason}); err != nil {
			return StopResult{}, fmt.Errorf("cancel_request to %s: %w", in.WorkflowID, err)
		}
	}
	closed, err := waitClosed(ctx, c, in.WorkflowID, poll, clearWait)
	if err != nil {
		return StopResult{}, err
	}
	if !closed {
		if in.WaitOnly {
			return StopResult{}, fmt.Errorf("%s did not close within %s", in.WorkflowID, clearWait)
		}
		outcome = "terminated"
		if err := c.TerminateWorkflow(ctx, in.WorkflowID, "", in.Reason); err != nil {
			return StopResult{}, fmt.Errorf("terminate %s: %w", in.WorkflowID, err)
		}
		if closed, err = waitClosed(ctx, c, in.WorkflowID, poll, clearWait); err != nil || !closed {
			return StopResult{}, fmt.Errorf("%s did not close after terminate: %v", in.WorkflowID, err)
		}
	}
	return StopResult{Outcome: outcome}, waitChildren(ctx, c, in.WorkflowID, in.Members, poll)
}

// runOpen reports whether a run is open; a run Temporal no longer has is closed.
func runOpen(ctx context.Context, c runClient, workflowID string) (bool, error) {
	described, err := c.DescribeWorkflowExecution(ctx, workflowID, "")
	if err != nil {
		var notFound *serviceerror.NotFound
		if errors.As(err, &notFound) {
			return false, nil
		}
		return false, err
	}
	return described.GetWorkflowExecutionInfo().GetStatus() == enumspb.WORKFLOW_EXECUTION_STATUS_RUNNING, nil
}

// waitClosed polls until the run is closed or the limit passes. Outputs: whether it closed.
func waitClosed(ctx context.Context, c runClient, workflowID string, poll, limit time.Duration) (bool, error) {
	deadline := time.Now().Add(limit)
	for {
		open, err := runOpen(ctx, c, workflowID)
		if err != nil || !open {
			return !open, err
		}
		if time.Now().After(deadline) {
			return false, nil
		}
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, "waiting for "+workflowID+" to close")
		}
		select {
		case <-ctx.Done():
			return false, ctx.Err()
		case <-time.After(poll):
		}
	}
}

// waitChildren waits until every /member/N child of a closed run is closed or unknown to Temporal (a terminated
// parent's children are terminated with it; a cancelled run's children have returned), so no step writes after the
// clear deletes. Each child is described by its ID (parent + "/member/" + N, N below members); heartbeats each round.
func waitChildren(ctx context.Context, c runClient, workflowID string, members int, poll time.Duration) error {
	for round := 0; round < 64; round++ {
		open := 0
		for i := 0; i < members; i++ {
			still, err := runOpen(ctx, c, workflowID+"/member/"+strconv.Itoa(i))
			if err != nil {
				return err
			}
			if still {
				open++
			}
		}
		if open == 0 {
			return nil
		}
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, fmt.Sprintf("%d children of %s still open", open, workflowID))
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(poll):
		}
	}
	return fmt.Errorf("children of %s are still open", workflowID)
}

// CleanSlateList is the clean slate's view of the runs: every open package run and the store and matter to clear.
type CleanSlateList struct {
	OpenRuns      []string `json:"open_runs"`
	PlatformStore string   `json:"platform_store"`
	MatterID      string   `json:"matter_id"`
}

// ListForCleanSlate lists every open package run for the clean slate (Activity package_clean_slate_list_activity).
// Inputs: none. Outputs: CleanSlateList; the store is the worker's PLATFORM_STORE and the matter the one the open runs
// name (the configured case when none is open). Effects: Temporal list and history reads only.
func (a *ClearActivities) ListForCleanSlate(ctx context.Context, _ struct{}) (CleanSlateList, error) {
	c := a.client(ctx)
	out := CleanSlateList{OpenRuns: []string{}}
	if a != nil {
		out.PlatformStore = a.PlatformStore
	}
	if out.PlatformStore == "" {
		return out, temporal.NewNonRetryableApplicationError("PLATFORM_STORE is not set on the worker", "RunClearInvalid", nil)
	}
	runs, err := openPackageRuns(ctx, c)
	if err != nil {
		return out, err
	}
	out.OpenRuns = append(out.OpenRuns, runs...)
	for _, run := range runs {
		start, err := startRequest(ctx, c, run)
		if err != nil {
			return out, err
		}
		if out.MatterID == "" {
			out.MatterID = start.MatterID
		}
	}
	if out.MatterID == "" {
		out.MatterID = caseidentity.AuthoritativeMatterID
	}
	return out, nil
}

// RegisterClear installs the two clear workflows and their three Go Activities on a worker. The Python step
// package_run_clear_step is registered with the other PythonSteps; record_container_studio_run_cleared by
// studioproposal.RegisterActivities. Inputs: the registrar and the Activities (nil uses the worker's own client and
// os.Getenv, and fails the store-less Activities naming PLATFORM_STORE). Effects: registration only.
func RegisterClear(r Registrar, a *ClearActivities) {
	if a == nil {
		a = &ClearActivities{}
	}
	r.RegisterWorkflowWithOptions(PackageRunClearWorkflow, workflow.RegisterOptions{Name: PackageRunClearWorkflowName})
	r.RegisterWorkflowWithOptions(PackageCleanSlateWorkflow, workflow.RegisterOptions{Name: PackageCleanSlateWorkflowName})
	r.RegisterActivityWithOptions(a.Inspect, activity.RegisterOptions{Name: RunClearInspectActivityName})
	r.RegisterActivityWithOptions(a.Stop, activity.RegisterOptions{Name: RunClearStopActivityName})
	r.RegisterActivityWithOptions(a.ListForCleanSlate, activity.RegisterOptions{Name: CleanSlateListActivityName})
	r.RegisterActivityWithOptions(a.OlderRuns, activity.RegisterOptions{Name: OlderRunsActivityName})
}
