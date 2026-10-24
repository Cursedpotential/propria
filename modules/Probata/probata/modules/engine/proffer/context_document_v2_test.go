package proffer

import (
	"context"
	"reflect"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
)

// documentV2Receipt binds a recorded fixture result to the original retained generation.
// Inputs: stage and original workflow ID. Outputs: bounded v2 receipt. Effects: none.
func documentV2Receipt(stage, original string) DocumentContextReceipt {
	r := documentResumeReceipt(stage)
	r.PipelineRecipe, r.GenerationRef, r.SourceWorkflowID = DocumentContextV2Recipe, "file:///fixture/generation", original
	return r
}

// TestDocumentV2Pipeline pins the generation before distinct scan, split and Chonkie Activities.
// Inputs: fresh histories and corrupted generation/recipe/provenance replies. Outputs: ordered stages or truthful partial.
// Effects: fake Activities in SDK only; no paid provider or production writes.
func TestDocumentV2Pipeline(t *testing.T) {
	for _, corrupt := range []string{"", "generation_ref", "pipeline_recipe", "chunker_id", "source_workflow_id"} {
		t.Run(corrupt, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			env.RegisterActivityWithOptions(func(context.Context, ContextSourceRegistrationRequest) (ContextSourceRegistrationResult, error) {
				return ContextSourceRegistrationResult{Status: "registered", SourceVersionRef: "registered-v2", ReceiptRef: "registration"}, nil
			}, activity.RegisterOptions{Name: contextRegisterActivityName})
			stages, descriptors, _ := DocumentContextPipeline(DocumentContextV2Recipe)
			var order []string
			for i, d := range descriptors {
				stage := stages[i]
				env.RegisterActivityWithOptions(func(_ context.Context, r DocumentContextRequest) (DocumentContextReceipt, error) {
					order = append(order, stage)
					if r.PipelineRecipe != DocumentContextV2Recipe || r.SourceWorkflowID != r.WorkflowID || r.SourceWorkflowID == "" {
						t.Fatalf("missing original workflow or recipe: %+v", r)
					}
					if stage == "retained" {
						if r.GenerationRef != "" || r.ChunkerID != "" {
							t.Fatal("fresh retention guessed generation")
						}
					} else if r.GenerationRef != "file:///fixture/generation" || r.ChunkerID != "recorded-chonkie" {
						t.Fatal("lost frozen generation/chunker")
					}
					if stage == "scan_tag" && r.DecodedRef == "" {
						t.Fatal("scan before decode")
					}
					if stage == "split" && (r.DecodedRef == "" || r.ScanTagRef == "") {
						t.Fatal("split before scan")
					}
					if stage == "prepared" && (r.DecodedRef == "" || r.ScanTagRef == "" || r.SplitRef == "") {
						t.Fatal("chunk before split")
					}
					out := documentV2Receipt(stage, r.SourceWorkflowID)
					if stage == "decoded" {
						switch corrupt {
						case "generation_ref":
							out.GenerationRef = "file:///replacement"
						case "pipeline_recipe":
							out.PipelineRecipe = "different"
						case "chunker_id":
							out.ChunkerID = "changed"
						case "source_workflow_id":
							out.SourceWorkflowID = "replacement"
						}
					}
					return out, nil
				}, activity.RegisterOptions{Name: string(d.ID)})
			}
			env.ExecuteWorkflow(contextFirstWorkflow, WorkflowInput{ContextContract: ContextContractVersion, RequestID: "context-source:v2", ActorSubjectUID: "owner", SourceRef: "b2://fixture/story", SourceKind: "narrative", DeclaredFormat: "markdown", DocumentTitle: "My story", DocumentAttribution: "owner_account"})
			if err := env.GetWorkflowError(); err != nil {
				t.Fatal(err)
			}
			var result WorkflowResult
			if err := env.GetWorkflowResult(&result); err != nil {
				t.Fatal(err)
			}
			if corrupt != "" {
				if result.Context.Reason != "document_decoded_failed" || len(order) != 2 || result.Context.DecodedRef != "" {
					t.Fatalf("corrupt receipt advanced: %v %+v", order, result.Context)
				}
			} else if !reflect.DeepEqual(order, stages) || result.Context.Status != "complete" || result.Context.ScanTagRef == "" || result.Context.SplitRef == "" || result.Context.SourceRef != "b2://fixture/story" || result.Context.Title != "My story" || result.Context.SourceWorkflowID == "" {
				t.Fatalf("lost pipeline or metadata: %v %+v", order, result.Context)
			}
		})
	}
}

