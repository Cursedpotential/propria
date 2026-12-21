package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"
	"unicode"

	"github.com/dop251/goja"
	"github.com/google/jsonschema-go/jsonschema"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type codeOperation struct {
	Name        string             `json:"name"`
	Description string             `json:"description"`
	Input       *jsonschema.Schema `json:"input_schema"`
	ReadOnly    bool               `json:"read_only"`
	// CodeOnly operations are discoverable and callable through code mode
	// (think_code_search / think_code_execute) but are not exposed as noisy
	// top-level MCP tools. Auxiliary inference and orchestration internals
	// live here.
	CodeOnly bool `json:"-"`
	validate func(any) error
	run      func(map[string]any) (map[string]any, error)
}

func registerCodeOperation[T any](operations map[string]codeOperation, name, description string, readOnly bool, run func(map[string]any) (map[string]any, error)) {
	schema, err := jsonschema.For[T](nil)
	if err != nil {
		panic(fmt.Sprintf("derive code schema for %s: %v", name, err))
	}
	resolved, err := schema.Resolve(nil)
	if err != nil {
		panic(fmt.Sprintf("resolve code schema for %s: %v", name, err))
	}
	operations[name] = codeOperation{Name: name, Description: description, Input: schema, ReadOnly: readOnly, validate: resolved.Validate, run: run}
}

// registerTypedCodeOp derives the input schema from T, validates arguments
// against it, and hands the run function a decoded value of type T.
func registerTypedCodeOp[T any](operations map[string]codeOperation, name, description string, readOnly bool, run func(T) (map[string]any, error)) {
	schema, err := jsonschema.For[T](nil)
	if err != nil {
		panic(fmt.Sprintf("derive code schema for %s: %v", name, err))
	}
	resolved, err := schema.Resolve(nil)
	if err != nil {
		panic(fmt.Sprintf("resolve code schema for %s: %v", name, err))
	}
	operations[name] = codeOperation{Name: name, Description: description, Input: schema, ReadOnly: readOnly, validate: resolved.Validate,
		run: func(args map[string]any) (map[string]any, error) {
			var t T
			raw, err := json.Marshal(args)
			if err != nil {
				return nil, err
			}
			if err := json.Unmarshal(raw, &t); err != nil {
				return nil, err
			}
			return run(t)
		}}
}

func boolOrDefault(value *bool, def bool) bool {
	if value == nil {
		return def
	}
	return *value
}

func toString(value any) string {
	if text, ok := value.(string); ok {
		return text
	}
	return ""
}

type OperationInput struct {
	Operation string         `json:"operation,omitempty" jsonschema:"Exact operation name discovered with think_code_search"`
	Arguments map[string]any `json:"arguments,omitempty" jsonschema:"Typed argument object for the selected operation"`
}

type codeInput struct {
	OperationInput
	Code string         `json:"code,omitempty" jsonschema:"JavaScript function body. Call think.graph_read({...}) and return a JSON value."`
	Vars map[string]any `json:"vars,omitempty" jsonschema:"JSON variables available as vars.*, including multiline text"`
}

func callOperation(ctx context.Context, operations map[string]codeOperation, name string, args map[string]any, readOnly bool) (map[string]any, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	op, ok := operations[name]
	if !ok {
		return nil, fmt.Errorf("unknown operation %q; discover it with think_code_search", name)
	}
	if readOnly && !op.ReadOnly {
		return nil, fmt.Errorf("%s mutates data; use think_code_execute", name)
	}
	if args == nil {
		args = map[string]any{}
	}
	if err := op.validate(args); err != nil {
		return nil, fmt.Errorf("%s arguments: %w", name, err)
	}
	return op.run(args)
}

func addOperationTools(server *mcp.Server, operations map[string]codeOperation) {
	closedWorld := false
	for name, operation := range operations {
		if operation.CodeOnly {
			// Buried behind code mode: discoverable via think_code_search and
			// callable via think_code_execute, but not a top-level MCP tool.
			continue
		}
		mcp.AddTool(server, &mcp.Tool{
			Name: name, Description: operation.Description, InputSchema: operation.Input,
			Annotations: &mcp.ToolAnnotations{ReadOnlyHint: operation.ReadOnly, DestructiveHint: &closedWorld, OpenWorldHint: &closedWorld},
			Meta:        graphAppToolMeta(),
		}, func(ctx context.Context, _ *mcp.CallToolRequest, args map[string]any) (*mcp.CallToolResult, map[string]any, error) {
			result, err := callOperation(ctx, operations, name, args, false)
			return nil, result, err
		})
	}
}

