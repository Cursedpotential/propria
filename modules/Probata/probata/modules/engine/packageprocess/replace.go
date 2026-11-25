package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-25. Matt, 2026-11-25 14:23 EST: "Make sure that when you ... restart a ...
// Process it, removes it from the pending ... processes."
//
// A new run of a package replaces that package's older open runs. At its start the run clears each one with the one
// clear operation (PackageRunClearWorkflow: stop it, delete what it left as draft) and waits for those clears, so the
// older run leaves the waiting list and its drafts are gone before the new run writes. The run itself does this, so
// every starter gets it: the Process button (Intake package_process.py), the processing queue (agent/queue.go) and the
// agent's start tool (agent/tools.go). The run also writes its package ID into its memo, which the Platform API's
// "newest run of this package" read uses, so a run started by the queue or the agent is found too.

import (
	"context"
	"fmt"
	"sort"
	"time"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/api/workflowservice/v1"
	"go.temporal.io/sdk/workflow"
)

const (
	// OlderRunsActivityName lists a package's other open runs (ClearActivities.OlderRuns).
	OlderRunsActivityName = "package_older_runs_activity"
	// RunPackageMemo is the memo key naming a run's package (read by Intake package_process.py latest_processing).
	RunPackageMemo = "package_id"
	// replaceOlderRunsChangeID marks the replace step; runs started before it replay without it.
	replaceOlderRunsChangeID = "package-process-replace-older-runs-v1"
)

// OlderRunsRequest names the new run, when it started and its package.
type OlderRunsRequest struct {
	WorkflowID string    `json:"workflow_id"`
	StartedAt  time.Time `json:"started_at"`
	PackageID  string    `json:"package_id"`
}

// startedBefore orders two runs by start time, then by workflow ID, so of two runs started together exactly one is
// the older and only the newer clears it.
func startedBefore(aID string, aStart time.Time, bID string, bStart time.Time) bool {
	if !aStart.Equal(bStart) {
		return aStart.Before(bStart)
	}
	return aID < bID
}

// OpenRunsOf lists the open runs of one package with their start times. Inputs: a Temporal client and the package
// ID. Output: workflow ID -> start time. Effects: one visibility list of open package runs and one history read per run
// (its start request names its package). The new-run clear (OlderRuns) and the processing queue (agent/queue.go) use it.
func OpenRunsOf(ctx context.Context, c runClient, packageID string) (map[string]time.Time, error) {
	query := "WorkflowType = '" + PackageProcessWorkflowName + "' AND ExecutionStatus = 'Running'"
	runs := map[string]time.Time{}
	var token []byte
	for {
		page, err := c.ListWorkflow(ctx, &workflowservice.ListWorkflowExecutionsRequest{Query: query, PageSize: 200, NextPageToken: token})
		if err != nil {
			return nil, fmt.Errorf("list open package runs: %w", err)
		}
		for _, execution := range page.GetExecutions() {
			id := execution.GetExecution().GetWorkflowId()
			request, err := startRequest(ctx, c, id)
			if err != nil {
				return nil, err
			}
			if request.PackageID == packageID {
				runs[id] = execution.GetStartTime().AsTime()
			}
		}
		token = page.GetNextPageToken()
		if len(token) == 0 {
			return runs, nil
		}
	}
}

// OlderRuns lists the open runs of one package that started before the new run (Activity
// package_older_runs_activity). Inputs: the new run's workflow ID, start time and package ID. Output: those runs'
// workflow IDs. Effects: OpenRunsOf.
func (a *ClearActivities) OlderRuns(ctx context.Context, in OlderRunsRequest) ([]string, error) {
	runs, err := OpenRunsOf(ctx, a.client(ctx), in.PackageID)
	if err != nil {
		return nil, err
	}
	older := []string{}
	for id, started := range runs {
		if id != in.WorkflowID && startedBefore(id, started, in.WorkflowID, in.StartedAt) {
			older = append(older, id)
		}
	}
	sort.Strings(older)
	return older, nil
}

// replaceOlderRuns names the run's package in its memo and clears every older open run of the same package.
// Inputs: the workflow context and the package ID. Output: an error when a clear failed (the new run then stops with
// it, so two runs of one package never wait side by side unseen). Effects: one memo upsert, OlderRuns, and one
// package_run_clear_workflow child per older run (AllowOpen, ID RunClearWorkflowID), waited for.
func replaceOlderRuns(ctx workflow.Context, packageID string) error {
	if workflow.GetVersion(ctx, replaceOlderRunsChangeID, workflow.DefaultVersion, 1) == workflow.DefaultVersion {
		return nil
	}
	if err := workflow.UpsertMemo(ctx, map[string]interface{}{RunPackageMemo: packageID}); err != nil {
		return err
	}
	self := workflow.GetInfo(ctx).WorkflowExecution.ID
	var older []string
	actx := workflow.WithActivityOptions(ctx, clearActivityOptions)
	if err := workflow.ExecuteActivity(actx, OlderRunsActivityName, OlderRunsRequest{WorkflowID: self, StartedAt: workflow.GetInfo(ctx).WorkflowStartTime, PackageID: packageID}).Get(ctx, &older); err != nil {
		return err
	}
	clears := make([]workflow.ChildWorkflowFuture, 0, len(older))
	for _, id := range older {
		childCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
			WorkflowID:            RunClearWorkflowID(id, false),
			ParentClosePolicy:     enumspb.PARENT_CLOSE_POLICY_ABANDON,
			WorkflowIDReusePolicy: enumspb.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
		})
		clears = append(clears, workflow.ExecuteChildWorkflow(childCtx, PackageRunClearWorkflowName,
			ClearRequest{WorkflowID: id, AllowOpen: true, Actor: "system:" + self, Reason: "replaced by the newer run " + self}))
	}
	for _, clear := range clears {
		var result ClearResult
		if err := clear.Get(ctx, &result); err != nil {
			return err
		}
	}
	return nil
}
