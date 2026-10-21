package temporal

import (
	"context"
	"fmt"
	"testing"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/sdk/client"

	"github.com/Cursedpotential/probata/engine/proffer"
)

// optionalPlacementClient returns a synthetic run to prove an ordinary source without proof can reach normal processing.
type optionalPlacementClient struct {
	client.Client
	calls int
}

type optionalPlacementRun struct{ client.WorkflowRun }

func (optionalPlacementRun) GetID() string    { return "synthetic-request" }
func (optionalPlacementRun) GetRunID() string { return "synthetic-run" }

// ExecuteWorkflow records an ordinary generic start; inputs: workflow start; outputs: synthetic run. Effects: in-memory test count only.
func (c *optionalPlacementClient) ExecuteWorkflow(context.Context, client.StartWorkflowOptions, interface{}, ...interface{}) (client.WorkflowRun, error) {
	c.calls++
	return optionalPlacementRun{}, nil
}

// TestStarterAllowsOrdinarySourceWithoutPlacementProof preserves current generic document processing.
// Inputs: ordinary-source start without proof; outputs: scheduled synthetic run. Effects: in-memory fake client only.
func TestStarterAllowsOrdinarySourceWithoutPlacementProof(t *testing.T) {
	c := &optionalPlacementClient{}
	s, err := NewWorkflowStarter(c, "synthetic-queue")
	if err != nil {
		t.Fatal(err)
	}
	wf, run, err := s.Start(context.Background(), proffer.WorkflowInput{RequestID: "synthetic-request", SourceRef: "upload://unplaced"})
	if err != nil {
		t.Fatalf("ordinary start rejected: %v", err)
	}
	if wf != "synthetic-request" || run != "synthetic-run" || c.calls != 1 {
		t.Fatalf("start=(%q,%q), calls=%d", wf, run, c.calls)
	}
}

func TestAlreadyStartedRunIDRecoversExistingExecution(t *testing.T) {
	runID, ok := alreadyStartedRunID(fmt.Errorf("wrapped: %w", &serviceerror.WorkflowExecutionAlreadyStarted{RunId: "run-existing"}))
	if !ok || runID != "run-existing" {
		t.Fatalf("runID=%q ok=%v", runID, ok)
	}
}

// A terminated run's query still reports its last recorded stage as running;
// Temporal's execution status decides. Byline: Claude Code · Opus 5.5 · 2026-10-02
func TestClosedExecutionStateFollowsTemporalStatus(t *testing.T) {
	running := proffer.OperationState{Lifecycle: proffer.OperationRunning, Wait: proffer.OperationWaitRepairDecision}
	cases := []struct {
		status enumspb.WorkflowExecutionStatus
		want   proffer.OperationLifecycle
		term   bool
	}{
		{enumspb.WORKFLOW_EXECUTION_STATUS_RUNNING, proffer.OperationRunning, false},
		{enumspb.WORKFLOW_EXECUTION_STATUS_TERMINATED, proffer.OperationCancelled, true},
		{enumspb.WORKFLOW_EXECUTION_STATUS_CANCELED, proffer.OperationCancelled, true},
		{enumspb.WORKFLOW_EXECUTION_STATUS_TIMED_OUT, proffer.OperationFailed, true},
		{enumspb.WORKFLOW_EXECUTION_STATUS_FAILED, proffer.OperationFailed, true},
		{enumspb.WORKFLOW_EXECUTION_STATUS_COMPLETED, proffer.OperationCompleted, true},
	}
	for _, c := range cases {
		got := closedExecutionState(running, c.status)
		if got.Lifecycle != c.want || got.Terminal != c.term {
			t.Fatalf("%v: lifecycle %q terminal %v", c.status, got.Lifecycle, got.Terminal)
		}
		if c.term && (got.Wait != "" || got.Reason == "") {
			t.Fatalf("%v: a closed run keeps wait %q / reason %q", c.status, got.Wait, got.Reason)
		}
	}
	if got := closedExecutionState(running, enumspb.WORKFLOW_EXECUTION_STATUS_RUNNING); got.Wait != proffer.OperationWaitRepairDecision {
		t.Fatal("an open run's state changed")
	}
}