func addCodeMode(server *mcp.Server, operations map[string]codeOperation) {
	names := make([]string, 0, len(operations))
	for name := range operations {
		names = append(names, name)
	}
	slices.Sort(names)
	mcp.AddTool(server, &mcp.Tool{Name: "think_code_search", Description: "Search Think by purpose, for example start a run, resume a run, or checkpoint. Use operation and arguments for an exact read.", Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true}, Meta: graphAppToolMeta()},
		func(ctx context.Context, _ *mcp.CallToolRequest, input struct {
			OperationInput
			Query string `json:"query,omitempty"`
		}) (*mcp.CallToolResult, map[string]any, error) {
			if input.Operation != "" {
				if input.Query != "" {
					return nil, nil, errors.New("provide either a discovery query or an operation")
				}
				result, err := callOperation(ctx, operations, input.Operation, input.Arguments, true)
				return nil, result, err
			}
			if len(input.Arguments) != 0 {
				return nil, nil, errors.New("operation is required when passing arguments")
			}
			query := strings.TrimSpace(strings.ToLower(input.Query))
			words := strings.FieldsFunc(query, func(ch rune) bool { return !unicode.IsLetter(ch) && !unicode.IsDigit(ch) })
			matches := make([]codeOperation, 0, len(names))
			scores := make(map[string]int)
			for _, name := range names {
				op := operations[name]
				key := strings.ToLower(name)
				description := strings.ToLower(op.Description)
				score := 0
				switch {
				case query == key:
					score = 100
				case strings.Contains(key+" "+description, query):
					score = 20
				default:
					for _, word := range words {
						if len(word) < 4 || word == "think" {
							continue
						}
						if strings.Contains(key, word) {
							score += 3
						} else if strings.Contains(description, word) {
							score++
						}
					}
				}
				if score > 0 {
					scores[name] = score
					matches = append(matches, op)
				}
			}
			if query != "" {
				slices.SortStableFunc(matches, func(a, b codeOperation) int { return scores[b.Name] - scores[a.Name] })
			}
			result := map[string]any{"operations": matches}
			if query == "" || slices.ContainsFunc(matches, func(op codeOperation) bool {
				return op.Name == "think_step" || op.Name == "think_resume"
			}) {
				result["workflow"] = map[string]any{
					"start": map[string]any{"tool": "think_code_execute", "operation": "think_step", "arguments": map[string]any{
						"kind": "start", "mode": "graph-of-thoughts", "method": "graph-thinking",
						"title": "Decision title", "text": "Question to decide and success criteria.",
					}},
					"resume": map[string]any{"tool": "think_code_search", "operation": "think_resume", "arguments": map[string]any{
						"graph": "<saved run ID>", "compact": true,
					}},
				}
			}
			return nil, result, nil
		})
	mcp.AddTool(server, &mcp.Tool{Name: "think_code_execute", Description: "Execute one typed Think operation or a JavaScript program with JSON variables. Each successful operation persists independently.", Meta: graphAppToolMeta()},
		func(ctx context.Context, _ *mcp.CallToolRequest, input codeInput) (*mcp.CallToolResult, map[string]any, error) {
			if input.Operation != "" {
				if input.Code != "" || len(input.Vars) != 0 {
					return nil, nil, errors.New("provide either one operation or a JavaScript program")
				}
				result, err := callOperation(ctx, operations, input.Operation, input.Arguments, false)
				return nil, result, err
			}
			if len(input.Arguments) != 0 {
				return nil, nil, errors.New("use vars for JavaScript or provide an operation")
			}
			result, err := executeThinkCode(ctx, operations, input)
			return nil, result, err
		})
}

