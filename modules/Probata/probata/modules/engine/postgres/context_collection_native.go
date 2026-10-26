package postgres

import (
	"context"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/jackc/pgx/v5"
	"reflect"
)

// NewMixedContextCollectionRegistry enables typed native membership using the already configured native authority.
// Inputs: native store with actual workflow reader/private catalog root. Outputs: existing collection registry.
// Effects: none; uses the same pool, adds no route, Activity registration, migration application or result authority.
func NewMixedContextCollectionRegistry(native *NativeReviewStore) (*ContextCollectionRegistry, error) {
	if native == nil || native.db == nil || native.workflows == nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &ContextCollectionRegistry{db: native.db, native: native}, nil
}

// MixedCollectionMembership resolves document and native identities without reclassifying either domain.
// Inputs: existing native authority. Outputs: complete ordered metadata. Effects: bounded metadata reads only.
type MixedCollectionMembership struct {
	native    *NativeReviewStore
	documents *ContextCollectionUnits
}

// NewMixedCollectionMembership binds both domains to the same configured authority database.
// Inputs: native store. Outputs: worker-only resolver/error. Effects: validation only, no new dispatch or registration.
func NewMixedCollectionMembership(native *NativeReviewStore) (*MixedCollectionMembership, error) {
	if native == nil || native.db == nil || native.workflows == nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &MixedCollectionMembership{native: native, documents: &ContextCollectionUnits{db: native.db}}, nil
}

// ResolveMembers reopens every exact issued revision in selection order, preserving each domain's source semantics.
// Inputs: authenticated actor/case and explicit typed selectors. Outputs: all resolved members or no result.
// Effects: metadata reads; native original workflow/catalog authority is independently rechecked, never inferred from IDs.
func (r *MixedCollectionMembership) ResolveMembers(ctx context.Context, scope collectionreview.Scope, selections []collectionreview.Selection) ([]collectionreview.Member, error) {
	if collectionreview.ValidateScope(scope) != nil || len(selections) > 200 {
		return nil, collectionreview.ErrInvalid
	}
	for _, p := range selections {
		if e := collectionreview.ValidateMembershipSelection(p); e != nil {
			return nil, e
		}
	}
	out := make([]collectionreview.Member, 0, len(selections))
	for _, p := range selections {
		if p.Kind != collectionreview.MemberNativeAI {
			doc, e := r.documents.ResolveMembers(ctx, scope, []collectionreview.Selection{p})
			if e != nil {
				return nil, e
			}
			out = append(out, doc[0])
			continue
		}
		snapshot, e := r.native.Read(ctx, scope, p.UnitID, p.UnitRevision)
		if e != nil {
			return nil, e
		}
		if e = r.native.checkNativeCollectionOriginals(ctx, scope, snapshot); e != nil {
			return nil, e
		}
		out = append(out, nativeCollectionMember(snapshot))
	}
	if e := collectionreview.ValidateMembers(out); e != nil {
		return nil, e
	}
	return out, nil
}

// nativeCollectionMember projects exact issued native metadata into the typed collection branch.
// Inputs: validated persisted snapshot. Outputs: observation pin and every contributor, no singular source anchor/body.
// Effects: none; registered UUIDs come from original bindings, never from portable labels or native ordinals.
func nativeCollectionMember(s nativereview.Snapshot) collectionreview.Member {
	originals := map[string]nativereview.Original{}
	for _, o := range s.Observation.Originals {
		originals[o.SourceLabel] = o
	}
	native := &collectionreview.NativeMember{ObservationSHA256: nativeDigest(s.Observation), Contributors: make([]collectionreview.NativeContributor, 0, len(s.Observation.Contributions))}
	for _, c := range s.Observation.Contributions {
		o := originals[c.SourceLabel]
		native.Contributors = append(native.Contributors, collectionreview.NativeContributor{SourceVersionID: o.SourceVersionID, RegistrationReceiptRef: o.RegistrationReceiptRef, SourceLabel: c.SourceLabel, NativeLocator: c.NativeLocator, ComponentSHA256: c.ComponentSHA256})
	}
	return collectionreview.Member{Kind: collectionreview.MemberNativeAI, UnitID: s.UnitID, UnitRevision: s.Revision, Native: native}
}

