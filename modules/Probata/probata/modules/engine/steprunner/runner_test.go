package steprunner

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). These tests run real Python, Node and shell children
// under the real prlimit; they skip where python3, node or prlimit is absent (the devbox has all three).

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"testing"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// fixture is a stand-in step entrypoint with the same protocol as server/pystep.py.
const fixture = `
import json, os, sys, time
name = sys.argv[1]
req = json.load(sys.stdin)
out = os.environ["STEP_RESULT_FILE"]
def answer(a):
    with open(out, "w") as f:
        json.dump(a, f)
if name == "echo":
    answer({"ok": True, "result": {"got": req, "secret": os.environ.get("WORKER_SECRET"), "store": os.environ.get("STORE_URL"), "tmp": os.environ.get("TMPDIR")}})
elif name == "refuse":
    answer({"ok": False, "error": {"message": "bad selection", "type": "Selection", "non_retryable": True}})
elif name == "hog":
    try:
        block = bytearray(int(req["mb"]) * 1024 * 1024)
        answer({"ok": True, "result": len(block)})
    except MemoryError:
        answer({"ok": False, "error": {"message": "out of memory", "type": "StepOutOfMemory", "non_retryable": True}})
        sys.exit(3)
elif name == "sleep":
    start = time.time()
    time.sleep(float(req["s"]))
    answer({"ok": True, "result": {"start": start, "end": time.time()}})
elif name == "crash":
    os._exit(9)
`