func executeThinkCode(ctx context.Context, operations map[string]codeOperation, input codeInput) (map[string]any, error) {
	if len(input.Code) == 0 || len(input.Code) > 24*1024 {
		return nil, errors.New("code must contain 1..24576 bytes")
	}
	variables, err := json.Marshal(input.Vars)
	if err != nil || len(variables) > 2<<20 {
		return nil, errors.New("vars must be JSON and fit within 2 MiB")
	}
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	vm := goja.New()
	vm.SetMaxCallStackSize(128)
	stop := context.AfterFunc(ctx, func() { vm.Interrupt("Think code deadline exceeded") })
	defer stop()
	jsonObject := vm.Get("JSON").ToObject(vm)
	parse, _ := goja.AssertFunction(jsonObject.Get("parse"))
	marshal, _ := goja.AssertFunction(jsonObject.Get("stringify"))
	vars, err := parse(jsonObject, vm.ToValue(string(variables)))
	if err != nil {
		return nil, err
	}
	if goja.IsNull(vars) {
		vars = vm.NewObject()
	}
	if err := vm.Set("vars", vars); err != nil {
		return nil, err
	}
	api := vm.NewObject()
	completed := make([]string, 0)
	attempts := 0
	for name := range operations {
		if err := api.Set(name, func(call goja.FunctionCall) goja.Value {
			attempts++
			if attempts > 24 || ctx.Err() != nil {
				panic(vm.NewTypeError("Think code operation budget exceeded"))
			}
			raw, err := marshal(jsonObject, call.Argument(0))
			if err != nil || goja.IsUndefined(raw) || len(raw.String()) > 2<<20 {
				panic(vm.NewTypeError("operation arguments must be JSON and fit within 2 MiB"))
			}
			var args map[string]any
			if err := json.Unmarshal([]byte(raw.String()), &args); err != nil || args == nil {
				panic(vm.NewTypeError("operation arguments must be a JSON object"))
			}
			result, err := callOperation(ctx, operations, name, args, false)
			if err != nil {
				panic(vm.NewTypeError("%s: %s", name, err))
			}
			completed = append(completed, name)
			body, err := json.Marshal(result)
			if err != nil {
				panic(vm.NewTypeError("encode %s result", name))
			}
			value, err := parse(jsonObject, vm.ToValue(string(body)))
			if err != nil {
				panic(vm.NewTypeError("parse %s result", name))
			}
			return value
		}); err != nil {
			return nil, err
		}
	}
	if err := vm.Set("think", api); err != nil {
		return nil, err
	}
	value, err := vm.RunString("(function () {\n\"use strict\";\n" + input.Code + "\n})()")
	if err != nil {
		return nil, fmt.Errorf("Think code stopped after %v: %w", completed, err)
	}
	var output any
	if !goja.IsUndefined(value) {
		raw, err := marshal(jsonObject, value)
		if err != nil || goja.IsUndefined(raw) || len(raw.String()) > 2<<20 {
			return nil, fmt.Errorf("Think code output after %v must be JSON and fit within 2 MiB", completed)
		}
		if err := json.Unmarshal([]byte(raw.String()), &output); err != nil {
			return nil, err
		}
	}
	return map[string]any{"value": output, "completed": completed}, nil
}

// auxTaskKind is the strictly typed duty of the auxiliary model. Every value is
// a background or on-demand job the primary agent can delegate.
type auxTaskKind string

const (
	AuxGraphBuild       auxTaskKind = "graph_build"
	AuxGraphOrganize    auxTaskKind = "graph_organize"
	AuxBackgroundReason auxTaskKind = "background_reason"
	AuxDecomposeTasks   auxTaskKind = "decompose_tasks"
	AuxRecommendMethods auxTaskKind = "recommend_methods"
	AuxCompressContext  auxTaskKind = "compress_context"
	AuxRetrieveMemory   auxTaskKind = "retrieve_memory"
	AuxMonitorProgress  auxTaskKind = "monitor_progress"
	AuxSecondOpinion    auxTaskKind = "second_opinion"
	AuxReview           auxTaskKind = "review"
)

var auxTaskKinds = map[auxTaskKind]bool{
	AuxGraphBuild: true, AuxGraphOrganize: true, AuxBackgroundReason: true,
	AuxDecomposeTasks: true, AuxRecommendMethods: true, AuxCompressContext: true,
	AuxRetrieveMemory: true, AuxMonitorProgress: true, AuxSecondOpinion: true,
	AuxReview: true,
}

// auxAssistInput is the typed input for the code-mode-only think.aux_assist
// operation. It is deliberately not exposed as a top-level MCP tool.
type auxAssistInput struct {
	Graph    string      `json:"graph,omitempty" jsonschema:"Graph or run scope for this assist request (informational)"`
	Run      string      `json:"run,omitempty" jsonschema:"Reasoning run ID for scoped context (informational)"`
	TaskKind auxTaskKind `json:"task_kind,omitempty" jsonschema:"Duty of the auxiliary model: graph_build, graph_organize, background_reason, decompose_tasks, recommend_methods, compress_context, retrieve_memory, monitor_progress, second_opinion or review"`
	Prompt   string      `json:"prompt" jsonschema:"Question or task for the auxiliary model"`
}

