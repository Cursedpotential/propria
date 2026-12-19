package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"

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
	mcp.AddTool(server, &mcp.Tool{Name: "think_code_search", Description: "Discover Think operations and their schemas by query, or perform an exact read using operation and arguments.", Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true}, Meta: graphAppToolMeta()},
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
			matches := make([]codeOperation, 0, len(names))
			for _, name := range names {
				op := operations[name]
				if strings.Contains(strings.ToLower(name+" "+op.Description), strings.ToLower(input.Query)) {
					matches = append(matches, op)
				}
			}
			return nil, map[string]any{"operations": matches}, nil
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

// auxAssistInput is the typed input for the code-mode-only think.aux_assist
// operation. It is deliberately not exposed as a top-level MCP tool.
type auxAssistInput struct {
	Graph          string `json:"graph,omitempty" jsonschema:"Graph or run scope for this assist request (informational)"`
	Run            string `json:"run,omitempty" jsonschema:"Reasoning run ID for scoped context (informational)"`
	Prompt         string `json:"prompt" jsonschema:"Question or task for the auxiliary model"`
}

func addAuxOperation(operations map[string]codeOperation) {
	registerCodeOperation[auxAssistInput](operations, "think.aux_assist", "Auxiliary model assist (code mode only). Calls the env-configured auxiliary OpenAI-compatible model (/chat/completions; LiteLLM / NVIDIA NIM compatible) and returns a concise structured result with the model used, latency and token usage. Configured from THINK_AUX_API_BASE, THINK_AUX_API_KEY, THINK_AUX_MODEL and THINK_AUX_FALLBACK_MODEL; disabled gracefully when unset. Not exposed as a top-level MCP tool.", true, func(args map[string]any) (map[string]any, error) {
		prompt, _ := args["prompt"].(string)
		graph, _ := args["graph"].(string)
		run, _ := args["run"].(string)
		if strings.TrimSpace(prompt) == "" {
			return nil, errors.New("prompt is required")
		}
		client := auxClientFromEnv()
		outcome, latency, err := client.chat(context.Background(), prompt)
		result := map[string]any{
			"graph":           graph,
			"run":             run,
			"disabled":        !client.enabled,
			"model":           outcome.Model,
			"latency_ms":      latency.Milliseconds(),
			"prompt_tokens":   outcome.PromptTokens,
			"completion_tokens": outcome.CompletionTokens,
			"total_tokens":    outcome.TotalTokens,
		}
		if err != nil {
			result["error"] = err.Error()
			return result, nil
		}
		result["result"] = outcome.Text
		return result, nil
	})
	op := operations["think.aux_assist"]
	op.CodeOnly = true
	operations["think.aux_assist"] = op
}
