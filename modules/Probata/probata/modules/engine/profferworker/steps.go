package profferworker

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). Matt, 09:32-10:35: "I WANT ONE ENGINE"; Go wraps the
// tool processes to keep them memory safe, launches them in parallel, and can call any tool (Python, JavaScript or
// TypeScript, or a command-line program) as an Activity.

import (
	"log/slog"
	"os"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/steprunner"
	"github.com/Cursedpotential/probata/engine/superindex"
)

// allSteps is the one table of child-process steps this worker serves, looked up by name: today the package
// processing steps (eight Intake steps and the chunk plan) and the four container placement steps, all Python. A Node
// tool or a binary is one more entry with its Command (steprunner.Step). They share one runner, so one memory budget
// covers them all.
func allSteps() []steprunner.Step {
	return append(append([]steprunner.Step{}, packageprocess.PythonSteps...), superindex.ContainerPlacementPythonSteps...)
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
		if runner, err = steprunner.New(cfg, getenv, allSteps()); err == nil {
			slog.Info("step runner ready", "budget_mb", cfg.BudgetMB, "limit", cfg.Limit, "steps", len(allSteps()))
			return runner, ""
		}
	}
	slog.Error("step runner not configured; every child-process step will fail until it is fixed", "error", err)
	return nil, err.Error()
}

// registerSteps registers every step of allSteps on the worker, each run as a capped child process of this worker.
// Inputs: the registrar. Outputs: none. Effects: builds the runner from the process environment and registers one
// Activity per step name (fail-closed handlers when the runner could not be built).
func registerSteps(registrar steprunner.Registrar) {
	runner, reason := buildStepRunner(os.Getenv)
	names := []string{}
	for _, s := range allSteps() {
		names = append(names, s.Name)
	}
	steprunner.Register(registrar, runner, names, reason)
}