// auxAssistResult is the typed result returned by think.aux_assist.
type auxAssistResult struct {
	Status       string `json:"status"` // ok | disabled | error
	TaskKind     string `json:"task_kind"`
	Result       string `json:"result,omitempty"`
	ModelUsed    string `json:"model_used,omitempty"`
	FallbackUsed bool   `json:"fallback_used,omitempty"`
	LatencyMs    int64  `json:"latency_ms,omitempty"`
	InputTokens  int    `json:"input_tokens,omitempty"`
	OutputTokens int    `json:"output_tokens,omitempty"`
	Error        string `json:"error,omitempty"`
}

const auxDisabledError = "auxiliary inference is disabled; set THINK_AUX_API_BASE, THINK_AUX_API_KEY and THINK_AUX_MODEL (optionally THINK_AUX_FALLBACK_MODEL)"

func addAuxOperation(operations map[string]codeOperation) {
	registerTypedCodeOp[auxAssistInput](operations, "think.aux_assist", "Auxiliary model assist (code mode only). Calls the env-configured auxiliary OpenAI-compatible model (/chat/completions; LiteLLM / NVIDIA NIM compatible) and returns a typed structured result with status, the model used, fallback and latency. Configured from THINK_AUX_API_BASE, THINK_AUX_API_KEY, THINK_AUX_MODEL and THINK_AUX_FALLBACK_MODEL; disabled gracefully when unset. Not exposed as a top-level MCP tool.", true, func(input auxAssistInput) (map[string]any, error) {
		if strings.TrimSpace(input.Prompt) == "" {
			return nil, errors.New("prompt is required")
		}
		if input.TaskKind != "" && !auxTaskKinds[input.TaskKind] {
			return nil, fmt.Errorf("invalid task_kind %q; expected one of graph_build, graph_organize, background_reason, decompose_tasks, recommend_methods, compress_context, retrieve_memory, monitor_progress, second_opinion, review", input.TaskKind)
		}
		client := auxClientFromEnv()
		result := auxAssistResult{Status: "ok", TaskKind: string(input.TaskKind)}
		if !client.enabled {
			result.Status = "disabled"
			result.Error = auxDisabledError
			return map[string]any{
				"status": result.Status, "task_kind": result.TaskKind,
				"error": result.Error,
			}, nil
		}
		outcome, latency, fallback, err := client.chat(context.Background(), input.Prompt)
		result.ModelUsed = outcome.Model
		result.FallbackUsed = fallback
		result.LatencyMs = latency.Milliseconds()
		result.InputTokens = outcome.PromptTokens
		result.OutputTokens = outcome.CompletionTokens
		if err != nil {
			result.Status = "error"
			result.Error = err.Error()
			return map[string]any{
				"status": result.Status, "task_kind": result.TaskKind, "model_used": result.ModelUsed,
				"fallback_used": result.FallbackUsed, "latency_ms": result.LatencyMs,
				"input_tokens": result.InputTokens, "output_tokens": result.OutputTokens,
				"error": result.Error,
			}, nil
		}
		result.Result = outcome.Text
		return map[string]any{
			"status": result.Status, "task_kind": result.TaskKind, "result": result.Result,
			"model_used": result.ModelUsed, "fallback_used": result.FallbackUsed,
			"latency_ms": result.LatencyMs, "input_tokens": result.InputTokens,
			"output_tokens": result.OutputTokens,
		}, nil
	})
	op := operations["think.aux_assist"]
	op.CodeOnly = true
	operations["think.aux_assist"] = op
}

// commandsListInput is the typed input for the code-mode-only think.commands_list
// operation: selective slash command discovery with optional query and category filters.
type commandsListInput struct {
	Query    string `json:"query,omitempty" jsonschema:"Filter commands by name, description or category"`
	Category string `json:"category,omitempty" jsonschema:"Restrict to one category: navigation, reasoning, orchestration, chat or history"`
}

type commandTarget struct {
	Kind string `json:"kind"` // operation | preset | action
	Name string `json:"name"`
	// Args are the default arguments the UI pre-fills when the command runs, JSON-encoded.
	Args string `json:"args,omitempty"`
}

type commandItem struct {
	Name        string `json:"name"`
	Description string `json:"description"`
	Category    string `json:"category"`
	// ArgsSchema documents the accepted argument shape, JSON-encoded.
	ArgsSchema string        `json:"args_schema,omitempty"`
	Target     commandTarget `json:"target"`
}

