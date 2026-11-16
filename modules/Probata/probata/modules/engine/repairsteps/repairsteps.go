// Package repairsteps runs the Python repair tools (server/tools/repair) as child steps of the Go worker and
// registers each one as an Activity under its tool id.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). Matt, 2026-11-16 10:33: "Make sure that all of the repair
// tools are available and callable as Activities"; 09:32-09:33: one engine, Go wraps the Python processes; 10:44: each
// capability built once. Plan: docs/planning/intermediate-intelligence-20261113/REPAIR-TOOLS-INVENTORY.md.
//
// Every tool runs `python -m server.pystep <tool id>` under the worker's one step runner (engine/steprunner), which
// calls server/tools/repair/steps.py, which calls the tool's own registry function: the same code the tool-runtime
// facade serves. A tool that reads a source file is addressed by LOCATOR (D-132): its Activity takes
// {"source_ref", "args"}, and toolgateway.Gateway, run in process with a step-runner ToolRunner, resolves the locator
// (toolgateway/sources.FromEnv, the gateway binary's own resolver), materializes a digest-verified scratch copy,
// passes its path to the step and removes it afterwards. No HTTP hop. A tool that takes its own paths (the quarantine
// plan and copy, the audit ledger check, the engine list) takes its payload as is.
//
// NOTHING MOVES (Matt, 2026-11-16 11:22): the four tools that write (write-derived, pdf-derived, flag-damaged,
// quarantine-copy) are registered but refuse with RepairWriteDisabled unless REPAIR_STEP_WRITES_ENABLED=on, which no
// deploy file sets; their own manual-approval check still applies after it.
package repairsteps

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"path/filepath"
	"strings"

	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/Cursedpotential/probata/engine/steprunner"
	"github.com/Cursedpotential/probata/engine/toolgateway"
	"github.com/Cursedpotential/probata/engine/toolgateway/sources"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// Settings.
const (
	// WritesEnabledEnv lets the writing tools run when it is "on"; unset (the deploy default) refuses them.
	WritesEnabledEnv = "REPAIR_STEP_WRITES_ENABLED"
	// MaterializeDirEnv is where a source tool's verified scratch copy is placed (default
	// $DERIVE_SCRATCH_DIR/repair-materialize); each copy is removed after its call.
	MaterializeDirEnv = "REPAIR_MATERIALIZE_DIR"
	// ErrUnconfigured is a repair Activity whose runner or gateway could not be built. Final.
	ErrUnconfigured = "RepairUnconfigured"
	// ErrInvalid is a source Activity called without a locator. Final.
	ErrInvalid = "RepairInvalidInput"
)

// Tool is one repair tool: its id (the Activity and step name), whether its Activity takes a source locator, whether
// it writes, and its default memory cap (MiB of RLIMIT_DATA; override with STEP_<ID>_MEMORY_MB).
type Tool struct {
	ID       string
	Source   bool
	Writes   bool
	MemoryMB int
}

// Tools is every Python repair tool (REPAIR-TOOLS-INVENTORY.md). Caps are first guesses, not measured: the streaming
// readers hold one chunk; json-repair holds a whole document of at most 64 MiB (its own cap) several times over; PDF
// repair loads one PDF through libqpdf.
var Tools = []Tool{
	{ID: "repair.capabilities", MemoryMB: 512},
	{ID: "repair.detect", Source: true, MemoryMB: 512},
	{ID: "repair.preview", Source: true, MemoryMB: 1024},
	{ID: "repair.write-derived", Source: true, Writes: true, MemoryMB: 1024},
	{ID: "repair.pdf-inspect", Source: true, MemoryMB: 1024},
	{ID: "repair.pdf-derived", Source: true, Writes: true, MemoryMB: 1536},
	{ID: "repair.flag-damaged", Source: true, Writes: true, MemoryMB: 1024},
	{ID: "repair.quarantine-plan", MemoryMB: 512},
	{ID: "repair.quarantine-copy", Writes: true, MemoryMB: 512},
	{ID: "repair.audit-verify", MemoryMB: 512},
	{ID: "repair.json-repair", Source: true, MemoryMB: 2048},
}

// Steps is the step-runner table of the repair tools. A writing tool's child sees WritesEnabledEnv; no tool sees
// anything else from the worker (its path arrives in the payload).
func Steps() []steprunner.Step {
	steps := make([]steprunner.Step, 0, len(Tools))
	for _, t := range Tools {
		step := steprunner.Step{Name: t.ID, MemoryMB: t.MemoryMB, MaxParallel: 2}
		if t.Writes {
			step.Env = []steprunner.EnvBinding{{Child: WritesEnabledEnv}}
		}
		steps = append(steps, step)
	}
	return steps
}

// StepRunner is the part of the worker's step runner the repair Activities use (*steprunner.Runner).
type StepRunner interface {
	Run(ctx context.Context, name string, input []byte, beat func(details any)) (json.RawMessage, steprunner.Usage, error)
}

