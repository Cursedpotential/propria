package profferworker

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove).

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// TestPythonStepTablesMatch proves every Go Python step has an entry in the Python step table (server/pystep.py),
// and that no name is defined twice on the Go side.
func TestPythonStepTablesMatch(t *testing.T) {
	source, err := os.ReadFile(filepath.Join("..", "..", "..", "server", "pystep.py"))
	if err != nil {
		t.Fatal(err)
	}
	seen := map[string]bool{}
	for _, step := range allPythonSteps() {
		if seen[step.Name] {
			t.Errorf("python step %s is defined twice", step.Name)
		}
		seen[step.Name] = true
		if !strings.Contains(string(source), `"`+step.Name+`"`) {
			t.Errorf("python step %s has no entry in server/pystep.py", step.Name)
		}
	}
	if len(seen) != 13 {
		t.Errorf("expected 13 python steps (8 Intake, chunk plan, 4 placement), got %d", len(seen))
	}
}

// TestPythonStepRunnerFailsClosedWhenUnconfigured proves a worker without the interpreter still starts, with a reason.
func TestPythonStepRunnerFailsClosedWhenUnconfigured(t *testing.T) {
	runner, reason := buildPythonStepRunner(func(k string) string {
		return map[string]string{"PYTHON_STEPS_PYTHON": "/nonexistent/python", "DERIVE_SCRATCH_DIR": t.TempDir()}[k]
	})
	if runner != nil || !strings.Contains(reason, "PYTHON_STEPS_PYTHON") {
		t.Fatalf("runner=%v reason=%q", runner, reason)
	}
}
