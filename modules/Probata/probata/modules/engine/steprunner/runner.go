// Package steprunner runs one tool step of a Go workflow as a short-lived child process of the Go worker.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove; Matt 09:32-10:35: "I WANT ONE ENGINE", "Go is supposed to
// work in concert and wrap the Python processes to keep it memory safe", "Go would be able to launch parallel Python
// processes rather than it being one process at a time", and any tool, Python, JavaScript/TypeScript or command line,
// callable as an Activity).
//
// The Go Proffer worker is the one engine. A step is a Go Activity registered under its name; each call starts the
// step's program under `prlimit`, so the kernel enforces a hard memory cap from the first instruction, passes a small
// JSON object of references on stdin, reads the answer from the file named by STEP_RESULT_FILE, and the process exits
// after the call, so its memory always returns. A Python step (no Command) runs `python -m <PythonModule> <name>`;
// a Node tool is Command ["node", "/app/tools/x.mjs"] (give it at least a 1 GiB data cap: V8 maps ~570 MiB of
// writable memory at start); a binary is Command ["/usr/local/bin/tool", "--flag"]. Every kind
// speaks the same protocol (see answer). Many children run at once: a worker-wide weighted semaphore
// keeps the SUM of the running children's caps under a memory budget, and each step has its own parallel limit. A call
// that does not fit waits, heartbeating, instead of failing.
//
// Sibling: nativeextraction.PythonProducer (the same exec-with-stdin-JSON pattern, for the native Semantica producer);
// this package is the reusable form of that pattern with caps, budget, heartbeats and error classification.
package steprunner

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"golang.org/x/sync/semaphore"
)

// Error types a step can surface besides the ones the tool reports itself. server/pystep.py uses the same
// out-of-memory type for a MemoryError it catches, so both paths read the same on a file card.
const (
	// ErrTypeOutOfMemory is a child that hit its memory cap (MemoryError, ENOMEM, or killed at the cap). Not retried:
	// the same input needs the same memory, so the cap must be raised (STEP_<NAME>_MEMORY_MB) instead.
	ErrTypeOutOfMemory = "StepOutOfMemory"
	// ErrTypeTimeout is a child that ran past its own step timeout. Retried.
	ErrTypeTimeout = "StepTimeout"
	// ErrTypeFailed is a child that exited without a readable answer (a crash, a bad program path). Retried.
	ErrTypeFailed = "StepFailed"
	// ErrTypeUnconfigured is a worker without a runner or a step without a definition. Not retried.
	ErrTypeUnconfigured = "StepUnconfigured"
	// ErrTypeInvalid is a request that is not a JSON object or exceeds the input limit. Not retried.
	ErrTypeInvalid = "StepInvalidInput"
	// ErrTypeSetup is a setup step (Step.ReadyEnv) that finished without a ready value. Retried.
	ErrTypeSetup = "StepSetupNotReady"
)

// EnvBinding passes one environment value from the Go worker to a child. Child is the name the tool reads;
// Parent is the Go worker's variable that holds it (empty means the same name). A child sees nothing else from the
// worker's environment except the fixed base list (PATH, HOME, locale, certificates, HF cache settings).
type EnvBinding struct {
	Child  string
	Parent string
}

// Step is one entry of the step table: its Activity name, the program to run, its default memory cap and parallel
// limit, an optional own timeout, and exactly the environment it may see.
type Step struct {
	Name string
	// Command is the program and its arguments, run as given (a bare program name is looked up on PATH at New).
	// Empty means a Python step: `<Python> -m <PythonModule> <Name>` in PythonRoot, the Name being a key of
	// server/pystep.py's STEPS table.
	Command []string
	// Dir is the working directory for a Command step (default: Config.PythonRoot).
	Dir         string
	MemoryMB    int
	MaxParallel int
	// Timeout ends the child after this long (0: only the Activity's StartToClose bounds it).
	Timeout time.Duration
	Env     []EnvBinding
	// Fixed values set for the child regardless of the worker's environment (thread counts, for example).
	Fixed map[string]string
	// Setup names a setup step that must have succeeded once on this worker before this step's child starts (the
	// platform store's schema setup, for example). The runner runs it at most once at a time, keeps its answer for the
	// life of the worker, and passes its "ready" value to this step's child as the setup step's ReadyEnv. Until it
	// succeeds, each call tries it again and, if it still fails, runs the child without the ready value (logged).
	// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps; Matt 11:15 "Stop." to per-call schema DDL).
	Setup string
	// ReadyEnv, on a setup step, is the variable its dependents receive: the non-empty "ready" string of its answer.
	ReadyEnv string
}

