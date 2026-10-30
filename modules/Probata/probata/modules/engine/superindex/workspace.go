package superindex

import (
	"fmt"
	"regexp"
	"strconv"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const WorkspaceWorkflowName = "PrepareUnitWorkspaceWorkflow"
const WorkspaceActivityName = "superindex_prepare_unit_workspace_activity"

// WorkspaceRequest selects one actor-private projection without carrying originals or credentials.
// Inputs: authenticated subject and exact catalog references. Output: Activity request.
// Effects: none; choose for explicit workspace prepare/retry, never context admission.
type WorkspaceRequest struct {
	Subject           string `json:"subject"`
	UnitID            string `json:"unit_id"`
	Revision          string `json:"revision"`
	ReceiptID         string `json:"receipt_id"`
	Mode              string `json:"mode"`
	ActivityTaskQueue string `json:"activity_task_queue,omitempty"`
}

// WorkspaceResult records a verified pointer projection, never original-byte or evidence acceptance.
// Inputs: Activity readback. Output: bounded durable receipt. Effects: none.
// Choose in history instead of copying package manifests or source bodies into Temporal.
type WorkspaceResult struct {
	UnitID        string `json:"unit_id"`
	Revision      string `json:"revision"`
	ReceiptID     string `json:"receipt_id"`
	FilesVerified int    `json:"files_verified"`
}

// PrepareUnitWorkspaceWorkflow schedules one retryable projection Activity on the existing worker.
// Inputs: trusted subject and exact refs. Output: verified projection receipt.
// Effects: immutable SurrealFS pointer publication through the Python Activity; no ingestion.
func PrepareUnitWorkspaceWorkflow(ctx workflow.Context, request WorkspaceRequest) (WorkspaceResult, error) {
	var result WorkspaceResult
	id := regexp.MustCompile(`^[A-Za-z0-9_.:-]{1,256}$`)
	revision, err := strconv.ParseInt(request.Revision, 10, 64)
	if err != nil || revision < 1 || strconv.FormatInt(revision, 10) != request.Revision ||
		!id.MatchString(request.UnitID) || !id.MatchString(request.ReceiptID) ||
		request.Subject == "" || len(request.Subject) > 512 || request.Mode != "LIVE" {
		return result, temporal.NewNonRetryableApplicationError("invalid exact workspace selection", "WorkspaceSelection", nil)
	}
	queue := request.ActivityTaskQueue
	if queue == "" {
		queue = TaskQueue
	}
	if !regexp.MustCompile(`^[A-Za-z0-9_-]{1,128}$`).MatchString(queue) {
		return result, temporal.NewNonRetryableApplicationError("invalid workspace Activity queue", "WorkspaceSelection", nil)
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		TaskQueue: queue, StartToCloseTimeout: 60 * time.Second,
		ScheduleToCloseTimeout: 3 * time.Minute,
		RetryPolicy:            &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 10 * time.Second, MaximumAttempts: 3},
	})
	if err := workflow.ExecuteActivity(ctx, WorkspaceActivityName, request).Get(ctx, &result); err != nil {
		return result, err
	}
	if result.UnitID != request.UnitID || result.Revision != request.Revision || result.ReceiptID != request.ReceiptID || result.FilesVerified < 1 {
		return WorkspaceResult{}, fmt.Errorf("workspace Activity did not confirm the exact requested projection")
	}
	return result, nil
}
