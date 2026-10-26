package collectionreview

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"net/url"
	"os"
	"path/filepath"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/worker"
)

// LaneMapping carries an exact deployment-owner supplied mapping, never a database-name default.
// Inputs: verified deployment configuration. Outputs: bounded graph routing metadata. Effects: none.
type LaneMapping struct {
	Lane             string `json:"lane"`
	Database         string `json:"database"`
	Extractor        string `json:"extractor"`
	ExtractorVersion string `json:"extractor_version"`
	MappingRevision  string `json:"mapping_revision"`
	VerificationRef  string `json:"verification_ref"`
	MaxBytes         int64  `json:"max_bytes"`
}

// DeploymentMappings resolves installed extractor/profile routing from verified configuration.
// Inputs: registered producer identity. Outputs: verified mapping/error. Effects: configuration read.
// Implementations must return unavailable when deployment evidence is absent; no evidence/sat default.
type DeploymentMappings interface {
	Lookup(context.Context, string, string, string) (LaneMapping, error)
}

// ResultRequest selects authorized metadata without accepting result bodies, digests or deployment lanes.
// Inputs: server-authenticated scope and registered selection. Outputs: worker request. Effects: none.
type ResultRequest struct {
	Scope     Scope           `json:"scope"`
	Selection ResultSelection `json:"selection"`
}

// VerifiedResult contains exact metadata after worker-local bounded bytes verification.
// Inputs: registered binding and verified deployment mapping. Outputs: references only. Effects: none.
type VerifiedResult struct {
	Binding ResultBinding `json:"binding"`
	Mapping LaneMapping   `json:"mapping"`
}

// ResultActivity composes collection authorization and bounded local result verification.
// Inputs: injected registry, verified mappings and explicit materialization root. Outputs: receipt.
// Effects: metadata/file reads; no graph writes, no source/result bodies in Temporal payloads.
type ResultActivity struct {
	Registry Registry
	Mappings DeploymentMappings
	Root     string
}

// Verify resolves actor/collection membership again and verifies actual bytes inside the worker.
// Inputs: trusted request. Outputs: exact reference-only result/mapping receipt. Effects: SQL/config/file reads.
// Choose before a profile-specific graph Activity; unsupported sizes/profiles cannot be truncated.
func (a *ResultActivity) Verify(ctx context.Context, in ResultRequest) (VerifiedResult, error) {
	var zero VerifiedResult
	if a.Registry == nil || a.Mappings == nil || !filepath.IsAbs(a.Root) {
		return zero, ErrUnavailable
	}
	if e := ValidateScope(in.Scope); e != nil {
		return zero, e
	}
	b, e := a.Registry.ResolveResult(ctx, in.Scope, in.Selection)
	if e != nil {
		return zero, e
	}
	if e = ValidateResult(b); e != nil {
		return zero, e
	}
	if b.CollectionID != in.Selection.CollectionID || b.CollectionRevision != in.Selection.CollectionRevision || b.ResultRef != in.Selection.ResultRef || b.ResultVersion != in.Selection.ResultVersion {
		return zero, ErrConflict
	}
	m, e := a.Mappings.Lookup(ctx, b.Extractor, b.ExtractorVersion, b.Profile)
	if e != nil {
		return zero, e
	}
	if m.Extractor != b.Extractor || m.ExtractorVersion != b.ExtractorVersion || (m.Lane != "evidence" && m.Lane != "sat-temporal") || !bounded(m.Database, 300) || !bounded(m.MappingRevision, 300) || !bounded(m.VerificationRef, 2048) || m.MaxBytes < 1 || m.MaxBytes > 4<<20 || b.Bytes > m.MaxBytes {
		return zero, ErrInvalid
	}
	u, e := url.Parse(b.ResultRef)
	if e != nil || u.Scheme != "file" || u.Host != "" || u.RawQuery != "" || u.Fragment != "" || !filepath.IsAbs(u.Path) {
		return zero, ErrInvalid
	}
	rel, e := filepath.Rel(a.Root, u.Path)
	if e != nil || !filepath.IsLocal(rel) {
		return zero, ErrInvalid
	}
	root, e := os.OpenRoot(a.Root)
	if e != nil {
		return zero, ErrUnavailable
	}
	defer root.Close()
	f, e := root.Open(rel)
	if e != nil {
		return zero, ErrUnavailable
	}
	defer f.Close()
	stat, e := f.Stat()
	if e != nil || !stat.Mode().IsRegular() || stat.Size() != b.Bytes {
		return zero, ErrConflict
	}
	hash := sha256.New()
	n, e := io.Copy(hash, io.LimitReader(f, m.MaxBytes+1))
	if e != nil {
		return zero, ErrUnavailable
	}
	if ctx.Err() != nil {
		return zero, ctx.Err()
	}
	if n != b.Bytes || hex.EncodeToString(hash.Sum(nil)) != b.SHA256 {
		return zero, ErrConflict
	}
	return VerifiedResult{Binding: b, Mapping: m}, nil
}

// Register installs the one atomic result verification operation in an existing Go worker.
// Inputs: existing Activity registry with injected dependencies. Outputs: registration. Effects: worker registration only.
// Choose at shared-worker composition after real registry/mapping bindings exist, never standalone worker startup.
func (a *ResultActivity) Register(reg worker.ActivityRegistry) {
	reg.RegisterActivityWithOptions(a.Verify, activity.RegisterOptions{Name: "context_collection_verify_result_v1"})
}
