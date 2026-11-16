package repairsteps

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). The table, the fail-closed registration, and the real
// repair tools (server/tools/repair, run by the real server/pystep.py under the real step runner and prlimit) over a
// digest-verified scratch copy made by the real toolgateway.Gateway. The real-tools test needs REPAIR_STEPS_PYTHON
// (an interpreter with the worker image's repair libraries); it skips without it. No live store or bucket is touched:
// the source is resolved from bytes held in the test.

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/Cursedpotential/probata/engine/steprunner"
	"github.com/Cursedpotential/probata/engine/toolgateway"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

func TestToolsTableMatchesTheInventory(t *testing.T) {
	if len(Tools) != 11 || len(Steps()) != 11 {
		t.Fatalf("tools=%d steps=%d, want 11", len(Tools), len(Steps()))
	}
	writes := map[string]bool{}
	for _, s := range Steps() {
		for _, e := range s.Env {
			if e.Child == WritesEnabledEnv {
				writes[s.Name] = true
			}
		}
	}
	for _, name := range []string{"repair.write-derived", "repair.pdf-derived", "repair.flag-damaged", "repair.quarantine-copy"} {
		if !writes[name] {
			t.Errorf("%s writes but does not see %s", name, WritesEnabledEnv)
		}
	}
	if len(writes) != 4 {
		t.Errorf("only the four writing tools may see %s: %v", WritesEnabledEnv, writes)
	}
}

type registry struct{ fns map[string]any }

func (r *registry) RegisterActivityWithOptions(fn interface{}, o activity.RegisterOptions) {
	if r.fns == nil {
		r.fns = map[string]any{}
	}
	r.fns[o.Name] = fn
}

func TestRegisterFailsClosedWithTheReason(t *testing.T) {
	reg := &registry{}
	Register(reg, nil, nil, "STEP_RUNNER_PRLIMIT is unavailable")
	if len(reg.fns) != 11 {
		t.Fatalf("registered %d", len(reg.fns))
	}
	source := reg.fns["repair.detect"].(func(context.Context, SourceRequest) (json.RawMessage, error))
	_, err := source(context.Background(), SourceRequest{SourceRef: "b2://salem-data/x.xml"})
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != ErrUnconfigured || !app.NonRetryable() || !strings.Contains(app.Message(), "PRLIMIT") {
		t.Fatalf("source tool without a gateway = %v", err)
	}
	payload := reg.fns["repair.capabilities"].(func(context.Context, json.RawMessage) (json.RawMessage, error))
	if _, err := payload(context.Background(), json.RawMessage(`{}`)); !errors.As(err, &app) || !app.NonRetryable() {
		t.Fatalf("payload tool without a runner = %v", err)
	}
}

// inline resolves every locator to the bytes given, as an immutable acquisition with their digest.
func inline(data []byte) platformpostgres.ImmutableAcquisitionResolver {
	sum := sha256.Sum256(data)
	return func(context.Context, proffer.Ref) (platformpostgres.ImmutableAcquisition, error) {
		return platformpostgres.ImmutableAcquisition{ContentSHA256: sum[:], ByteLength: int64(len(data)), InlineBytes: data}, nil
	}
}

func TestRealRepairToolsThroughTheGatewayAndRunner(t *testing.T) {
	python := os.Getenv("REPAIR_STEPS_PYTHON")
	prlimit, err := exec.LookPath("prlimit")
	if python == "" || err != nil {
		t.Skip("set REPAIR_STEPS_PYTHON to an interpreter with the worker image's repair libraries (and install prlimit)")
	}
	root, _ := filepath.Abs(filepath.Join("..", "..", ".."))
	scratch := t.TempDir()
	cfg := steprunner.Config{Python: python, PythonRoot: root, PythonModule: "server.pystep", Prlimit: prlimit,
		Limit: "data", ScratchRoot: filepath.Join(scratch, "steps"), BudgetMB: 4096, Heartbeat: time.Second}
	env := map[string]string{"PATH": os.Getenv("PATH"), "HOME": os.Getenv("HOME")}
	runner, err := steprunner.New(cfg, func(k string) string { return env[k] }, Steps())
	if err != nil {
		t.Fatal(err)
	}
	materialize := filepath.Join(scratch, "materialize")
	ctx := context.Background()
	gw := func(data []byte) *toolgateway.Gateway {
		return &toolgateway.Gateway{Runner: ToolRunner{Runner: runner}, Resolve: inline(data), MaterializeDir: materialize}
	}

	// A cut-off SMS-like XML: detect names xml, preview reports it is not clean.
	xml := []byte(`<?xml version="1.0"?><smses count="3"><sms body="one"/><sms body="two"/><sms bo`)
	out, err := RunSource(ctx, gw(xml), "repair.detect", SourceRequest{SourceRef: "b2://salem-data/test.xml"}, "")
	if err != nil {
		t.Fatalf("detect: %v", err)
	}
	var detected struct {
		Detection struct{ Fmt string } `json:"detection"`
	}
	if json.Unmarshal(out, &detected) != nil || detected.Detection.Fmt != "xml" {
		t.Fatalf("detect answered %s", out)
	}
	out, err = RunSource(ctx, gw(xml), "repair.preview", SourceRequest{SourceRef: "b2://salem-data/test.xml", Args: map[string]any{"format": "xml"}}, "")
	if err != nil {
		t.Fatalf("preview: %v", err)
	}
	var previewed struct {
		Report struct{ Clean bool } `json:"report"`
	}
	if json.Unmarshal(out, &previewed) != nil || previewed.Report.Clean {
		t.Fatalf("preview of a cut-off XML answered %s", out)
	}

	// Broken JSON through the one JSON repair.
	out, err = RunSource(ctx, gw([]byte(`{"a": 1, "b": [1, 2`)), "repair.json-repair", SourceRequest{SourceRef: "b2://salem-data/t.json"}, "")
	if err != nil || !strings.Contains(string(out), `"was_valid": false`) {
		t.Fatalf("json-repair: %s %v", out, err)
	}

	// A writing tool is refused (final) while REPAIR_STEP_WRITES_ENABLED is unset, even with its approvals given.
	_, err = RunSource(ctx, gw(xml), "repair.write-derived", SourceRequest{SourceRef: "b2://salem-data/test.xml",
		Args: map[string]any{"_execution_mode": "manual", "approved": true, "artifact_root": scratch, "dest": filepath.Join(scratch, "out.xml")}}, "")
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != "RepairWriteDisabled" || !app.NonRetryable() {
		t.Fatalf("write-derived with writes off = %v", err)
	}
	if _, statErr := os.Stat(filepath.Join(scratch, "out.xml")); !os.IsNotExist(statErr) {
		t.Fatal("write-derived wrote a file while writes are off")
	}

	// A payload tool straight through the runner.
	caps, _, err := runner.Run(ctx, "repair.capabilities", []byte(`{}`), nil)
	if err != nil || !strings.Contains(string(caps), "engines") {
		t.Fatalf("capabilities: %s %v", caps, err)
	}

	// Every scratch copy was removed after its call.
	left, _ := os.ReadDir(materialize)
	if len(left) != 0 {
		t.Fatalf("scratch copies left behind: %v", left)
	}
	t.Logf("detect, preview, json-repair, write refusal and capabilities ran as child steps; capabilities: %.200s", caps)
}
