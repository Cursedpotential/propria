package profferworker

import (
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const initialMessageSentimentWorkflow = "AnalyzeInitialMessageSentiment"
const initialMessageSentimentActivity = "initial_message_sentiment"

func analyzeInitialMessageSentiment(ctx workflow.Context, pin map[string]any) (map[string]any, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 2 * time.Minute,
		// A user retry is explicit so an ambiguous provider timeout does not
		// automatically make a second model request.
		RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1},
	})
	var receipt map[string]any
	err := workflow.ExecuteActivity(ctx, initialMessageSentimentActivity, pin).Get(ctx, &receipt)
	return receipt, err
}
