package chatshistory

import (
	"fmt"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/workflow"
)

const WholeClaimsWorkflowName = "ExtractWholeChatClaims"

type WholeClaimsInput struct {
	Windows []map[string]any `json:"windows"`
}

type wholeClaimsChild struct {
	RunID      string `json:"run_id"`
	WorkflowID string `json:"workflow_id"`
	Status     string `json:"status"`
	Candidates int    `json:"candidates"`
	ModelCalls int    `json:"model_calls"`
	Error      string `json:"error,omitempty"`
}

type WholeClaimsReceipt struct {
	Total      int                `json:"total"`
	Completed  int                `json:"completed"`
	Failed     int                `json:"failed"`
	Candidates int                `json:"candidates"`
	ModelCalls int                `json:"model_calls"`
	Children   []wholeClaimsChild `json:"children"`
}

// ExtractWholeClaims processes one pinned source window at a time. Temporal
// history preserves finished children and resumes the active child after replay.
func ExtractWholeClaims(ctx workflow.Context, input WholeClaimsInput) (WholeClaimsReceipt, error) {
	progress := WholeClaimsReceipt{
		Total:    len(input.Windows),
		Children: make([]wholeClaimsChild, 0, len(input.Windows)),
	}
	seen := make(map[string]bool, len(input.Windows))
	for index, window := range input.Windows {
		runID, ok := window["run_id"].(string)
		if !ok || runID == "" || seen[runID] {
			return progress, fmt.Errorf("missing or duplicate extraction run ID at window %d", index+1)
		}
		seen[runID] = true
	}
	if err := workflow.SetQueryHandler(ctx, "progress", func() (WholeClaimsReceipt, error) {
		return progress, nil
	}); err != nil {
		return progress, err
	}

	for _, window := range input.Windows {
		runID := window["run_id"].(string)
		child := wholeClaimsChild{RunID: runID, WorkflowID: runID}
		childCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
			WorkflowID:            child.WorkflowID,
			WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE,
		})
		if err := workflow.ExecuteChildWorkflow(childCtx, ClaimsWorkflowName, window).Get(ctx, &child); err != nil {
			if ctx.Err() != nil {
				return progress, ctx.Err()
			}
			child.Status = "failed"
			child.Error = err.Error()
			progress.Failed++
		} else {
			child.Status = "completed"
			progress.Completed++
			progress.Candidates += child.Candidates
			progress.ModelCalls += child.ModelCalls
		}
		progress.Children = append(progress.Children, child)
	}
	return progress, nil
}
