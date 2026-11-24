// Byline: Claude Code · Opus 5.5 · 2026-11-23 (Matt 17:03: "once I approve it, click it, it creates its folder, it
// creates its metadata folder within that and it gets moved").
//
// Approval starts the move: when the execute step returns a reserved move, the approval run starts the one move
// implementation, ContainerPlacementWorkflow, as an abandoned child whose workflow ID is the plan ID. The child here is
// a recording stand-in registered under the real name (the move itself is tested in superindex and the Platform suite).
package studioproposal

import (
	"context"
	"errors"
	"testing"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

const testPlan = "placement_0123456789abcdef"

func registerReservedExecute(env *testsuite.TestWorkflowEnvironment, placements map[string]any) {
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (remindResult, error) {
		return remindResult{Waiting: true}, nil
	}, activity.RegisterOptions{Name: RemindActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (executeResult, error) {
		return executeResult{Status: 200, Body: map[string]any{"container_id": "ctr_x", "placements": placements}}, nil
	}, activity.RegisterOptions{Name: ExecuteActivity})
}

func TestApprovalStartsTheReservedMoveAsChild(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerReservedExecute(env, map[string]any{
		"ctr_x": map[string]any{"state": "reserved", "plan_id": testPlan, "plan_digest": "d1"},
		"ctr_y": map[string]any{"state": "nothing_to_move"},
	})
	var started []map[string]string
	var childID string
	env.RegisterWorkflowWithOptions(func(ctx workflow.Context, in map[string]string) (string, error) {
		started = append(started, in)
		childID = workflow.GetInfo(ctx).WorkflowExecution.ID
		return "moved", nil
	}, workflow.RegisterOptions{Name: placementWorkflowName})
	var got updateResult
	send(env, time.Minute, Decision{DecisionID: decisionID("a"), Action: "approve"}, &got)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if progress.State != "approved" || got.outcome == nil || got.outcome.Status != 200 {
		t.Fatalf("progress=%+v outcome=%+v", progress, got.outcome)
	}
	if len(started) != 1 || started[0]["plan_id"] != testPlan || started[0]["plan_digest"] != "d1" || childID != testPlan {
		t.Fatalf("child starts=%v id=%q, want one start of %s", started, childID, testPlan)
	}
	moves := got.outcome.Body["placements"].(map[string]any)
	if moves["ctr_x"].(map[string]any)["state"] != "started" || moves["ctr_y"].(map[string]any)["state"] != "nothing_to_move" {
		t.Fatalf("placements after the run: %+v", moves)
	}
	if got.outcome.Body["placement"].(map[string]any)["workflow_id"] != testPlan {
		t.Fatalf("placement of the approved container: %+v", got.outcome.Body["placement"])
	}
}

func TestApprovalWithoutAReservedMoveStartsNothing(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerReservedExecute(env, map[string]any{"ctr_x": map[string]any{"state": "started", "plan_id": testPlan}})
	env.RegisterWorkflowWithOptions(func(ctx workflow.Context, in map[string]string) (string, error) {
		return "", errors.New("must not start: the Platform API already started this move")
	}, workflow.RegisterOptions{Name: placementWorkflowName})
	var got updateResult
	send(env, time.Minute, Decision{DecisionID: decisionID("a"), Action: "approve"}, &got)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	if progress := progressOf(t, env); progress.State != "approved" || got.outcome.Status != 200 {
		t.Fatalf("progress=%+v outcome=%+v", progress, got.outcome)
	}
}

// The proposal is already approved when a move cannot start, so the outcome stays 200 and the move itself says
// start_failed with the plan's start route; the other container's move still starts.
func TestAMoveThatCannotStartIsReportedOnTheMoveAndTheOthersStart(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerReservedExecute(env, map[string]any{
		"ctr_a": map[string]any{"state": "reserved", "plan_id": "placement_bad"},
		"ctr_x": map[string]any{"state": "reserved", "plan_id": testPlan, "plan_digest": "d1"},
	})
	var started []string
	env.RegisterWorkflowWithOptions(func(ctx workflow.Context, in map[string]string) (string, error) {
		started = append(started, in["plan_id"])
		return "moved", nil
	}, workflow.RegisterOptions{Name: placementWorkflowName})
	var got updateResult
	send(env, time.Minute, Decision{DecisionID: decisionID("a"), Action: "approve"}, &got)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if progress.State != "approved" || got.outcome == nil || got.outcome.Status != 200 || progress.LastError == "" {
		t.Fatalf("progress=%+v outcome=%+v", progress, got.outcome)
	}
	moves := got.outcome.Body["placements"].(map[string]any)
	bad := moves["ctr_a"].(map[string]any)
	if bad["state"] != "start_failed" || bad["retry"] != "POST /api/placement/plans/placement_bad/start" || bad["error"] == "" {
		t.Fatalf("failed move: %+v", bad)
	}
	if moves["ctr_x"].(map[string]any)["state"] != "started" || len(started) != 1 || started[0] != testPlan {
		t.Fatalf("other move: %+v started=%v", moves["ctr_x"], started)
	}
}