// Config is the runner's deployment configuration (ConfigFromEnv reads it).
type Config struct {
	// Python is the interpreter for Python steps; PythonRoot is their working directory and PYTHONPATH; PythonModule
	// is their entrypoint (server.pystep).
	Python, PythonRoot, PythonModule string
	// Prlimit is the util-linux prlimit binary that sets the child's limit before it executes.
	Prlimit string
	// Limit is the resource capped: "data" (heap and private writable mappings, the default) or "as" (address space).
	Limit string
	// ScratchRoot holds one private directory per call (the child's TMPDIR and its result file), removed afterwards.
	ScratchRoot string
	// BudgetMB is the most memory, in caps summed over running children, the worker gives to steps at once.
	BudgetMB int
	// Heartbeat is how often a running or waiting call records a Temporal heartbeat.
	Heartbeat time.Duration
}

// Usage reports one call: how long it waited for room in the budget, how long the child ran, and its peak RSS.
type Usage struct {
	Waited    time.Duration
	Ran       time.Duration
	PeakRSSKB int64
	CapMB     int
}

// Runner starts step children within the memory budget and per-step limits.
type Runner struct {
	cfg    Config
	budget *semaphore.Weighted
	steps  map[string]*stepState
	getenv func(string) string
}

type stepState struct {
	step  Step
	slots *semaphore.Weighted
	// setup holds a setup step's once-per-worker answer (nil for an ordinary step).
	setup *setupState
}

// setupState is one setup step's outcome on this worker: run by one caller at a time, kept once it succeeds.
type setupState struct {
	turn  *semaphore.Weighted
	mu    sync.Mutex
	ready string
	runs  int
}

const (
	maxInputBytes  = 2 << 20 // the Temporal payload limit is 2 MiB; references only ever cross
	maxOutputBytes = 4 << 20
	tailBytes      = 8 << 10
)

// baseEnv is what every child inherits from the worker: process basics only, never credentials or store settings.
// COPY_QUALITY_REGISTRY_FILE: where the image keeps registry/copy_quality.yaml, the one copy-quality policy every
// Python step that imports propria_containerkit reads (Matt 2026-11-24 16:05); without it the placement move failed
// with "copy-quality registry ... cannot be read" (2026-11-25 00:18). Claude Code · Opus 5.5 · 2026-11-25.
var baseEnv = []string{"PATH", "HOME", "LANG", "LC_ALL", "TZ", "SSL_CERT_FILE", "SSL_CERT_DIR", "HF_HOME", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "COPY_QUALITY_REGISTRY_FILE"}

