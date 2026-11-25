package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task runclear). The clear workflow's gates and order in the Temporal test
// suite, with the Activities as stand-ins (no live Temporal, no store); the live proof is the clear of a real run on
// the VPS after deploy.

import (
	"context"
	"strings"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

const clearRun = "package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421"

func TestClearFailedRunsOn(t *testing.T) {
	for value, want := range map[string]bool{"": true, "on": true, "1": true, "off": false, "OFF": false, "false": false, "0": false, "no": false} {
		if got := ClearFailedRunsOn(value); got != want {
			t.Errorf("ClearFailedRunsOn(%q) = %v, want %v", value, got, want)
		}
	}
}

func TestRunClearWorkflowID(t *testing.T) {
	if got := RunClearWorkflowID(clearRun, false); got != "package-run-clear-"+clearRun {
		t.Fatal(got)
	}
	if got := RunClearWorkflowID(clearRun, true); got != "package-run-clear-dry-"+clearRun {
		t.Fatal(got)
	}
}

func TestClearGate(t *testing.T) {
	cases := []struct {
		name    string
		in      ClearRequest
		found   ClearInspection
		outcome string
	}{
		{"tool clears a failed run", ClearRequest{}, ClearInspection{Status: StateFailed}, ""},
		{"tool clears a cancelled run", ClearRequest{}, ClearInspection{Status: StateCancelled}, ""},
		{"tool clears a terminated run", ClearRequest{}, ClearInspection{Status: "terminated"}, ""},
		{"tool refuses an open run", ClearRequest{}, ClearInspection{Status: StateRunning, Open: true}, "refused"},
		{"tool refuses completed_with_issues", ClearRequest{}, ClearInspection{Status: StateCompletedWithIssues}, "refused"},
		{"nobody clears a completed run", ClearRequest{AllowOpen: true}, ClearInspection{Status: StateCompleted}, "refused"},
		{"owner route stops an open run", ClearRequest{AllowOpen: true}, ClearInspection{Status: StateRunning, Open: true}, ""},
		{"auto with the flag off does nothing", ClearRequest{Auto: true}, ClearInspection{Status: StateFailed}, "skipped"},
		{"auto with the flag on clears completed_with_issues", ClearRequest{Auto: true}, ClearInspection{Status: StateCompletedWithIssues, FlagOn: true}, ""},
	}
	for _, c := range cases {
		if got, _ := clearGate(c.in, c.found); got != c.outcome {
			t.Errorf("%s: outcome %q, want %q", c.name, got, c.outcome)
		}
	}
}

// clearHarness registers the clear workflow with stand-in Activities and records what ran.
type clearHarness struct {
	inspections []ClearInspection
	stops       []StopRequest
	steps       []ClearStepRequest
	audits      []map[string]any
}

func (h *clearHarness) env(t *testing.T) *testsuite.TestWorkflowEnvironment {
	t.Helper()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterWorkflowWithOptions(PackageRunClearWorkflow, workflow.RegisterOptions{Name: PackageRunClearWorkflowName})
	calls := 0
	env.RegisterActivityWithOptions(func(_ context.Context, id string) (ClearInspection, error) {
		found := h.inspections[min(calls, len(h.inspections)-1)]
		calls++
		found.WorkflowID = id
		return found, nil
	}, activity.RegisterOptions{Name: RunClearInspectActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in StopRequest) (StopResult, error) {
		h.stops = append(h.stops, in)
		if in.WaitOnly {
			return StopResult{Outcome: "closed_by_itself"}, nil
		}
		return StopResult{Outcome: "cancelled"}, nil
	}, activity.RegisterOptions{Name: RunClearStopActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in ClearStepRequest) (map[string]any, error) {
		h.steps = append(h.steps, in)
		return map[string]any{"tables": map[string]any{"context_record": 225, "context_generation": 1}, "kept": map[string]any{}}, nil
	}, activity.RegisterOptions{Name: RunClearStepName})
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]any) (map[string]any, error) {
		h.audits = append(h.audits, in)
		return map[string]any{"recorded": true}, nil
	}, activity.RegisterOptions{Name: RunClearedAuditActivityName})
	return env
}

