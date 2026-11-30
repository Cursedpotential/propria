package profferworker

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). Matt, 09:32-10:35: "I WANT ONE ENGINE"; Go wraps the
// tool processes to keep them memory safe, launches them in parallel, and can call any tool (Python, JavaScript or
// TypeScript, or a command-line program) as an Activity.
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps): one shared runner per worker, the schema setup step run at
// worker start (Matt 11:15 "Stop." to per-call DDL), and the steps other Go Activities call through the runner
// without registering them as Activities of their own (Container Studio approvals, repair tools).

import (
	"context"
	"log/slog"
	"os"
	"sync"
	"time"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/repairsteps"
	"github.com/Cursedpotential/probata/engine/steprunner"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"github.com/Cursedpotential/probata/engine/superindex"
	"github.com/Cursedpotential/probata/engine/toolgateway"
)

// allSteps is the one table of child-process steps this worker registers as Activities of their own, looked up by
// name: package processing, container placement, workspace preparation and the former Python platform worker's
// Activities (platform_steps.go), all Python.
// A Node tool or a binary is one more entry with its Command
// (steprunner.Step). They share one runner, so one memory budget covers them all.
func allSteps() []steprunner.Step {
	steps := append(append([]steprunner.Step{}, packageprocess.PythonSteps...), superindex.ContainerPlacementPythonSteps...)
	steps = append(steps, platformSteps()...)
	return append(steps, steprunner.Step{
		Name: superindex.WorkspaceActivityName, MemoryMB: 512, MaxParallel: 2,
		Env: []steprunner.EnvBinding{
			{Child: "PROPRIA_WORKSPACE_ENDPOINT"},
			{Child: "PROPRIA_WORKSPACE_NAMESPACE"},
			{Child: "PROPRIA_WORKSPACE_DATABASE"},
			{Child: "PROPRIA_WORKSPACE_USERNAME"},
			{Child: "PROPRIA_WORKSPACE_PASSWORD_FILE"},
			{Child: "PROFFER_PLACEMENT_URL"},
			{Child: "INTAKE_CONTEXT_BACKEND_URL"},
		},
	})
}

// runnerSteps is every step the shared runner can start: allSteps plus the steps that a Go Activity calls through
// the runner itself (internalSteps), which are not registered as Activities under their own names.
func runnerSteps() []steprunner.Step {
	return append(append(allSteps(), internalSteps()...), repairsteps.Steps()...)
}

// buildRepairTools builds the in-process gateway over the repair steps from the worker's environment.
// Outputs: the gateway, or nil and the reason (no runner, or a source resolver or scratch setting is missing).
// Effects: reads credential files; logs a missing lane loudly without stopping the worker.
func buildRepairTools() (*toolgateway.Gateway, string) {
	runner, reason := stepRunner()
	if runner == nil {
		return nil, reason
	}
	gateway, err := repairsteps.NewGateway(runner, os.Getenv)
	if err != nil {
		skipLane("repair tool steps (REPAIR_MATERIALIZE_DIR, source resolvers)", err)
		return nil, err.Error()
	}
	return gateway, ""
}

// registerRepairTools registers every Python repair tool as an Activity under its tool id (engine/repairsteps).
func registerRepairTools(registrar steprunner.Registrar, gateway *toolgateway.Gateway, reason string) {
	runner, runnerReason := stepRunner()
	if reason == "" {
		reason = runnerReason
	}
	repairsteps.Register(registrar, gateway, runner, reason)
}

// internalSteps are the steps a Go Activity of this worker calls through the shared runner (Runner.Run); the Go
// Activity keeps its own name, validation and error classes, so these are never registered under their own names.
func internalSteps() []steprunner.Step {
	return append(append([]steprunner.Step{}, studioproposal.Steps...), platformInternalSteps()...)
}