// ConfigFromEnv reads the runner settings.
// Inputs: an environment getter. Outputs: the Config with defaults filled in, or an error naming a bad value.
// Effects: none. Settings: STEP_RUNNER_PYTHON (default /usr/local/bin/python), STEP_RUNNER_PYTHON_ROOT (/app),
// STEP_RUNNER_PYTHON_MODULE (server.pystep), STEP_RUNNER_PRLIMIT (/usr/bin/prlimit), STEP_RUNNER_LIMIT (data: RLIMIT_DATA,
// the heap and private writable memory, which tracks what a child really holds; "as" caps the whole address space,
// which for the chunk plan was 1.9 GiB against 0.9 GiB of data and 0.84 GiB RSS, devbox 2026-11-16),
// STEP_RUNNER_SCRATCH_ROOT (DERIVE_SCRATCH_DIR/steps, else the system temp dir), STEP_RUNNER_BUDGET_MB
// (4096: the 6 GiB proffer-worker limit less 512 MiB for the Go worker and 1.5 GiB for the legacy platform-python
// program), STEP_RUNNER_HEARTBEAT_SECONDS (10).
func ConfigFromEnv(getenv func(string) string) (Config, error) {
	get := func(name, fallback string) string {
		if v := strings.TrimSpace(getenv(name)); v != "" {
			return v
		}
		return fallback
	}
	scratch := filepath.Join(os.TempDir(), "steps")
	if d := strings.TrimSpace(getenv("DERIVE_SCRATCH_DIR")); d != "" {
		scratch = filepath.Join(d, "steps")
	}
	cfg := Config{
		Python:       get("STEP_RUNNER_PYTHON", "/usr/local/bin/python"),
		PythonRoot:   get("STEP_RUNNER_PYTHON_ROOT", "/app"),
		PythonModule: get("STEP_RUNNER_PYTHON_MODULE", "server.pystep"),
		Prlimit:      get("STEP_RUNNER_PRLIMIT", "/usr/bin/prlimit"),
		Limit:        get("STEP_RUNNER_LIMIT", "data"),
		ScratchRoot:  get("STEP_RUNNER_SCRATCH_ROOT", scratch),
	}
	var err error
	if cfg.BudgetMB, err = positive(getenv, "STEP_RUNNER_BUDGET_MB", 4096); err != nil {
		return Config{}, err
	}
	seconds, err := positive(getenv, "STEP_RUNNER_HEARTBEAT_SECONDS", 10)
	if err != nil {
		return Config{}, err
	}
	cfg.Heartbeat = time.Duration(seconds) * time.Second
	return cfg, nil
}

// positive reads a positive integer setting or returns the fallback when it is unset.
func positive(getenv func(string) string, name string, fallback int) (int, error) {
	raw := strings.TrimSpace(getenv(name))
	if raw == "" {
		return fallback, nil
	}
	n, err := strconv.Atoi(raw)
	if err != nil || n <= 0 {
		return 0, fmt.Errorf("%s must be a positive integer", name)
	}
	return n, nil
}

// settingPrefix is the per-step override prefix, e.g. STEP_PACKAGE_CHUNK_PLAN_ACTIVITY_.
func settingPrefix(name string) string {
	return "STEP_" + strings.ToUpper(strings.NewReplacer("-", "_", ".", "_").Replace(name)) + "_"
}