// documentV2ResumeFixture captures a v2 partial with all successful references and original recipe pins.
// Inputs: missing stage. Outputs: exact synthetic prefix. Effects: none.
func documentV2ResumeFixture(missing int) DocumentContextResumeInput {
	in := documentResumeFixture(0)
	in.Request.PipelineRecipe, in.Request.SourceWorkflowID, in.Request.WorkflowID = DocumentContextV2Recipe, "context-source:original", "context-source:original"
	in.Prior.PipelineRecipe, in.Prior.SourceWorkflowID = DocumentContextV2Recipe, in.Request.SourceWorkflowID
	stages, _, _ := DocumentContextPipeline(DocumentContextV2Recipe)
	in.Prior.Reason = "document_" + stages[missing] + "_failed"
	for i := 0; i < missing; i++ {
		r := documentV2Receipt(stages[i], in.Request.SourceWorkflowID)
		in.Completed = append(in.Completed, r)
		switch stages[i] {
		case "retained":
			in.Prior.RetainedRef, in.Prior.BodyRef, in.Prior.GenerationRef, in.Prior.ChunkerID = r.BundleRef, r.BodyRef, r.GenerationRef, r.ChunkerID
		case "decoded":
			in.Prior.DecodedRef = r.BundleRef
		case "scan_tag":
			in.Prior.ScanTagRef = r.BundleRef
		case "split":
			in.Prior.SplitRef = r.BundleRef
		case "prepared":
			in.Prior.PreparedRef, in.Prior.Chunks = r.BundleRef, r.Chunks
		case "embedded":
			in.Prior.EmbeddingsRef = r.BundleRef
		case "published":
			in.Prior.PublicationRef = r.BundleRef
		}
	}
	return in
}

// TestDocumentV2ResumeRetainsRecipe skips successful scans and partitions without changing source provenance.
// Inputs: each v2 terminal partial. Outputs: exact remaining stages or explicit zero-dispatch uncertain result.
// Effects: SDK and fake Activities only; provider/publication blocks remain until producer proof.
func TestDocumentV2ResumeRetainsRecipe(t *testing.T) {
	stages, descriptors, _ := DocumentContextPipeline(DocumentContextV2Recipe)
	for missing := range stages {
		t.Run(stages[missing], func(t *testing.T) {
			in := documentV2ResumeFixture(missing)
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			var order []string
			for i, d := range descriptors {
				stage := stages[i]
				env.RegisterActivityWithOptions(func(_ context.Context, r DocumentContextRequest) (DocumentContextReceipt, error) {
					order = append(order, stage)
					if r.SourceWorkflowID != in.Request.SourceWorkflowID || r.WorkflowID == r.SourceWorkflowID || r.RequestID != in.Request.RequestID {
						t.Fatal("attempt replaced source workflow")
					}
					if stage != "retained" && r.GenerationRef != "file:///fixture/generation" {
						t.Fatal("generation changed on continuation")
					}
					return documentV2Receipt(stage, r.SourceWorkflowID), nil
				}, activity.RegisterOptions{Name: string(d.ID)})
			}
			env.ExecuteWorkflow(DocumentContextResumeWorkflow, in)
			if err := env.GetWorkflowError(); err != nil {
				t.Fatal(err)
			}
			var result WorkflowResult
			if err := env.GetWorkflowResult(&result); err != nil {
				t.Fatal(err)
			}
			if in.ResumeBlockReason() != "" {
				if len(order) != 0 || result.Context.Status != "partial" {
					t.Fatal("uncertain stage dispatched")
				}
			} else if !reflect.DeepEqual(order, stages[missing:]) || result.Context.Status != "complete" {
				t.Fatalf("wrong v2 suffix: %v %+v", order, result.Context)
			}
		})
	}
	in := documentV2ResumeFixture(7)
	in.Completed[2].GenerationRef = "file:///replacement"
	if in.Validate() == nil {
		t.Fatal("changed recipe generation accepted")
	}
}
