package proffer

import (
	"context"
	"reflect"
	"testing"

	"github.com/Cursedpotential/probata/engine/stagegraph"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

// documentResumeFixture builds a synthetic immutable successful prefix, without bodies or provider calls.
// Inputs: missing-stage index. Outputs: exact continuation pins. Effects: none; test helper only.
func documentResumeFixture(missing int) DocumentContextResumeInput {
	in := DocumentContextResumeInput{ParentWorkflowID: "context-source:original", ParentRunID: "original-run",
		Request: DocumentContextRequest{ContractVersion: DocumentContextContract, RequestID: "context-source:original", SourceRef: "b2://fixture/story", ProviderVersionID: "native-v1", SourceSHA256: "optional-original-digest", SourceKind: "narrative", SourceFormat: "markdown", SourceVersionID: "registered-generation", Title: "My story", Attribution: "owner_account", ContextResourceBounds: (ContextResourceBounds{}).defaults()},
		Prior:   ContextSummary{ActorSubjectUID: "owner", SourceVersionRef: "registered-generation", ReceiptRef: "registration", Status: "partial", Reason: "document_" + documentStages[missing] + "_failed", SearchStatus: "not_searchable"}}
	for i := 0; i < missing; i++ {
		r := documentResumeReceipt(documentStages[i])
		in.Completed = append(in.Completed, r)
		switch i {
		case 0:
			in.Prior.RetainedRef, in.Prior.BodyRef = r.BundleRef, r.BodyRef
		case 1:
			in.Prior.DecodedRef = r.BundleRef
		case 2:
			in.Prior.PreparedRef, in.Prior.Chunks = r.BundleRef, r.Chunks
		case 3:
			in.Prior.EmbeddingsRef = r.BundleRef
		case 4:
			in.Prior.PublicationRef, in.Prior.SearchStatus = r.BundleRef, "verification_pending"
		}
	}
	if missing == 4 {
		in.Prior.SearchStatus = "publication_partial_or_unknown"
	}
	return in
}

// documentResumeReceipt supplies complete bounded synthetic receipts for workflow scheduling assertions.
// Inputs: stage. Outputs: reference-only receipt. Effects: none; no claims of real embedding or publication.
func documentResumeReceipt(stage string) DocumentContextReceipt {
	return DocumentContextReceipt{ContractVersion: DocumentContextContract, Stage: stage, Status: "complete", BundleRef: "file:///fixture/" + stage + ".json", BodyRef: "file:///fixture/body.txt", Records: 1, Chunks: 2, Vectors: 2, Dimensions: 2048, ModelID: "recorded-model", ModelCalls: 1, ChunkerID: "recorded-chonkie", ObjectsWritten: 2, ObjectsVerified: 2}
}

// TestDocumentResumeSuffix proves completed stages are never called and original generation pins survive.
// Inputs: every possible terminal partial. Outputs: exact missing calls or zero-dispatch unknown outcome.
// Effects: SDK in-memory workflows and fake Activities only; no providers or canonical writes.
func TestDocumentResumeSuffix(t *testing.T) {
	for missing := range documentStages {
		t.Run(documentStages[missing], func(t *testing.T) {
			in := documentResumeFixture(missing)
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			var called []string
			for i, descriptor := range stagegraph.DocumentContextStages {
				stage := documentStages[i]
				env.RegisterActivityWithOptions(func(ctx context.Context, r DocumentContextRequest) (DocumentContextReceipt, error) {
					called = append(called, stage)
					if r.RequestID != in.Request.RequestID || r.SourceVersionID != in.Request.SourceVersionID || r.SourceRef != in.Request.SourceRef || r.ProviderVersionID != in.Request.ProviderVersionID || r.SourceSHA256 != in.Request.SourceSHA256 || r.Title != in.Request.Title || r.Attribution != in.Request.Attribution || r.TemporalRunID == in.ParentRunID {
						t.Fatalf("changed original generation or lost new attempt: %+v", r)
					}
					return documentResumeReceipt(stage), nil
				}, activity.RegisterOptions{Name: string(descriptor.ID)})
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
				if len(called) != 0 || result.Context.Status != "partial" || result.Context.Reason != in.Prior.Reason || result.Context.SearchStatus != in.Prior.SearchStatus {
					t.Fatalf("unknown outcome retried or lost: %v %+v", called, result.Context)
				}
			} else if !reflect.DeepEqual(called, documentStages[missing:]) || result.Context.Status != "complete" || result.Context.SearchStatus != "verified" || result.Context.Reason != "" {
				t.Fatalf("wrong suffix or terminal result: %v %+v", called, result.Context)
			}
		})
	}
}

// TestDocumentResumeDoesNotRetryUncertainActivity preserves a failed first provider attempt without automatic retries.
// Inputs: a decoded-stage continuation and failing prepared provider. Outputs: one attempt and retained partial.
// Effects: SDK simulation only; use to guard against repeating paid work after a lost response.
func TestDocumentResumeDoesNotRetryUncertainActivity(t *testing.T) {
	in := documentResumeFixture(1)
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterActivityWithOptions(func(context.Context, DocumentContextRequest) (DocumentContextReceipt, error) {
		return documentResumeReceipt("decoded"), nil
	}, activity.RegisterOptions{Name: string(stagegraph.DocumentContextStages[1].ID)})
	calls := 0
	env.RegisterActivityWithOptions(func(context.Context, DocumentContextRequest) (DocumentContextReceipt, error) {
		calls++
		return DocumentContextReceipt{}, temporal.NewApplicationError("lost recorded provider response", "fixture")
	}, activity.RegisterOptions{Name: string(stagegraph.DocumentContextStages[2].ID)})
	env.ExecuteWorkflow(DocumentContextResumeWorkflow, in)
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var result WorkflowResult
	if err := env.GetWorkflowResult(&result); err != nil {
		t.Fatal(err)
	}
	if calls != 1 || result.Context.Reason != "document_prepared_failed" || result.Context.DecodedRef == "" {
		t.Fatalf("repeated or lost failed attempt: %d %+v", calls, result.Context)
	}
}

// TestDocumentResumeRejectsAlteredPrefix rejects missing, out-of-order and forged downstream receipts.
// Inputs: mutated exact-generation fixtures. Outputs: validation errors. Effects: none.
func TestDocumentResumeRejectsAlteredPrefix(t *testing.T) {
	for _, mutate := range []func(*DocumentContextResumeInput){
		func(in *DocumentContextResumeInput) { in.Completed[0].Stage = "decoded" },
		func(in *DocumentContextResumeInput) { in.Request.SourceVersionID = "replacement" },
		func(in *DocumentContextResumeInput) { in.Prior.PreparedRef = "different" },
		func(in *DocumentContextResumeInput) { in.Prior.VerificationRef = "unconfirmed" },
		func(in *DocumentContextResumeInput) { in.Completed[3].Vectors = 0 },
		func(in *DocumentContextResumeInput) { in.Request.MaxChunks = 0 },
	} {
		in := documentResumeFixture(5)
		mutate(&in)
		if in.Validate() == nil {
			t.Fatal("accepted changed document receipt graph")
		}
	}
}