// checkNativeCollectionOriginals rechecks the actual actor-owned workflows and original catalog bindings.
// Inputs: trusted scope and issued snapshot. Outputs: error. Effects: read-only workflow/SQL/receipt I/O; no source processing.
func (s *NativeReviewStore) checkNativeCollectionOriginals(ctx context.Context, scope collectionreview.Scope, snapshot nativereview.Snapshot) error {
	for _, original := range snapshot.Observation.Originals {
		progress, e := s.workflows.Status(ctx, original.WorkflowID)
		if e != nil {
			return nativereview.Dependency("original_workflow_unavailable")
		}
		actual, e := s.ResolveOriginal(ctx, scope, original.SourceLabel, original.WorkflowID, progress)
		if e != nil {
			return e
		}
		if !reflect.DeepEqual(actual, original) {
			return nativereview.Dependency("original_authority_changed")
		}
	}
	return nil
}

// verifyNativeCollectionAuthority validates exact issued membership and every contributor within the collection transaction.
// Inputs: scoped transaction and server-resolved member. Outputs: error. Effects: metadata reads only before atomic append.
func (s *ContextCollectionRegistry) verifyNativeCollectionAuthority(ctx context.Context, tx pgx.Tx, scope collectionreview.Scope, member collectionreview.Member) error {
	if s.native == nil {
		return collectionreview.ErrUnavailable
	}
	snapshot, e := readNativeSnapshot(ctx, tx, member.UnitID, member.UnitRevision)
	if e != nil {
		return e
	}
	if !collectionreview.EqualMember(nativeCollectionMember(snapshot), member) {
		return collectionreview.ErrConflict
	}
	for _, original := range snapshot.Observation.Originals {
		if e = verifyNativeOriginal(ctx, tx, scope, original); e != nil {
			return e
		}
	}
	return nil
}

// readNativeCollectionBindings checks relational membership plus all immutable native contributors on cold collection reopen.
// Inputs: actor-scoped transaction/snapshot. Outputs: error. Effects: SELECT only; legacy document snapshots need no new table.
func readNativeCollectionBindings(ctx context.Context, tx pgx.Tx, snapshot collectionreview.Snapshot) error {
	expected := map[int]collectionreview.Member{}
	for ordinal, m := range snapshot.Members {
		if m.Kind == collectionreview.MemberNativeAI {
			expected[ordinal] = m
		}
	}
	if len(expected) == 0 {
		return nil
	}
	rows, e := tx.Query(ctx, `SELECT ordinal,native_unit_id::text,native_revision,observation_sha256 FROM context_review.collection_native_member WHERE collection_id=$1::uuid AND revision=$2 ORDER BY ordinal`, snapshot.CollectionID, snapshot.Revision)
	if e != nil {
		return collectionError(e)
	}
	count := 0
	for rows.Next() {
		var ordinal int
		var id, digest string
		var revision collectionreview.Revision
		if rows.Scan(&ordinal, &id, &revision, &digest) != nil {
			rows.Close()
			return collectionreview.ErrUnavailable
		}
		m, ok := expected[ordinal]
		if !ok || m.UnitID != id || m.UnitRevision != revision || m.Native.ObservationSHA256 != digest {
			rows.Close()
			return collectionreview.ErrUnavailable
		}
		count++
	}
	e = rows.Err()
	rows.Close()
	if e != nil || count != len(expected) {
		return collectionreview.ErrUnavailable
	}
	for _, m := range expected {
		native, e := readNativeSnapshot(ctx, tx, m.UnitID, m.UnitRevision)
		if e != nil {
			return e
		}
		if !collectionreview.EqualMember(nativeCollectionMember(native), m) {
			return collectionreview.ErrUnavailable
		}
	}
	return nil
}