// New builds a runner for the given steps.
// Inputs: the Config, an environment getter (per-step overrides and child values are read through it at call time)
// and the step definitions. Outputs: the Runner, or an error naming the bad setting. Effects: stats prlimit, and when
// any step is a Python step the interpreter and PythonRoot; resolves each Command program (PATH lookup for a bare
// name); creates ScratchRoot (mode 0700). Per-step overrides: STEP_<NAME>_MEMORY_MB, _MAX_PARALLEL and
// _TIMEOUT_SECONDS. A step whose cap exceeds the whole budget is refused here, not at call time.
func New(cfg Config, getenv func(string) string, steps []Step) (*Runner, error) {
	if cfg.Limit != "as" && cfg.Limit != "data" {
		return nil, errors.New(`STEP_RUNNER_LIMIT must be "as" or "data"`)
	}
	required := [][2]string{{"STEP_RUNNER_PRLIMIT", cfg.Prlimit}}
	for _, s := range steps {
		if len(s.Command) == 0 {
			required = append(required, [2]string{"STEP_RUNNER_PYTHON", cfg.Python}, [2]string{"STEP_RUNNER_PYTHON_ROOT", cfg.PythonRoot})
			if cfg.PythonModule == "" {
				return nil, errors.New("STEP_RUNNER_PYTHON_MODULE is required for Python steps")
			}
			break
		}
	}
	for _, setting := range required {
		if !filepath.IsAbs(setting[1]) {
			return nil, fmt.Errorf("%s must be an absolute path", setting[0])
		}
		if _, err := os.Stat(setting[1]); err != nil {
			return nil, fmt.Errorf("%s is unavailable: %w", setting[0], err)
		}
	}
	if cfg.BudgetMB <= 0 || cfg.Heartbeat <= 0 || !filepath.IsAbs(cfg.ScratchRoot) {
		return nil, errors.New("step runner needs a positive budget and heartbeat, and an absolute scratch root")
	}
	if err := os.MkdirAll(cfg.ScratchRoot, 0o700); err != nil {
		return nil, fmt.Errorf("STEP_RUNNER_SCRATCH_ROOT unavailable: %w", err)
	}
	r := &Runner{cfg: cfg, budget: semaphore.NewWeighted(int64(cfg.BudgetMB)), steps: map[string]*stepState{}, getenv: getenv}
	for _, s := range steps {
		prefix := settingPrefix(s.Name)
		var err error
		if s.MemoryMB, err = positive(getenv, prefix+"MEMORY_MB", s.MemoryMB); err != nil {
			return nil, err
		}
		if s.MaxParallel, err = positive(getenv, prefix+"MAX_PARALLEL", max(s.MaxParallel, 1)); err != nil {
			return nil, err
		}
		seconds, err := positive(getenv, prefix+"TIMEOUT_SECONDS", int(s.Timeout/time.Second))
		if err != nil {
			return nil, err
		}
		s.Timeout = time.Duration(seconds) * time.Second
		if s.Name == "" || s.MemoryMB <= 0 {
			return nil, fmt.Errorf("step %q needs a name and a memory cap", s.Name)
		}
		if s.MemoryMB > cfg.BudgetMB {
			return nil, fmt.Errorf("step %s: cap %d MiB exceeds STEP_RUNNER_BUDGET_MB %d", s.Name, s.MemoryMB, cfg.BudgetMB)
		}
		if len(s.Command) > 0 {
			program, err := exec.LookPath(s.Command[0])
			if err != nil {
				return nil, fmt.Errorf("step %s: program %s is unavailable: %w", s.Name, s.Command[0], err)
			}
			s.Command = append([]string{program}, s.Command[1:]...)
		}
		r.steps[s.Name] = &stepState{step: s, slots: semaphore.NewWeighted(int64(s.MaxParallel))}
	}
	for _, st := range r.steps {
		if st.step.Setup == "" {
			continue
		}
		setup, ok := r.steps[st.step.Setup]
		if !ok || setup.step.ReadyEnv == "" || setup.step.Setup != "" {
			return nil, fmt.Errorf("step %s: setup step %q must be in the table, name a ReadyEnv and need no setup itself", st.step.Name, st.step.Setup)
		}
		if setup.setup == nil {
			setup.setup = &setupState{turn: semaphore.NewWeighted(1)}
		}
	}
	return r, nil
}

// Prepare runs a setup step once for this worker and returns its "ready" value; later calls return the kept value.
// Inputs: the context and the setup step's name. Outputs: the ready value, or the setup's error (a failure is not
// kept: the next call runs the setup again). Effects: at most one setup child at a time (callers wait their turn on
// the context), with the setup step's own cap and budget. The worker calls it at start; Run calls it before every
// dependent step whose setup has not succeeded yet.
func (r *Runner) Prepare(ctx context.Context, name string) (string, error) {
	var st *stepState
	if r != nil {
		st = r.steps[name]
	}
	if st == nil || st.setup == nil {
		return "", temporal.NewNonRetryableApplicationError("setup step "+name+" is not configured on this worker", ErrTypeUnconfigured, nil)
	}
	s := st.setup
	if ready := s.value(); ready != "" {
		return ready, nil
	}
	if err := s.turn.Acquire(ctx, 1); err != nil {
		return "", err
	}
	defer s.turn.Release(1)
	if ready := s.value(); ready != "" {
		return ready, nil
	}
	s.mu.Lock()
	s.runs++
	s.mu.Unlock()
	out, _, err := r.Run(ctx, name, []byte("{}"), nil)
	if err != nil {
		return "", err
	}
	var answer struct {
		Ready string `json:"ready"`
	}
	if json.Unmarshal(out, &answer) != nil || strings.TrimSpace(answer.Ready) == "" {
		return "", temporal.NewApplicationError("setup step "+name+" answered without a ready value", ErrTypeSetup)
	}
	s.mu.Lock()
	s.ready = answer.Ready
	s.mu.Unlock()
	slog.Info("step setup ready", "step", name, "ready", answer.Ready)
	return answer.Ready, nil
}

