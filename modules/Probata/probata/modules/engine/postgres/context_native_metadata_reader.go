// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/hex"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/jackc/pgx/v5"
)

// NativeMetadataReader exposes only issued native units and registered historical result metadata.
// Inputs: dedicated scoped transaction provider. Outputs: two read capabilities, never a mutable store.
// Effects: none on construction; choose for metadata GETs without workflow or filesystem dependencies.
type NativeMetadataReader struct {
	db SourcePlacementDB
}

// NewNativeMetadataReader validates the database dependency without opening a connection or admitting a role.
// Inputs: configured least-privilege database. Outputs: metadata reader or unavailable error.
// Effects: validation only; genuine role/RLS/catalog authority is checked by each read transaction.
func NewNativeMetadataReader(db SourcePlacementDB) (*NativeMetadataReader, error) {
	if db == nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &NativeMetadataReader{db: db}, nil
}

// Read reopens one exact native observation and its ordered contributors using existing read admission.
// Inputs: authenticated scope, issued UUID and positive revision. Outputs: stored snapshot or safe error.
// Effects: read-only repeatable-read SQL with rollback; no fresh workflow, filesystem or byte verification.
func (s *NativeMetadataReader) Read(ctx context.Context, scope collectionreview.Scope, id string, revision collectionreview.Revision) (nativereview.Snapshot, error) {
	var zero nativereview.Snapshot
	if s == nil || s.db == nil {
		return zero, collectionreview.ErrUnavailable
	}
	if !nativereview.ValidUUID(id) || revision < 1 {
		return zero, nativereview.ErrInvalid
	}
	units := &ContextCollectionUnits{db: s.db}
	tx, err := units.beginSourceUnits(ctx, scope, true)
	if err != nil {
		return zero, err
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	return readNativeSnapshot(ctx, tx, id, revision)
}

// ResolveNativeResultVersion resolves one exact registered result with every persisted original rechecked.
// Inputs: authenticated scope, collection UUID, revision and lowercase SHA256 version. Outputs: binding/error.
// Effects: one read-only repeatable-read transaction; registration and independent catalog checks share it.
func (s *NativeMetadataReader) ResolveNativeResultVersion(ctx context.Context, scope collectionreview.Scope, id string, revision collectionreview.Revision, version string) (collectionreview.ResultBinding, error) {
	var zero collectionreview.ResultBinding
	digest, err := hex.DecodeString(version)
	if !nativereview.ValidUUID(id) || revision < 1 || err != nil || len(digest) != sha256.Size || hex.EncodeToString(digest) != version {
		return zero, collectionreview.ErrInvalid
	}
	if s == nil || s.db == nil {
		return zero, collectionreview.ErrUnavailable
	}
	if err = collectionreview.ValidateScope(scope); err != nil {
		return zero, err
	}
	tx, err := beginScopedCollectionTx(ctx, s.db, scope, pgx.TxOptions{AccessMode: pgx.ReadOnly, IsoLevel: pgx.RepeatableRead})
	if err != nil {
		return zero, err
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	return resolveNativeResultVersionTx(ctx, tx, scope, id, revision, version)
}
