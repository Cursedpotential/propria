package proffer

import (
	"context"
	"encoding/json"
	"reflect"
	"testing"

	"github.com/Cursedpotential/probata/engine/stagegraph"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// TestDocumentContextStages verifies actual Temporal scheduling and rejects missing embeddings/readback.
// Inputs: synthetic reference-only stage responses. Outputs: ordered commands and truthful partial results.
// Effects: SDK in-memory Activities; this does not claim deployed Chonkie/provider functionality.
func TestDocumentContextStages(t *testing.T) {
	for _, fail := range []string{"", "retained", "prepared", "embedded", "published", "verified", "vectors_missing", "readback_missing"} {
		t.Run("failure_"+fail, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			env.OnGetVersion(contextDocumentV2ChangeID, workflow.DefaultVersion, workflow.Version(1)).Return(workflow.DefaultVersion)
			var order []string
			env.RegisterActivityWithOptions(func(context.Context, ContextSourceRegistrationRequest) (ContextSourceRegistrationResult, error) {
				order = append(order, "registered")
				return ContextSourceRegistrationResult{SourceVersionRef: "source-version", ReceiptRef: "receipt", Status: "registered"}, nil
			}, activity.RegisterOptions{Name: contextRegisterActivityName})
			stages := []string{"retained", "decoded", "prepared", "embedded", "published", "verified"}
			for index, descriptor := range stagegraph.DocumentContextStages {
				stage, name := stages[index], string(descriptor.ID)
				env.RegisterActivityWithOptions(func(_ context.Context, in DocumentContextRequest) (DocumentContextReceipt, error) {
					order = append(order, stage)
					if in.ContractVersion != DocumentContextContract || in.SourceVersionID != "source-version" || in.SourceKind != "narrative" || in.Attribution != "owner_account" || in.TemporalActivityID != name || in.SourceSHA256 != "pinned-digest" {
						t.Fatalf("lost document identity: %+v", in)
					}
					if stage != "retained" && in.RetainedRef == "" {
						t.Fatal("processing began before retention")
					}
					if stage == "embedded" && in.PreparedRef == "" {
						t.Fatal("embedding before chunks")
					}
					if stage == "published" && in.EmbeddingsRef == "" {
						t.Fatal("publication before embeddings")
					}
					if stage == "verified" && in.PublicationRef == "" {
						t.Fatal("verification before publication")
					}
					if fail == stage {
						return DocumentContextReceipt{}, temporal.NewNonRetryableApplicationError("synthetic stage failure", "fixture", nil)
					}
					r := DocumentContextReceipt{ContractVersion: DocumentContextContract, Stage: stage, Status: "complete", BundleRef: "file:///fixture/" + stage + ".json", BodyRef: "file:///fixture/body.txt", Records: 1, Chunks: 2, Vectors: 2, Dimensions: 2048, ModelID: "fixture-nim", ModelCalls: 1, ChunkerID: "fixture-chonkie", ObjectsWritten: 2, ObjectsVerified: 2}
					if fail == "vectors_missing" && stage == "embedded" {
						r.Vectors = 0
					}
					if fail == "readback_missing" && stage == "verified" {
						r.ObjectsVerified = 1
					}
					return r, nil
				}, activity.RegisterOptions{Name: name})
			}
			env.ExecuteWorkflow(contextFirstWorkflow, WorkflowInput{ContextContract: ContextContractVersion, RequestID: "context-source:narrative", ActorSubjectUID: "owner", SourceRef: "b2://fixture/story.md", ProviderVersionID: "version", SourceSHA256: "pinned-digest", SourceKind: "narrative", DeclaredFormat: "markdown", DocumentAttribution: "owner_account"})
			if err := env.GetWorkflowError(); err != nil {
				t.Fatal(err)
			}
			var result WorkflowResult
			if err := env.GetWorkflowResult(&result); err != nil {
				t.Fatal(err)
			}
			if fail == "" {
				want := append([]string{"registered"}, stages...)
				if !reflect.DeepEqual(order, want) || result.Context.Status != "complete" || result.Context.SearchStatus != "verified" || result.Context.EmbeddingModelID != "fixture-nim" || result.Context.ChunkerID == "" || result.Context.BodyRef == "" {
					t.Fatalf("incomplete document: order=%v result=%+v", order, result.Context)
				}
			} else if result.Context.Status != "partial" || result.Context.SearchStatus == "verified" {
				t.Fatalf("false success: %+v", result.Context)
			}
			if fail == "published" && result.Context.SearchStatus != "publication_partial_or_unknown" {
				t.Fatal("partial publication reported absent")
			}
			if fail != "retained" && result.Context.RetainedRef == "" {
				t.Fatal("lost successful retained body on downstream failure")
			}
			if result.Context.EnrichmentStatus != "not_run" {
				t.Fatal("narrative requires optional extraction")
			}
		})
	}
}

// TestDocumentContextLegacyHistoryPreservesNeedsParser checks the added version marker's old-history branch.
// Inputs: recorded default marker. Outputs: unchanged unsupported-format result. Effects: SDK only.
func TestDocumentContextLegacyHistoryPreservesNeedsParser(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.OnGetVersion(contextDocumentChangeID, workflow.DefaultVersion, workflow.Version(1)).Return(workflow.DefaultVersion)
	env.RegisterActivityWithOptions(func(context.Context, ContextSourceRegistrationRequest) (ContextSourceRegistrationResult, error) {
		return ContextSourceRegistrationResult{SourceVersionRef: "source", ReceiptRef: "receipt", Status: "registered"}, nil
	}, activity.RegisterOptions{Name: contextRegisterActivityName})
	env.ExecuteWorkflow(contextFirstWorkflow, WorkflowInput{ContextContract: ContextContractVersion, RequestID: "context-source:old", ActorSubjectUID: "owner", SourceRef: "b2://fixture/story", SourceKind: "document", DeclaredFormat: "plain_text"})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var result WorkflowResult
	if err := env.GetWorkflowResult(&result); err != nil {
		t.Fatal(err)
	}
	if result.Context.Status != "needs_parser" {
		t.Fatalf("replayed new commands: %+v", result)
	}
}

// TestDocumentRequestContainsNoContentFields prevents accidental narrative or vector payloads in history.
// Inputs: the public Activity request structure. Outputs: prohibited-key assertion. Effects: none.
func TestDocumentRequestContainsNoContentFields(t *testing.T) {
	data, err := json.Marshal(DocumentContextRequest{})
	if err != nil {
		t.Fatal(err)
	}
	var decoded map[string]any
	if err := json.Unmarshal(data, &decoded); err != nil {
		t.Fatal(err)
	}
	for _, key := range []string{"body", "text", "content", "vectors", "chunks", "records"} {
		if _, ok := decoded[key]; ok {
			t.Fatalf("payload field %s in Activity contract", key)
		}
	}
}