// SetupRuns reports how many times a setup step's child was started on this worker (0 for an unknown name).
func (r *Runner) SetupRuns(name string) int {
	if r == nil || r.steps[name] == nil || r.steps[name].setup == nil {
		return 0
	}
	s := r.steps[name].setup
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.runs
}

// value returns the kept ready value ("" until the setup succeeded).
func (s *setupState) value() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.ready
}

// BudgetMB returns the runner's memory budget (STEP_RUNNER_BUDGET_MB): the most MiB, summed over the caps of the
// running children, the worker gives to steps at once. Inputs: none. Outputs: the budget, 0 for a nil runner. Effects:
// none. The agent's processing-queue loop sizes its batch by it (Claude Code · Opus 5.5 · 2026-11-20, task queuebuild).
func (r *Runner) BudgetMB() int {
	if r == nil {
		return 0
	}
	return r.cfg.BudgetMB
}

// Step returns the effective definition of one step (after overrides) and whether it exists.
func (r *Runner) Step(name string) (Step, bool) {
	if r == nil {
		return Step{}, false
	}
	st, ok := r.steps[name]
	if !ok {
		return Step{}, false
	}
	return st.step, true
}

// answer is the result file every step writes at STEP_RESULT_FILE (the protocol for any tool kind):
// {"ok": true, "result": <JSON>} or {"ok": false, "error": {"message", "type", "non_retryable"}}.
type answer struct {
	OK     bool            `json:"ok"`
	Result json.RawMessage `json:"result"`
	Error  *struct {
		Message      string `json:"message"`
		Type         string `json:"type"`
		NonRetryable bool   `json:"non_retryable"`
	} `json:"error"`
}

