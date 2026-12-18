package profferworker

import (
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	initialMessageSentimentWorkflow  = "AnalyzeInitialMessageSentiment"
	initialMessageSentimentActivity  = "initial_message_sentiment"
	planMessageDiscourseActivity     = "plan_message_discourse"
	segmentMessageDiscourseActivity  = "segment_message_discourse"
	classifyMessageDiscourseActivity = "classify_message_discourse"
)

type messageDiscoursePlan struct {
	Receipt map[string]any   `json:"receipt"`
	Windows []map[string]any `json:"windows"`
}

func analyzeInitialMessageSentiment(ctx workflow.Context, pin map[string]any) (map[string]any, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 2 * time.Minute,
		// An ambiguous provider timeout should not automatically make another model request.
		RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1},
	})
	if pin["recipe"] == nil {
		// Keep the original activity sequence for version-one Temporal histories.
		var receipt map[string]any
		err := workflow.ExecuteActivity(ctx, initialMessageSentimentActivity, pin).Get(ctx, &receipt)
		return receipt, err
	}

	var plan messageDiscoursePlan
	if err := workflow.ExecuteActivity(ctx, planMessageDiscourseActivity, pin).Get(ctx, &plan); err != nil {
		return nil, err
	}
	chunks := make([]map[string]any, 0, len(plan.Windows))
	for _, window := range plan.Windows {
		var segments map[string]any
		if err := workflow.ExecuteActivity(ctx, segmentMessageDiscourseActivity, map[string]any{
			"pin": pin, "window": window,
		}).Get(ctx, &segments); err != nil {
			return nil, err
		}

		var chunk map[string]any
		if err := workflow.ExecuteActivity(ctx, classifyMessageDiscourseActivity, map[string]any{
			"pin": pin, "window": window, "segments": segments,
		}).Get(ctx, &chunk); err != nil {
			return nil, err
		}
		chunks = append(chunks, chunk)
	}
	plan.Receipt["chunks"] = chunks
	return plan.Receipt, nil
}
