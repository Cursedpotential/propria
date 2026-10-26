package proffer

import (
	"bytes"
	"context"
	"encoding/json"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/stagegraph"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// TestDocumentActualPythonStages checks Go/JSON/Python stage compatibility with installed Chonkie and NIM.
// Inputs: explicitly enabled server-side runner; outputs: real stage references and counts.
// Effects: synthetic retained files and paid provider calls only when opted in. The runner uses a test publication sink.
// This SDK integration does not claim production Temporal polling or a live Weaviate write.
func TestDocumentActualPythonStages(t *testing.T) {
	runner := os.Getenv("NARRATIVE_STAGE_RUNNER")
	if runner == "" {
		t.Skip("set NARRATIVE_STAGE_RUNNER only on the configured server for real Chonkie/NIM integration")
	}
	root := t.TempDir()
	source := filepath.Join(root, "story.md")
	text := "# Synthetic account\nI remember visiting the library in winter; the exact day is unknown.\n\n# Garden\nThe apple tree needed water. Unicode: café 雪 🌳.\n"
	if err := os.WriteFile(source, []byte(text), 0600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("AI_CONTEXT_SOURCE_ROOT", root)
	t.Setenv("DOCUMENT_CONTEXT_ROOT", filepath.Join(root, "derived"))
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.OnGetVersion(contextDocumentV2ChangeID, workflow.DefaultVersion, workflow.Version(1)).Return(workflow.DefaultVersion)
	env.SetTestTimeout(5 * time.Minute)
	env.RegisterActivityWithOptions(func(context.Context, ContextSourceRegistrationRequest) (ContextSourceRegistrationResult, error) {
		return ContextSourceRegistrationResult{Status: "registered", SourceVersionRef: "3d267a43-2427-451d-9514-00d3543cab36", ReceiptRef: "synthetic-registration"}, nil
	}, activity.RegisterOptions{Name: contextRegisterActivityName})
	for _, descriptor := range stagegraph.DocumentContextStages {
		name := string(descriptor.ID)
		env.RegisterActivityWithOptions(func(ctx context.Context, in DocumentContextRequest) (DocumentContextReceipt, error) {
			data, err := json.Marshal(in)
			if err != nil {
				return DocumentContextReceipt{}, err
			}
			cmd := exec.CommandContext(ctx, "python", runner, name)
			cmd.Stdin = bytes.NewReader(data)
			var stderr bytes.Buffer
			cmd.Stderr = &stderr
			out, err := cmd.Output()
			if err != nil {
				t.Logf("stage %s failed: %s", name, stderr.String())
				return DocumentContextReceipt{}, err
			}
			var result DocumentContextReceipt
			err = json.Unmarshal(out, &result)
			return result, err
		}, activity.RegisterOptions{Name: name})
	}
	env.ExecuteWorkflow(contextFirstWorkflow, WorkflowInput{ContextContract: ContextContractVersion, RequestID: "context-source:installed-stage-test", ActorSubjectUID: "synthetic-owner", SourceRef: Ref((&url.URL{Scheme: "file", Path: source}).String()), SourceKind: "narrative", DeclaredFormat: "markdown", DocumentAttribution: "owner_account"})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var result WorkflowResult
	if err := env.GetWorkflowResult(&result); err != nil {
		t.Fatal(err)
	}
	if result.Context.Status != "complete" || result.Context.ObjectsVerified != result.Context.Chunks || result.Context.Chunks < 1 || result.Context.EmbeddingModelID != "nvidia/nemotron-3-embed-1b" {
		t.Fatalf("actual stage integration incomplete: %+v", result.Context)
	}
	t.Logf("real Chonkie/NIM stage integration: chunks=%d written=%d verified=%d model=%s; SDK orchestration and test publication sink", result.Context.Chunks, result.Context.ObjectsWritten, result.Context.ObjectsVerified, result.Context.EmbeddingModelID)
}
