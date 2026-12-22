package chatshistory

import (
	"fmt"
	"go.temporal.io/sdk/temporal"
	"time"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/workflow"
)

const WholeClaimsWorkflowName = "ExtractWholeChatClaims"

type ChatSelection struct {
	RunID    string         `json:"run_id"`
	Citation map[string]any `json:"citation"`
}

type WholeClaimsInput struct {
	// Older histories have full windows. The agent passes the shared recipe once.
	Windows    []map[string]any `json:"windows,omitempty"`
	Selections []ChatSelection  `json:"selections,omitempty"`
	Recipe     string           `json:"recipe,omitempty"`
	Settings   map[string]any   `json:"settings,omitempty"`
	PassIDs    []string         `json:"pass_ids,omitempty"`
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

// ExtractWholeClaims preserves source order while independent windows execute concurrently.
func ExtractWholeClaims(ctx workflow.Context, input WholeClaimsInput) (WholeClaimsReceipt, error) {
	if len(input.Selections) != 0 {
		for _, selected := range input.Selections {
			input.Windows = append(input.Windows, map[string]any{
				"run_id": selected.RunID, "citation": selected.Citation,
				"recipe": input.Recipe, "settings": input.Settings, "pass_ids": input.PassIDs,
			})
		}
	}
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

	if workflow.GetVersion(ctx, "shared-chat-window-slots", workflow.DefaultVersion, 1) != workflow.DefaultVersion {
		err := runWholeWindows(ctx, input.Windows, &progress)
		cleanup, _ := workflow.NewDisconnectedContext(ctx)
		cleanup = workflow.WithActivityOptions(cleanup, workflow.ActivityOptions{
			StartToCloseTimeout: 30 * time.Second, ScheduleToCloseTimeout: time.Minute,
			RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 2},
		})
		if dropErr := workflow.ExecuteActivity(cleanup, "drop_chat_extraction_snapshot", map[string]any{"run_id": workflow.GetInfo(ctx).WorkflowExecution.ID}).Get(cleanup, nil); dropErr != nil {
			workflow.GetLogger(ctx).Warn("Window cache cleanup deferred to expiry")
		}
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

// A slot is a short-lived parent with one of five namespace-wide workflow IDs.
// Temporal admits one execution of each ID across all files and worker replicas.
// The nested child keeps its stable run ID and the existing result/query contract.
const WindowSlotWorkflowName = "ProcessChatWindowSlot"
const maxChatWindows = 5

func ProcessChatWindowSlot(ctx workflow.Context, window map[string]any) (wholeClaimsChild, error) {
	runID := window["run_id"].(string)
	child := wholeClaimsChild{RunID: runID, WorkflowID: runID}
	childCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
		WorkflowID:            runID,
		WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE,
	})
	if err := workflow.ExecuteChildWorkflow(childCtx, ClaimsWorkflowName, window).Get(ctx, &child); err != nil {
		if ctx.Err() != nil {
			return child, ctx.Err()
		}
		child.Status, child.Error = "failed", err.Error()
	} else {
		child.Status = "completed"
	}
	return child, nil
}

func runWholeWindows(ctx workflow.Context, windows []map[string]any, progress *WholeClaimsReceipt) error {
	type result struct {
		Index int
		Child wholeClaimsChild
	}
	results := workflow.NewBufferedChannel(ctx, maxChatWindows)
	next := 0
	for slot := 0; slot < min(maxChatWindows, len(windows)); slot++ {
		slot := slot
		workflow.Go(ctx, func(ctx workflow.Context) {
			for next < len(windows) && ctx.Err() == nil {
				i := next
				next++
				window := windows[i]
				runID := window["run_id"].(string)
				child := wholeClaimsChild{RunID: runID, WorkflowID: runID}
				for attempt := 0; ; attempt++ {
					slotCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
						WorkflowID:            fmt.Sprintf("chat-window-slot-%d", (slot+attempt)%maxChatWindows),
						WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
					})
					err := workflow.ExecuteChildWorkflow(slotCtx, WindowSlotWorkflowName, window).Get(ctx, &child)
					if ctx.Err() != nil {
						return
					}
					if temporal.IsWorkflowExecutionAlreadyStartedError(err) {
						if (attempt+1)%maxChatWindows == 0 && workflow.Sleep(ctx, 5*time.Second) != nil {
							return
						}
						continue
					}
					if err != nil {
						child.Status, child.Error = "failed", err.Error()
					}
					break
				}
				results.Send(ctx, result{i, child})
			}
		})
	}
	ordered := make([]wholeClaimsChild, len(windows))
	for range windows {
		var r result
		selectResult := workflow.NewSelector(ctx)
		selectResult.AddReceive(ctx.Done(), func(workflow.ReceiveChannel, bool) {})
		selectResult.AddReceive(results, func(c workflow.ReceiveChannel, _ bool) { c.Receive(ctx, &r) })
		selectResult.Select(ctx)
		if ctx.Err() != nil {
			return ctx.Err()
		}
		ordered[r.Index] = r.Child
		if r.Child.Status == "completed" {
			progress.Completed++
			progress.Candidates += r.Child.Candidates
			progress.ModelCalls += r.Child.ModelCalls
		} else {
			progress.Failed++
		}
		progress.Children = progress.Children[:0]
		for _, child := range ordered {
			if child.RunID != "" {
				progress.Children = append(progress.Children, child)
			}
		}
	}
	return nil
}
