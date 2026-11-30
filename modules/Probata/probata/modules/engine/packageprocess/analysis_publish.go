package packageprocess

import (
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const AnalysisPublishWorkflowName = "package_analysis_publish_workflow"

const (
	SelectedMessagesWorkflowName      = "package_selected_messages_workflow"
	StoreMessageSelectionActivityName = "package_store_sbv_selection_activity"
	SelectedMessagesActivityName      = "package_selected_messages_activity"
	SelectedMessengerActivityName     = "package_selected_messenger_activity"
)

// DeviceRecordActivityName writes the P1-approved device and holder_of before a selection is stored (TASK-21).
const DeviceRecordActivityName = "package_sbv_device_record_activity"

// AnalysisPublishRequest points to an applied P3 decision in the review journal.
// The worker resolves the selected candidates and source pins from that decision.
type AnalysisPublishRequest struct {
	DecisionID string `json:"decision_id"`
	WorkflowID string `json:"workflow_id"`
}

// AnalysisPublishWorkflow runs S5 on the package worker. Its separate execution
// lets an applied P3 decision publish after the original run has closed.
func AnalysisPublishWorkflow(ctx workflow.Context, in AnalysisPublishRequest) (map[string]any, error) {
	ctx = analysisActivityContext(ctx)
	var receipt map[string]any
	err := workflow.ExecuteActivity(ctx, CommitCandidatesActivityName, in).Get(ctx, &receipt)
	return receipt, err
}

// SelectedMessagesWorkflow records this batch of owner decisions, then reads only
// selected conversations from their pinned generations on the same package worker.
func SelectedMessagesWorkflow(ctx workflow.Context, selections []map[string]any) ([]map[string]any, error) {
	ctx = analysisActivityContext(ctx)
	receipts := make([]map[string]any, 0, len(selections))
	for _, selection := range selections {
		var receipt map[string]any
		if messenger, ok := selection["messenger"]; ok {
			if err := workflow.ExecuteActivity(ctx, SelectedMessengerActivityName, messenger).Get(ctx, &receipt); err != nil {
				return receipts, err
			}
			receipts = append(receipts, receipt)
			continue
		}
		var device map[string]any
		if err := workflow.ExecuteActivity(ctx, DeviceRecordActivityName, selection).Get(ctx, &device); err != nil {
			return receipts, err
		}
		if err := workflow.ExecuteActivity(ctx, StoreMessageSelectionActivityName, selection).Get(ctx, &receipt); err != nil {
			return receipts, err
		}
		if receipt["verdict"] == "select" {
			request := map[string]any{
				"request_key":    receipt["request_key"],
				"projection_run": workflow.GetInfo(ctx).WorkflowExecution.ID,
			}
			if err := workflow.ExecuteActivity(ctx, SelectedMessagesActivityName, request).Get(ctx, &receipt); err != nil {
				return receipts, err
			}
		}
		receipts = append(receipts, receipt)
	}
	return receipts, nil
}

func analysisActivityContext(ctx workflow.Context) workflow.Context {
	return workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout:    pythonStepBudget,
		ScheduleToCloseTimeout: time.Hour,
		HeartbeatTimeout:       pythonStepHeartbeat,
		RetryPolicy:            &temporal.RetryPolicy{MaximumAttempts: 3},
	})
}