// catalogCommands is the selective slash-command registry, mirrored in the UI
// (modules/think/ui/src/model.ts). Keep both lists in sync.
func catalogCommands() []commandItem {
	return []commandItem{
		{
			Name:        "/think",
			Description: "Start or resume a reasoning run with objective anchoring (structure, modes, techniques, deliverable).",
			Category:    "reasoning",
			ArgsSchema:  `{"title":"","text":"","structure":"network","thinking_modes":["systems"],"techniques":["pre_mortem"],"objective":"","deliverable":""}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step"},
		},
		{
			Name:        "/sequential",
			Description: "Sequential run sharing one run state; orchestration and the ReAct loop stay on.",
			Category:    "reasoning",
			ArgsSchema:  `{"kind":"start","structure":"sequential","thinking_modes":["systems"],"techniques":["five_whys"],"sequential_orchestration":true,"react_enabled":true}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step", Args: `{"kind":"start","structure":"sequential","sequential_orchestration":true,"react_enabled":true}`},
		},
		{
			Name:        "/graph",
			Description: "Open the graph workspace in memory mode.",
			Category:    "navigation",
			Target:      commandTarget{Kind: "action", Name: "open_graph"},
		},
		{
			Name:        "/second-order",
			Description: "Second-order pass: examine effects beyond the immediate consequences.",
			Category:    "reasoning",
			ArgsSchema:  `{"kind":"start","structure":"dag","thinking_modes":["second_order"],"techniques":["sensitivity_analysis"]}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step", Args: `{"kind":"start","structure":"dag","thinking_modes":["second_order"]}`},
		},
		{
			Name:        "/counterfactual",
			Description: "Counterfactual analysis: what would reverse or change the conclusion.",
			Category:    "reasoning",
			ArgsSchema:  `{"kind":"start","thinking_modes":["counterfactual"],"techniques":["thought_experiment"]}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step", Args: `{"kind":"start","thinking_modes":["counterfactual"]}`},
		},
		{
			Name:        "/hypothesis",
			Description: "Hypothesis testing: state a falsifiable check and the evidence that would decide it.",
			Category:    "reasoning",
			ArgsSchema:  `{"kind":"start","techniques":["hypothesis_testing"],"thinking_modes":["abductive"]}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step", Args: `{"kind":"start","techniques":["hypothesis_testing"]}`},
		},
		{
			Name:        "/experiment",
			Description: "Thought experiment: explore an idea without side effects.",
			Category:    "reasoning",
			ArgsSchema:  `{"kind":"start","thinking_modes":["systems"],"techniques":["thought_experiment"]}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step", Args: `{"kind":"start","thinking_modes":["systems"],"techniques":["thought_experiment"]}`},
		},
		{
			Name:        "/compare",
			Description: "Compare options with a decision matrix and recorded tradeoffs.",
			Category:    "reasoning",
			ArgsSchema:  `{"kind":"start","structure":"dag","techniques":["decision_matrix"],"thinking_modes":["first_principles"]}`,
			Target:      commandTarget{Kind: "operation", Name: "think_step", Args: `{"kind":"start","structure":"dag","techniques":["decision_matrix"]}`},
		},
		{
			Name:        "/resume",
			Description: "Resume the latest reasoning run from its saved checkpoint.",
			Category:    "navigation",
			Target:      commandTarget{Kind: "action", Name: "resume_latest"},
		},
		{
			Name:        "/history",
			Description: "Show the list of reasoning runs and saved graphs.",
			Category:    "navigation",
			Target:      commandTarget{Kind: "action", Name: "list_runs"},
		},
		{
			Name:        "/menu",
			Description: "Open this command menu.",
			Category:    "navigation",
			Target:      commandTarget{Kind: "action", Name: "open_menu"},
		},
	}
}

func registerCommandsList(operations map[string]codeOperation) {
	registerTypedCodeOp[commandsListInput](operations, "think.commands_list", "Discover selective slash commands and their argument schemas (code mode only). Filter by query or category.", true, func(input commandsListInput) (map[string]any, error) {
		query := strings.ToLower(strings.TrimSpace(input.Query))
		category := strings.ToLower(strings.TrimSpace(input.Category))
		matched := make([]commandItem, 0, len(catalogCommands()))
		for _, command := range catalogCommands() {
			if query != "" && !strings.Contains(strings.ToLower(command.Name+" "+command.Description+" "+command.Category), query) {
				continue
			}
			if category != "" && command.Category != category {
				continue
			}
			matched = append(matched, command)
		}
		return map[string]any{"commands": matched}, nil
	})
}

