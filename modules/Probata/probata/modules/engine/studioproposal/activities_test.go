// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task s4move).
//
// The Go approval Activities: reference validation (only exact IDs, only the expected keys) and the error
// classification the Python version had (final vs retried), against an httptest stand-in for the Platform API's
// private /v1/studio/proposals/... routes. Also the whole workflow with the real Activities in Temporal's
// time-skipping test environment, so the 24-hour reminder and the approval both cross real HTTP.
package studioproposal

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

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

// platformStub stands in for the Platform API's two private routes and records what it was asked.
type platformStub struct {
	mu        sync.Mutex
	paths     []string
	status    int    // status for every call (0 means 200)
	body      string // body for every call ("" means the route's normal JSON)
	reminders int
	executes  []int // statuses per execute call, in order; the last repeats (nil means 200)
	waiting   bool
}

func (s *platformStub) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if r.Method != http.MethodPost || r.Header.Get("Content-Type") != "application/json" {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	s.paths = append(s.paths, r.URL.Path)
	w.Header().Set("Content-Type", "application/json")
	if s.status != 0 && s.status != http.StatusOK {
		w.WriteHeader(s.status)
		_, _ = w.Write([]byte(s.body))
		return
	}
	if s.body != "" {
		_, _ = w.Write([]byte(s.body))
		return
	}
	parts := strings.Split(strings.Trim(r.URL.Path, "/"), "/")
	switch {
	case len(parts) == 5 && parts[4] == "reminders":
		s.reminders++
		_ = json.NewEncoder(w).Encode(map[string]any{"proposal_id": parts[3], "waiting": s.waiting, "state": "pending", "reminders": s.reminders})
	case len(parts) == 7 && parts[6] == "execute":
		status := 200
		if len(s.executes) > 0 {
			count := 0
			for _, p := range s.paths {
				if strings.HasSuffix(p, "/execute") {
					count++
				}
			}
			status = s.executes[min(count, len(s.executes))-1]
		}
		body := map[string]any{"state": "approved", "container_id": "ctr_stub", "proposal_id": parts[3], "decision_id": parts[5]}
		if status != 200 {
			body = map[string]any{"error": map[string]any{"code": "stale_proposal"}, "state": "failed"}
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"status": status, "body": body})
	default:
		w.WriteHeader(http.StatusNotFound)
	}
}

func appError(t *testing.T, err error) *temporal.ApplicationError {
	t.Helper()
	var app *temporal.ApplicationError
	if !errors.As(err, &app) {
		t.Fatalf("not an ApplicationError: %v", err)
	}
	return app
}

func TestExecuteAndRemindCallTheirRoutes(t *testing.T) {
	stub := &platformStub{waiting: true}
	server := httptest.NewServer(stub)
	defer server.Close()
	a := &Activities{PlatformURL: server.URL + "/"}
	out, err := a.Execute(context.Background(), raw(t, map[string]string{"proposal_id": testProposal, "decision_id": decisionID("c")}))
	if err != nil || out["status"] != float64(200) {
		t.Fatalf("execute: %v %v", out, err)
	}
	out, err = a.Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
	if err != nil || out["waiting"] != true {
		t.Fatalf("remind: %v %v", out, err)
	}
	want := []string{"/v1/studio/proposals/" + testProposal + "/decisions/" + decisionID("c") + "/execute",
		"/v1/studio/proposals/" + testProposal + "/reminders"}
	if strings.Join(stub.paths, ",") != strings.Join(want, ",") {
		t.Fatalf("paths %v, want %v", stub.paths, want)
	}
}

