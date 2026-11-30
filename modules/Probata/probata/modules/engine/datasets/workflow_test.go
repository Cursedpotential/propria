package datasets

import (
	"context"
	"errors"
	"testing"
	"time"

	"github.com/stretchr/testify/require"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

// datasetFixture supplies only synthetic source coordinates and no source payload.
// Inputs: none. Outputs: valid bounded input. Effects: none; choose for workflow tests.
func datasetFixture() Input {
	revision := int64(3)
	return Input{ContractVersion: ContractVersion, DatasetID: "dataset-1", DocumentID: "doc-1", SourceRef: "b2://fixture/document.md", ProviderVersionID: "version-1", MatterID: "matter-1", ActorSubjectUID: "owner", RequestID: "dataset-document:test", ExpectedRevision: &revision, ActivityTaskQueue: "proffer-v1"}
}

// registerStages installs bounded synthetic Activity implementations with independent stage hooks.
// Inputs: Temporal test environment and optional mutator. Outputs: observed stage sequence.
// Effects: in-memory test registration; choose to verify orchestration, never parser accuracy.
func registerStages(env *testsuite.TestWorkflowEnvironment, hook func(string, ActivityRequest, *Receipt) error) *[]string {
	seen := []string{}
	for _, stage := range []struct{ name, stage string }{{ParseActivity, "parsed"}, {ScanTagActivity, "tagged"}, {SplitActivity, "split"}, {ChunkActivity, "chunked"}, {EmbedActivity, "embedded"}, {EnrichActivity, "enriched"}, {PublishActivity, "published"}, {VerifyActivity, "verified"}, {CompileActivity, "compiled"}, {CancelActivity, "cancelled"}, {FailActivity, "failed"}} {
		s := stage
		env.RegisterActivityWithOptions(func(ctx context.Context, in ActivityRequest) (Receipt, error) {
			seen = append(seen, s.stage)
			r := Receipt{ContractVersion: ContractVersion, Stage: s.stage, Status: "complete", BundleRef: "artifact:" + s.stage, DatasetID: in.DatasetID, DocumentID: in.DocumentID, RequestID: in.RequestID, GenerationID: in.RequestID, Documents: 1, Chunks: 2}
			if s.stage == "enriched" {
				r.Status = "not_run"
			}
			if s.stage == "tagged" || s.stage == "split" {
				r.Status = "skipped"
			}
			if s.stage == "published" {
				r.ObjectsWritten = 2
			}
			if s.stage == "verified" {
				r.ObjectsVerified = 2
			}
			if hook != nil {
				if e := hook(s.stage, in, &r); e != nil {
					return r, e
				}
			}
			return r, nil
		}, activity.RegisterOptions{Name: s.name})
	}
	return &seen
}

// TestDatasetWorkflowSeparatesStagesAndReadback verifies ordering, reference propagation and optional enrichment.
// Inputs: synthetic versioned source. Outputs: complete verified result. Effects: Temporal test memory only.
func TestDatasetWorkflowSeparatesStagesAndReadback(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	seen := registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		require.Equal(t, "proffer-v1", in.ActivityTaskQueue)
		if stage != "parsed" {
			require.Nil(t, in.ExpectedRevision)
			require.Equal(t, "artifact:parsed", in.ParsedRef)
		}
		if stage == "published" {
			require.Equal(t, "artifact:chunked", in.ChunkedRef)
			require.Equal(t, "artifact:embedded", in.EmbeddedRef)
			require.Equal(t, "artifact:tagged", in.TaggedRef)
			require.Equal(t, "artifact:split", in.SplitRef)
		}
		return nil
	})
	env.ExecuteWorkflow(Workflow, datasetFixture())
	require.NoError(t, env.GetWorkflowError())
	var out Progress
	require.NoError(t, env.GetWorkflowResult(&out))
	require.Equal(t, []string{"parsed", "tagged", "split", "chunked", "embedded", "enriched", "published", "verified"}, *seen)
	require.Equal(t, "complete", out.Status)
	require.Equal(t, "not_run", out.EnrichmentStatus)
	require.Equal(t, 2, out.ObjectsVerified)
	q, e := env.QueryWorkflow(StatusQueryName)
	require.NoError(t, e)
	var status Progress
	require.NoError(t, q.Get(&status))
	require.Equal(t, out, status)
}

