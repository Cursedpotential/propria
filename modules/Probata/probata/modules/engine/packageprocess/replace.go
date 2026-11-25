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

	enumspb "go.temporal.io/api/enums/v1"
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

// OlderRunsRequest names the new run and its package.
type OlderRunsRequest struct {
	WorkflowID string `json:"workflow_id"`
	PackageID  string `json:"package_id"`
}

// OlderRuns lists the open runs of one package other than the new run (Activity package_older_runs_activity).
// Inputs: the new run's workflow ID and its package ID. Output: the other open runs' workflow IDs. Effects: one
// visibility list of open package runs and one history read per run (its start request names its package).
func (a *ClearActivities) OlderRuns(ctx context.Context, in OlderRunsRequest) ([]string, error) {
	c := a.client(ctx)
	open, err := openPackageRuns(ctx, c)
	if err != nil {
		return nil, err
	}
	older := []string{}
	for _, id := range open {
		if id == in.WorkflowID {
			continue
		}
		request, err := startRequest(ctx, c, id)
		if err != nil {
			return nil, err
		}
		if request.PackageID == in.PackageID {
			older = append(older, id)
		}
	}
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
	if err := workflow.ExecuteActivity(actx, OlderRunsActivityName, OlderRunsRequest{WorkflowID: self, PackageID: packageID}).Get(ctx, &older); err != nil {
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
