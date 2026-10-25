// Package nativeextraction binds optional external extraction to issued native review authority.
// Inputs: authenticated collection/native selectors. Outputs: external result receipts only.
// Effects: authority reads and worker-local production; explicit optional metadata registration, no graph or ingestion gate.
package nativeextraction

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"reflect"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
)

const Profile = "retained-native-semantica/v1"

// Request selects existing issued units without accepting source paths, bodies or asserted byte pins.
// Inputs: trusted scope and exact collection revision/selectors. Outputs: bounded operation. Effects: none.
type Request struct {
	Scope              collectionreview.Scope       `json:"scope"`
	CollectionID       string                       `json:"collection_id"`
	CollectionRevision collectionreview.Revision    `json:"collection_revision"`
	RequestID          string                       `json:"request_id"`
	Selections         []collectionreview.Selection `json:"selections"`
}

// Authorized carries independently resolved observations only across the private worker-local boundary.
// Inputs: authority records. Outputs: producer input. Effects: none; never accepts a public serialized authority claim.
type Authorized struct {
	Request Request                 `json:"selection"`
	Units   []nativereview.Snapshot `json:"units"`
}

// Reference locates a bounded section of the same immutable external result.
// Inputs/outputs: canonical file reference and JSON pointer. Effects: none; no body or candidate identity.
type Reference struct {
	ResultRef string `json:"result_ref"`
	Pointer   string `json:"pointer"`
}

// Receipt returns exact external bytes and section references without source, candidates or failure prose.
// Inputs/outputs: compact metadata. Effects: none; not collection result registration or graph authority.
type Receipt struct {
	Profile       string    `json:"profile"`
	ResultVersion string    `json:"result_version"`
	ResultRef     string    `json:"result_ref"`
	SHA256        string    `json:"sha256"`
	Bytes         int64     `json:"bytes"`
	Request       Reference `json:"request"`
	Support       Reference `json:"support"`
	Coverage      Reference `json:"coverage"`
}

// Producer performs one bounded native operation inside the configured worker.
// Inputs: resolved observations. Outputs: exact compact receipt. Effects: private file reads/writes, no PG writes.
type Producer interface {
	Produce(context.Context, Authorized) (Receipt, error)
}

// Worker reuses collection/native stores and original authority before invoking the native producer.
// Inputs: existing injected authorities. Outputs: unregistered operation. Effects: none at construction.
type Worker struct {
	Registry  collectionreview.Registry
	Members   collectionreview.MembershipResolver
	Native    nativereview.Store
	Workflows nativereview.StatusReader
	Producer  Producer
}

// Run resolves every selected native unit and all originals before any producer file I/O.
// Inputs: trusted request. Outputs: body-free receipt. Effects: scoped reads then external immutable write.
// Choose for optional native review; no Activity registration or caller-URI result enrollment is performed.
func (w *Worker) Run(ctx context.Context, in Request) (Receipt, error) {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Minute)
	defer cancel()
	authorized, _, e := w.authorize(ctx, in)
	if e != nil {
		return Receipt{}, e
	}
	return w.Producer.Produce(ctx, authorized)
}

// authorize resolves the same complete native authority for publication, registration and cold verification.
// Inputs: trusted scope/selectors. Outputs: private observations and metadata members. Effects: scoped reads only.
func (w *Worker) authorize(ctx context.Context, in Request) (Authorized, []collectionreview.Member, error) {
	var zero Authorized
	if collectionreview.ValidateScope(in.Scope) != nil || !nativereview.ValidUUID(in.CollectionID) || in.CollectionRevision < 1 || !nativereview.Bounded(in.RequestID, 200) || len(in.Selections) < 1 || len(in.Selections) > 200 {
		return zero, nil, collectionreview.ErrInvalid
	}
	if e := caseidentity.RequireCanonicalWrite(in.Scope.OperatingMode); e != nil {
		return zero, nil, e
	}
	seen := map[string]bool{}
	for _, s := range in.Selections {
		if s.Kind != collectionreview.MemberNativeAI || collectionreview.ValidateMembershipSelection(s) != nil || seen[s.UnitID] {
			return zero, nil, collectionreview.ErrInvalid
		}
		seen[s.UnitID] = true
	}
	if w.Registry == nil || w.Members == nil || w.Native == nil || w.Workflows == nil || w.Producer == nil {
		return zero, nil, collectionreview.ErrUnavailable
	}
	collection, e := w.Registry.Read(ctx, in.Scope, in.CollectionID, in.CollectionRevision)
	if e != nil {
		return zero, nil, e
	}
	members, e := w.Members.ResolveMembers(ctx, in.Scope, in.Selections)
	if e != nil {
		return zero, nil, e
	}
	if len(members) != len(in.Selections) {
		return zero, nil, collectionreview.ErrConflict
	}
	authorized := Authorized{Request: in, Units: make([]nativereview.Snapshot, 0, len(members))}
	var group nativereview.Pin
	for i, m := range members {
		selector := in.Selections[i]
		if m.Kind != selector.Kind || m.UnitID != selector.UnitID || m.UnitRevision != selector.UnitRevision || m.Native == nil {
			return zero, nil, collectionreview.ErrConflict
		}
		found := false
		for _, saved := range collection.Members {
			found = found || collectionreview.EqualMember(m, saved)
		}
		if !found {
			return zero, nil, collectionreview.ErrConflict
		}
		unit, e := w.Native.Read(ctx, in.Scope, m.UnitID, m.UnitRevision)
		if e != nil {
			return zero, nil, e
		}
		if unit.UnitID != m.UnitID || unit.Revision != m.UnitRevision || nativereview.ValidateObservation(unit.Observation) != nil {
			return zero, nil, collectionreview.ErrConflict
		}
		raw, _ := json.Marshal(unit.Observation)
		digest := sha256.Sum256(raw)
		if hex.EncodeToString(digest[:]) != m.Native.ObservationSHA256 {
			return zero, nil, collectionreview.ErrConflict
		}
		pin := unit.Observation.Pin
		pin.NativeUnitID = ""
		if i == 0 {
			group = pin
		} else if pin != group {
			return zero, nil, nativereview.Dependency("native_mixed_master_window")
		}
		for _, original := range unit.Observation.Originals {
			progress, e := w.Workflows.Status(ctx, original.WorkflowID)
			if e != nil {
				return zero, nil, nativereview.Dependency("original_workflow_unavailable")
			}
			if progress.ActorSubjectUID != in.Scope.ActorSubjectUID {
				return zero, nil, nativereview.Dependency("original_not_owned")
			}
			actual, e := w.Native.ResolveOriginal(ctx, in.Scope, original.SourceLabel, original.WorkflowID, progress)
			if e != nil {
				return zero, nil, e
			}
			if !reflect.DeepEqual(actual, original) {
				return zero, nil, nativereview.Dependency("original_authority_changed")
			}
		}
		authorized.Units = append(authorized.Units, unit)
	}
	return authorized, members, nil
}