// Run executes one step call.
// Inputs: the context (cancellation kills the child), the step name, the JSON input (an object of references, at most
// 2 MiB) and a beat function called every Heartbeat with progress details (nil in plain Go callers).
// Outputs: the step's JSON result and the call's Usage, or a Temporal ApplicationError: the tool's own error
// type and retry flag, or one of the ErrType* values. Effects: waits for a per-step slot and for room in the budget,
// creates and removes one private scratch directory, runs one child process, forwards its output lines to the log.
func (r *Runner) Run(ctx context.Context, name string, input []byte, beat func(details any)) (json.RawMessage, Usage, error) {
	var usage Usage
	var st *stepState
	ok := false
	if r != nil {
		st, ok = r.steps[name]
	}
	if !ok {
		return nil, usage, temporal.NewNonRetryableApplicationError("step "+name+" is not configured on this worker", ErrTypeUnconfigured, nil)
	}
	step := st.step
	usage.CapMB = step.MemoryMB
	trimmed := bytes.TrimSpace(input)
	if len(trimmed) == 0 || trimmed[0] != '{' || len(trimmed) > maxInputBytes || !json.Valid(trimmed) {
		return nil, usage, temporal.NewNonRetryableApplicationError("step "+name+" takes one JSON object of at most 2 MiB", ErrTypeInvalid, nil)
	}

	var phase sync.Mutex
	state := map[string]any{"step": name, "phase": "waiting", "cap_mb": step.MemoryMB}
	started := time.Now()
	var pid int
	stopBeat := make(chan struct{})
	beatDone := make(chan struct{})
	go func() {
		defer close(beatDone)
		ticker := time.NewTicker(r.cfg.Heartbeat)
		defer ticker.Stop()
		for {
			if beat != nil {
				phase.Lock()
				details := map[string]any{}
				for k, v := range state {
					details[k] = v
				}
				if pid > 0 {
					details["rss_mb"] = sampleRSSKB(pid) / 1024
				}
				details["elapsed_s"] = int(time.Since(started).Seconds())
				phase.Unlock()
				beat(details)
			}
			select {
			case <-stopBeat:
				return
			case <-ticker.C:
			}
		}
	}()
	defer func() { close(stopBeat); <-beatDone }()

	// A dependent step waits (heartbeating) for its setup step before it takes a slot or budget, so the setup child
	// can always get room. The setup's answer reaches the child as the setup step's ReadyEnv. A setup that fails is
	// not hidden and not kept: it is logged, the child runs WITHOUT the ready value (so it does what it did before
	// setups existed, e.g. its own idempotent schema DDL, which fails the same way when the store is down), and the
	// next dependent call runs the setup again.
	var extra []string
	if step.Setup != "" {
		phase.Lock()
		state["phase"] = "setup:" + step.Setup
		phase.Unlock()
		ready, err := r.Prepare(ctx, step.Setup)
		if ctx.Err() != nil {
			return nil, usage, ctx.Err()
		}
		if err != nil {
			slog.Warn("step setup failed; this call runs without its ready value", "step", name, "setup", step.Setup, "error", err)
		} else {
			extra = append(extra, r.steps[step.Setup].step.ReadyEnv+"="+ready)
		}
		phase.Lock()
		state["phase"] = "waiting"
		phase.Unlock()
	}

	if err := st.slots.Acquire(ctx, 1); err != nil {
		return nil, usage, err
	}
	defer st.slots.Release(1)
	if err := r.budget.Acquire(ctx, int64(step.MemoryMB)); err != nil {
		return nil, usage, err
	}
	defer r.budget.Release(int64(step.MemoryMB))
	usage.Waited = time.Since(started)

	dir, err := os.MkdirTemp(r.cfg.ScratchRoot, name+"-")
	if err != nil {
		return nil, usage, temporal.NewApplicationError("step scratch directory unavailable: "+err.Error(), ErrTypeFailed)
	}
	defer os.RemoveAll(dir)
	resultFile := filepath.Join(dir, "result.json")

	runCtx := ctx
	if step.Timeout > 0 {
		var cancel context.CancelFunc
		runCtx, cancel = context.WithTimeout(ctx, step.Timeout)
		defer cancel()
	}
	capBytes := strconv.FormatInt(int64(step.MemoryMB)<<20, 10)
	program, workdir := r.programFor(step)
	cmd := exec.CommandContext(runCtx, r.cfg.Prlimit, append([]string{"--" + r.cfg.Limit + "=" + capBytes, "--"}, program...)...)
	cmd.Dir = workdir
	cmd.Env = append(r.childEnv(step, dir, resultFile), extra...)
	cmd.Stdin = bytes.NewReader(trimmed)
	tail := &tailBuffer{limit: tailBytes}
	logs := &lineLogger{step: name}
	cmd.Stdout = io.MultiWriter(tail, logs)
	cmd.Stderr = cmd.Stdout
	cmd.WaitDelay = 10 * time.Second

	ran := time.Now()
	if err := cmd.Start(); err != nil {
		return nil, usage, temporal.NewApplicationError("step "+name+" did not start: "+err.Error(), ErrTypeFailed)
	}
	phase.Lock()
	pid = cmd.Process.Pid
	state["phase"] = "running"
	state["waited_s"] = int(usage.Waited.Seconds())
	phase.Unlock()
	waitErr := cmd.Wait()
	logs.flush()
	usage.Ran = time.Since(ran)
	usage.PeakRSSKB = peakRSSKB(cmd.ProcessState)
	slog.Info("step finished", "step", name, "cap_mb", step.MemoryMB, "peak_rss_mb", usage.PeakRSSKB/1024,
		"waited_s", usage.Waited.Seconds(), "ran_s", usage.Ran.Seconds(), "exit", cmd.ProcessState.String())

	if ctx.Err() != nil {
		return nil, usage, ctx.Err()
	}
	if runCtx.Err() != nil {
		return nil, usage, temporal.NewApplicationError(fmt.Sprintf("step %s ran past its %s timeout", name, step.Timeout), ErrTypeTimeout)
	}
	if got, err := readAnswer(resultFile); err == nil {
		if got.OK {
			if len(got.Result) == 0 {
				return json.RawMessage("null"), usage, nil
			}
			return got.Result, usage, nil
		}
		if got.Error != nil {
			kind := got.Error.Type
			if kind == "" {
				kind = ErrTypeFailed
			}
			message := bounded(got.Error.Message)
			if got.Error.NonRetryable {
				return nil, usage, temporal.NewNonRetryableApplicationError(message, kind, nil)
			}
			return nil, usage, temporal.NewApplicationError(message, kind)
		}
	}
	// No answer: the child died. A kill by signal at (or near) the cap is the kernel or the cap ending it for memory.
	if signal, killed := exitSignal(cmd.ProcessState); killed && (usage.PeakRSSKB >= int64(step.MemoryMB)*1024*9/10 || signal == "killed") {
		return nil, usage, temporal.NewNonRetryableApplicationError(
			fmt.Sprintf("step %s was killed (%s) at %d MiB peak RSS against a %d MiB cap; raise %sMEMORY_MB", name, signal, usage.PeakRSSKB/1024, step.MemoryMB, settingPrefix(name)),
			ErrTypeOutOfMemory, nil)
	}
	detail := strings.TrimSpace(tail.String())
	if waitErr != nil {
		detail = waitErr.Error() + ": " + detail
	}
	return nil, usage, temporal.NewApplicationError(bounded("step "+name+" exited without an answer: "+detail), ErrTypeFailed)
}

