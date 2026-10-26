package flow

import (
	"context"
	"testing"

	"github.com/stretchr/testify/mock"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// TestAssemblyConversationLegacyChildPayload preserves the recorded omitted mode at both historical version boundaries.
// Inputs: old parent/child markers and exact resolved run. Outputs: unchanged child Activity request pins.
// Effects: real SDK workflow scheduling with synthetic Activity transport only; choose for operator compatibility.
func TestAssemblyConversationLegacyChildPayload(t *testing.T) {
	env, _ := requestEnv()
	env.OnGetVersion("conversation-child-operating-mode-v1", workflow.DefaultVersion, 1).Return(workflow.DefaultVersion)
	env.OnGetVersion("extraction-single-case-operating-mode-v1", workflow.DefaultVersion, 1).Return(workflow.DefaultVersion)
	resolved := twoRuns()
	resolved.Targets[0].Runs = resolved.Targets[0].Runs[:1]
	resolved.Targets[0].Runs[0].MatterMode = ""
	env.OnActivity(ResolveConversationsActivity, mock.Anything, mock.Anything).Return(resolved, nil)
	seen := false
	env.OnActivity(ProposeRulesActivity, mock.Anything, mock.Anything).Return(func(_ context.Context, in ExtractionRequest) (ProposeResult, error) {
		if in.Run.MatterMode != "" || in.Run.SourceVersionID != "s1" || in.Run.GenerationID != "g1" {
			t.Fatalf("old child payload changed: %+v", in)
		}
		seen = true
		return ProposeResult{}, nil
	})
	env.OnActivity(ExtractModelActivity, mock.Anything, mock.Anything).Return(ProposeResult{}, nil)
	env.OnActivity(ReconcileActivity, mock.Anything, mock.Anything).Return(ReconcileResult{}, nil)
	env.ExecuteWorkflow(RequestWorkflowName, request(DefaultExtractorID))
	var out Progress
	if err := env.GetWorkflowResult(&out); err != nil || out.Outcome != OutcomeCompleted || !seen {
		t.Fatalf("legacy child %+v err%v seen%v", out, err, seen)
	}
}

// TestAssemblyConversationLegacyAllFailed preserves the old nil workflow error with failed business progress.
// Inputs: old parent failure marker and one permanently failing actual child workflow.
// Outputs: failed Progress without a new terminal error. Effects: SDK/synthetic Activity transport only.
func TestAssemblyConversationLegacyAllFailed(t *testing.T) {
	env, _ := requestEnv()
	env.OnGetVersion("conversation-all-children-failed-v1", workflow.DefaultVersion, 1).Return(workflow.DefaultVersion)
	resolved := twoRuns()
	resolved.Targets[0].Runs = resolved.Targets[0].Runs[:1]
	env.OnActivity(ResolveConversationsActivity, mock.Anything, mock.Anything).Return(resolved, nil)
	env.OnActivity(ProposeRulesActivity, mock.Anything, mock.Anything).Return(ProposeResult{}, temporal.NewNonRetryableApplicationError("synthetic historical failure", "fixture", nil))
	env.ExecuteWorkflow(RequestWorkflowName, request(DefaultExtractorID))
	var out Progress
	if err := env.GetWorkflowResult(&out); err != nil || out.Outcome != OutcomeFailed {
		t.Fatalf("legacy failure changed: %+v err%v", out, err)
	}
}
