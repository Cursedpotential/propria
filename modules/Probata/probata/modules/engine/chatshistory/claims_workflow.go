package chatshistory

import (
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const ClaimsWorkflowName = "ExtractApprovedChatClaims"

// ExtractClaims passes only an approved passage citation and the run ID into
// the capped Python Activity. The original chat text stays outside history.
func ExtractClaims(ctx workflow.Context, selection map[string]any) (map[string]any, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 4 * time.Minute,
		RetryPolicy:         &temporal.RetryPolicy{MaximumAttempts: 3},
	})
	var receipt map[string]any
	err := workflow.ExecuteActivity(ctx, "extract_approved_chat_claims", selection).Get(ctx, &receipt)
	return receipt, err
}
