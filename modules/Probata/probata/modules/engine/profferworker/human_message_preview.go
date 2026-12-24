package profferworker

import (
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const humanMessagePreviewWorkflow = "PreviewHumanMessageReadings"
const humanMessagePreviewActivity = "preview_human_message_readings"

// A new isolated workflow, so existing message-sentiment and import histories remain unchanged.
func previewHumanMessageReadings(ctx workflow.Context, pin map[string]any) (map[string]any, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 12 * time.Minute,
		RetryPolicy:         &temporal.RetryPolicy{MaximumAttempts: 1},
	})
	var receipt map[string]any
	err := workflow.ExecuteActivity(ctx, humanMessagePreviewActivity, pin).Get(ctx, &receipt)
	return receipt, err
}
