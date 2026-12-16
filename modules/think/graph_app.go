package main

import (
	"context"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func graphAppToolMeta() mcp.Meta {
	audience := []string{"model", "app"}
	return mcp.Meta{"ui": map[string]any{"visibility": audience, "audience": audience}}
}

func addGraphApp(server *mcp.Server, html []byte) {
	const uri = "ui://think/graph.html"
	const mime = "text/html;profile=mcp-app"
	policy := mcp.Meta{"ui": map[string]any{
		"prefersBorder": true,
		"csp": map[string]any{
			"connectDomains": []string{}, "resourceDomains": []string{},
			"frameDomains": []string{}, "baseUriDomains": []string{},
		},
		"sandbox": []string{"allow-scripts"},
	}}
	server.AddResource(&mcp.Resource{
		URI: uri, Name: "Think graph", MIMEType: mime,
		Description: "View and edit Think graphs, search their entries, and trace reasoning runs.",
		Meta:        policy,
	}, func(_ context.Context, _ *mcp.ReadResourceRequest) (*mcp.ReadResourceResult, error) {
		return &mcp.ReadResourceResult{Contents: []*mcp.ResourceContents{{
			URI: uri, MIMEType: mime, Text: string(html),
			Meta: policy,
		}}}, nil
	})
	mcp.AddTool(server, &mcp.Tool{
		Name:        "graph_open",
		Description: "Open Unified Thinking with the method library, comparison, graph and notebook. Call directly after starting a run with its graph ID.",
		Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true},
		Meta: mcp.Meta{
			"ui": map[string]any{"resourceUri": uri}, "ui/resourceUri": uri,
			"openai/ui": map[string]any{"entrypoints": []map[string]string{{"type": "global"}, {"type": "thread"}}},
		},
	}, func(_ context.Context, _ *mcp.CallToolRequest, input struct {
		Graph string `json:"graph,omitempty" jsonschema:"Graph or reasoning run ID to open"`
	}) (*mcp.CallToolResult, map[string]any, error) {
		return nil, map[string]any{"graph_id": input.Graph}, nil
	})
}