func runClear(t *testing.T, h *clearHarness, in ClearRequest) ClearResult {
	t.Helper()
	env := h.env(t)
	env.ExecuteWorkflow(PackageRunClearWorkflowName, in)
	if !env.IsWorkflowCompleted() || env.GetWorkflowError() != nil {
		t.Fatalf("clear workflow: %v", env.GetWorkflowError())
	}
	var out ClearResult
	if err := env.GetWorkflowResult(&out); err != nil {
		t.Fatal(err)
	}
	return out
}

var oneFile = []ClearFile{{FileKey: "fd4a30eb8d612a81ff6c74d1d", OccurrenceID: "occ", VersionID: "ver", GenerationID: strings.Repeat("8", 64)}}

func TestClearFailedRunDeletesAndAudits(t *testing.T) {
	h := &clearHarness{inspections: []ClearInspection{{Status: StateFailed, PackageID: "pkg_b0acbecdf0d6dcf6ec5f3edd", MatterID: "m",
		PlatformStore: "propria/platform", Files: oneFile, Protected: []string{strings.Repeat("9", 64)}}}}
	out := runClear(t, h, ClearRequest{WorkflowID: clearRun, Actor: "agent:test", Reason: "failed"})
	if out.Outcome != "cleared" || len(h.stops) != 1 || len(h.steps) != 1 || len(h.audits) != 1 {
		t.Fatalf("outcome %q stops %d steps %d audits %d", out.Outcome, len(h.stops), len(h.steps), len(h.audits))
	}
	step := h.steps[0]
	if step.Mode != "run" || step.DryRun || step.PackageID != "pkg_b0acbecdf0d6dcf6ec5f3edd" || len(step.Files) != 1 || len(step.Protected) != 1 {
		t.Fatalf("step request %+v", step)
	}
	if h.audits[0]["workflow_id"] != clearRun || h.audits[0]["actor"] != "agent:test" {
		t.Fatalf("audit %+v", h.audits[0])
	}
}

func TestClearDryRunCountsOnly(t *testing.T) {
	h := &clearHarness{inspections: []ClearInspection{{Status: StateRunning, Open: true, PackageID: "pkg_x", MatterID: "m", PlatformStore: "propria/platform", Files: oneFile}}}
	out := runClear(t, h, ClearRequest{WorkflowID: clearRun, DryRun: true, AllowOpen: true, Actor: "matt"})
	if out.Outcome != "dry_run" || len(h.stops) != 0 || len(h.audits) != 0 || len(h.steps) != 1 || !h.steps[0].DryRun {
		t.Fatalf("dry run: outcome %q stops %d audits %d steps %+v", out.Outcome, len(h.stops), len(h.audits), h.steps)
	}
}

func TestClearOwnerStopsAWaitingRunFirst(t *testing.T) {
	h := &clearHarness{inspections: []ClearInspection{
		{Status: StateRunning, Open: true, PackageID: "pkg_x", MatterID: "m", PlatformStore: "propria/platform", Files: oneFile},
		{Status: StateCancelled, PackageID: "pkg_x", MatterID: "m", PlatformStore: "propria/platform", Files: oneFile},
	}}
	out := runClear(t, h, ClearRequest{WorkflowID: clearRun, AllowOpen: true, Actor: "matt", Reason: "Brain stages pinned off"})
	if out.Outcome != "cleared" || out.Stopped != "cancelled" || out.RunStatus != StateCancelled || len(h.stops) != 1 || h.stops[0].WaitOnly {
		t.Fatalf("owner clear: %+v stops %+v", out, h.stops)
	}
}

