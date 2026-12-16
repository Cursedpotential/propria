package chatshistory

import (
	"errors"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const PreviewClaimName = "PreviewClaimContext"

// PreviewClaimContext verifies the original and reruns retrieval for an
// already reviewed revision. It has no decision or publication activity.
func PreviewClaimContext(ctx workflow.Context, id string, rev int) (map[string]any, error) {
	if id == "" || rev < 1 {
		return nil, errors.New("approved claim and revision required")
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 5 * time.Minute,
		RetryPolicy:         &temporal.RetryPolicy{MaximumAttempts: 3, InitialInterval: 5 * time.Second},
	})
	pin := map[string]any{"candidate": id, "rev": rev}
	var source struct {
		Verified bool `json:"verified"`
	}
	if err := workflow.ExecuteActivity(ctx, "verify_claim_source", pin).Get(ctx, &source); err != nil {
		return nil, err
	}
	if !source.Verified {
		return nil, errors.New("source verification missing")
	}
	var result map[string]any
	if err := workflow.ExecuteActivity(ctx, RetrieveActivity, pin).Get(ctx, &result); err != nil {
		return nil, err
	}
	delete(result, "hits") // source references remain available in the Activity receipt
	return result, nil
}
