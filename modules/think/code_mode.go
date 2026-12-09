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
	validate    func(any) error
}

func registerCodeOperation[T any](operations map[string]codeOperation, name, description string) {
	if strings.HasPrefix(name, "think_") {
		return
	}
	schema, err := jsonschema.For[T](nil)
	if err != nil {
		panic(fmt.Sprintf("derive code schema for %s: %v", name, err))
	}
	resolved, err := schema.Resolve(nil)
	if err != nil {
		panic(fmt.Sprintf("resolve code schema for %s: %v", name, err))
	}
	operations[name] = codeOperation{name, description, schema, resolved.Validate}
}

type codeInput struct {
	Code string         `json:"code" jsonschema:"JavaScript function body. Call think.graph_read({...}) and return a JSON value."`
	Vars map[string]any `json:"vars,omitempty" jsonschema:"Variables available as vars.*, including multiline source text. Never interpolate source text into code."`
}

func addCodeMode(server *mcp.Server, s *store, operations map[string]codeOperation) {
	names := make([]string, 0, len(operations))
	for name := range operations {
		names = append(names, name)
	}
	slices.Sort(names)
	mcp.AddTool(server, &mcp.Tool{Name: "think_code_search", Description: "Discover typed graph, memory, document and corpus functions callable from Think JavaScript.", Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true}},
		func(_ context.Context, _ *mcp.CallToolRequest, input struct {
			Query string `json:"query,omitempty"`
		}) (*mcp.CallToolResult, map[string]any, error) {
			matches := make([]codeOperation, 0, len(names))
			for _, name := range names {
				op := operations[name]
				if strings.Contains(strings.ToLower(name+" "+op.Description), strings.ToLower(input.Query)) {
					matches = append(matches, op)
				}
			}
			return nil, map[string]any{
				"operations": matches,
				"examples": map[string]string{
					"read_graph": `return think.graph_read({graph: vars.graph});`,
					"find_nodes": `return think.graph_search({graph: vars.graph, query: vars.query});`,
					"make_graph": `const {graph} = think.graph_create({title: vars.title}); return think.graph_write_node({graph: graph.id, title: vars.nodeTitle, text: vars.text});`,
				},
			}, nil
		})
	mcp.AddTool(server, &mcp.Tool{Name: "think_code_execute", Description: "Run JavaScript over registered Think functions with dynamic vars. Each completed operation persists independently. Use think_code_search for schemas and examples."},
		func(ctx context.Context, _ *mcp.CallToolRequest, input codeInput) (*mcp.CallToolResult, map[string]any, error) {
			result, err := executeThinkCode(ctx, s, operations, input)
			return nil, result, err
		})
}

func executeThinkCode(ctx context.Context, s *store, operations map[string]codeOperation, input codeInput) (map[string]any, error) {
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
	for name, operation := range operations {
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
			if err := operation.validate(args); err != nil {
				panic(vm.NewTypeError("%s: %s", name, err))
			}
			result, err := s.call(name, args)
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
