package nativeextraction

import (
	"bytes"
	"context"
	"encoding/json"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"io"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
)

// PythonProducer invokes the actual native Semantica module in private worker-owned roots.
// Inputs: deployment-fixed executable and roots. Outputs: metadata only. Effects: bounded subprocess I/O.
type PythonProducer struct{ Executable, ModuleRoot, MasterRoot, OriginalRoot, ResultRoot string }

// metadataBuffer bounds child output without forwarding arbitrary producer error text.
// Inputs: stdout bytes. Outputs: bounded buffer/error. Effects: memory only.
type metadataBuffer struct{ bytes.Buffer }

// Write bounds protocol bytes; inputs stdout bytes, outputs count/error, memory only.
func (b *metadataBuffer) Write(p []byte) (int, error) {
	if b.Len()+len(p) > 32<<10 {
		return 0, nativereview.Dependency("native_result_output_limit")
	}
	return b.Buffer.Write(p)
}

// Produce calls one native producer and validates its compact external receipt.
// Inputs: server-resolved authority. Outputs: refs/digest/version only. Effects: private external-file I/O.
// This is not registered with Temporal and never calls RegisterResult or accepts an executable from the request.
func (p *PythonProducer) Produce(ctx context.Context, in Authorized) (Receipt, error) {
	var zero Receipt
	for _, s := range []string{p.Executable, p.ModuleRoot, p.MasterRoot, p.OriginalRoot, p.ResultRoot} {
		if !filepath.IsAbs(s) {
			return zero, nativereview.Dependency("native_producer_not_configured")
		}
	}
	raw, e := json.Marshal(in)
	if e != nil || len(raw) > 2<<20 {
		return zero, nativereview.Dependency("native_authority_input_limit")
	}
	cmd := exec.CommandContext(ctx, p.Executable, "-m", "server.analysis.native_semantica")
	cmd.Dir = p.ModuleRoot
	cmd.Stdin = bytes.NewReader(raw)
	cmd.Stderr = io.Discard
	cmd.Env = append(os.Environ(), "PYTHONPATH="+p.ModuleRoot, "NATIVE_REVIEW_MASTER_ROOT="+p.MasterRoot, "NATIVE_REVIEW_ORIGINAL_ROOT="+p.OriginalRoot, "AI_CONTENT_ROOT="+p.ResultRoot, "PYTHONDONTWRITEBYTECODE=1")
	var out metadataBuffer
	cmd.Stdout = &out
	if e = cmd.Run(); e != nil {
		return zero, nativereview.Dependency("native_producer_failed")
	}
	var result struct {
		Receipt    Receipt `json:"receipt"`
		Dependency string  `json:"dependency"`
	}
	d := json.NewDecoder(bytes.NewReader(out.Bytes()))
	d.DisallowUnknownFields()
	if d.Decode(&result) != nil || result.Dependency != "" {
		return zero, nativereview.Dependency("native_producer_refused")
	}
	var trailing any
	if d.Decode(&trailing) != io.EOF {
		return zero, nativereview.Dependency("native_result_receipt_invalid")
	}
	r := result.Receipt
	if r.Profile != Profile || r.ResultVersion != r.SHA256 || len(r.SHA256) != 64 || r.Bytes < 1 || r.Bytes > 32<<20 {
		return zero, nativereview.Dependency("native_result_receipt_invalid")
	}
	for _, c := range r.SHA256 {
		if !(c >= '0' && c <= '9' || c >= 'a' && c <= 'f') {
			return zero, nativereview.Dependency("native_result_receipt_invalid")
		}
	}
	u, e := url.Parse(r.ResultRef)
	if e != nil || u.Scheme != "file" || u.Host != "" || u.RawQuery != "" || u.Fragment != "" {
		return zero, nativereview.Dependency("native_result_receipt_invalid")
	}
	rel, e := filepath.Rel(p.ResultRoot, u.Path)
	if e != nil || !filepath.IsLocal(rel) {
		return zero, nativereview.Dependency("native_result_receipt_invalid")
	}
	for _, ref := range []struct {
		got  Reference
		want string
	}{{r.Request, "/request"}, {r.Support, "/support"}, {r.Coverage, "/coverage"}} {
		if ref.got.ResultRef != r.ResultRef || ref.got.Pointer != ref.want {
			return zero, nativereview.Dependency("native_result_receipt_invalid")
		}
	}
	return r, nil
}

// Inspect invokes the separate read-only native result inspector with server-resolved authority.
// Inputs: private observations and exact receipt. Outputs: bounded metadata from actual bytes. Effects: local reads.
// Choose before registration or cold use; producer stdout alone is never proof of byte/source attribution.
func (p *PythonProducer) Inspect(ctx context.Context, in Authorized, receipt Receipt) (Inspection, error) {
	var zero Inspection
	for _, path := range []string{p.Executable, p.ModuleRoot, p.MasterRoot, p.OriginalRoot, p.ResultRoot} {
		if !filepath.IsAbs(path) {
			return zero, nativereview.Dependency("native_inspector_not_configured")
		}
	}
	raw, e := json.Marshal(struct {
		Authority Authorized `json:"authority"`
		Receipt   Receipt    `json:"receipt"`
	}{in, receipt})
	if e != nil || len(raw) > 2<<20 {
		return zero, nativereview.Dependency("native_authority_input_limit")
	}
	cmd := exec.CommandContext(ctx, p.Executable, "-m", "server.analysis.native_semantica_result")
	cmd.Dir = p.ModuleRoot
	cmd.Stdin = bytes.NewReader(raw)
	cmd.Stderr = io.Discard
	cmd.Env = append(os.Environ(), "PYTHONPATH="+p.ModuleRoot, "NATIVE_REVIEW_MASTER_ROOT="+p.MasterRoot, "NATIVE_REVIEW_ORIGINAL_ROOT="+p.OriginalRoot, "AI_CONTENT_ROOT="+p.ResultRoot, "PYTHONDONTWRITEBYTECODE=1")
	var out metadataBuffer
	cmd.Stdout = &out
	if e = cmd.Run(); e != nil {
		return zero, nativereview.Dependency("native_result_inspection_failed")
	}
	var result struct {
		Inspection Inspection `json:"inspection"`
		Dependency string     `json:"dependency"`
	}
	d := json.NewDecoder(bytes.NewReader(out.Bytes()))
	d.DisallowUnknownFields()
	if d.Decode(&result) != nil || result.Dependency != "" {
		return zero, nativereview.Dependency("native_result_inspection_refused")
	}
	var trailing any
	if d.Decode(&trailing) != io.EOF {
		return zero, nativereview.Dependency("native_result_inspection_invalid")
	}
	return result.Inspection, nil
}