// TestDatasetWorkflowCompilationUsesPublishedDatasetOnly verifies dataset-level compilation skips source processing.
// Inputs: dataset and matter with no document or source pin. Outputs: reconciled artifact-manifest readback.
// Effects: Temporal test memory only; provenance remains in the referenced native artifact manifest.
func TestDatasetWorkflowCompilationUsesPublishedDatasetOnly(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	in := datasetFixture()
	in.Operation = "compile"
	in.DocumentID = ""
	in.SourceRef = ""
	in.ProviderVersionID = ""
	seen := registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		if stage == "compiled" {
			r.Documents = 2
			r.ObjectsWritten = 6
		}
		if stage == "verified" {
			require.Equal(t, "artifact:compiled", in.CompiledRef)
			require.Empty(t, in.ParsedRef)
			r.Documents = 2
			r.ObjectsVerified = 6
		}
		return nil
	})
	env.ExecuteWorkflow(Workflow, in)
	require.NoError(t, env.GetWorkflowError())
	require.Equal(t, []string{"compiled", "verified"}, *seen)
	var out Progress
	require.NoError(t, env.GetWorkflowResult(&out))
	require.Equal(t, "complete", out.Status)
	require.Equal(t, 6, out.ObjectsVerified)
	require.Equal(t, "compile", out.Operation)
}

// TestDatasetWorkflowRejectsCrossDocumentReceipt stops before chunking and records canonical failure cleanup.
// Inputs: a foreign document receipt. Outputs: failed workflow and no publication. Effects: test memory only.
func TestDatasetWorkflowRejectsCrossDocumentReceipt(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	seen := registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		if stage == "parsed" {
			r.DocumentID = "foreign"
		}
		return nil
	})
	env.ExecuteWorkflow(Workflow, datasetFixture())
	require.Error(t, env.GetWorkflowError())
	require.Equal(t, []string{"parsed", "failed"}, *seen)
	q, e := env.QueryWorkflow(StatusQueryName)
	require.NoError(t, e)
	var out Progress
	require.NoError(t, q.Get(&out))
	require.Equal(t, "failed", out.Status)
	require.Equal(t, "complete", out.StateUpdateStatus)
}

// TestDatasetWorkflowRetriesTransientActivity preserves one operation identity across retries.
// Inputs: a transient parser failure. Outputs: complete result after one retry. Effects: test memory only.
func TestDatasetWorkflowRetriesTransientActivity(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	attempts := 0
	registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		if stage == "parsed" {
			attempts++
			if attempts == 1 {
				return errors.New("temporary source service failure")
			}
		}
		return nil
	})
	env.ExecuteWorkflow(Workflow, datasetFixture())
	require.NoError(t, env.GetWorkflowError())
	require.Equal(t, 2, attempts)
}

// TestDatasetWorkflowReadbackMismatchFails verifies that publication alone does not mean completion.
// Inputs: verified count differing from the chunk artifact. Outputs: explicit failure. Effects: test memory only.
func TestDatasetWorkflowReadbackMismatchFails(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		if stage == "verified" {
			r.ObjectsVerified = 1
		}
		return nil
	})
	env.ExecuteWorkflow(Workflow, datasetFixture())
	require.Error(t, env.GetWorkflowError())
	q, e := env.QueryWorkflow(StatusQueryName)
	require.NoError(t, e)
	var out Progress
	require.NoError(t, q.Get(&out))
	require.Equal(t, "publication_readback_count_mismatch", out.Reason)
}

// TestDatasetWorkflowCancellationUpdatesDocumentState verifies disconnected cleanup survives cancellation.
// Inputs: cancellation during a retry wait. Outputs: cancelled workflow and canonical cancel Activity.
// Effects: virtual-time Temporal test only; choose to verify durable cancellation semantics.
func TestDatasetWorkflowCancellationUpdatesDocumentState(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	seen := registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		if stage == "parsed" {
			return errors.New("retry later")
		}
		return nil
	})
	env.RegisterDelayedCallback(env.CancelWorkflow, time.Second)
	env.ExecuteWorkflow(Workflow, datasetFixture())
	require.Error(t, env.GetWorkflowError())
	require.Contains(t, *seen, "cancelled")
	q, e := env.QueryWorkflow(StatusQueryName)
	require.NoError(t, e)
	var out Progress
	require.NoError(t, q.Get(&out))
	require.Equal(t, "cancelled", out.Status)
}

// TestDatasetWorkflowUnsupportedParserDoesNotRetry verifies Python permanent capability failures surface.
// Inputs: typed nonretryable parser failure. Outputs: one parser attempt and failed cleanup. Effects: test memory only.
func TestDatasetWorkflowUnsupportedParserDoesNotRetry(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	attempts := 0
	registerStages(env, func(stage string, in ActivityRequest, r *Receipt) error {
		if stage == "parsed" {
			attempts++
			return temporal.NewNonRetryableApplicationError("unsupported parser", "DatasetUnsupportedParser", nil)
		}
		return nil
	})
	env.ExecuteWorkflow(Workflow, datasetFixture())
	require.Error(t, env.GetWorkflowError())
	require.Equal(t, 1, attempts)
}
