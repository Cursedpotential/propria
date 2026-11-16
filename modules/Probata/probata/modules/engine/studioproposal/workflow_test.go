// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4 of E1).
//
// The approval workflow in Temporal's test environment (time skips, so the 24-hour reminder runs in milliseconds).
// Here the two Activities are recording stand-ins registered under their names, because this test is about the wait,
// the reminders, the Update and the resume. The real Go Activities (activities.go) are tested against a stand-in
// Platform API in activities_test.go; the Platform side (the stored decision and the real create/adopt) is tested in
// Container Studio's own suite. (Activities moved to Go, task s4move, Claude Code · Opus 5.5 · 2026-11-16.)
package studioproposal

import (
	"context"
	"errors"
	"strings"
	"testing"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
)

const testProposal = "prop_0123456789abcdef0123456789abcdef"

func decisionID(n string) string { return "dec_" + strings.Repeat(n, 32) }

type recorder struct {
	reminders int
	executed  []string
	statuses  []int // status per execute call, in order; the last one repeats
	waiting   bool
}

func (r *recorder) register(env *testsuite.TestWorkflowEnvironment) {
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (remindResult, error) {
		if in["proposal_id"] != testProposal {
			return remindResult{}, errors.New("wrong proposal")
		}
		r.reminders++
		return remindResult{Waiting: r.waiting, State: "pending"}, nil
	}, activity.RegisterOptions{Name: RemindActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (executeResult, error) {
		r.executed = append(r.executed, in["decision_id"])
		status := r.statuses[min(len(r.executed), len(r.statuses))-1]
		body := map[string]any{"container_id": "ctr_x", "decision_id": in["decision_id"]}
		if status != 200 {
			body = map[string]any{"error": map[string]any{"code": "stale_proposal"}}
		}
		return executeResult{Status: status, Body: body}, nil
	}, activity.RegisterOptions{Name: ExecuteActivity})
}

type updateResult struct {
	accepted bool
	rejected error
	outcome  *Outcome
	err      error
}

func send(env *testsuite.TestWorkflowEnvironment, at time.Duration, decision Decision, into *updateResult) {
	// Each send is its own Update (Temporal returns the first result again for a repeated Update ID, so the repeat of a
	// decision ID below is a new Update carrying the same decision, as a second approve call would be).
	updateID := decision.DecisionID + "@" + at.String()
	env.RegisterDelayedCallback(func() {
		env.UpdateWorkflow(DecisionUpdate, updateID, &testsuite.TestUpdateCallback{
			OnAccept: func() { into.accepted = true },
			OnReject: func(err error) { into.rejected = err },
			OnComplete: func(value interface{}, err error) {
				into.err = err
				if out, ok := value.(Outcome); ok {
					into.outcome = &out
				}
			},
		}, decision)
	}, at)
}

func progressOf(t *testing.T, env *testsuite.TestWorkflowEnvironment) Progress {
	t.Helper()
	if !env.IsWorkflowCompleted() {
		t.Fatal("workflow did not complete")
	}
	if err := env.GetWorkflowError(); err != nil {
		t.Fatalf("workflow error: %v", err)
	}
	var progress Progress
	if err := env.GetWorkflowResult(&progress); err != nil {
		t.Fatal(err)
	}
	return progress
}

// It waits through two reminders (49 hours), then Matt approves and the run carries it out and ends.
func TestWaitsWithRemindersThenResumesOnApproval(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	rec := &recorder{statuses: []int{200}, waiting: true}
	rec.register(env)
	var got updateResult
	send(env, 49*time.Hour, Decision{DecisionID: decisionID("a"), Action: "approve"}, &got)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if rec.reminders != 2 || progress.Reminders != 2 {
		t.Fatalf("reminders: activity=%d progress=%d, want 2", rec.reminders, progress.Reminders)
	}
	if !got.accepted || got.err != nil || got.outcome == nil || got.outcome.Status != 200 ||
		got.outcome.Body["container_id"] != "ctr_x" {
		t.Fatalf("update result: %+v outcome=%+v", got, got.outcome)
	}
	if progress.State != "approved" || len(rec.executed) != 1 || rec.executed[0] != decisionID("a") {
		t.Fatalf("progress=%+v executed=%v", progress, rec.executed)
	}
}

// A failed approval goes back to waiting; the same decision ID is refused; a new approval resumes and succeeds.
func TestFailedApprovalWaitsAgainAndARepeatIsRefused(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	rec := &recorder{statuses: []int{409, 200}, waiting: true}
	rec.register(env)
	var first, repeat, malformed, second updateResult
	send(env, time.Hour, Decision{DecisionID: decisionID("a"), Action: "approve"}, &first)
	send(env, 2*time.Hour, Decision{DecisionID: decisionID("a"), Action: "approve"}, &repeat)
	send(env, 3*time.Hour, Decision{DecisionID: "dec_bad", Action: "approve"}, &malformed)
	send(env, 30*time.Hour, Decision{DecisionID: decisionID("b"), Action: "approve"}, &second)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if first.outcome == nil || first.outcome.Status != 409 {
		t.Fatalf("first outcome: %+v", first.outcome)
	}
	if repeat.rejected == nil || malformed.rejected == nil {
		t.Fatalf("validator let through: repeat=%v malformed=%v", repeat.rejected, malformed.rejected)
	}
	if second.outcome == nil || second.outcome.Status != 200 || progress.State != "approved" || progress.Runs != 2 {
		t.Fatalf("second=%+v progress=%+v", second.outcome, progress)
	}
	if progress.Reminders != 1 {
		t.Fatalf("one reminder expected between the failure and the second approval, got %d", progress.Reminders)
	}
}

// A rejection ends the run with no Activity at all.
func TestRejectionEndsTheRunWithoutRunningAnything(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	rec := &recorder{statuses: []int{200}, waiting: true}
	rec.register(env)
	var got updateResult
	send(env, 5*time.Hour, Decision{DecisionID: decisionID("c"), Action: "reject"}, &got)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if progress.State != "rejected" || len(rec.executed) != 0 || got.outcome == nil || got.outcome.Action != "reject" {
		t.Fatalf("progress=%+v executed=%v outcome=%+v", progress, rec.executed, got.outcome)
	}
}

// A reminder that finds the proposal decided elsewhere ends the run.
func TestReminderEndsARunWhoseProposalWasDecidedElsewhere(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	rec := &recorder{statuses: []int{200}, waiting: false}
	rec.register(env)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if progress.State != "closed" || progress.Reminders != 1 || len(rec.executed) != 0 {
		t.Fatalf("progress=%+v", progress)
	}
}

func TestRequestAndDecisionValidation(t *testing.T) {
	if _, err := (Request{ProposalID: testProposal}).normalized(); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []Request{{ProposalID: "prop_x"}, {ProposalID: "../" + testProposal}} {
		if _, err := bad.normalized(); err == nil {
			t.Fatalf("accepted %+v", bad)
		}
	}
	for _, bad := range []Decision{{DecisionID: decisionID("a"), Action: "adopt"}, {DecisionID: "x", Action: "approve"}} {
		if bad.valid() == nil {
			t.Fatalf("accepted %+v", bad)
		}
	}
}
