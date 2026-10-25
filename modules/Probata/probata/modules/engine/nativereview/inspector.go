package nativereview

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"os/exec"
	"path/filepath"
)

// PythonInspector invokes the real installed native reopen module inside the worker.
// Inputs: fixed executable/module roots supplied by deployment. Outputs: metadata only. Effects: bounded subprocess reads.
// Roots must be private worker-owned trees; no caller-supplied executable or command arguments are accepted.
type PythonInspector struct{ Executable, ModuleRoot, MasterRoot, OriginalRoot string }

// cappedOutput prevents native output from exceeding the metadata transport ceiling.
// Inputs: worker bytes. Outputs: bounded buffer/error. Effects: in-memory append only.
type cappedOutput struct{ bytes.Buffer }

// Write appends within the metadata ceiling; input bytes, output count/error, memory-only effect.
func (w *cappedOutput) Write(p []byte) (int, error) {
	if w.Len()+len(p) > 256<<10 {
		return 0, errors.New("native metadata output limit")
	}
	return w.Buffer.Write(p)
}

// Inspect runs exact source contribution comparison, rejecting errors without exposing source stderr.
// Inputs: immutable pin and actual original metadata. Outputs: observation/dependency. Effects: bounded worker subprocess.
func (p *PythonInspector) Inspect(ctx context.Context, pin Pin, originals []Original) (Observation, error) {
	var zero Observation
	for _, v := range []string{p.Executable, p.ModuleRoot, p.MasterRoot, p.OriginalRoot} {
		if !filepath.IsAbs(v) {
			return zero, Dependency("native_inspector_not_configured")
		}
	}
	raw, e := json.Marshal(struct {
		Pin       Pin        `json:"pin"`
		Originals []Original `json:"originals"`
	}{pin, originals})
	if e != nil || len(raw) > 256<<10 {
		return zero, ErrInvalid
	}
	cmd := exec.CommandContext(ctx, p.Executable, "-m", "server.analysis.native_review")
	cmd.Dir = p.ModuleRoot
	cmd.Stdin = bytes.NewReader(raw)
	cmd.Env = append(os.Environ(), "PYTHONPATH="+p.ModuleRoot, "NATIVE_REVIEW_MASTER_ROOT="+p.MasterRoot, "NATIVE_REVIEW_ORIGINAL_ROOT="+p.OriginalRoot, "PYTHONDONTWRITEBYTECODE=1")
	var out cappedOutput
	cmd.Stdout = &out
	cmd.Stderr = io.Discard
	if e = cmd.Run(); e != nil {
		return zero, Dependency("native_inspection_unavailable")
	}
	var result struct {
		Observation Observation `json:"observation"`
		Dependency  string      `json:"dependency"`
	}
	if json.Unmarshal(out.Bytes(), &result) != nil {
		return zero, Dependency("native_inspection_invalid")
	}
	if result.Dependency != "" {
		return zero, Dependency(result.Dependency)
	}
	return result.Observation, nil
}
