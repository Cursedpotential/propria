package nativeextraction

import (
	"context"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"reflect"
	"time"
)

// Inspection contains metadata recovered from the exact native result bytes after source revalidation.
// Inputs/outputs: bounded private inspector protocol. Effects: none; no source/support body or generic JSON.
type Inspection struct {
	Receipt          Receipt `json:"receipt"`
	ExtractorVersion string  `json:"extractor_version"`
	ToolRevision     string  `json:"tool_revision"`
	ConfigSHA256     string  `json:"config_sha256"`
	Python           string  `json:"python"`
	Pydantic         string  `json:"pydantic"`
}

// ResultInspector independently reopens the same pinned bytes and compares resolved issued authority.
// Inputs: private authority and producer receipt. Outputs: compact inspection. Effects: worker-local reads only.
type ResultInspector interface {
	Inspect(context.Context, Authorized, Receipt) (Inspection, error)
}

// inspectedBinding builds only typed metadata after exact receipt comparison.
// Inputs: server-resolved request/members and private inspection. Outputs: validated registration. Effects: none.
func inspectedBinding(in Request, members []collectionreview.Member, r Receipt, i Inspection) (collectionreview.ResultBinding, error) {
	if !reflect.DeepEqual(r, i.Receipt) {
		return collectionreview.ResultBinding{}, collectionreview.ErrConflict
	}
	ref := func(r Reference) collectionreview.ResultSectionReference {
		return collectionreview.ResultSectionReference{ResultRef: r.ResultRef, Pointer: r.Pointer}
	}
	b := collectionreview.ResultBinding{CollectionID: in.CollectionID, CollectionRevision: in.CollectionRevision, ResultRef: r.ResultRef, ResultVersion: r.ResultVersion, Profile: r.Profile, SHA256: r.SHA256, Bytes: r.Bytes, Extractor: "semantica", ExtractorVersion: i.ExtractorVersion, ToolRevision: i.ToolRevision, RequestID: in.RequestID, Members: members, Native: &collectionreview.NativeResultMetadata{Request: ref(r.Request), Support: ref(r.Support), Coverage: ref(r.Coverage), ConfigSHA256: i.ConfigSHA256, Python: i.Python, Pydantic: i.Pydantic}}
	return b, collectionreview.ValidateRegisteredResult(b)
}

// Register publishes actual native bytes, independently inspects them, then registers metadata in existing SQL.
// Inputs: trusted request/private inspector. Outputs: existing compact receipt only after SQL success.
// Effects: external immutable publication BEFORE SQL; SQL failure leaves the artifact for retry, never deletes it.
// Choose for optional native association; unregistered with Temporal and no shared registry or graph changes.
func (w *Worker) Register(ctx context.Context, in Request, inspector ResultInspector) (Receipt, error) {
	var zero Receipt
	if inspector == nil {
		return zero, collectionreview.ErrUnavailable
	}
	ctx, cancel := context.WithTimeout(ctx, 5*time.Minute)
	defer cancel()
	authority, members, e := w.authorize(ctx, in)
	if e != nil {
		return zero, e
	}
	receipt, e := w.Producer.Produce(ctx, authority)
	if e != nil {
		return zero, e
	}
	inspection, e := inspector.Inspect(ctx, authority, receipt)
	if e != nil {
		return zero, e
	}
	binding, e := inspectedBinding(in, members, receipt, inspection)
	if e != nil {
		return zero, e
	}
	if e = w.Registry.RegisterResult(ctx, in.Scope, binding); e != nil {
		return zero, e
	}
	return receipt, nil
}

// VerifyRegistered reopens an exact registered native result without publishing or rerunning extraction.
// Inputs: authenticated scope/registered selection/private inspector. Outputs: same compact verified receipt.
// Effects: metadata/source/file reads; absent or corrupt bytes leave stored association intact but unavailable.
func (w *Worker) VerifyRegistered(ctx context.Context, scope collectionreview.Scope, selection collectionreview.ResultSelection, inspector ResultInspector) (Receipt, error) {
	var zero Receipt
	if w.Registry == nil || inspector == nil {
		return zero, collectionreview.ErrUnavailable
	}
	ctx, cancel := context.WithTimeout(ctx, 5*time.Minute)
	defer cancel()
	b, e := w.Registry.ResolveResult(ctx, scope, selection)
	if e != nil {
		return zero, e
	}
	if b.Native == nil {
		return zero, collectionreview.ErrInvalid
	}
	in := Request{Scope: scope, CollectionID: b.CollectionID, CollectionRevision: b.CollectionRevision, RequestID: b.RequestID}
	for _, m := range b.Members {
		in.Selections = append(in.Selections, collectionreview.Selection{Kind: m.Kind, UnitID: m.UnitID, UnitRevision: m.UnitRevision})
	}
	authority, members, e := w.authorize(ctx, in)
	if e != nil {
		return zero, e
	}
	ref := func(r collectionreview.ResultSectionReference) Reference {
		return Reference{ResultRef: r.ResultRef, Pointer: r.Pointer}
	}
	r := Receipt{Profile: b.Profile, ResultVersion: b.ResultVersion, ResultRef: b.ResultRef, SHA256: b.SHA256, Bytes: b.Bytes, Request: ref(b.Native.Request), Support: ref(b.Native.Support), Coverage: ref(b.Native.Coverage)}
	i, e := inspector.Inspect(ctx, authority, r)
	if e != nil {
		return zero, e
	}
	actual, e := inspectedBinding(in, members, r, i)
	if e != nil {
		return zero, e
	}
	if !reflect.DeepEqual(actual, b) {
		return zero, collectionreview.ErrConflict
	}
	return r, nil
}
