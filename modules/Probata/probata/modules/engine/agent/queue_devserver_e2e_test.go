// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild).
//
// The processing queue on a real Temporal server: the schedule created paused, the agent's trigger running it anyway,
// the real run-state Activity (activity.GetClient, describe, pending_reviews query) and three runs in a row that each
// start the next package while the earlier ones wait on Matt or have finished. Skipped unless AGENT_QUEUE_E2E_TEMPORAL
// names a THROWAWAY server (temporal server start-dev); never point it at the platform's Temporal. The membership read
// and PackageProcessWorkflow are stand-ins registered under their names (the read step needs the hosted store; the
// package run is not what this checks).
package agent

import (
	"context"
	"fmt"
	"os"
	"reflect"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

func TestDevServerQueueScheduleBatches(t *testing.T) {
	address := os.Getenv("AGENT_QUEUE_E2E_TEMPORAL")
	if address == "" {
		t.Skip("set AGENT_QUEUE_E2E_TEMPORAL to a throwaway temporal dev server")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	c, err := client.Dial(client.Options{HostPort: address})
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	queueName := fmt.Sprintf("agent-queue-e2e-%d", time.Now().UnixNano())
	w := worker.New(c, queueName, worker.Options{})
	w.RegisterWorkflowWithOptions(ProcessingQueueWorkflow, workflow.RegisterOptions{Name: QueueWorkflowName})
	w.RegisterWorkflowWithOptions(QueueStatusWorkflow, workflow.RegisterOptions{Name: QueueStatusWorkflowName})
	states := &QueueActivities{Getenv: func(name string) string {
		if name == SubjectEnv {
			return "proffer-agent-e2e"
		}
		return ""
	}}
	w.RegisterActivityWithOptions(states.QueueRunStates, activity.RegisterOptions{Name: QueueRunStatesActivityName})
	stamp := time.Now().UTC().Format(time.RFC3339Nano)
	w.RegisterActivityWithOptions(func(_ context.Context, _ studioproposal.MembershipReadRequest) (map[string]any, error) {
		packages := []any{}
		for i, id := range []string{"pkg_a", "pkg_b", "pkg_c"} {
			packages = append(packages, map[string]any{"package_id": id, "container_id": "ctr_e2e", "processing_queued_by": "matt-uid",
				"processing_queue_order": i + 1, "processing_queued_at": stamp})
		}
		return map[string]any{"defined": true, "packages": packages, "truncated": false, "step_budget_mb": PackageRunMemoryMB}, nil
	}, activity.RegisterOptions{Name: studioproposal.MembershipReadActivity})
	// The stand-in package run waits at one pause until it is told to finish.
	var recorded []string
	w.RegisterActivityWithOptions(func(_ context.Context, request studioproposal.QueueRunRecord) (map[string]any, error) {
		recorded = append(recorded, request.PackageID+"/"+request.Status)
		return map[string]any{"package_id": request.PackageID, "recorded": true, "cleared": request.Status == RunCompleted}, nil
	}, activity.RegisterOptions{Name: studioproposal.QueueRunActivity})
	w.RegisterWorkflowWithOptions(func(ctx workflow.Context, request packageprocess.ProcessRequest) (packageprocess.Progress, error) {
		if err := workflow.SetQueryHandler(ctx, packageprocess.PendingReviewsQuery, func() (packageprocess.PendingReviews, error) {
			return packageprocess.PendingReviews{PackageID: request.PackageID, Reviews: []packageprocess.PendingReview{{FileKey: "f1", Pause: "P1"}}}, nil
		}); err != nil {
			return packageprocess.Progress{}, err
		}
		var state string
		workflow.GetSignalChannel(ctx, "e2e_done").Receive(ctx, &state)
		return packageprocess.Progress{PackageID: request.PackageID, State: state}, nil
	}, workflow.RegisterOptions{Name: packageprocess.PackageProcessWorkflowName})
	if err := w.Start(); err != nil {
		t.Fatal(err)
	}
	defer w.Stop()

	_, err = c.ScheduleClient().Create(ctx, client.ScheduleOptions{
		ID:      QueueScheduleID,
		Spec:    client.ScheduleSpec{Intervals: []client.ScheduleIntervalSpec{{Every: 15 * time.Minute}}},
		Action:  &client.ScheduleWorkflowAction{ID: QueueWorkflowIDPrefix, Workflow: QueueWorkflowName, Args: []any{QueueRequest{}}, TaskQueue: queueName},
		Overlap: enums.SCHEDULE_OVERLAP_POLICY_SKIP,
		Paused:  true,
	})
	if err != nil {
		t.Fatal(err)
	}
	defer func() {
		_ = c.ScheduleClient().GetHandle(context.Background(), QueueScheduleID).Delete(context.Background())
	}()
	tools := &Tools{Temporal: c, Schedule: NewQueueSchedule(c), Settings: Settings{TaskQueue: queueName, Subject: "proffer-agent-e2e", MatterID: "m", MaxIterations: 3}}

	runOnce := func(seen int) QueueRunResult {
		if err := tools.Schedule.Trigger(ctx); err != nil {
			t.Fatal(err)
		}
		var id string
		for id == "" {
			state, err := tools.switchState(ctx)
			if err != nil {
				t.Fatal(err)
			}
			if state.Enabled || !state.Exists {
				t.Fatalf("switch %+v; want the schedule present and still off", state)
			}
			if len(state.RecentRuns) > seen {
				id = state.RecentRuns[len(state.RecentRuns)-1]
				break
			}
			time.Sleep(200 * time.Millisecond)
		}
		var result QueueRunResult
		if err := c.GetWorkflow(ctx, id, "").Get(ctx, &result); err != nil {
			t.Fatal(err)
		}
		return result
	}
	outcomes := func(result QueueRunResult) map[string]string {
		out := map[string]string{}
		for _, entry := range result.Entries {
			out[entry.PackageID] = entry.Outcome + "/" + entry.RunState
		}
		return out
	}

	first := runOnce(0)
	if !reflect.DeepEqual(first.Batch, []string{"pkg_a"}) || first.Capacity != 1 {
		t.Fatalf("first run %+v", first)
	}
	second := runOnce(1)
	if !reflect.DeepEqual(second.Batch, []string{"pkg_b"}) || outcomes(second)["pkg_a"] != "has_run/"+RunWaitingOnMatt {
		t.Fatalf("second run %v batch %v; want pkg_a waiting on Matt and pkg_b started", outcomes(second), second.Batch)
	}
	if err := c.SignalWorkflow(ctx, first.Entries[0].WorkflowID, "", "e2e_done", packageprocess.StateCompleted); err != nil {
		t.Fatal(err)
	}
	if err := c.GetWorkflow(ctx, first.Entries[0].WorkflowID, "").Get(ctx, nil); err != nil {
		t.Fatal(err)
	}
	third := runOnce(2)
	if !reflect.DeepEqual(third.Batch, []string{"pkg_c"}) || outcomes(third)["pkg_a"] != "cleared/completed" {
		t.Fatalf("third run %v batch %v; want pkg_a completed and cleared, pkg_c started", outcomes(third), third.Batch)
	}
	// pkg_b is cancelled: it keeps its mark, shows as cancelled and is not started again.
	if err := c.SignalWorkflow(ctx, second.Entries[1].WorkflowID, "", "e2e_done", packageprocess.StateCancelled); err != nil {
		t.Fatal(err)
	}
	if err := c.GetWorkflow(ctx, second.Entries[1].WorkflowID, "").Get(ctx, nil); err != nil {
		t.Fatal(err)
	}
	fourth := runOnce(3)
	if len(fourth.Batch) != 0 || outcomes(fourth)["pkg_b"] != "has_run/"+packageprocess.StateCancelled {
		t.Fatalf("fourth run %v batch %v; want nothing started and pkg_b cancelled, kept", outcomes(fourth), fourth.Batch)
	}
	want := []string{"pkg_a/completed", "pkg_a/completed", "pkg_b/cancelled"}
	if !reflect.DeepEqual(recorded, want) {
		// The stand-in read keeps answering pkg_a as queued, so run four records it again; the real write is guarded
		// on the queue time and answers recorded=false then (tests/test_processing_queue.py).
		t.Fatalf("recorded %v; want %v", recorded, want)
	}
	t.Logf("runs: %v | %v | %v | %v", outcomes(first), outcomes(second), outcomes(third), outcomes(fourth))
	for _, entry := range third.Entries[2:] {
		_ = c.TerminateWorkflow(context.Background(), entry.WorkflowID, "", "e2e cleanup")
	}
}