// programFor returns a step's argv and working directory: its Command in Dir (or PythonRoot), or for a Python step
// `<Python> -m <PythonModule> <Name>` in PythonRoot.
func (r *Runner) programFor(step Step) ([]string, string) {
	if len(step.Command) > 0 {
		dir := step.Dir
		if dir == "" {
			dir = r.cfg.PythonRoot
		}
		return step.Command, dir
	}
	return []string{r.cfg.Python, "-m", r.cfg.PythonModule, step.Name}, r.cfg.PythonRoot
}

// childEnv builds the child's whole environment: the base list, the step's bindings and fixed values, and the
// runner's own settings (STEP_RESULT_FILE, STEP_MEMORY_MB, TMPDIR, plus PYTHONPATH and friends for a Python step).
// Nothing else from the worker reaches the child.
func (r *Runner) childEnv(step Step, dir, resultFile string) []string {
	env := []string{}
	for _, name := range baseEnv {
		if v := r.getenv(name); v != "" {
			env = append(env, name+"="+v)
		}
	}
	for _, b := range step.Env {
		parent := b.Parent
		if parent == "" {
			parent = b.Child
		}
		if v := r.getenv(parent); v != "" {
			env = append(env, b.Child+"="+v)
		}
	}
	for k, v := range step.Fixed {
		env = append(env, k+"="+v)
	}
	if len(step.Command) == 0 {
		env = append(env, "PYTHONPATH="+r.cfg.PythonRoot, "PYTHONDONTWRITEBYTECODE=1", "PYTHONUNBUFFERED=1")
		// pyarrow's default mimalloc pool reserves far more address space than it uses (1.4 GB of VmData for 117 MB
		// resident after one small Parquet write, worker image 2026-11-23). Under the "data" cap that reservation
		// starves the child's next allocation, which aborted container_studio_proposal_execute_step at 256 MB peak RSS.
		// The system allocator counts what the step holds. Applies to every Python step (Claude Code · Opus 5.5).
		env = append(env, "ARROW_DEFAULT_MEMORY_POOL=system")
	}
	return append(env, "TMPDIR="+dir, "STEP_RESULT_FILE="+resultFile, "STEP_MEMORY_MB="+strconv.Itoa(step.MemoryMB))
}