func TestErrorClassificationMirrorsThePythonActivities(t *testing.T) {
	ref := map[string]string{"proposal_id": testProposal, "decision_id": decisionID("d")}
	for _, c := range []struct {
		status    int
		body      string
		final     bool
		wantInMsg string
	}{
		{400, `{"error":{"code":"bad","message":"malformed decision"}}`, true, "malformed decision"},
		{403, `{"error":{"code":"not_owner","message":"not Matt's decision"}}`, true, "not Matt's decision"},
		{404, `{"error":{"code":"unknown_decision","message":"no such decision"}}`, true, "no such decision"},
		{409, `{"error":{"code":"already_decided","message":"already decided"}}`, true, "already decided"},
		{422, `{"detail":[]}`, true, "Platform returned HTTP 422"},
		{500, `not json`, false, "Platform returned HTTP 500"},
		{502, ``, false, "Platform returned HTTP 502"},
		{503, `{"error":{"code":"studio_unavailable","message":"Container Studio is not mounted"}}`, false, "Container Studio is not mounted"},
	} {
		stub := &platformStub{status: c.status, body: c.body}
		server := httptest.NewServer(stub)
		_, err := (&Activities{PlatformURL: server.URL}).Execute(context.Background(), raw(t, ref))
		server.Close()
		app := appError(t, err)
		if app.Type() != ErrorFailed || app.NonRetryable() != c.final || !strings.Contains(app.Error(), c.wantInMsg) {
			t.Errorf("HTTP %d: type=%s final=%v msg=%q", c.status, app.Type(), app.NonRetryable(), app.Error())
		}
	}

	// A 200 whose body is not JSON is an empty result, as in Python.
	stub := &platformStub{body: "plain text"}
	server := httptest.NewServer(stub)
	out, err := (&Activities{PlatformURL: server.URL}).Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
	server.Close()
	if err != nil || len(out) != 0 {
		t.Fatalf("non-JSON 200: %v %v", out, err)
	}

	// Connection failure: retried, ProposalConnection.
	closed := httptest.NewServer(http.NotFoundHandler())
	url := closed.URL
	closed.Close()
	app := appError(t, func() error {
		_, err := (&Activities{PlatformURL: url}).Execute(context.Background(), raw(t, ref))
		return err
	}())
	if app.Type() != ErrorConnection || app.NonRetryable() {
		t.Fatalf("connection: type=%s final=%v", app.Type(), app.NonRetryable())
	}

	// No PLATFORM_API_URL, or a nil *Activities (unwired): final, ProposalConfiguration, naming the setting.
	for _, a := range []*Activities{{}, nil} {
		app = appError(t, func() error {
			_, err := a.Remind(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
			return err
		}())
		if app.Type() != ErrorConfiguration || !app.NonRetryable() || !strings.Contains(app.Error(), PlatformURLEnv) {
			t.Fatalf("unconfigured: type=%s final=%v msg=%q", app.Type(), app.NonRetryable(), app.Error())
		}
	}

	// A bad reference is final, ProposalInvalid, and never reaches the network.
	stub = &platformStub{}
	server = httptest.NewServer(stub)
	defer server.Close()
	app = appError(t, func() error {
		_, err := (&Activities{PlatformURL: server.URL}).Execute(context.Background(), raw(t, map[string]string{"proposal_id": testProposal}))
		return err
	}())
	if app.Type() != ErrorInvalid || !app.NonRetryable() || len(stub.paths) != 0 {
		t.Fatalf("invalid: type=%s final=%v calls=%v", app.Type(), app.NonRetryable(), stub.paths)
	}
}

type registry struct{ names []string }

func (r *registry) RegisterActivityWithOptions(_ interface{}, options activity.RegisterOptions) {
	r.names = append(r.names, options.Name)
}

func TestRegisterActivitiesUsesTheWorkflowNames(t *testing.T) {
	r := &registry{}
	RegisterActivities(r, nil)
	if strings.Join(r.names, ",") != ExecuteActivity+","+RemindActivity {
		t.Fatalf("registered %v", r.names)
	}
}

// The whole run with the real Activities over HTTP: two reminders, a refused approval that waits again, then an
// approval that lands. Time skips in the test environment; the Activities' HTTP calls are real.
func TestWorkflowWithRealActivitiesOverHTTP(t *testing.T) {
	stub := &platformStub{waiting: true, executes: []int{409, 200}}
	server := httptest.NewServer(stub)
	defer server.Close()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	RegisterActivities(env, &Activities{PlatformURL: server.URL})
	var first, second updateResult
	send(env, 49*time.Hour, Decision{DecisionID: decisionID("e"), Action: "approve"}, &first)
	send(env, 50*time.Hour, Decision{DecisionID: decisionID("f"), Action: "approve"}, &second)
	env.ExecuteWorkflow(Workflow, Request{ProposalID: testProposal})
	progress := progressOf(t, env)
	if stub.reminders != 2 || progress.Reminders != 2 {
		t.Fatalf("reminders: platform=%d progress=%d", stub.reminders, progress.Reminders)
	}
	if first.outcome == nil || first.outcome.Status != 409 || second.outcome == nil || second.outcome.Status != 200 ||
		second.outcome.Body["container_id"] != "ctr_stub" {
		t.Fatalf("first=%+v second=%+v", first.outcome, second.outcome)
	}
	if progress.State != "approved" || progress.Runs != 2 {
		t.Fatalf("progress %+v", progress)
	}
}
