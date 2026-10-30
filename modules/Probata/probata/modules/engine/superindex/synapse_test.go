package superindex

import (
	"context"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"testing"
)

// TestSynapseReadbackRejectsMismatch exercises real workflow sequencing and receipt comparison.
func TestSynapseReadbackRejectsMismatch(t *testing.T) {
	for _, mismatch := range []bool{false, true} {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		calls := []string{}
		expected := SynapseReceipt{Status: "verified", Path: "/home/actor/synapse/key.json", OperationKey: "key", SHA256: "digest", NodeCount: 2}
		env.RegisterActivityWithOptions(func(context.Context, SynapseRequest) (SynapseReceipt, error) {
			calls = append(calls, "project")
			return expected, nil
		}, activity.RegisterOptions{Name: "synapse_project_context_activity"})
		env.RegisterActivityWithOptions(func(context.Context, SynapseRequest) (SynapseReceipt, error) {
			calls = append(calls, "verify")
			v := expected
			if mismatch {
				v.SHA256 = "different"
			}
			return v, nil
		}, activity.RegisterOptions{Name: "synapse_verify_context_activity"})
		env.ExecuteWorkflow(SynapseContextWorkflow, SynapseRequest{Subject: "owner", MatterID: "matter", UnitID: "unit", OccurrenceID: "occurrence", VersionID: "version", GenerationID: "parser", Mode: "LIVE"})
		if (env.GetWorkflowError() != nil) != mismatch {
			t.Fatalf("mismatch=%v error=%v", mismatch, env.GetWorkflowError())
		}
		if len(calls) != 2 || calls[0] != "project" || calls[1] != "verify" {
			t.Fatalf("wrong Activity order: %v", calls)
		}
	}
}