// readAnswer reads the bounded result file.
func readAnswer(path string) (answer, error) {
	var got answer
	f, err := os.Open(path)
	if err != nil {
		return got, err
	}
	defer f.Close()
	raw, err := io.ReadAll(io.LimitReader(f, maxOutputBytes+1))
	if err != nil {
		return got, err
	}
	if len(raw) > maxOutputBytes {
		return got, errors.New("step answer exceeds 4 MiB")
	}
	return got, json.Unmarshal(raw, &got)
}

// bounded keeps an error message within what the workflow shows on a file card.
func bounded(message string) string {
	if len(message) > 2000 {
		return message[:2000]
	}
	return message
}

// Activity returns the Temporal Activity function for one step: JSON object in, JSON out, heartbeating throughout.
// Inputs: the step name. Outputs: a function with the Activity signature. Effects: those of Run.
func (r *Runner) Activity(name string) func(context.Context, json.RawMessage) (json.RawMessage, error) {
	return func(ctx context.Context, in json.RawMessage) (json.RawMessage, error) {
		out, _, err := r.Run(ctx, name, in, func(details any) { activity.RecordHeartbeat(ctx, details) })
		return out, err
	}
}

// Registrar is the part of a Temporal worker Register needs.
type Registrar interface {
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register installs one Activity per step name. With a nil runner (not configured, or its configuration failed at
// start), each name is still registered and fails with a non-retryable error carrying reason, so a run never waits
// on a queue nobody serves. Inputs: registrar, runner (may be nil), step names, reason. Effects: registry only.
func Register(reg Registrar, r *Runner, names []string, reason string) {
	for _, name := range names {
		name := name
		if r != nil {
			if _, ok := r.steps[name]; ok {
				reg.RegisterActivityWithOptions(r.Activity(name), activity.RegisterOptions{Name: name})
				continue
			}
		}
		message := "step " + name + " is not available on this worker: " + reason
		reg.RegisterActivityWithOptions(func(context.Context, json.RawMessage) (json.RawMessage, error) {
			return nil, temporal.NewNonRetryableApplicationError(message, ErrTypeUnconfigured, nil)
		}, activity.RegisterOptions{Name: name})
	}
}

// tailBuffer keeps the last limit bytes written.
type tailBuffer struct {
	mu    sync.Mutex
	limit int
	buf   []byte
}

// Write appends p and drops the oldest bytes beyond the limit.
func (t *tailBuffer) Write(p []byte) (int, error) {
	t.mu.Lock()
	defer t.mu.Unlock()
	t.buf = append(t.buf, p...)
	if len(t.buf) > t.limit {
		t.buf = t.buf[len(t.buf)-t.limit:]
	}
	return len(p), nil
}

// String returns the kept bytes.
func (t *tailBuffer) String() string {
	t.mu.Lock()
	defer t.mu.Unlock()
	return string(t.buf)
}

// lineLogger forwards a child's output to the worker log one line at a time, tagged with the step.
type lineLogger struct {
	mu      sync.Mutex
	step    string
	pending []byte
}

// Write logs every complete line and keeps a partial one (bounded) for the next write.
func (l *lineLogger) Write(p []byte) (int, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.pending = append(l.pending, p...)
	for {
		i := bytes.IndexByte(l.pending, '\n')
		if i < 0 {
			break
		}
		slog.Info("step output", "step", l.step, "line", string(bytes.TrimRight(l.pending[:i], "\r")))
		l.pending = l.pending[i+1:]
	}
	if len(l.pending) > tailBytes {
		slog.Info("step output", "step", l.step, "line", string(l.pending))
		l.pending = nil
	}
	return len(p), nil
}

// flush logs a final partial line.
func (l *lineLogger) flush() {
	l.mu.Lock()
	defer l.mu.Unlock()
	if len(l.pending) > 0 {
		slog.Info("step output", "step", l.step, "line", string(l.pending))
		l.pending = nil
	}
}
