// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task s4move).
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps, S4 option B): the Activities run child steps through the
// worker's step runner, not HTTP. stepStub stands in for the runner and answers as server/studio/steps.py does; the
// real runner and the real Python steps are checked in server/studio tests and steprunner's own tests.
//
// The Go approval Activities: reference validation (only exact IDs, only the expected keys) and the error
// classification (final vs retried). Also the whole workflow with the real Activities in Temporal's time-skipping
// test environment, so the 24-hour reminder and the approval both go through the step runner interface.
package studioproposal

import (
	"context"
	"encoding/json"
	"errors"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/steprunner"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

func raw(t *testing.T, v any) json.RawMessage {
	t.Helper()
	data, err := json.Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	return data
}

func TestProposalReferenceReturnsExactIDs(t *testing.T) {
	p, d, err := ProposalReference(raw(t, map[string]string{"proposal_id": testProposal, "decision_id": decisionID("b")}), true)
	if err != nil || p != testProposal || d != decisionID("b") {
		t.Fatalf("got %q %q %v", p, d, err)
	}
	p, d, err = ProposalReference(raw(t, map[string]string{"proposal_id": testProposal}), false)
	if err != nil || p != testProposal || d != "" {
		t.Fatalf("got %q %q %v", p, d, err)
	}
}

func TestProposalReferenceRefusesAnythingElse(t *testing.T) {
	cases := []struct {
		name     string
		input    any
		decision bool
	}{
		{"decision missing", map[string]any{"proposal_id": testProposal}, true},
		{"decision on reminder", map[string]any{"proposal_id": testProposal, "decision_id": decisionID("b")}, false},
		{"path in proposal", map[string]any{"proposal_id": testProposal + "/../x", "decision_id": decisionID("b")}, true},
		{"uppercase decision", map[string]any{"proposal_id": testProposal, "decision_id": "dec_" + strings.Repeat("B", 32)}, true},
		{"extra key", map[string]any{"proposal_id": testProposal, "decision_id": decisionID("b"), "actor": "matt"}, true},
		{"not an object", "prop", true},
		{"null", nil, false},
		{"number id", map[string]any{"proposal_id": 5}, false},
		{"short id", map[string]any{"proposal_id": "prop_x"}, false},
	}
	for _, c := range cases {
		if _, _, err := ProposalReference(raw(t, c.input), c.decision); err == nil {
			t.Errorf("%s: accepted %v", c.name, c.input)
		}
	}
}

// stepStub stands in for the worker's step runner and records each call as "<step> <input>".
type stepStub struct {
	mu        sync.Mutex
	calls     []string
	err       error // returned for every call when set
	answer    string
	reminders int
	executes  []int // statuses per execute call, in order; the last repeats (nil means 200)
	waiting   bool
	beats     int
}

// Run answers as server/studio/steps.py does.
func (s *stepStub) Run(_ context.Context, name string, input []byte, beat func(any)) (json.RawMessage, steprunner.Usage, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.calls = append(s.calls, name+" "+string(input))
	if beat != nil {
		s.beats++
	}
	if s.err != nil {
		return nil, steprunner.Usage{}, s.err
	}
	if s.answer != "" {
		return json.RawMessage(s.answer), steprunner.Usage{}, nil
	}
	var ref map[string]string
	_ = json.Unmarshal(input, &ref)
	var out any
	switch name {
	case RemindStep:
		s.reminders++
		out = map[string]any{"proposal_id": ref["proposal_id"], "waiting": s.waiting, "state": "pending", "reminders": s.reminders}
	case ExecuteStep:
		status, count := 200, 0
		for _, c := range s.calls {
			if strings.HasPrefix(c, ExecuteStep+" ") {
				count++
			}
		}
		if len(s.executes) > 0 {
			status = s.executes[min(count, len(s.executes))-1]
		}
		body := map[string]any{"state": "approved", "container_id": "ctr_stub", "proposal_id": ref["proposal_id"], "decision_id": ref["decision_id"]}
		if status != 200 {
			body = map[string]any{"error": map[string]any{"code": "stale_proposal"}, "state": "failed"}
		}
		out = map[string]any{"status": status, "body": body}
	default:
		return nil, steprunner.Usage{}, temporal.NewNonRetryableApplicationError("unknown step "+name, steprunner.ErrTypeUnconfigured, nil)
	}
	data, _ := json.Marshal(out)
	return data, steprunner.Usage{}, nil
}

func appError(t *testing.T, err error) *temporal.ApplicationError {
	t.Helper()
	var app *temporal.ApplicationError
	if !errors.As(err, &app) {
		t.Fatalf("not an ApplicationError: %v", err)
	}
	return app
}

func TestExecuteAndRemindRunTheirSteps(t *testing.T) {
	stub := &stepStub{waiting: true}
	a := &Activities{Runner: stub}
	out, err := a.Execute(context.Background(), raw(t, map[string]string{"proposal_id": testProposal, "decision_id": decisionID("c")}))
	if err != nil || out["status"] != float64(200) {
		t.Fatalf("execute: %v %v", out, err)
	}
	out, err = a.Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
	if err != nil || out["waiting"] != true {
		t.Fatalf("remind: %v %v", out, err)
	}
	want := []string{
		ExecuteStep + ` {"decision_id":"` + decisionID("c") + `","proposal_id":"` + testProposal + `"}`,
		RemindStep + ` {"proposal_id":"` + testProposal + `"}`,
	}
	if strings.Join(stub.calls, "\n") != strings.Join(want, "\n") {
		t.Fatalf("calls %v, want %v", stub.calls, want)
	}
}

func TestErrorClassificationKeepsTheProposalClasses(t *testing.T) {
	ref := map[string]string{"proposal_id": testProposal, "decision_id": decisionID("d")}
	for _, c := range []struct {
		name      string
		err       error
		wantType  string
		final     bool
		wantInMsg string
	}{
		// The step's own refusals, as server/studio/steps.py raises them from the kit's MembershipError.
		{"not Matt's", temporal.NewNonRetryableApplicationError("not Matt's decision", ErrorFailed, nil), ErrorFailed, true, "not Matt's decision"},
		{"database down", temporal.NewApplicationError("working database is unavailable", ErrorFailed), ErrorFailed, false, "unavailable"},
		{"not hosted", temporal.NewNonRetryableApplicationError("set CS_DB_MODE=hosted", ErrorConfiguration, nil), ErrorConfiguration, true, "CS_DB_MODE"},
		// The runner's own failures.
		{"crash", temporal.NewApplicationError("step exited without an answer", steprunner.ErrTypeFailed), ErrorFailed, false, "without an answer"},
		{"timeout", temporal.NewApplicationError("step ran past its timeout", steprunner.ErrTypeTimeout), ErrorFailed, false, "timeout"},
		{"memory", temporal.NewNonRetryableApplicationError("killed at the cap", steprunner.ErrTypeOutOfMemory, nil), ErrorFailed, true, "cap"},
		{"unconfigured", temporal.NewNonRetryableApplicationError("step not configured", steprunner.ErrTypeUnconfigured, nil), ErrorConfiguration, true, "not configured"},
		// Any other Python exception: retried, under the proposal class.
		{"other", temporal.NewApplicationError("boom", "RuntimeError"), ErrorFailed, false, "boom"},
	} {
		_, err := (&Activities{Runner: &stepStub{err: c.err}}).Execute(context.Background(), raw(t, ref))
		app := appError(t, err)
		if app.Type() != c.wantType || app.NonRetryable() != c.final || !strings.Contains(app.Error(), c.wantInMsg) {
			t.Errorf("%s: type=%s final=%v msg=%q", c.name, app.Type(), app.NonRetryable(), app.Error())
		}
	}

	// A null answer is an empty result; a non-object answer is a retried failure.
	out, err := (&Activities{Runner: &stepStub{answer: "null"}}).Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
	if err != nil || len(out) != 0 {
		t.Fatalf("null answer: %v %v", out, err)
	}
	_, err = (&Activities{Runner: &stepStub{answer: "[1]"}}).Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
	if app := appError(t, err); app.Type() != ErrorFailed || app.NonRetryable() {
		t.Fatalf("array answer: type=%s final=%v", app.Type(), app.NonRetryable())
	}

	// No runner, or a nil *Activities (unwired): final, ProposalConfiguration, with the reason.
	for _, a := range []*Activities{{Reason: "STEP_RUNNER_PRLIMIT is unavailable"}, nil} {
		app := appError(t, func() error {
			_, err := a.Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
			return err
		}())
		if app.Type() != ErrorConfiguration || !app.NonRetryable() || !strings.Contains(app.Error(), "step runner") {
			t.Fatalf("unconfigured: type=%s final=%v msg=%q", app.Type(), app.NonRetryable(), app.Error())
		}
	}

	// A bad reference is final, ProposalInvalid, and never reaches a step.
	stub := &stepStub{}
	app := appError(t, func() error {
		_, err := (&Activities{Runner: stub}).Execute(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
		return err
	}())
	if app.Type() != ErrorInvalid || !app.NonRetryable() || len(stub.calls) != 0 {
		t.Fatalf("invalid: type=%s final=%v calls=%v", app.Type(), app.NonRetryable(), stub.calls)
	}
}

type registry struct{ names []string }

func (r *registry) RegisterActivityWithOptions(_ interface{}, options activity.RegisterOptions) {
	r.names = append(r.names, options.Name)
}

func TestRegisterActivitiesUsesTheWorkflowNames(t *testing.T) {
	r := &registry{}
	RegisterActivities(r, nil)
	// The five upload Activities follow (task upload, Claude Code · Opus 5.5 · 2026-11-23).
	if strings.Join(r.names, ",") != ExecuteActivity+","+RemindActivity+","+SmsProposeActivity+","+SmsSummarySaveActivity+","+RescanActivity+","+MembershipReadActivity+","+QueueRunActivity+","+RunClearedActivity+","+SplitChatExportActivity+
		","+RecoverChatWorksActivity+","+UploadHashActivity+","+UploadFilesActivity+","+UploadHashesActivity+","+UploadPlaceActivity+","+UploadFailedActivity+
		","+UploadIndexActivity {
		t.Fatalf("registered %v", r.names)
	}
}

// The whole run with the real Activities: two reminders, a refused approval that waits again, then an approval that
// lands. Time skips in the test environment; each Activity calls the step runner interface and heartbeats.
func TestWorkflowWithRealActivitiesThroughTheStepRunner(t *testing.T) {
	stub := &stepStub{waiting: true, executes: []int{409, 200}}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	RegisterActivities(env, &Activities{Runner: stub})
	var first, second updateResult
	send(env, 49*time.Hour, Decision{DecisionID: decisionID("e"), Action: "approve"}, &first)
	send(env, 50*time.Hour, Decision{DecisionID: decisionID("f"), Action: "approve"}, &second)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if stub.reminders != 2 || progress.Reminders != 2 {
		t.Fatalf("reminders: steps=%d progress=%d", stub.reminders, progress.Reminders)
	}
	if first.outcome == nil || first.outcome.Status != 409 || second.outcome == nil || second.outcome.Status != 200 ||
		second.outcome.Body["container_id"] != "ctr_stub" {
		t.Fatalf("first=%+v second=%+v", first.outcome, second.outcome)
	}
	if progress.State != "approved" || progress.Runs != 2 || stub.beats == 0 {
		t.Fatalf("progress %+v, heartbeating calls %d", progress, stub.beats)
	}
}

// The summary save Activity passes only the four references to its step and refuses anything else before the step
// runs (Claude Code · Opus 5.5 · 2026-11-23, task sbvsummary).
func TestSaveSmsSummaryChecksItsInput(t *testing.T) {
	good := map[string]any{"package_id": "pkg_abc", "path": "Evidence/SMS/sms-20231120000000.xml",
		"source": map[string]any{"source_ref": "b2://bucket/key"}, "summary": map[string]any{"records_seen": 3}}
	if _, err := SmsSummaryReference(raw(t, good)); err != nil {
		t.Fatal(err)
	}
	for name, mutate := range map[string]func(map[string]any){
		"extra key":    func(m map[string]any) { m["text"] = "x" },
		"bad id":       func(m map[string]any) { m["package_id"] = "pkg abc" },
		"escape":       func(m map[string]any) { m["path"] = "a/../b.xml" },
		"absolute":     func(m map[string]any) { m["path"] = "/etc/x.xml" },
		"summary text": func(m map[string]any) { m["summary"] = "x" },
		"no source":    func(m map[string]any) { delete(m, "source") },
	} {
		copied := map[string]any{}
		for k, v := range good {
			copied[k] = v
		}
		mutate(copied)
		if _, err := SmsSummaryReference(raw(t, copied)); err == nil {
			t.Errorf("%s accepted", name)
		}
	}
	huge := map[string]any{"package_id": "pkg_abc", "path": "a.xml", "source": map[string]any{},
		"summary": map[string]any{"x": strings.Repeat("y", maxSummaryBytes)}}
	if _, err := SmsSummaryReference(raw(t, huge)); err == nil {
		t.Error("oversize summary accepted")
	}
}
