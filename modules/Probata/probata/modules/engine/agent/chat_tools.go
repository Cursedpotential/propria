package agent

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"regexp"
	"time"

	"github.com/Cursedpotential/probata/engine/chatshistory"
	"github.com/tmc/langchaingo/chains"
	"github.com/tmc/langchaingo/schema"
	"github.com/tmc/langchaingo/tools"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// Bind each tool to one authorized task. The planner can select an operation,
// but cannot supply a different citation, Python command or review decision.
type chatPlan []tools.Tool

func (p chatPlan) GetInputKeys() []string  { return []string{"input"} }
func (p chatPlan) GetOutputKeys() []string { return []string{"output"} }
func (p chatPlan) GetTools() []tools.Tool  { return p }

func (p chatPlan) Plan(ctx context.Context, steps []schema.AgentStep, _ map[string]string, _ ...chains.ChainCallOption) ([]schema.AgentAction, *schema.AgentFinish, error) {
	if err := ctx.Err(); err != nil {
		return nil, nil, err
	}
	i := len(steps)
	if i > 0 && (i > len(p) || steps[i-1].Action.Tool != p[i-1].Name() || steps[i-1].Observation != "ok") {
		return nil, nil, errors.New("chat tool did not complete")
	}
	if i == len(p) {
		return nil, &schema.AgentFinish{ReturnValues: map[string]any{"output": "ok"}}, nil
	}
	return []schema.AgentAction{{Tool: p[i].Name(), ToolInput: "{}"}}, nil, nil
}

// Keep typed results and original Temporal errors outside model observations.
type chatTool struct {
	name        string
	description string
	call        func() error
}

func (t chatTool) Name() string        { return t.name }
func (t chatTool) Description() string { return t.description }
func (t chatTool) Call(ctx context.Context, input string) (string, error) {
	if err := ctx.Err(); err != nil {
		return "", err
	}
	if input != "{}" {
		return "", errors.New("chat tool takes no replacement input")
	}
	if err := t.call(); err != nil {
		return "", err
	}
	return "ok", nil
}

func (p chatPlan) run(ctx context.Context) error {
	executor := Executor{maxIterations: len(p) + 1}
	_, err := executor.execute(ctx, p, "Run the approved chat task")
	return err
}

var conversationID = regexp.MustCompile(`^chat-conversation-[0-9a-f]{64}$`)
var extractionID = regexp.MustCompile(`^chat-claims-[0-9a-f]{64}$`)

// StartWholeChat is the private Workbench command. Unlike general model tools,
// these tools are bound only after the owner and approved source are checked.
func (t *Tools) StartWholeChat(ctx context.Context, raw json.RawMessage) (any, error) {
	var task struct {
		RunID      string                       `json:"run_id"`
		Recipe     string                       `json:"recipe"`
		Settings   map[string]any               `json:"settings"`
		Selections []chatshistory.ChatSelection `json:"selections"`
	}
	if err := decodeStrict(raw, &task); err != nil {
		return nil, err
	}
	var input chatshistory.WholeClaimsInput
	existing := false
	plan := chatPlan{
		chatTool{"plan_chat_windows", "Bind approved spans to the saved extraction passes.", func() error {
			if !conversationID.MatchString(task.RunID) || task.Settings["conversation_run"] != task.RunID || len(task.Selections) == 0 || task.Recipe == "" {
				return errors.New("invalid chat task")
			}
			seen := make(map[string]bool)
			for _, selection := range task.Selections {
				if !extractionID.MatchString(selection.RunID) || seen[selection.RunID] || len(selection.Citation) == 0 {
					return errors.New("invalid or duplicate chat window")
				}
				seen[selection.RunID] = true
			}
			passes, _ := task.Settings["passes"].([]any)
			if len(passes) == 0 {
				return errors.New("missing saved chat passes")
			}
			for _, raw := range passes {
				pass, _ := raw.(map[string]any)
				id, _ := pass["id"].(string)
				if id == "" {
					return errors.New("missing chat pass ID")
				}
				input.PassIDs = append(input.PassIDs, id)
			}
			input.Settings, input.Selections, input.Recipe = task.Settings, task.Selections, task.Recipe
			return nil
		}},
		chatTool{"start_whole_chat", "Start or reopen the pinned Temporal extraction.", func() error {
			queue := os.Getenv("PROFFER_PROCESSING_QUEUE")
			if queue == "" {
				queue = t.Settings.TaskQueue
			}
			minutes := 5 + (15+4*len(input.PassIDs))*len(input.Selections)
			_, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
				ID: task.RunID, TaskQueue: queue,
				WorkflowIDConflictPolicy:                 enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
				WorkflowIDReusePolicy:                    enums.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE,
				WorkflowExecutionErrorWhenAlreadyStarted: true,
				WorkflowExecutionTimeout:                 time.Duration(minutes) * time.Minute,
			}, chatshistory.WholeClaimsWorkflowName, input)
			if temporal.IsWorkflowExecutionAlreadyStartedError(err) {
				existing = true
				return nil
			}
			return err
		}},
	}
	if err := plan.run(ctx); err != nil {
		return nil, err
	}
	slog.Info("Go agent handled whole chat", "windows", len(input.Selections), "passes", len(input.PassIDs), "existing", existing)
	return map[string]any{"run_id": task.RunID, "windows": len(task.Selections), "existing": existing}, nil
}

// ExtractClaims is registered under the original workflow type. The fixed
// LangChainGo plan is synchronous and model-free. Only Temporal activities
// cross the process boundary. Workflow cancellation and retries stay in Go.
func ExtractClaims(ctx workflow.Context, selection map[string]any) (map[string]any, error) {
	return chatshistory.ExtractClaims(ctx, selection, runChatTools)
}

func runChatTools(ctx, readCtx workflow.Context, selection map[string]any) (map[string]any, error) {
	var receipt map[string]any
	activity := func(wctx workflow.Context, name, description string) chatTool {
		return chatTool{name, description, func() error {
			workflow.GetLogger(ctx).Info("Chat agent tool", "tool", name)
			var result map[string]any
			if err := workflow.ExecuteActivity(wctx, name, selection).Get(ctx, &result); err != nil {
				return err
			}
			if result == nil {
				return fmt.Errorf("missing %s receipt", name)
			}
			switch name {
			case "read_chat_units":
				delete(selection, "run_configured_passes")
				selection[name] = result
			case "find_chat_omissions":
				selection[name] = result
			case "extract_approved_chat_claims":
				receipt = result
			}
			return nil
		}}
	}
	selection["run_configured_passes"] = true
	plan := chatPlan{
		activity(readCtx, "read_chat_units", "Run the pinned Python passes on one shared source read."),
		activity(ctx, "find_chat_omissions", "Check coverage against the same source."),
		activity(ctx, "extract_approved_chat_claims", "Stage source-linked drafts for owner review."),
	}
	// The SDK's workflow.Context is carried by each tool, not by the planner.
	if err := plan.run(context.Background()); err != nil {
		return nil, err
	}
	return receipt, nil
}
