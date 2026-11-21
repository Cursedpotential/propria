// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild).
//
// The processing-queue loop in Temporal's test environment. The two read Activities are recording stand-ins
// registered under their names, and PackageProcessWorkflow is a stand-in that records its start, because this test
// is about the batch: queue order, the memory cap, skipping packages that have a run, and never starting one twice.
// The real read step is tested in Probata's tests/test_studio_steps.py and Container Studio's
// tests/test_processing_queue.py.
package agent

import (
	"context"
	"os"
	"reflect"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

func queued(id string, order int) map[string]any {
	return map[string]any{"package_id": id, "container_id": "ctr_1", "processing_queued_by": "matt-uid",
		"processing_queue_order": order, "processing_queued_at": "2026-11-20T16:50:0" + string(rune('0'+order)) + "Z"}
}

// TestQueueStartsABatchInOrderWithinTheBudget: capacity 2 with one queued run already busy leaves room for one; the
// waiting and failed packages are skipped and never started again; the rest wait for the next run.
func TestQueueStartsABatchInOrderWithinTheBudget(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	packages := []any{queued("pkg_wait", 1), queued("pkg_busy", 2), queued("pkg_failed", 3), queued("pkg_b", 4),
		queued("pkg_c", 5), queued("pkg_d", 6), queued("pkg_done", 7), queued("pkg_cancel", 8), queued("pkg_forgotten", 9)}
	// Temporal has forgotten pkg_forgotten's failed run (history retention), but its mark records it.
	forgotten := packages[8].(map[string]any)
	forgottenID, _ := PackageWorkflowID("pkg_forgotten", QueueRequestKeyPrefix+forgotten["processing_queued_at"].(string))
	forgotten["processing_last_run_id"], forgotten["processing_last_status"] = forgottenID, "failed"
	states := map[string]string{"pkg_wait": RunWaitingOnMatt, "pkg_busy": RunRunning, "pkg_failed": "failed",
		"pkg_done": RunCompleted, "pkg_cancel": "cancelled"}
	var recorded []studioproposal.QueueRunRecord
	env.RegisterActivityWithOptions(func(_ context.Context, request studioproposal.QueueRunRecord) (map[string]any, error) {
		recorded = append(recorded, request)
		return map[string]any{"package_id": request.PackageID, "recorded": true, "cleared": request.Status == RunCompleted}, nil
	}, activity.RegisterOptions{Name: studioproposal.QueueRunActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, request studioproposal.MembershipReadRequest) (map[string]any, error) {
		if request.Read != studioproposal.MembershipReadQueue {
			t.Fatalf("queue loop read %q", request.Read)
		}
		return map[string]any{"defined": true, "packages": packages, "truncated": false, "step_budget_mb": 2 * PackageRunMemoryMB}, nil
	}, activity.RegisterOptions{Name: studioproposal.MembershipReadActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, request QueueRunStatesRequest) (QueueRunStatesResult, error) {
		out := QueueRunStatesResult{Subject: "proffer-agent"}
		for _, ref := range request.Runs {
			state := states[ref.PackageID]
			if state == "" {
				state = RunNotStarted
			}
			out.Runs = append(out.Runs, QueueRunState{PackageID: ref.PackageID, WorkflowID: ref.WorkflowID, State: state})
		}
		return out, nil
	}, activity.RegisterOptions{Name: QueueRunStatesActivityName})
	var started []packageprocess.ProcessRequest
	env.RegisterWorkflowWithOptions(func(ctx workflow.Context, request packageprocess.ProcessRequest) error {
		started = append(started, request)
		return nil
	}, workflow.RegisterOptions{Name: packageprocess.PackageProcessWorkflowName})
	env.ExecuteWorkflow(ProcessingQueueWorkflow, QueueRequest{})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var result QueueRunResult
	if err := env.GetWorkflowResult(&result); err != nil {
		t.Fatal(err)
	}
	if result.Capacity != 2 || result.Busy != 1 || !reflect.DeepEqual(result.Batch, []string{"pkg_b"}) {
		t.Fatalf("batch %+v; want capacity 2, busy 1, batch [pkg_b]", result)
	}
	want := map[string]string{"pkg_wait": "has_run", "pkg_busy": "has_run", "pkg_failed": "has_run", "pkg_b": "started",
		"pkg_c": "next_run", "pkg_d": "next_run", "pkg_done": "cleared", "pkg_cancel": "has_run", "pkg_forgotten": "has_run"}
	for _, entry := range result.Entries {
		if entry.Outcome != want[entry.PackageID] {
			t.Fatalf("%s outcome %q; want %q", entry.PackageID, entry.Outcome, want[entry.PackageID])
		}
	}
	if len(started) != 1 || started[0].PackageID != "pkg_b" || started[0].Subject != "proffer-agent" ||
		started[0].RequestKey != QueueRequestKeyPrefix+"2026-11-20T16:50:04Z" {
		t.Fatalf("started %+v; want pkg_b once, as the agent, with the queue key", started)
	}
	doneID, _ := PackageWorkflowID("pkg_done", QueueRequestKeyPrefix+"2026-11-20T16:50:07Z")
	byPackage := map[string]studioproposal.QueueRunRecord{}
	for _, record := range recorded {
		byPackage[record.PackageID] = record
	}
	if len(recorded) != 3 || byPackage["pkg_done"].WorkflowID != doneID || byPackage["pkg_done"].Status != RunCompleted ||
		byPackage["pkg_done"].ProcessingQueuedAt != "2026-11-20T16:50:07Z" || byPackage["pkg_failed"].Status != "failed" ||
		byPackage["pkg_cancel"].Status != "cancelled" {
		t.Fatalf("recorded %+v; want pkg_failed, pkg_done and pkg_cancel with their run, queue time and status", recorded)
	}
	wantID, _ := PackageWorkflowID("pkg_b", started[0].RequestKey)
	if result.Entries[3].WorkflowID != wantID || !strings.HasPrefix(wantID, PackageWorkflowPrefix) {
		t.Fatalf("pkg_b run ID %q; want the start_package scheme %q", result.Entries[3].WorkflowID, wantID)
	}
}

// TestQueueWithoutTheFieldsStartsNothing: before the DDL is applied the read says defined=false and nothing starts.
func TestQueueWithoutTheFieldsStartsNothing(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterActivityWithOptions(func(_ context.Context, _ studioproposal.MembershipReadRequest) (map[string]any, error) {
		return map[string]any{"defined": false, "packages": []any{}, "truncated": false, "step_budget_mb": 4096}, nil
	}, activity.RegisterOptions{Name: studioproposal.MembershipReadActivity})
	env.ExecuteWorkflow(ProcessingQueueWorkflow, QueueRequest{})
	var result QueueRunResult
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if err := env.GetWorkflowResult(&result); err != nil || result.Defined || len(result.Batch) != 0 {
		t.Fatalf("result %+v, %v; want nothing started", result, err)
	}
}

// TestBatchCapacity: the budget over the largest package step cap, never below one.
func TestBatchCapacity(t *testing.T) {
	if PackageRunMemoryMB <= 0 || BatchCapacity(0) != 1 || BatchCapacity(PackageRunMemoryMB*3+1) != 3 {
		t.Fatalf("capacity wrong for cap %d", PackageRunMemoryMB)
	}
}

// TestQueueNamesMatchThePlatformAPI: the schedule the Platform API creates starts this workflow under this ID.
func TestQueueNamesMatchThePlatformAPI(t *testing.T) {
	source, err := os.ReadFile("../../../server/studio/queue.py")
	if err != nil {
		t.Fatal(err)
	}
	for _, line := range []string{
		`SCHEDULE_ID = "` + QueueScheduleID + `"`,
		`WORKFLOW = "` + QueueWorkflowName + `"`,
		`WORKFLOW_ID_PREFIX = "` + QueueWorkflowIDPrefix + `"`,
		`QUEUE_REQUEST_KEY_PREFIX = "` + QueueRequestKeyPrefix + `"`,
		"EVERY = timedelta(minutes=15)",
	} {
		if !strings.Contains(string(source), line) {
			t.Fatalf("server/studio/queue.py lacks %s", line)
		}
	}
}

// TestTheAgentCannotFlipTheSwitch: the agent's schedule interface reads and triggers only, and no agent file pauses,
// unpauses, creates, updates or deletes a schedule, or writes the queue mark.
func TestTheAgentCannotFlipTheSwitch(t *testing.T) {
	api := reflect.TypeOf((*QueueSchedule)(nil)).Elem()
	if api.NumMethod() != 2 || api.Method(0).Name != "Describe" || api.Method(1).Name != "Trigger" {
		t.Fatalf("QueueSchedule has %d methods; want Describe and Trigger only", api.NumMethod())
	}
	for _, file := range []string{"queue.go", "queue_tools.go", "tools.go", "workflows.go", "studio.go"} {
		source, err := os.ReadFile(file)
		if err != nil {
			t.Fatal(err)
		}
		for _, word := range []string{".Pause(", ".Unpause(", ".Update(", ".Delete(", "CreateSchedule", "processing-queue/schedule", "queue_for_processing", "unqueue_from_processing"} {
			if strings.Contains(string(source), word) {
				t.Fatalf("%s contains %s: the switch and the queue mark are Matt's only", file, word)
			}
		}
	}
}
