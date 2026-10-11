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

// placementGuardClient fails the test if rejected input reaches Temporal.
// Inputs: workflow start; outputs: panic. Effects: none; choose to prove admission precedes dispatch.
type placementGuardClient struct{ client.Client }

// ExecuteWorkflow rejects an unexpected scheduling call; inputs: workflow; outputs: panic; effects: none.
func (placementGuardClient) ExecuteWorkflow(context.Context, client.StartWorkflowOptions, interface{}, ...interface{}) (client.WorkflowRun, error) {
	panic("placement-free start reached Temporal")
}

// TestStarterRejectsMissingPlacementBeforeTemporal proves direct callers cannot bypass the proof gate.
// Inputs: an ordinary-source start without proof; outputs: rejection. Effects: zero Temporal calls.
func TestStarterRejectsMissingPlacementBeforeTemporal(t *testing.T) {
	s, err := NewWorkflowStarter(placementGuardClient{}, "synthetic-queue")
	if err != nil {
		t.Fatal(err)
	}
	if _, _, err = s.Start(context.Background(), proffer.WorkflowInput{RequestID: "synthetic-request", SourceRef: "upload://unplaced"}); err == nil {
		t.Fatal("missing placement proof admitted")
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
