package chatshistory

import (
	"errors"
	"go.temporal.io/api/enums/v1"
	"strconv"
	"strings"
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
	if workflow.GetVersion(ctx, "continuous-chat-window", workflow.DefaultVersion, 1) != workflow.DefaultVersion && selection["recipe"] != nil && selection["recipe"] != "explicit-chat-accounts/v1" {
		timeout := 8 * time.Minute
		settings, _ := selection["settings"].(map[string]any)
		passes, _ := settings["passes"].([]any)
		for _, p := range passes {
			step, _ := p.(map[string]any)
			seconds, _ := step["timeout_seconds"].(float64)
			timeout += time.Duration(max(1, seconds)) * time.Second
		}
		options := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
			StartToCloseTimeout: timeout, HeartbeatTimeout: 90 * time.Second,
			RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 3, InitialInterval: 5 * time.Second},
		})
		var result map[string]any
		if err := workflow.ExecuteActivity(options, "process_chat_window", selection).Get(ctx, &result); err != nil {
			return nil, err
		}
		return result, nil
	}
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
	if workflow.GetVersion(ctx, "finish-after-chat-save", workflow.DefaultVersion, 1) != workflow.DefaultVersion {
		delete(receipt, "pending")
		return receipt, nil
	}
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

// ReviewClaim handles explicit decisions and assessments alongside replay of older review waiters.
func ReviewClaim(ctx workflow.Context, id string) (map[string]any, error) {
	started := workflow.Now(ctx).UTC().Format(time.RFC3339Nano)
	stage := "Checking review"
	if err := workflow.SetQueryHandler(ctx, "stage", func() (string, error) { return stage, nil }); err != nil {
		return nil, err
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 5 * time.Minute, RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 3, InitialInterval: 5 * time.Second},
	})
	// Legacy executions carry the bare candidate ID. Explicit requests use a
	// separate execution identity and encode which single operation was authorized.
	parts := strings.Split(id, "/")
	operation, requestKey, revision := "", "", 0
	if len(parts) == 3 {
		operation, id = parts[0], parts[1]
		switch operation {
		case "decision":
			requestKey = parts[2]
		case "assessment":
			var err error
			revision, err = strconv.Atoi(parts[2])
			if err != nil || revision < 1 {
				return nil, errors.New("missing approved revision")
			}
		default:
			return nil, errors.New("unrecognized review operation")
		}
	}

	wake := workflow.GetSignalChannel(ctx, "decision")
	retire := false
	for {
		var state struct {
			Status string `json:"status"`
			Rev    int    `json:"rev"`
		}
		stage = "Checking review"
		if operation == "assessment" {
			state.Status, state.Rev = "accepted", revision
		} else {
			params := map[string]any{"candidate": id}
			if operation == "decision" {
				params["request_key"] = requestKey
			}
			if err := workflow.ExecuteActivity(ctx, "resolve_claim_review", params).Get(ctx, &state); err != nil {
				return nil, err
			}
		}
		if operation == "decision" || retire {
			return map[string]any{"status": state.Status}, nil
		}
		switch state.Status {
		case "pending", "deferred":
			stage = "Waiting for review"
			var key string
			wake.ReceiveWithTimeout(ctx, 30*time.Minute, &key)
			if key == "retire-verified-idle-v1" {
				return map[string]any{"status": state.Status}, nil
			}
			if key == "retire-legacy-review-v1" {
				retire = true
				continue
			}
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
		if operation == "" && workflow.GetVersion(ctx, "explicit-claim-assessment", workflow.DefaultVersion, 1) != workflow.DefaultVersion {
			return map[string]any{"status": state.Status}, nil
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
