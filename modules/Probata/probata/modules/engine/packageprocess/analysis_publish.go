package packageprocess

import (
	"github.com/Cursedpotential/probata/engine/chatshistory"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const AnalysisPublishWorkflowName = "package_analysis_publish_workflow"

const (
	SelectedMessagesWorkflowName  = "package_selected_messages_workflow"
	SelectedMessengerActivityName = "package_selected_messenger_activity"
)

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

// SelectedMessagesWorkflow runs the Messenger selection of this batch. The SMS selection (device record, store selection,
// selected-messages activities) was removed 2026-12-02: SMS threads are copied with POST /v1/sms/runs instead.
func SelectedMessagesWorkflow(ctx workflow.Context, selections []map[string]any) ([]map[string]any, error) {
	ctx = analysisActivityContext(ctx)
	receipts := make([]map[string]any, 0, len(selections))
	for _, selection := range selections {
		messenger, ok := selection["messenger"]
		if !ok {
			return receipts, temporal.NewNonRetryableApplicationError("SMS selection moved to POST /v1/sms/runs", "sms_selection_removed", nil)
		}
		var receipt map[string]any
		if err := workflow.ExecuteActivity(ctx, SelectedMessengerActivityName, messenger).Get(ctx, &receipt); err != nil {
			return receipts, err
		}
		receipts = append(receipts, receipt)
		if receipt["status"] == "published" && workflow.GetVersion(ctx, "human-message-facebook-post-accept", workflow.DefaultVersion, 1) == 1 {
			if run, ok := receipt["run_id"].(string); ok {
				chatshistory.StartAcceptedMessageRun(ctx, run)
			}
		}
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
