package agent

import (
	"context"
	"errors"
	"fmt"

	"github.com/Cursedpotential/probata/engine/extraction/model"
	"github.com/tmc/langchaingo/agents"
	"github.com/tmc/langchaingo/llms"
	"github.com/tmc/langchaingo/schema"
	"github.com/tmc/langchaingo/tools"
)

// intermediateStepsKey is the result key langchaingo's executor uses for the tool calls when
// WithReturnIntermediateSteps is set.
const intermediateStepsKey = "intermediateSteps"

// systemMessage tells the model what it is for and what it must never do (E1 §2f).
const systemMessage = `You are the Propria engine agent inside proffer-worker. You run Matt Salem's package process: you start package runs and container runs in order, watch their progress, list what waits on Matt, and read the Brain.

Every tool takes one JSON object as its argument.

You never decide for Matt. You never answer a pause (P1 file metadata, P2 chunks, P3 candidates, conversation selection or the final commit), create a container, change container or package membership, or send a final commit. Only when Matt explicitly requests it, use split_chat_export or recover_chat_works with the exact placement references to write that tool's derived files for an already approved and placed package. A candidate rescan is only ever a dry run; applying it is Matt's go. A result marked skipped_takeout_locked is a candidate locked by a provisional Takeout: report it to Matt and never try to work around it. When something waits on Matt, say what it is, where, which revision, and since when, and stop there. You use full names as they appear in the data; you never invent people, dates or IDs. If a tool answers with an error, say what failed.`

// Executor runs one agent request: the langchaingo OpenAI functions agent over the tool set, through LiteLLM.
type Executor struct {
	llm           llms.Model
	tools         []tools.Tool
	maxIterations int
}

// NewExecutor builds the agent from the engine's one model configuration and the tool set.
// Inputs: the model config (extraction/model.ConfigFromEnv: LITELLM_BASE_URL, ENTITY_MODEL_ID default
// "default", ENTITY_MODEL_API_KEY_FILE holding the LiteLLM virtual key) and the tools. Outputs: the executor.
// Effects: none; no model call until Run.
func NewExecutor(config model.Config, toolList []Tool, maxIterations int) (*Executor, error) {
	llm, err := model.NewLangChainModel(config)
	if err != nil {
		return nil, fmt.Errorf("agent model client: %w", err)
	}
	list := make([]tools.Tool, 0, len(toolList))
	for _, tool := range toolList {
		list = append(list, tool)
	}
	return &Executor{llm: maxTokensModel{Model: llm, maxTokens: config.MaxTokens}, tools: list, maxIterations: maxIterations}, nil
}

// maxTokensModel adds the configured max tokens to every model call. The primary model is a reasoning model and
// answers with empty content below about 1,500 tokens (extraction/model.MinMaxTokens), so the cap is always sent.
type maxTokensModel struct {
	llms.Model
	maxTokens int
}

// GenerateContent calls the wrapped model with the max tokens option first, so a caller's own option still wins.
func (m maxTokensModel) GenerateContent(ctx context.Context, messages []llms.MessageContent, options ...llms.CallOption) (*llms.ContentResponse, error) {
	return m.Model.GenerateContent(ctx, messages, append([]llms.CallOption{llms.WithMaxTokens(m.maxTokens)}, options...)...)
}

// Answer is one request's result: the model's final text and the tool calls it made, in order.
type Answer struct {
	Output string     `json:"output"`
	Steps  []StepNote `json:"steps"`
}

// StepNote is one tool call as the request saw it.
type StepNote struct {
	Tool   string `json:"tool"`
	Input  string `json:"input"`
	Output string `json:"output"`
}

// Run answers one instruction. It holds no state between requests: everything durable lives in the workflows.
// Inputs: the instruction text. Outputs: the answer and its tool calls. Effects: model calls through LiteLLM and
// the tools the model picks (each a Temporal start, query, signal or tool workflow).
func (e *Executor) Run(ctx context.Context, instruction string) (Answer, error) {
	if instruction == "" {
		return Answer{}, errors.New("instruction required")
	}
	agent := agents.NewOpenAIFunctionsAgent(e.llm, e.tools, agents.NewOpenAIOption().WithSystemMessage(systemMessage))
	return e.execute(ctx, agent, instruction)
}

// execute shares the LangChainGo executor with the fixed, model-free claim pass.
func (e *Executor) execute(ctx context.Context, agent agents.Agent, instruction string) (Answer, error) {
	executor := agents.NewExecutor(agent, agents.WithMaxIterations(e.maxIterations), agents.WithReturnIntermediateSteps())
	result, err := executor.Call(ctx, map[string]any{"input": instruction})
	if err != nil {
		return Answer{}, err
	}
	answer := Answer{}
	if output, ok := result["output"].(string); ok {
		answer.Output = output
	}
	if steps, ok := result[intermediateStepsKey].([]schema.AgentStep); ok {
		for _, step := range steps {
			answer.Steps = append(answer.Steps, StepNote{Tool: step.Action.Tool, Input: step.Action.ToolInput, Output: step.Observation})
		}
	}
	return answer, nil
}
