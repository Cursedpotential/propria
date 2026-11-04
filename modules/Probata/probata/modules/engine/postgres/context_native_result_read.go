// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package postgres

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
)

// ResolveNativeResultVersion retrieves one exact historical native binding without accepting a private URI.
// Inputs: authenticated canonical scope, issued collection ID, exact revision and lowercase SHA256 version.
// Outputs: fully validated stored binding, not-found, conflict for ambiguity, or safe unavailable.
// Effects: read-only scoped SQL; choose for metadata GETs, never as proof of current result bytes.
func (s *ContextCollectionRegistry) ResolveNativeResultVersion(ctx context.Context, scope collectionreview.Scope, id string, revision collectionreview.Revision, version string) (collectionreview.ResultBinding, error) {
	var zero collectionreview.ResultBinding
	digest, err := hex.DecodeString(version)
	if !nativereview.ValidUUID(id) || revision < 1 || err != nil || len(digest) != sha256.Size || hex.EncodeToString(digest) != version {
		return zero, collectionreview.ErrInvalid
	}
	if s == nil || s.db == nil || s.native == nil {
		return zero, collectionreview.ErrUnavailable
	}
	tx, err := s.beginCollection(ctx, scope, true)
	if err != nil {
		return zero, err
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	rows, err := tx.Query(ctx, `SELECT result_ref,result_version,result_key,binding FROM context_review.collection_result
 WHERE collection_id=$1::uuid AND revision=$2 AND result_version=$3 AND binding->>'profile'=$4 LIMIT 2`,
		id, revision, version, collectionreview.NativeSemanticaProfile)
	if err != nil {
		return zero, collectionError(err)
	}
	var raw []byte
	var ref, storedVersion, key string
	count := 0
	for rows.Next() {
		count++
		if err = rows.Scan(&ref, &storedVersion, &key, &raw); err != nil {
			rows.Close()
			return zero, collectionreview.ErrUnavailable
		}
	}
	err = rows.Err()
	rows.Close()
	if err != nil {
		return zero, collectionError(err)
	}
	if count == 0 {
		return zero, collectionreview.ErrNotFound
	}
	if count != 1 {
		return zero, collectionreview.ErrConflict
	}
	if len(raw) > 1<<20 {
		return zero, collectionreview.ErrUnavailable
	}
	var binding collectionreview.ResultBinding
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if decoder.Decode(&binding) != nil || decoder.Decode(new(any)) != io.EOF || collectionreview.ValidateRegisteredResult(binding) != nil || binding.Native == nil {
		return zero, collectionreview.ErrUnavailable
	}
	expectedKey := sha256.Sum256([]byte(ref + "\x00" + storedVersion))
	if binding.CollectionID != id || binding.CollectionRevision != revision || binding.ResultRef != ref || binding.ResultVersion != version || storedVersion != version || key != hex.EncodeToString(expectedKey[:]) {
		return zero, collectionreview.ErrConflict
	}
	snapshot, err := readCollectionSnapshot(ctx, tx, id, revision)
	if err != nil {
		return zero, err
	}
	if err = s.verifyNativeResultTx(ctx, tx, scope, binding, snapshot); err != nil {
		return zero, err
	}
	return binding, nil
}
