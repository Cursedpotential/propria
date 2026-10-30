package superindex

import (
	"context"
	"errors"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
)

func TestWorkspaceRetriesExactReferencesAndRejectsWrongReceipt(t *testing.T) {
	for _, wrong := range []bool{false, true} {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		request := WorkspaceRequest{Subject: "synthetic-actor", UnitID: "unit-fixture", Revision: "9007199254740993", ReceiptID: "receipt-fixture", Mode: "LIVE"}
		attempts := 0
		env.RegisterActivityWithOptions(func(ctx context.Context, got WorkspaceRequest) (WorkspaceResult, error) {
			if got != request {
				t.Fatalf("Activity references changed: %+v", got)
			}
			attempts++
			if attempts == 1 {
				return WorkspaceResult{}, errors.New("transient test failure")
			}
			result := WorkspaceResult{UnitID: got.UnitID, Revision: got.Revision, ReceiptID: got.ReceiptID, FilesVerified: 3}
			if wrong {
				result.ReceiptID = "wrong-receipt"
			}
			return result, nil
		}, activity.RegisterOptions{Name: WorkspaceActivityName})
		env.ExecuteWorkflow(PrepareUnitWorkspaceWorkflow, request)
		if !env.IsWorkflowCompleted() || attempts != 2 {
			t.Fatalf("not retried exactly once: %d", attempts)
		}
		if (env.GetWorkflowError() != nil) != wrong {
			t.Fatalf("unexpected completion: %v", env.GetWorkflowError())
		}
	}
}

func TestWorkspaceRejectsInvalidSelectionBeforeDispatch(t *testing.T) {
	for _, revision := range []string{"0", "08", "9007199254740993.0", "9223372036854775808"} {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		env.ExecuteWorkflow(PrepareUnitWorkspaceWorkflow, WorkspaceRequest{Subject: "actor", UnitID: "unit-fixture", Revision: revision, ReceiptID: "receipt-fixture", Mode: "LIVE"})
		if env.GetWorkflowError() == nil {
			t.Fatal("invalid revision dispatched")
		}
	}
}