// registerOrchestrationOperations registers the CodeOnly Cognitive Orchestration
// operations. They are persisted onto the active graph/run through the store,
// make zero mandatory LLM calls, and are never top-level MCP tools.
func registerOrchestrationOperations(s *store, operations map[string]codeOperation) {
	registerCommandsList(operations)
	registerTypedCodeOp[orchestrateInput](operations, "think.orchestrate", "Coordinate a reasoning run: structure, thinking modes, techniques, specialist roles and shared run state. Starts a run when none is given, otherwise records the plan as a step in the existing run.", false, func(args orchestrateInput) (map[string]any, error) {
		return orchestrateRun(s, args)
	})
	registerTypedCodeOp[ultrathinkInput](operations, "think.ultrathink", "Deep multi-stage structured pass anchored to objective, deliverable and success criteria: frame, examine, conclude. Zero mandatory LLM calls; every stage is persisted to the run.", false, func(args ultrathinkInput) (map[string]any, error) {
		return ultrathinkRun(s, args)
	})
	registerTypedCodeOp[multiPerspectiveInput](operations, "think.multi_perspective", "Typed multi-angle evaluation: one reasoned step per distinct speaker/role label over the same subject.", false, func(args multiPerspectiveInput) (map[string]any, error) {
		return multiPerspectiveRun(s, args)
	})
	registerTypedCodeOp[constructiveDissentInput](operations, "think.constructive_dissent", "Structured adversarial pass: surfaces failure modes and alternative readings of a proposition as critique steps.", false, func(args constructiveDissentInput) (map[string]any, error) {
		return constructiveDissentRun(s, args)
	})
}

type orchestrateInput struct {
	Graph                   string   `json:"graph,omitempty" jsonschema:"Run graph ID (created when omitted)"`
	Run                     string   `json:"run,omitempty" jsonschema:"Existing run to coordinate within"`
	Title                   string   `json:"title,omitempty" jsonschema:"Run title"`
	Objective               string   `json:"objective,omitempty" jsonschema:"What the run decides or produces"`
	Deliverable             string   `json:"deliverable,omitempty" jsonschema:"Concrete work product"`
	Structure               string   `json:"structure,omitempty" jsonschema:"chain, sequential, tree, forest, dag, network or cognitive_orchestration"`
	ThinkingModes           []string `json:"thinking_modes,omitempty" jsonschema:"Cognitive modes applied to this run"`
	Techniques              []string `json:"techniques,omitempty" jsonschema:"Analytical techniques applied to this run"`
	Roles                   []string `json:"roles,omitempty" jsonschema:"Specialist roles consulted by the orchestration"`
	Method                  string   `json:"method,omitempty" jsonschema:"Exact method id from think_methods (defaults to graph-thinking)"`
	Depth                   string   `json:"depth,omitempty" jsonschema:"adaptive, micro, focused or full"`
	SequentialOrchestration *bool    `json:"sequential_orchestration,omitempty"`
	ReactEnabled            *bool    `json:"react_enabled,omitempty"`
	ManualLock              *bool    `json:"manual_lock,omitempty"`
}

type ultrathinkInput struct {
	Graph           string   `json:"graph,omitempty" jsonschema:"Run graph ID (created when omitted)"`
	Run             string   `json:"run,omitempty" jsonschema:"Existing run to deepen"`
	Objective       string   `json:"objective" jsonschema:"What this pass decides or produces"`
	Deliverable     string   `json:"deliverable,omitempty" jsonschema:"Concrete work product being examined"`
	SuccessCriteria []string `json:"success_criteria,omitempty" jsonschema:"How you will know the pass is done"`
	Structure       string   `json:"structure,omitempty" jsonschema:"chain, sequential, tree, forest, dag, network or cognitive_orchestration"`
	Depth           string   `json:"depth,omitempty" jsonschema:"adaptive, micro, focused or full (defaults to full)"`
}

type multiPerspectiveInput struct {
	Graph        string   `json:"graph,omitempty" jsonschema:"Run graph ID (created when omitted)"`
	Run          string   `json:"run,omitempty" jsonschema:"Existing run to evaluate within"`
	Subject      string   `json:"subject" jsonschema:"Question, option or artifact being evaluated"`
	Perspectives []string `json:"perspectives" jsonschema:"Distinct speaker/role labels, one reasoned step each"`
}

