package profferworker

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove).

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/repairsteps"
	"github.com/Cursedpotential/probata/engine/superindex"
)

// TestPythonStepTablesMatch proves every Go Python step has an entry in the Python step table (server/pystep.py),
// and that no name is defined twice on the Go side.
func TestPythonStepTablesMatch(t *testing.T) {
	source, err := os.ReadFile(filepath.Join("..", "..", "..", "server", "pystep.py"))
	if err != nil {
		t.Fatal(err)
	}
	seen := map[string]bool{}
	for _, step := range allSteps() {
		if seen[step.Name] {
			t.Errorf("python step %s is defined twice", step.Name)
		}
		seen[step.Name] = true
		if !strings.Contains(string(source), `"`+step.Name+`"`) {
			t.Errorf("python step %s has no entry in server/pystep.py", step.Name)
		}
	}
	if len(seen) != 22 {
		t.Errorf("expected 22 registered python steps (schema setup, 8 Intake, chunk plan, run clear, Brain documents and held batch, S5 commit, SBV selection store, selected messages, 6 placement), got %d", len(seen))
	}
	// The steps Go Activities call through the runner and the repair tools (task steps): in the Python table too,
	// never defined twice.
	for _, step := range append(internalSteps(), repairsteps.Steps()...) {
		if seen[step.Name] {
			t.Errorf("internal step %s is also a registered step", step.Name)
		}
		seen[step.Name] = true
		if !strings.Contains(string(source), `"`+step.Name+`"`) {
			t.Errorf("internal step %s has no entry in server/pystep.py", step.Name)
		}
	}
}

// TestStoreStepsNeedTheSchemaSetup proves every package step that opens the platform store names the schema setup
// step, and that the setup step is in the table with its ready variable (task steps, Claude Code · Opus 5.5 ·
// 2026-11-16; Matt 11:15 "Stop." to per-call schema DDL).
func TestStoreStepsNeedTheSchemaSetup(t *testing.T) {
	// The three Analysis publication steps write analysis/main through their own login (analysisPublishEnv), not the
	// platform store this setup prepares (S5, a675f306d; Claude Code · Opus 5.5 · 2026-11-23).
	storeless := map[string]bool{packageprocess.RecoverContextProductsActivityName: true, packageprocess.SchemaSetupStepName: true,
		packageprocess.CommitCandidatesActivityName: true, packageprocess.StoreMessageSelectionActivityName: true,
		packageprocess.SelectedMessagesActivityName: true}
	found := false
	for _, step := range packageprocess.PythonSteps {
		if step.Name == packageprocess.SchemaSetupStepName {
			found = step.ReadyEnv == packageprocess.SchemaReadyEnv && step.Setup == ""
			continue
		}
		if !storeless[step.Name] && step.Setup != packageprocess.SchemaSetupStepName {
			t.Errorf("store step %s does not name the schema setup", step.Name)
		}
	}
	if !found {
		t.Fatal("the schema setup step is missing or has no ready variable")
	}
	for _, step := range superindex.ContainerPlacementPythonSteps {
		if step.Setup != "" {
			t.Errorf("placement step %s only calls the Platform API and needs no schema setup", step.Name)
		}
	}
}

// TestPythonStepRunnerFailsClosedWhenUnconfigured proves a worker without the interpreter still starts, with a reason.
func TestPythonStepRunnerFailsClosedWhenUnconfigured(t *testing.T) {
	self, _ := os.Executable()
	scratch := t.TempDir()
	runner, reason := buildStepRunner(func(k string) string {
		// prlimit is pointed at this test binary so the check that fails is the interpreter, on any build image.
		return map[string]string{"STEP_RUNNER_PYTHON": "/nonexistent/python", "STEP_RUNNER_PRLIMIT": self, "DERIVE_SCRATCH_DIR": scratch}[k]
	})
	if runner != nil || !strings.Contains(reason, "STEP_RUNNER_PYTHON") {
		t.Fatalf("runner=%v reason=%q", runner, reason)
	}
}
