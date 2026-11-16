package profferworker

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). Matt, 09:32-09:36: "I WANT ONE ENGINE"; Go wraps the
// Python processes to keep them memory safe and launches them in parallel.

import (
	"log/slog"
	"os"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/pystep"
	"github.com/Cursedpotential/probata/engine/superindex"
)

// allPythonSteps is every Python step this worker serves: the package processing steps (eight Intake steps and the
// chunk plan) and the four container placement steps. They share one runner, so one memory budget covers them all.
func allPythonSteps() []pystep.Step {
	return append(append([]pystep.Step{}, packageprocess.PythonSteps...), superindex.ContainerPlacementPythonSteps...)
}

// buildPythonStepRunner builds the one Python step runner from the worker's environment.
// Inputs: an environment getter (PYTHON_STEPS_* and PYTHON_STEP_<NAME>_* settings, see pystep.ConfigFromEnv).
// Outputs: the runner, or nil and the reason it could not be built. Effects: stats the interpreter, prlimit and project
// root and creates the scratch root. A failure is logged loudly and never stops the worker: every step then fails
// with a non-retryable error that carries the reason.
func buildPythonStepRunner(getenv func(string) string) (*pystep.Runner, string) {
	cfg, err := pystep.ConfigFromEnv(getenv)
	if err == nil {
		var runner *pystep.Runner
		if runner, err = pystep.New(cfg, getenv, allPythonSteps()); err == nil {
			slog.Info("python step runner ready", "budget_mb", cfg.BudgetMB, "limit", cfg.Limit, "steps", len(allPythonSteps()))
			return runner, ""
		}
	}
	slog.Error("python step runner not configured; every Python step will fail until it is fixed", "error", err)
	return nil, err.Error()
}

// registerPythonSteps registers every Python step on the worker, each run as a capped child process of this worker.
// Inputs: the registrar. Outputs: none. Effects: builds the runner from the process environment and registers one
// Activity per step name (fail-closed handlers when the runner could not be built).
func registerPythonSteps(registrar pystep.Registrar) {
	runner, reason := buildPythonStepRunner(os.Getenv)
	names := []string{}
	for _, s := range allPythonSteps() {
		names = append(names, s.Name)
	}
	pystep.Register(registrar, runner, names, reason)
}
