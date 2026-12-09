package main

import (
	"context"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func addGraphApp(server *mcp.Server, html []byte) {
	const uri = "ui://think/graph.html"
	const mime = "text/html;profile=mcp-app"
	server.AddResource(&mcp.Resource{
		URI: uri, Name: "Think graph", MIMEType: mime,
		Description: "View and edit Think graphs, search their entries, and trace reasoning runs.",
		Meta:        mcp.Meta{"ui": map[string]any{}},
	}, func(_ context.Context, _ *mcp.ReadResourceRequest) (*mcp.ReadResourceResult, error) {
		return &mcp.ReadResourceResult{Contents: []*mcp.ResourceContents{{
			URI: uri, MIMEType: mime, Text: string(html),
			Meta: mcp.Meta{"ui": map[string]any{"prefersBorder": true}},
		}}}, nil
	})
	mcp.AddTool(server, &mcp.Tool{
		Name:        "graph_open",
		Description: "Open Think's interactive graph workspace. Optionally open one graph by ID.",
		Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true},
		Meta:        mcp.Meta{"ui": map[string]any{"resourceUri": uri}, "ui/resourceUri": uri},
	}, func(_ context.Context, _ *mcp.CallToolRequest, input struct {
		Graph string `json:"graph,omitempty" jsonschema:"Graph or reasoning run ID to open"`
	}) (*mcp.CallToolResult, map[string]any, error) {
		return nil, map[string]any{"graph_id": input.Graph}, nil
	})
}
