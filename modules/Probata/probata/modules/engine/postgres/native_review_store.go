package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"math"
	"reflect"
)

// nativeDigest computes an unambiguous metadata fingerprint; input typed value, output hex SHA, no I/O.
func nativeDigest(v any) string {
	raw, _ := json.Marshal(v)
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

// Enroll atomically appends a fully checked native observation and every contributor association.
// Inputs: trusted inspector output, authenticated scope, CAS revision and key. Outputs: stable UnitID/exact revision.
// Effects: reads current actor/source authority then appends native review metadata only; any missing contributor rolls back all rows.
func (s *NativeReviewStore) Enroll(ctx context.Context, scope collectionreview.Scope, o nativereview.Observation, expected collectionreview.Revision, key string) (nativereview.Snapshot, error) {
	var zero nativereview.Snapshot
	if collectionreview.ValidateScope(scope) != nil || nativereview.ValidateObservation(o) != nil || expected < 0 || expected == math.MaxInt64 || !nativereview.Bounded(key, 200) {
		return zero, nativereview.ErrInvalid
	}
	raw, _ := json.Marshal(o)
	if len(raw) > 256<<10 {
		return zero, nativereview.ErrInvalid
	}
	// Recheck every actual original workflow; metadata syntax alone cannot claim another actor's source.
	for _, original := range o.Originals {
		progress, e := s.workflows.Status(ctx, original.WorkflowID)
		if e != nil {
			return zero, nativereview.Dependency("original_workflow_unavailable")
		}
		actual, e := s.ResolveOriginal(ctx, scope, original.SourceLabel, original.WorkflowID, progress)
		if e != nil {
			return zero, e
		}
		if !reflect.DeepEqual(actual, original) {
			return zero, nativereview.Dependency("original_authority_changed")
		}
	}
	units := &ContextCollectionUnits{db: s.db}
	tx, e := units.beginSourceUnits(ctx, scope, false)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	for _, original := range o.Originals {
		if e = verifyNativeOriginal(ctx, tx, scope, original); e != nil {
			return zero, e
		}
	}
	identity := nativeDigest([]string{o.Pin.MasterID, o.Pin.NativeUnitID})
	if _, e = tx.Exec(ctx, `SELECT pg_advisory_xact_lock(hashtextextended($1,0))`, scope.ActorSubjectUID+identity); e != nil {
		return zero, unitStoreError(e)
	}
	var id string
	var current collectionreview.Revision
	e = tx.QueryRow(ctx, `SELECT unit_id::text,current_revision FROM context_review.native_unit WHERE identity_key=$1 FOR UPDATE`, identity).Scan(&id, &current)
	if errors.Is(e, pgx.ErrNoRows) {
		if expected != 0 {
			return zero, collectionreview.ErrConflict
		}
		id = uuid.NewString()
		_, e = tx.Exec(ctx, `INSERT INTO context_review.native_unit(unit_id,actor_subject_uid,matter_id,court_case_id,identity_key,master_id,native_unit_id,current_revision) VALUES($1::uuid,$2,$3::uuid,$4::uuid,$5,$6,$7,0)`, id, scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID, identity, o.Pin.MasterID, o.Pin.NativeUnitID)
	}
	if e != nil {
		return zero, unitStoreError(e)
	}
	digest := nativeDigest(struct {
		Expected    collectionreview.Revision
		Observation nativereview.Observation
	}{expected, o})
	var replay collectionreview.Revision
	var priorDigest string
	e = tx.QueryRow(ctx, `SELECT revision,request_sha256 FROM context_review.native_unit_revision WHERE unit_id=$1::uuid AND request_key=$2`, id, key).Scan(&replay, &priorDigest)
	if e == nil {
		if priorDigest != digest {
			return zero, collectionreview.ErrConflict
		}
		return readNativeSnapshot(ctx, tx, id, replay)
	}
	if !errors.Is(e, pgx.ErrNoRows) {
		return zero, unitStoreError(e)
	}
	if expected != current {
		return zero, collectionreview.ErrConflict
	}
	_, e = tx.Exec(ctx, `INSERT INTO context_review.native_unit_revision(unit_id,revision,expected_revision,request_key,request_sha256,observation) VALUES($1::uuid,$2,$3,$4,$5,$6::jsonb)`, id, current+1, current, key, digest, raw)
	if e != nil {
		return zero, unitStoreError(e)
	}
	originals := map[string]nativereview.Original{}
	for _, original := range o.Originals {
		originals[original.SourceLabel] = original
	}
	for i, c := range o.Contributions {
		original := originals[c.SourceLabel]
		_, e = tx.Exec(ctx, `INSERT INTO context_review.native_contributor(unit_id,revision,ordinal,source_version_id,registration_receipt_id,source_label,native_locator,component_sha256) VALUES($1::uuid,$2,$3,$4::uuid,$5::uuid,$6,$7,$8)`, id, current+1, i, original.SourceVersionID, original.RegistrationReceiptRef, c.SourceLabel, c.NativeLocator, c.ComponentSHA256)
		if e != nil {
			return zero, unitStoreError(e)
		}
	}
	if _, e = tx.Exec(ctx, `UPDATE context_review.native_unit SET current_revision=$2 WHERE unit_id=$1::uuid`, id, current+1); e != nil {
		return zero, unitStoreError(e)
	}
	out, e := readNativeSnapshot(ctx, tx, id, current+1)
	if e != nil {
		return zero, e
	}
	if e = tx.Commit(ctx); e != nil {
		return zero, unitStoreError(e)
	}
	return out, nil
}

// Read reopens one explicit native review revision under current actor/case RLS.
// Inputs: scope/issued UUID/revision. Outputs: metadata snapshot. Effects: read-only SQL.
func (s *NativeReviewStore) Read(ctx context.Context, scope collectionreview.Scope, id string, revision collectionreview.Revision) (nativereview.Snapshot, error) {
	var zero nativereview.Snapshot
	if !nativereview.ValidUUID(id) || revision < 1 {
		return zero, nativereview.ErrInvalid
	}
	units := &ContextCollectionUnits{db: s.db}
	tx, e := units.beginSourceUnits(ctx, scope, true)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	return readNativeSnapshot(ctx, tx, id, revision)
}

// readNativeSnapshot verifies JSON metadata and relational contributor membership on cold reopen.
// Inputs: scoped transaction and exact revision. Outputs: snapshot/error. Effects: SELECT only.
func readNativeSnapshot(ctx context.Context, tx pgx.Tx, id string, revision collectionreview.Revision) (nativereview.Snapshot, error) {
	var out nativereview.Snapshot
	var raw []byte
	e := tx.QueryRow(ctx, `SELECT unit_id::text,revision,observation,created_at FROM context_review.native_unit_revision WHERE unit_id=$1::uuid AND revision=$2`, id, revision).Scan(&out.UnitID, &out.Revision, &raw, &out.CreatedAt)
	if e != nil {
		return out, unitStoreError(e)
	}
	if json.Unmarshal(raw, &out.Observation) != nil || nativereview.ValidateObservation(out.Observation) != nil {
		return out, collectionreview.ErrUnavailable
	}
	rows, e := tx.Query(ctx, `SELECT ordinal,source_version_id::text,registration_receipt_id::text,source_label,native_locator,component_sha256 FROM context_review.native_contributor WHERE unit_id=$1::uuid AND revision=$2 ORDER BY ordinal`, id, revision)
	if e != nil {
		return out, unitStoreError(e)
	}
	defer rows.Close()
	originals := map[string]nativereview.Original{}
	for _, o := range out.Observation.Originals {
		originals[o.SourceLabel] = o
	}
	count := 0
	for rows.Next() {
		var ordinal int
		var source, receipt, label, locator, digest string
		if rows.Scan(&ordinal, &source, &receipt, &label, &locator, &digest) != nil || ordinal != count || count >= len(out.Observation.Contributions) {
			return out, collectionreview.ErrUnavailable
		}
		c := out.Observation.Contributions[count]
		o := originals[label]
		if source != o.SourceVersionID || receipt != o.RegistrationReceiptRef || label != c.SourceLabel || locator != c.NativeLocator || digest != c.ComponentSHA256 {
			return out, collectionreview.ErrUnavailable
		}
		count++
	}
	if rows.Err() != nil || count != len(out.Observation.Contributions) {
		return out, collectionreview.ErrUnavailable
	}
	return out, nil
}