// newTestRunner writes the fixture and builds a runner with the given budget over the given steps.
func newTestRunner(t *testing.T, budgetMB int, steps []Step, env map[string]string) *Runner {
	t.Helper()
	python, err := exec.LookPath("python3")
	if err != nil {
		t.Skip("python3 not installed")
	}
	prlimit, err := exec.LookPath("prlimit")
	if err != nil {
		t.Skip("prlimit not installed")
	}
	root := t.TempDir()
	if err := os.WriteFile(filepath.Join(root, "fixture_step.py"), []byte(fixture), 0o600); err != nil {
		t.Fatal(err)
	}
	getenv := func(k string) string { return env[k] }
	cfg := Config{Python: python, PythonRoot: root, PythonModule: "fixture_step", Prlimit: prlimit, Limit: "data",
		ScratchRoot: filepath.Join(t.TempDir(), "scratch"), BudgetMB: budgetMB, Heartbeat: 50 * time.Millisecond}
	r, err := New(cfg, getenv, steps)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

// TestRunPassesOnlyBoundEnvironment proves a child sees its bindings (renamed from the worker's name) and nothing else.
func TestRunPassesOnlyBoundEnvironment(t *testing.T) {
	r := newTestRunner(t, 1024, []Step{{Name: "echo", MemoryMB: 512, Env: []EnvBinding{{Child: "STORE_URL", Parent: "WORKER_STORE"}}}},
		map[string]string{"WORKER_STORE": "ws://store", "WORKER_SECRET": "never", "PATH": os.Getenv("PATH")})
	beats := 0
	out, usage, err := r.Run(context.Background(), "echo", []byte(`{"package_id":"pkg_1"}`), func(any) { beats++ })
	if err != nil {
		t.Fatal(err)
	}
	var got struct {
		Got    map[string]string `json:"got"`
		Secret *string           `json:"secret"`
		Store  string            `json:"store"`
		Tmp    string            `json:"tmp"`
	}
	if err := json.Unmarshal(out, &got); err != nil {
		t.Fatal(err)
	}
	if got.Got["package_id"] != "pkg_1" || got.Secret != nil || got.Store != "ws://store" || !strings.HasPrefix(got.Tmp, r.cfg.ScratchRoot) {
		t.Fatalf("child saw %+v", got)
	}
	if _, err := os.Stat(got.Tmp); !os.IsNotExist(err) {
		t.Fatalf("per-call scratch directory was not removed: %v", err)
	}
	if beats == 0 || usage.PeakRSSKB <= 0 {
		t.Fatalf("no heartbeat (%d) or no peak RSS (%d)", beats, usage.PeakRSSKB)
	}
	t.Logf("echo peak RSS %d KiB, ran %s", usage.PeakRSSKB, usage.Ran)
}

// TestRunKeepsPythonErrorClassification proves a Python-side refusal keeps its type and retry flag.
func TestRunKeepsPythonErrorClassification(t *testing.T) {
	r := newTestRunner(t, 1024, []Step{{Name: "refuse", MemoryMB: 512}, {Name: "crash", MemoryMB: 512}}, map[string]string{})
	_, _, err := r.Run(context.Background(), "refuse", []byte(`{}`), nil)
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != "Selection" || !app.NonRetryable() || app.Message() != "bad selection" {
		t.Fatalf("refusal = %v", err)
	}
	_, _, err = r.Run(context.Background(), "crash", []byte(`{}`), nil)
	if !errors.As(err, &app) || app.Type() != ErrTypeFailed || app.NonRetryable() {
		t.Fatalf("crash must be a retryable StepFailed, got %v", err)
	}
	if _, _, err = r.Run(context.Background(), "refuse", []byte(`[1]`), nil); !errors.As(err, &app) || app.Type() != ErrTypeInvalid {
		t.Fatalf("non-object input = %v", err)
	}
}

// TestRunEnforcesMemoryCap proves the kernel cap stops a child that allocates past it, as a non-retryable OOM.
func TestRunEnforcesMemoryCap(t *testing.T) {
	r := newTestRunner(t, 2048, []Step{{Name: "hog", MemoryMB: 256}}, map[string]string{})
	for _, limit := range []string{"data", "as"} {
		r.cfg.Limit = limit
		if _, _, err := r.Run(context.Background(), "hog", []byte(`{"mb": 32}`), nil); err != nil {
			t.Fatalf("%s: a 32 MiB allocation under a 256 MiB cap failed: %v", limit, err)
		}
		_, usage, err := r.Run(context.Background(), "hog", []byte(`{"mb": 600}`), nil)
		var app *temporal.ApplicationError
		if !errors.As(err, &app) || app.Type() != ErrTypeOutOfMemory || !app.NonRetryable() {
			t.Fatalf("%s: 600 MiB under a 256 MiB cap = %v", limit, err)
		}
		if usage.PeakRSSKB > 256*1024 {
			t.Fatalf("%s: child exceeded its cap: %d KiB", limit, usage.PeakRSSKB)
		}
	}
}

// TestRunStepTimeout proves a step's own timeout ends the child as a retryable timeout.
func TestRunStepTimeout(t *testing.T) {
	r := newTestRunner(t, 1024, []Step{{Name: "sleep", MemoryMB: 256, Timeout: time.Second}}, map[string]string{})
	_, _, err := r.Run(context.Background(), "sleep", []byte(`{"s": 30}`), nil)
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != ErrTypeTimeout || app.NonRetryable() {
		t.Fatalf("timeout = %v", err)
	}
}

type span struct{ start, end float64 }

// runSleepers starts n sleep calls at once and returns each child's own start/end times, sorted by start.
func runSleepers(t *testing.T, r *Runner, n int, seconds string) []span {
	t.Helper()
	var mu sync.Mutex
	var spans []span
	var wg sync.WaitGroup
	for range n {
		wg.Add(1)
		go func() {
			defer wg.Done()
			out, _, err := r.Run(context.Background(), "sleep", []byte(`{"s": `+seconds+`}`), nil)
			if err != nil {
				t.Error(err)
				return
			}
			var s struct{ Start, End float64 }
			if err := json.Unmarshal(out, &s); err != nil {
				t.Error(err)
				return
			}
			mu.Lock()
			spans = append(spans, span{s.Start, s.End})
			mu.Unlock()
		}()
	}
	wg.Wait()
	sort.Slice(spans, func(i, j int) bool { return spans[i].start < spans[j].start })
	return spans
}

// TestRunParallelWithinBudget proves children run at the same time when the budget holds them all, and that the
// (N+1)th waits, without failing, until a running child returns its share of the budget.
func TestRunParallelWithinBudget(t *testing.T) {
	// Budget for three 256 MiB children; per-step limit higher, so the budget is what binds.
	r := newTestRunner(t, 768, []Step{{Name: "sleep", MemoryMB: 256, MaxParallel: 8}}, map[string]string{})
	spans := runSleepers(t, r, 3, "2")
	if len(spans) != 3 || spans[2].start >= spans[0].end {
		t.Fatalf("three children within budget did not overlap: %+v", spans)
	}
	t.Logf("3 within budget: %+v", spans)
	spans = runSleepers(t, r, 4, "2")
	if len(spans) != 4 || spans[2].start >= spans[0].end || spans[3].start < spans[0].end-0.05 {
		t.Fatalf("fourth child must wait for a running child to finish: %+v", spans)
	}
	t.Logf("4 against a 3-child budget: %+v", spans)
}

// TestRunPerStepParallelLimit proves a step's own limit binds below the budget.
func TestRunPerStepParallelLimit(t *testing.T) {
	r := newTestRunner(t, 4096, []Step{{Name: "sleep", MemoryMB: 256, MaxParallel: 1}}, map[string]string{})
	spans := runSleepers(t, r, 2, "1")
	if len(spans) != 2 || spans[1].start < spans[0].end-0.05 {
		t.Fatalf("MaxParallel 1 ran two children at once: %+v", spans)
	}
}

// TestNewRefusesCapAboveBudget proves a step that can never fit is refused at start, with its override name.
func TestNewRefusesCapAboveBudget(t *testing.T) {
	python, _ := exec.LookPath("python3")
	prlimit, _ := exec.LookPath("prlimit")
	if python == "" || prlimit == "" {
		t.Skip("python3 or prlimit not installed")
	}
	cfg := Config{Python: python, PythonRoot: t.TempDir(), PythonModule: "x", Prlimit: prlimit, Limit: "as", ScratchRoot: t.TempDir(), BudgetMB: 512, Heartbeat: time.Second}
	env := map[string]string{"STEP_BIG_STEP_MEMORY_MB": "1024"}
	if _, err := New(cfg, func(k string) string { return env[k] }, []Step{{Name: "big_step", MemoryMB: 256}}); err == nil || !strings.Contains(err.Error(), "exceeds") {
		t.Fatalf("cap above budget accepted: %v", err)
	}
}

// TestRunNodeAndBinarySteps proves a JavaScript tool and a plain command-line program plug in as steps: same
// protocol (JSON on stdin, answer at STEP_RESULT_FILE), same cap, only their Command differs.
func TestRunNodeAndBinarySteps(t *testing.T) {
	node, err := exec.LookPath("node")
	if err != nil {
		t.Skip("node not installed")
	}
	tools := t.TempDir()
	script := `const fs = require("fs");
const req = JSON.parse(fs.readFileSync(0, "utf8"));
fs.writeFileSync(process.env.STEP_RESULT_FILE, JSON.stringify({ok: true, result: {tool: "node", got: req.n * 2, cap: process.env.STEP_MEMORY_MB}}));`
	if err := os.WriteFile(filepath.Join(tools, "double.js"), []byte(script), 0o600); err != nil {
		t.Fatal(err)
	}
	// A binary: /bin/sh here stands for any program that reads stdin and writes the answer file.
	shell := `read -r line; printf '{"ok":true,"result":{"tool":"sh","bytes":%d}}' "${#line}" > "$STEP_RESULT_FILE"`
	// Node needs a data cap of about 1 GiB even for a tiny script: V8 maps ~570 MiB of writable memory at start (RSS
	// ~43 MiB); under 512 MiB it dies with SIGTRAP (devbox, node 24.22.3, 2026-11-16).
	r := newTestRunner(t, 2048, []Step{
		{Name: "node_double", MemoryMB: 1024, Command: []string{node, "double.js"}, Dir: tools},
		{Name: "sh_count", MemoryMB: 64, Command: []string{"sh", "-c", shell}},
	}, map[string]string{"PATH": os.Getenv("PATH")})
	out, usage, err := r.Run(context.Background(), "node_double", []byte(`{"n": 21}`), nil)
	if err != nil || !strings.Contains(string(out), `"got":42`) || !strings.Contains(string(out), `"cap":"1024"`) {
		t.Fatalf("node step: %s %v", out, err)
	}
	t.Logf("node step: %s, peak RSS %d KiB", out, usage.PeakRSSKB)
	out, _, err = r.Run(context.Background(), "sh_count", []byte(`{"n": 1}`), nil)
	if err != nil || !strings.Contains(string(out), `"tool":"sh"`) {
		t.Fatalf("binary step: %s %v", out, err)
	}
	t.Logf("binary step: %s", out)
}

// recordingRegistrar keeps registered functions by name.
type recordingRegistrar struct{ fns map[string]any }

// RegisterActivityWithOptions records fn under its name.
func (r *recordingRegistrar) RegisterActivityWithOptions(fn interface{}, options activity.RegisterOptions) {
	if r.fns == nil {
		r.fns = map[string]any{}
	}
	r.fns[options.Name] = fn
}

// TestRegisterFailsClosedWithoutRunner proves every name is still served, with the reason, when the runner is absent.
func TestRegisterFailsClosedWithoutRunner(t *testing.T) {
	reg := &recordingRegistrar{}
	Register(reg, nil, []string{"a_step", "b_step"}, "STEP_RUNNER_PRLIMIT is unavailable")
	if len(reg.fns) != 2 {
		t.Fatalf("registered %d", len(reg.fns))
	}
	fn := reg.fns["a_step"].(func(context.Context, json.RawMessage) (json.RawMessage, error))
	_, err := fn(context.Background(), json.RawMessage(`{}`))
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || !app.NonRetryable() || !strings.Contains(app.Message(), "STEP_RUNNER_PRLIMIT") {
		t.Fatalf("fail-closed handler = %v", err)
	}
}