type constructiveDissentInput struct {
	Graph               string   `json:"graph,omitempty" jsonschema:"Run graph ID (created when omitted)"`
	Run                 string   `json:"run,omitempty" jsonschema:"Existing run to extend"`
	Proposition         string   `json:"proposition" jsonschema:"Claim or plan to stress-test"`
	FailureModes        []string `json:"failure_modes,omitempty" jsonschema:"Ways the proposition could fail"`
	AlternativeReadings []string `json:"alternative_readings,omitempty" jsonschema:"Plausible alternative readings of the same evidence"`
}

func orchestrateRun(s *store, args orchestrateInput) (map[string]any, error) {
	structure := strings.TrimSpace(args.Structure)
	if structure == "" {
		structure = "cognitive_orchestration"
	}
	depth := strings.TrimSpace(args.Depth)
	if depth == "" {
		depth = "focused"
	}
	method := strings.TrimSpace(args.Method)
	if method == "" {
		method = "graph-thinking"
	}
	title := strings.TrimSpace(args.Title)
	if title == "" {
		title = "Orchestrated run (" + structure + ")"
	}
	text := strings.TrimSpace(args.Objective)
	if args.Deliverable != "" {
		text += " — deliverable: " + args.Deliverable
	}

	startRun := func() (map[string]any, error) {
		input := map[string]any{
			"title": title, "text": text, "kind": "start", "mode": modeForStructure(structure),
			"method": method, "depth": depth,
			"structure":                structure,
			"thinking_modes":           args.ThinkingModes,
			"techniques":               args.Techniques,
			"objective":                args.Objective,
			"deliverable":              args.Deliverable,
			"react_enabled":            boolOrDefault(args.ReactEnabled, true),
			"sequential_orchestration": boolOrDefault(args.SequentialOrchestration, true),
			"manual_lock":              boolOrDefault(args.ManualLock, false),
		}
		if len(args.Roles) > 0 {
			subtasks := make([]map[string]any, 0, len(args.Roles))
			for index, role := range args.Roles {
				subtasks = append(subtasks, map[string]any{
					"id": fmt.Sprintf("role-%d", index+1), "title": role,
					"status": "open", "dependencies": []string{}, "revision": 0, "verification": "",
				})
			}
			input["subtasks"] = subtasks
		}
		return s.call("think_step", input)
	}

	if args.Run != "" {
		plan := strings.TrimSpace(args.Objective)
		if plan == "" {
			plan = "Coordinate " + structure + " with modes " + strings.Join(args.ThinkingModes, ", ")
		}
		body := plan
		if args.Deliverable != "" {
			body += ". Deliverable: " + args.Deliverable
		}
		out, err := s.call("think_step", map[string]any{
			"graph": args.Run, "kind": "thought", "title": "Orchestration plan", "text": body,
		})
		if err != nil {
			return nil, err
		}
		return map[string]any{
			"graph": args.Run, "run": args.Run, "step": entryID(out), "process": out["process"], "coordinated": true,
		}, nil
	}
	out, err := startRun()
	if err != nil {
		return nil, err
	}
	return map[string]any{
		"graph": out["graph"], "run": out["run"], "process": out["process"], "coordinated": true,
	}, nil
}

func ultrathinkRun(s *store, args ultrathinkInput) (map[string]any, error) {
	structure := strings.TrimSpace(args.Structure)
	if structure == "" {
		structure = "cognitive_orchestration"
	}
	depth := strings.TrimSpace(args.Depth)
	if depth == "" {
		depth = "full"
	}
	objective := strings.TrimSpace(args.Objective)
	if objective == "" {
		return nil, errors.New("objective is required")
	}
	deliverable := strings.TrimSpace(args.Deliverable)

	var run string
	var lastOut map[string]any
	var err error
	if args.Run == "" {
		lastOut, err = s.call("think_step", map[string]any{
			"title": "Ultrathink — " + objective, "text": objective, "kind": "start", "mode": "graph-of-thoughts",
			"method": "graph-thinking", "depth": depth, "structure": structure,
			"objective": objective, "deliverable": deliverable, "success_criteria": args.SuccessCriteria,
			"react_enabled": true, "sequential_orchestration": true,
		})
		if err != nil {
			return nil, err
		}
		run = toString(lastOut["run"])
	} else {
		run = args.Run
	}
	record := func(kind, title, text string) error {
		out, callErr := s.call("think_step", map[string]any{
			"graph": run, "kind": kind, "title": title, "text": text,
		})
		if callErr != nil {
			return callErr
		}
		lastOut = out
		return nil
	}
	examine := "Examine the deliverable against the success criteria."
	if deliverable != "" {
		examine = "Deliverable: " + deliverable + ". " + examine
	}
	if len(args.SuccessCriteria) > 0 {
		examine += " Criteria: " + strings.Join(args.SuccessCriteria, "; ")
	}
	if err := record("thought", "Frame the objective", objective); err != nil {
		return nil, err
	}
	if err := record("thought", "Examine deliverable and criteria", examine); err != nil {
		return nil, err
	}
	verdict := "Verdict: proceed with the objective as framed."
	if deliverable != "" {
		verdict = "Verdict: the deliverable '" + deliverable + "' addresses the objective under the stated success criteria."
	}
	if err := record("conclusion", "Record the verdict", verdict); err != nil {
		return nil, err
	}
	return map[string]any{
		"graph": run, "run": run, "steps": []string{}, "pass": "ultrathink", "process": lastOut["process"],
	}, nil
}

