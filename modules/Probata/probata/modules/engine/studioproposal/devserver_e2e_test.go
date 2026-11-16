// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task s4move).
//
// End-to-end on a real Temporal server: a Go worker serves ContainerStudioProposalWorkflow and its two Go Activities
// on one task queue (as the proffer worker does), the Activities call an httptest stand-in for the Platform API's
// private routes, and a client starts the run and sends Matt's decisions as Updates the way server/studio/approvals.py
// does. Skipped unless STUDIOPROPOSAL_E2E_TEMPORAL names a THROWAWAY server (temporal server start-dev); never point
// it at a live namespace. The reminder interval is shortened to two seconds for this test only.
package studioproposal

import (
	"context"
	"fmt"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

func TestDevServerProposeRemindApproveExecute(t *testing.T) {
	address := os.Getenv("STUDIOPROPOSAL_E2E_TEMPORAL")
	if address == "" {
		t.Skip("set STUDIOPROPOSAL_E2E_TEMPORAL to a throwaway temporal dev server")
	}
	reminderInterval = 2 * time.Second
	defer func() { reminderInterval = ReminderInterval }()

	stub := &platformStub{waiting: true, executes: []int{409, 200}}
	platform := httptest.NewServer(stub)
	defer platform.Close()

	c, err := client.Dial(client.Options{HostPort: address})
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	queue := fmt.Sprintf("s4move-e2e-%d", time.Now().UnixNano())
	w := worker.New(c, queue, worker.Options{})
	w.RegisterWorkflowWithOptions(Workflow, workflow.RegisterOptions{Name: WorkflowName})
	RegisterActivities(w, &Activities{PlatformURL: platform.URL})
	if err := w.Start(); err != nil {
		t.Fatal(err)
	}
	defer w.Stop()
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()

	start := func(proposal string) client.WorkflowRun {
		// The Platform API starts with {"proposal_id"} on the workflow queue and no Activity queue (approvals.py).
		run, err := c.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: "container-studio-proposal-" + proposal,
			TaskQueue: queue, WorkflowIDConflictPolicy: enumspb.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING},
			WorkflowName, map[string]string{"proposal_id": proposal})
		if err != nil {
			t.Fatal(err)
		}
		return run
	}
	decide := func(run client.WorkflowRun, id, action string) Outcome {
		handle, err := c.UpdateWorkflow(ctx, client.UpdateWorkflowOptions{WorkflowID: run.GetID(), UpdateName: DecisionUpdate,
			Args: []interface{}{map[string]string{"decision_id": id, "action": action}}, WaitForStage: client.WorkflowUpdateStageCompleted})
		if err != nil {
			t.Fatalf("update %s: %v", id, err)
		}
		var out Outcome
		if err := handle.Get(ctx, &out); err != nil {
			t.Fatalf("update %s result: %v", id, err)
		}
		return out
	}

	// A: propose, wait for a reminder, a refused approval (409) waits again, a second approval lands.
	a := start(testProposal)
	deadline := time.Now().Add(30 * time.Second)
	for {
		stub.mu.Lock()
		reminded := stub.reminders
		stub.mu.Unlock()
		if reminded >= 1 {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("no reminder reached the Platform stand-in")
		}
		time.Sleep(200 * time.Millisecond)
	}
	first := decide(a, decisionID("1"), "approve")
	second := decide(a, decisionID("2"), "approve")
	var progress Progress
	if err := a.Get(ctx, &progress); err != nil {
		t.Fatal(err)
	}
	if first.Status != 409 || second.Status != 200 || second.Body["container_id"] != "ctr_stub" ||
		progress.State != "approved" || progress.Runs != 2 || progress.Reminders < 1 {
		t.Fatalf("first=%+v second=%+v progress=%+v", first, second, progress)
	}

	// B: a rejection ends the run without any Activity.
	otherProposal := "prop_" + strings.Repeat("e", 32)
	b := start(otherProposal)
	rejected := decide(b, decisionID("3"), "reject")
	var closed Progress
	if err := b.Get(ctx, &closed); err != nil {
		t.Fatal(err)
	}
	if rejected.Action != "reject" || closed.State != "rejected" {
		t.Fatalf("reject=%+v progress=%+v", rejected, closed)
	}

	stub.mu.Lock()
	defer stub.mu.Unlock()
	executes := 0
	for _, path := range stub.paths {
		if strings.HasSuffix(path, "/execute") {
			executes++
			if strings.Contains(path, otherProposal) {
				t.Fatalf("the rejected proposal ran an Activity: %s", path)
			}
		}
	}
	if executes != 2 {
		t.Fatalf("execute calls %d, want 2: %v", executes, stub.paths)
	}
	t.Logf("receipt: reminders=%d executes=%d paths=%v progressA=%+v progressB=%+v", stub.reminders, executes, stub.paths, progress, closed)
}
