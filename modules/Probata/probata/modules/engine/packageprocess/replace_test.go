package packageprocess

import (
	"context"
	"testing"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// A new run clears its package's older open run with AllowOpen and waits for that clear (Matt 2026-11-25 14:23).
func TestNewRunClearsTheOlderRunOfItsPackage(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	var asked OlderRunsRequest
	env.RegisterActivityWithOptions(func(_ context.Context, in OlderRunsRequest) ([]string, error) {
		asked = in
		return []string{clearRun}, nil
	}, activity.RegisterOptions{Name: OlderRunsActivityName})
	var cleared []ClearRequest
	env.RegisterWorkflowWithOptions(func(_ workflow.Context, in ClearRequest) (ClearResult, error) {
		cleared = append(cleared, in)
		return ClearResult{Outcome: "cleared"}, nil
	}, workflow.RegisterOptions{Name: PackageRunClearWorkflowName})
	env.RegisterWorkflowWithOptions(func(ctx workflow.Context) error {
		return replaceOlderRuns(ctx, "pkg_one")
	}, workflow.RegisterOptions{Name: "replace_under_test"})

	env.ExecuteWorkflow("replace_under_test")
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if asked.PackageID != "pkg_one" || asked.WorkflowID == "" {
		t.Fatalf("older runs asked for %+v", asked)
	}
	if len(cleared) != 1 || cleared[0].WorkflowID != clearRun || !cleared[0].AllowOpen || cleared[0].Auto {
		t.Fatalf("clears = %+v, want one AllowOpen clear of the older run", cleared)
	}
}

// Of two runs started at the same moment exactly one is older, so they never clear each other.
func TestStartedBeforeOrdersTwoRunsOneWay(t *testing.T) {
	at := time.Date(2026, 11, 25, 19, 0, 0, 0, time.UTC)
	a, b := "package-process-a", "package-process-b"
	if startedBefore(a, at, b, at) == startedBefore(b, at, a, at) {
		t.Fatal("two runs started together must order one way only")
	}
	if !startedBefore(b, at, a, at.Add(time.Second)) || startedBefore(a, at.Add(time.Second), b, at) {
		t.Fatal("the earlier start is the older run")
	}
}