func multiPerspectiveRun(s *store, args multiPerspectiveInput) (map[string]any, error) {
	subject := strings.TrimSpace(args.Subject)
	if subject == "" {
		return nil, errors.New("subject is required")
	}
	seen := make(map[string]bool)
	var labels []string
	for _, label := range args.Perspectives {
		label = strings.TrimSpace(label)
		if label == "" || seen[label] {
			continue
		}
		seen[label] = true
		labels = append(labels, label)
	}
	if len(labels) == 0 {
		return nil, errors.New("provide at least one perspective")
	}
	var run string
	if args.Run == "" {
		out, err := s.call("think_step", map[string]any{
			"title": "Multi-perspective evaluation — " + subject, "text": subject, "kind": "start",
			"mode": "graph-of-thoughts", "method": "graph-thinking", "depth": "focused",
			"structure": "cognitive_orchestration", "objective": subject,
			"react_enabled": true, "sequential_orchestration": true,
		})
		if err != nil {
			return nil, err
		}
		run = toString(out["run"])
	} else {
		run = args.Run
	}
	steps := make([]map[string]string, 0, len(labels))
	for _, label := range labels {
		out, err := s.call("think_step", map[string]any{
			"graph": run, "kind": "thought", "title": "Perspective: " + label,
			"text": subject + " — viewed through the " + label + " lens.",
		})
		if err != nil {
			return nil, err
		}
		steps = append(steps, map[string]string{"label": label, "step": entryID(out)})
	}
	return map[string]any{"graph": run, "run": run, "steps": steps}, nil
}

func constructiveDissentRun(s *store, args constructiveDissentInput) (map[string]any, error) {
	proposition := strings.TrimSpace(args.Proposition)
	if proposition == "" {
		return nil, errors.New("proposition is required")
	}
	var run string
	if args.Run == "" {
		out, err := s.call("think_step", map[string]any{
			"title": "Constructive dissent — " + proposition, "text": proposition, "kind": "start",
			"mode": "graph-of-thoughts", "method": "graph-thinking", "depth": "focused",
			"structure": "cognitive_orchestration", "objective": proposition,
			"react_enabled": true, "sequential_orchestration": true,
		})
		if err != nil {
			return nil, err
		}
		run = toString(out["run"])
	} else {
		run = args.Run
	}
	steps := make([]map[string]string, 0)
	record := func(kind, title, text string) error {
		out, err := s.call("think_step", map[string]any{
			"graph": run, "kind": kind, "title": title, "text": text,
		})
		if err != nil {
			return err
		}
		steps = append(steps, map[string]string{"title": title, "step": entryID(out)})
		return nil
	}
	for index, mode := range args.FailureModes {
		mode = strings.TrimSpace(mode)
		if mode == "" {
			continue
		}
		if err := record("critique", fmt.Sprintf("Failure mode %d", index+1), mode+": "+proposition); err != nil {
			return nil, err
		}
	}
	for index, reading := range args.AlternativeReadings {
		reading = strings.TrimSpace(reading)
		if reading == "" {
			continue
		}
		if err := record("critique", fmt.Sprintf("Alternative reading %d", index+1), reading); err != nil {
			return nil, err
		}
	}
	return map[string]any{"graph": run, "run": run, "steps": steps}, nil
}

func modeForStructure(structure string) string {
	switch structure {
	case "sequential":
		return "sequential-thinking"
	case "tree":
		return "tree-of-thoughts"
	default:
		return "graph-of-thoughts"
	}
}

func entryID(out map[string]any) string {
	if entry, ok := out["entry"].(map[string]any); ok {
		return toString(entry["id"])
	}
	return ""
}