// studioProposalActivities wires the Container Studio approval Activities to the shared runner (S4 option B: no
// HTTP hop). A runner that could not be built is passed as its reason, so both Activities fail closed naming it.
func studioProposalActivities() *studioproposal.Activities {
	// The upload workflow's hash Activity reads the b2 store directly (task upload, Claude Code · Opus 5.5 · 2026-11-23).
	hasher, hasherReason := studioproposal.UploadHasherFromEnv()
	runner, reason := stepRunner()
	if runner == nil {
		return &studioproposal.Activities{Reason: reason, Hasher: hasher, HasherReason: hasherReason}
	}
	return &studioproposal.Activities{Runner: runner, Hasher: hasher, HasherReason: hasherReason}
}

// buildStepRunner builds the one step runner from the worker's environment.
// Inputs: an environment getter (STEP_RUNNER_* and STEP_<NAME>_* settings, see steprunner.ConfigFromEnv).
// Outputs: the runner, or nil and the reason it could not be built. Effects: stats the interpreter, prlimit, the
// Python root and every step's program, and creates the scratch root. A failure is logged loudly and never stops the
// worker: every step then fails with a non-retryable error that carries the reason.
func buildStepRunner(getenv func(string) string) (*steprunner.Runner, string) {
	cfg, err := steprunner.ConfigFromEnv(getenv)
	if err == nil {
		var runner *steprunner.Runner
		if runner, err = steprunner.New(cfg, getenv, runnerSteps()); err == nil {
			slog.Info("step runner ready", "budget_mb", cfg.BudgetMB, "limit", cfg.Limit, "steps", len(runnerSteps()))
			return runner, ""
		}
	}
	slog.Error("step runner not configured; every child-process step will fail until it is fixed", "error", err)
	return nil, err.Error()
}

var (
	sharedRunnerOnce   sync.Once
	sharedRunner       *steprunner.Runner
	sharedRunnerReason string
)

// stepRunner returns this process's one step runner, built from the process environment on first use, so the
// registered steps and the Go Activities that call steps share one memory budget. Outputs: the runner (nil when it
// could not be built) and the reason.
func stepRunner() (*steprunner.Runner, string) {
	sharedRunnerOnce.Do(func() { sharedRunner, sharedRunnerReason = buildStepRunner(os.Getenv) })
	return sharedRunner, sharedRunnerReason
}

// registerSteps registers every step of allSteps on the worker, each run as a capped child process of this worker.
// Inputs: the registrar. Outputs: none. Effects: builds the shared runner from the process environment (once) and
// registers one Activity per step name (fail-closed handlers when the runner could not be built).
func registerSteps(registrar steprunner.Registrar) {
	runner, reason := stepRunner()
	names := []string{}
	for _, s := range allSteps() {
		names = append(names, s.Name)
	}
	steprunner.Register(registrar, runner, names, reason)
	registerIdentitySteps(registrar)
}

// setupRetryDelays is how long prepareStepSetups waits between failed attempts (the last one repeats).
var setupRetryDelays = []time.Duration{5 * time.Second, 15 * time.Second, 30 * time.Second, time.Minute, 5 * time.Minute}

// prepareStepSetups runs every setup step once at worker start, in the background, retrying until it succeeds or the
// worker stops, so the first package run does not pay for it. Inputs: the worker's context and the runner (nil is a
// no-op). Effects: the setup steps' children (for the schema setup: DDL only for a schema version not yet recorded
// in the store). A step that needs a setup before this finishes runs it itself (steprunner.Runner.Prepare).
func prepareStepSetups(ctx context.Context, runner *steprunner.Runner) {
	if runner == nil {
		return
	}
	for _, name := range []string{packageprocess.SchemaSetupStepName} {
		go func(name string) {
			for attempt := 0; ; attempt++ {
				ready, err := runner.Prepare(ctx, name)
				if err == nil {
					slog.Info("step setup done at worker start", "step", name, "ready", ready)
					return
				}
				delay := setupRetryDelays[min(attempt, len(setupRetryDelays)-1)]
				slog.Warn("step setup failed at worker start; retrying", "step", name, "error", err, "retry_in", delay)
				select {
				case <-ctx.Done():
					return
				case <-time.After(delay):
				}
			}
		}(name)
	}
}