func TestClearToolRefusesAnOpenRun(t *testing.T) {
	h := &clearHarness{inspections: []ClearInspection{{Status: StateRunning, Open: true, PackageID: "pkg_x"}}}
	out := runClear(t, h, ClearRequest{WorkflowID: clearRun, Actor: "agent:test", Reason: "x"})
	if out.Outcome != "refused" || len(h.stops) != 0 || len(h.steps) != 0 {
		t.Fatalf("tool on open run: %+v", out)
	}
}

func TestAutoClearWaitsAndHonoursTheFlag(t *testing.T) {
	off := &clearHarness{inspections: []ClearInspection{{Status: StateRunning, Open: true, PackageID: "pkg_x"}}}
	if out := runClear(t, off, ClearRequest{WorkflowID: clearRun, Auto: true, Actor: "system:" + clearRun}); out.Outcome != "skipped" || len(off.steps) != 0 {
		t.Fatalf("flag off: %+v", out)
	}
	on := &clearHarness{inspections: []ClearInspection{
		{Status: StateRunning, Open: true, PackageID: "pkg_x", MatterID: "m", PlatformStore: "propria/platform", FlagOn: true},
		{Status: StateCompletedWithIssues, PackageID: "pkg_x", MatterID: "m", PlatformStore: "propria/platform", FlagOn: true, Files: oneFile},
	}}
	out := runClear(t, on, ClearRequest{WorkflowID: clearRun, Auto: true, Actor: "system:" + clearRun})
	if out.Outcome != "cleared" || len(on.stops) != 1 || !on.stops[0].WaitOnly || len(on.steps[0].Files) != 1 {
		t.Fatalf("flag on: %+v stops %+v", out, on.stops)
	}
}

func TestCleanSlateIsADryRunByDefault(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterWorkflowWithOptions(PackageCleanSlateWorkflow, workflow.RegisterOptions{Name: PackageCleanSlateWorkflowName})
	stops, steps := 0, []ClearStepRequest{}
	env.RegisterActivityWithOptions(func(_ context.Context, _ struct{}) (CleanSlateList, error) {
		return CleanSlateList{OpenRuns: []string{clearRun}, PlatformStore: "propria/platform", MatterID: "m"}, nil
	}, activity.RegisterOptions{Name: CleanSlateListActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, _ StopRequest) (StopResult, error) {
		stops++
		return StopResult{Outcome: "terminated"}, nil
	}, activity.RegisterOptions{Name: RunClearStopActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in ClearStepRequest) (map[string]any, error) {
		steps = append(steps, in)
		return map[string]any{"tables": map[string]any{}}, nil
	}, activity.RegisterOptions{Name: RunClearStepName})
	env.ExecuteWorkflow(PackageCleanSlateWorkflowName, CleanSlateRequest{Actor: "matt"})
	var out CleanSlateResult
	if env.GetWorkflowError() != nil || env.GetWorkflowResult(&out) != nil {
		t.Fatal(env.GetWorkflowError())
	}
	if !out.DryRun || stops != 0 || len(steps) != 1 || steps[0].Mode != "clean_slate" || !steps[0].DryRun || len(out.OpenRuns) != 1 {
		t.Fatalf("clean slate default: %+v stops %d steps %+v", out, stops, steps)
	}
}

// registerClearStub stands in for the clear a non-completed reviews run starts on itself, so the package workflow
// tests run without it (the clear has its own tests above).
func registerClearStub(env *testsuite.TestWorkflowEnvironment) {
	env.RegisterWorkflowWithOptions(func(workflow.Context, ClearRequest) (ClearResult, error) {
		return ClearResult{Outcome: "skipped"}, nil
	}, workflow.RegisterOptions{Name: PackageRunClearWorkflowName})
	env.RegisterActivityWithOptions(func(context.Context, OlderRunsRequest) ([]string, error) {
		return []string{}, nil
	}, activity.RegisterOptions{Name: OlderRunsActivityName})
}
