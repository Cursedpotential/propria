package postgres

import (
	"context"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/jackc/pgx/v5"
)

// preflightNativeResult checks external workflow/catalog authority without holding a result transaction.
// Inputs: trusted scope/native metadata. Outputs: error. Effects: bounded reads, never file publication or nested tx.
func (s *ContextCollectionRegistry) preflightNativeResult(ctx context.Context, scope collectionreview.Scope, b collectionreview.ResultBinding) error {
	if e := collectionreview.ValidateScope(scope); e != nil {
		return e
	}
	if e := caseidentity.RequireCanonicalWrite(scope.OperatingMode); e != nil {
		return e
	}
	if s.native == nil {
		return collectionreview.ErrUnavailable
	}
	for _, member := range b.Members {
		snapshot, e := s.native.Read(ctx, scope, member.UnitID, member.UnitRevision)
		if e != nil {
			return e
		}
		if !collectionreview.EqualMember(nativeCollectionMember(snapshot), member) {
			return collectionreview.ErrConflict
		}
		if e = s.native.checkNativeCollectionOriginals(ctx, scope, snapshot); e != nil {
			return e
		}
	}
	return nil
}

// verifyNativeResultTx verifies the exact subset, pin group and every original inside the supplied transaction.
// Inputs: scoped transaction and registered metadata. Outputs: error. Effects: SQL reads only, no pool reacquisition.
// The table supplies RLS/FK/size enforcement; these repository checks supply native semantics, not a SQL shape guard.
func (s *ContextCollectionRegistry) verifyNativeResultTx(ctx context.Context, tx pgx.Tx, scope collectionreview.Scope, b collectionreview.ResultBinding, snapshot collectionreview.Snapshot) error {
	if s.native == nil {
		return collectionreview.ErrUnavailable
	}
	var group nativereview.Pin
	for i, member := range b.Members {
		found := false
		for _, saved := range snapshot.Members {
			found = found || collectionreview.EqualMember(saved, member)
		}
		if !found {
			return collectionreview.ErrConflict
		}
		if e := s.verifyNativeCollectionAuthority(ctx, tx, scope, member); e != nil {
			return e
		}
		native, e := readNativeSnapshot(ctx, tx, member.UnitID, member.UnitRevision)
		if e != nil {
			return e
		}
		pin := native.Observation.Pin
		pin.NativeUnitID = ""
		if i == 0 {
			group = pin
		} else if pin != group {
			return collectionreview.ErrConflict
		}
	}
	return nil
}
