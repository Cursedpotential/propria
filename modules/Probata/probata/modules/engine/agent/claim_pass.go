package agent

import (
	"context"
	"encoding/json"
	"errors"
	"github.com/tmc/langchaingo/chains"
	"github.com/tmc/langchaingo/schema"
	"github.com/tmc/langchaingo/tools"
)

// claimPass can call only the read tool bound to this reviewed revision.
// No source text, model-selected operations or decision tools enter the plan.
type claimPass struct{ read Tool }

func (p claimPass) GetInputKeys() []string  { return []string{"input"} }
func (p claimPass) GetOutputKeys() []string { return []string{"output"} }
func (p claimPass) GetTools() []tools.Tool  { return []tools.Tool{p.read} }
func (p claimPass) Plan(ctx context.Context, steps []schema.AgentStep, _ map[string]string, _ ...chains.ChainCallOption) ([]schema.AgentAction, *schema.AgentFinish, error) {
	if err := ctx.Err(); err != nil {
		return nil, nil, err
	}
	if len(steps) == 0 {
		return []schema.AgentAction{{Tool: p.read.Name(), ToolInput: "{}"}}, nil, nil
	}
	var receipt struct {
		Error   string
		Scanned *int
	}
	if len(steps) != 1 || steps[0].Action.Tool != p.read.Name() || json.Unmarshal([]byte(steps[0].Observation), &receipt) != nil || receipt.Error != "" || receipt.Scanned == nil {
		return nil, nil, errors.New("message retrieval did not return coverage")
	}
	return nil, &schema.AgentFinish{ReturnValues: map[string]any{"output": steps[0].Observation}}, nil
}

// RetrieveClaim runs as one read-only Activity. Only source references leave the worker.
func RetrieveClaim(ctx context.Context, pin ClaimPin) (Retrieval, error) {
	var result Retrieval
	var queryErr error
	plan := claimPass{read: Tool{name: "rank_message_sources", description: "Find related normalized messages in the authorized matter.", run: func(ctx context.Context, _ json.RawMessage) (any, error) {
		result, queryErr = rankMessages(ctx, pin)
		return map[string]int{"scanned": result.Scanned}, queryErr
	}}}
	executor := Executor{maxIterations: 2}
	answer, err := executor.execute(ctx, plan, "Find related sources for the approved claim")
	if queryErr != nil {
		return Retrieval{}, queryErr
	}
	if err != nil {
		return Retrieval{}, err
	}
	if len(answer.Steps) != 1 {
		return Retrieval{}, errors.New("missing retrieval receipt")
	}
	result.Tool = answer.Steps[0].Tool
	return result, nil
}
