package chatshistory

import (
	"errors"
	"go.temporal.io/api/enums/v1"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const ClaimsWorkflowName = "ExtractApprovedChatClaims"

// ExtractClaims passes only an approved passage citation and the run ID into
// the capped Python Activity. The original chat text stays outside history.
func ExtractClaims(ctx workflow.Context, selection map[string]any, runConfigured func(workflow.Context, workflow.Context, map[string]any) (map[string]any, error)) (map[string]any, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 4 * time.Minute,
		RetryPolicy:         &temporal.RetryPolicy{MaximumAttempts: 3},
	})
	if workflow.GetVersion(ctx, "typed-chat-passes", workflow.DefaultVersion, 1) != workflow.DefaultVersion && selection["recipe"] != nil {
		steps := []string{"read_chat_units", "find_chat_omissions"}
		// New requests pin ordered pass IDs. Older histories retain their two activities.
		if ids, ok := selection["pass_ids"].([]any); ok && len(ids) > 0 {
			if workflow.GetVersion(ctx, "reuse-configured-chat-read", workflow.DefaultVersion, 1) != workflow.DefaultVersion {
				settings, _ := selection["settings"].(map[string]any)
				passes, _ := settings["passes"].([]any)
				timeout := 3 * time.Minute
				for _, pass := range passes {
					step, _ := pass.(map[string]any)
					seconds, _ := step["timeout_seconds"].(float64)
					timeout += time.Duration(max(1, seconds)) * time.Second
				}
				readCtx := workflow.WithStartToCloseTimeout(ctx, max(timeout, 4*time.Minute))
				receipt, err := runConfigured(ctx, readCtx, selection)
				if err != nil {
					return nil, err
				}
				return startClaimReviews(ctx, receipt)
			} else {
				for _, id := range ids {
					selection["pass_id"] = id
					var refs map[string]any
					if err := workflow.ExecuteActivity(ctx, "read_chat_units", selection).Get(ctx, &refs); err != nil {
						return nil, err
					}
					selection["read_chat_units"] = refs
				}
				delete(selection, "pass_id")
			}
			steps = steps[1:]
		}
		for _, name := range steps {
			var refs map[string]any
			if err := workflow.ExecuteActivity(ctx, name, selection).Get(ctx, &refs); err != nil {
				return nil, err
			}
			selection[name] = refs
		}
	}
	var receipt map[string]any
	err := workflow.ExecuteActivity(ctx, "extract_approved_chat_claims", selection).Get(ctx, &receipt)
	if err != nil {
		return nil, err
	}
	return startClaimReviews(ctx, receipt)
}

func startClaimReviews(ctx workflow.Context, receipt map[string]any) (map[string]any, error) {
	if workflow.GetVersion(ctx, "durable-claim-review", workflow.DefaultVersion, 1) != workflow.DefaultVersion {
		pending, _ := receipt["pending"].([]any)
		for _, raw := range pending {
			id, ok := raw.(string)
			if !ok || id == "" {
				return nil, errors.New("invalid candidate reference")
			}
			child := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
				WorkflowID: ClaimReviewID(id), ParentClosePolicy: enums.PARENT_CLOSE_POLICY_ABANDON,
				WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY,
			})
			future := workflow.ExecuteChildWorkflow(child, ClaimReviewName, id)
			var execution workflow.Execution
			if err := future.GetChildWorkflowExecution().Get(ctx, &execution); err != nil && !temporal.IsWorkflowExecutionAlreadyStartedError(err) {
				return nil, err
			}
		}
		delete(receipt, "pending")
	}
	return receipt, nil
}

const ClaimReviewName = "ReviewClaimAndAssess"
const RetrieveActivity = "retrieve_claim_messages"

func ClaimReviewID(id string) string { return "claim-review-" + id }

// ReviewClaim also resumes an already decided candidate from its saved receipt.
// Signals wake the workflow. The authenticated recorded request is authoritative.
func ReviewClaim(ctx workflow.Context, id string) (map[string]any, error) {
	started := workflow.Now(ctx).UTC().Format(time.RFC3339Nano)
	stage := "Checking review"
	if err := workflow.SetQueryHandler(ctx, "stage", func() (string, error) { return stage, nil }); err != nil {
		return nil, err
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 5 * time.Minute, RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 3, InitialInterval: 5 * time.Second},
	})
	wake := workflow.GetSignalChannel(ctx, "decision")
	for {
		var state struct {
			Status string `json:"status"`
			Rev    int    `json:"rev"`
		}
		stage = "Checking review"
		if err := workflow.ExecuteActivity(ctx, "resolve_claim_review", map[string]any{"candidate": id}).Get(ctx, &state); err != nil {
			return nil, err
		}
		switch state.Status {
		case "pending", "deferred":
			stage = "Waiting for review"
			var key string
			wake.ReceiveWithTimeout(ctx, 30*time.Minute, &key)
			if workflow.GetInfo(ctx).GetContinueAsNewSuggested() {
				return nil, workflow.NewContinueAsNewError(ctx, ClaimReviewName, id)
			}
			continue
		case "published":
			return map[string]any{"status": "published"}, nil
		case "rejected":
			return map[string]any{"status": "rejected"}, nil
		case "accepted", "edited":
			if state.Rev < 1 {
				return nil, errors.New("missing approved revision")
			}
		default:
			return nil, errors.New("unrecognized decision state")
		}
		pin := map[string]any{"candidate": id, "rev": state.Rev}
		stage = "Verifying source"
		if err := workflow.ExecuteActivity(ctx, "verify_claim_source", pin).Get(ctx, nil); err != nil {
			return nil, err
		}
		stage = "Searching messages"
		var found map[string]any
		if err := workflow.ExecuteActivity(ctx, RetrieveActivity, pin).Get(ctx, &found); err != nil {
			return nil, err
		}
		stage = "Saving assessment"
		pin["retrieval"] = found
		pin["started"] = started
		pin["workflow"] = workflow.GetInfo(ctx).WorkflowExecution.ID
		var receipt map[string]any
		if err := workflow.ExecuteActivity(ctx, "save_claim_assessment", pin).Get(ctx, &receipt); err != nil {
			return nil, err
		}
		stage = "Draft ready"
		return receipt, nil
	}
}