// ToolRunner runs a tool through the step runner; it is the toolgateway.ToolRunner of the in-process gateway.
type ToolRunner struct {
	Runner StepRunner
}

// Run sends the payload (the gateway has put the scratch copy's path in it) to the tool's step and returns its JSON.
// Inputs: the tool id and payload. Outputs: the step's answer or its error (steprunner error types, or the tool's own:
// RepairSourceMissing, RepairToolRejected, RepairNotApproved, RepairWriteDisabled). Effects: one child process;
// heartbeats when called from an Activity.
func (t ToolRunner) Run(ctx context.Context, toolID string, payload map[string]any) (json.RawMessage, error) {
	if t.Runner == nil {
		return nil, temporal.NewNonRetryableApplicationError("the step runner is not configured on this worker", ErrUnconfigured, nil)
	}
	input, err := json.Marshal(payload)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError("repair payload is not JSON: "+err.Error(), ErrInvalid, nil)
	}
	var beat func(any)
	if activity.IsActivity(ctx) {
		beat = func(details any) { activity.RecordHeartbeat(ctx, details) }
	}
	out, _, err := t.Runner.Run(ctx, toolID, input, beat)
	return out, err
}

// NewGateway builds the in-process gateway the source tools and assess_source_repair_activity use.
// Inputs: the step runner and an environment getter (toolgateway/sources settings; MaterializeDirEnv, else
// DERIVE_SCRATCH_DIR/repair-materialize). Outputs: the gateway, or an error naming the setting. Effects: reads
// credential files; creates nothing until a call materializes a copy.
func NewGateway(runner StepRunner, getenv func(string) string) (*toolgateway.Gateway, error) {
	resolve, open, _, err := sources.FromEnv(getenv)
	if err != nil {
		return nil, err
	}
	dir := strings.TrimSpace(getenv(MaterializeDirEnv))
	if dir == "" {
		scratch := strings.TrimSpace(getenv("DERIVE_SCRATCH_DIR"))
		if scratch == "" {
			return nil, fmt.Errorf("set %s or DERIVE_SCRATCH_DIR for the repair tools' scratch copies", MaterializeDirEnv)
		}
		dir = filepath.Join(scratch, "repair-materialize")
	}
	if !filepath.IsAbs(dir) {
		return nil, fmt.Errorf("%s must be an absolute path", MaterializeDirEnv)
	}
	return &toolgateway.Gateway{Runner: ToolRunner{Runner: runner}, Resolve: resolve, MaterializeDir: dir, Open: open}, nil
}

// SourceRequest is a source tool Activity's input: the source by locator (upload://, b2://, ...) and the tool's
// options. A host path is refused by the gateway ("args" must not carry "path").
type SourceRequest struct {
	SourceRef string         `json:"source_ref"`
	Args      map[string]any `json:"args,omitempty"`
}

// Registrar is the part of a Temporal worker the registration needs.
type Registrar interface {
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register registers one Activity per repair tool, named by its tool id.
// Inputs: the registrar, the in-process gateway (nil when it could not be built), the runner (nil when it could not
// be built) and the reason either is missing. Effects: registration only. A source tool's Activity takes a
// SourceRequest and goes through the gateway; the others take the tool's payload and go straight to the step. Every
// Activity fails closed (RepairUnconfigured, final) with the reason when its part is missing.
func Register(reg Registrar, gateway *toolgateway.Gateway, runner *steprunner.Runner, reason string) {
	var payloadNames []string
	for _, t := range Tools {
		if !t.Source {
			payloadNames = append(payloadNames, t.ID)
			continue
		}
		id := t.ID
		reg.RegisterActivityWithOptions(func(ctx context.Context, req SourceRequest) (json.RawMessage, error) {
			return RunSource(ctx, gateway, id, req, reason)
		}, activity.RegisterOptions{Name: id})
	}
	steprunner.Register(reg, runner, payloadNames, reason)
}

// RunSource runs one source tool through the gateway and keeps the step's error class (the gateway wraps errors in
// text; a Temporal ApplicationError found inside is returned as itself so its type and retry flag survive).
// Inputs: the gateway, tool id, request and the reason it may be missing. Outputs: the tool's JSON answer.
// Effects: resolve, one verified scratch copy (removed after), one child step.
func RunSource(ctx context.Context, gateway *toolgateway.Gateway, toolID string, req SourceRequest, reason string) (json.RawMessage, error) {
	if gateway == nil {
		return nil, temporal.NewNonRetryableApplicationError("repair tools are not available on this worker: "+reason, ErrUnconfigured, nil)
	}
	if strings.TrimSpace(req.SourceRef) == "" {
		return nil, temporal.NewNonRetryableApplicationError(toolID+" needs a source_ref locator", ErrInvalid, nil)
	}
	out, err := gateway.Run(ctx, toolID, proffer.Ref(req.SourceRef), req.Args)
	if err != nil {
		var app *temporal.ApplicationError
		if errors.As(err, &app) {
			return nil, app
		}
		return nil, err
	}
	return out, nil
}
