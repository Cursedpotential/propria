// Package postgres persists actor-scoped logical source-unit metadata in append-only context_review tables.
// Inputs: authenticated scope, verified registration receipt and workflow-derived producer pins. Outputs: immutable unit revisions.
// Effects: bounded SQL reads/writes only; never changes historical source rows or source bytes.
package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"strings"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

// ContextCollectionUnits stores new logical document-unit IDs separately from source/version IDs.
// Inputs: dedicated context_collection_writer transaction provider. Outputs: collectionreview.SourceUnitStore.
// Effects: SQL metadata only; choose for source-unit enrollment/revision and exact collection selections.
type ContextCollectionUnits struct{ db SourcePlacementDB }

var _ collectionreview.SourceUnitStore = (*ContextCollectionUnits)(nil)

// NewContextCollectionUnits constructs the source-unit adapter without applying DDL or opening a connection.
// Inputs: dedicated least-privilege writer pool. Outputs: adapter or unavailable error. Effects: none.
func NewContextCollectionUnits(db SourcePlacementDB) (*ContextCollectionUnits, error) {
	if db == nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &ContextCollectionUnits{db: db}, nil
}

// unitStoreError classifies database failures without exposing SQL or connection details.
// Inputs: SQL error. Outputs: stable domain error. Effects: none; uncertain commits stay unavailable.
func unitStoreError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, pgx.ErrNoRows) {
		return collectionreview.ErrNotFound
	}
	for _, known := range []error{collectionreview.ErrInvalid, collectionreview.ErrNotFound, collectionreview.ErrConflict, collectionreview.ErrUnavailable, context.Canceled, context.DeadlineExceeded} {
		if errors.Is(err, known) {
			return err
		}
	}
	var p *pgconn.PgError
	if errors.As(err, &p) {
		switch p.Code {
		case "23505", "40001", "40P01":
			return collectionreview.ErrConflict
		case "23514", "22P02":
			return collectionreview.ErrInvalid
		}
	}
	return collectionreview.ErrUnavailable
}

// beginSourceUnits binds canonical actor/case RLS settings and verifies the dedicated writer role.
// Inputs: owner scope and read/write intent. Outputs: transaction/error. Effects: transaction-local settings only.
func (s *ContextCollectionUnits) beginSourceUnits(ctx context.Context, scope collectionreview.Scope, read bool) (pgx.Tx, error) {
	if e := collectionreview.ValidateScope(scope); e != nil {
		return nil, e
	}
	if !read {
		if e := caseidentity.RequireCanonicalWrite(scope.OperatingMode); e != nil {
			return nil, e
		}
	}
	opts := pgx.TxOptions{}
	if read {
		opts.AccessMode = pgx.ReadOnly
		opts.IsoLevel = pgx.RepeatableRead
	}
	tx, e := s.db.BeginTx(ctx, opts)
	if e != nil {
		return nil, unitStoreError(e)
	}
	var admitted bool
	e = tx.QueryRow(ctx, `SELECT pg_has_role(current_user,'context_collection_writer','USAGE') AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreatedb AND NOT rolcreaterole FROM pg_roles WHERE rolname=current_user`).Scan(&admitted)
	if e != nil || !admitted {
		_ = tx.Rollback(ctx)
		return nil, collectionreview.ErrUnavailable
	}
	_, e = tx.Exec(ctx, `SELECT set_config('context_review.actor',$1,true),set_config('context_review.matter',$2,true),set_config('context_review.court',$3,true),set_config('statement_timeout','5000',true),set_config('lock_timeout','2000',true)`, scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID)
	if e != nil {
		_ = tx.Rollback(ctx)
		return nil, unitStoreError(e)
	}
	return tx, nil
}

type unitRegistrationRow struct{ sourceRef, workflow, format, matter, court string }

// verifyUnitRegistration checks the supplied handle against the exact successful native registration receipt and scope.
// Inputs: transaction, trusted scope and registration. Outputs: verified source coordinates. Effects: read-only SQL.
func verifyUnitRegistration(ctx context.Context, tx pgx.Tx, scope collectionreview.Scope, r collectionreview.SourceRegistration) (unitRegistrationRow, error) {
	var out unitRegistrationRow
	versionID, e := uuid.Parse(r.SourceVersionRef)
	if e != nil {
		return out, collectionreview.ErrInvalid
	}
	receiptID, e := uuid.Parse(r.RegistrationReceiptRef)
	if e != nil {
		return out, collectionreview.ErrInvalid
	}
	e = tx.QueryRow(ctx, `SELECT s.source_key,v.workflow_id,v.declared_format,v.matter_id::text,v.court_case_id::text
	FROM context.source_version v JOIN context.source s ON s.id=v.source_id
	JOIN context.source_metadata m ON m.source_version_id=v.id AND m.metadata_class='record_native' AND m.extractor_id='context-source-registration'
	JOIN context.activity_receipt ar ON ar.id=m.extraction_activity_receipt_id AND ar.status='success'
	JOIN context.activity_execution ae ON ae.id=ar.activity_execution_id AND ae.source_version_id=v.id
	WHERE v.id=$1::uuid AND ar.id=$2::uuid AND ae.workflow_id=$3 AND v.workflow_id=$3
	AND ae.activity_name='context_register_source_activity'
	AND ar.result_ref->>'ref_kind'='source_version' AND ar.result_ref->>'ref_id'=v.id::text
	AND m.metadata->>'workflow_id'=v.workflow_id AND m.metadata->>'source_ref'=s.source_key
	AND m.metadata->>'declared_format'=v.declared_format AND v.declared_format IN ('plain_text','markdown')
	AND m.metadata->>'source_kind' IN ('narrative','document','ai_derived_document')
	AND v.matter_id=$4::uuid AND v.court_case_id=$5::uuid
	AND m.metadata->>'matter_id'=$4::uuid::text AND m.metadata->>'court_case_id'=$5::uuid::text
	AND m.metadata->>'request_id'=v.submission_idempotency_key`, versionID, receiptID, r.SourceWorkflowID, scope.MatterID, scope.CourtCaseID).Scan(&out.sourceRef, &out.workflow, &out.format, &out.matter, &out.court)
	if errors.Is(e, pgx.ErrNoRows) {
		return out, collectionreview.ErrUnsupportedSourceUnit
	}
	if e != nil {
		return out, unitStoreError(e)
	}
	if out.sourceRef != r.SourceRef || out.workflow != r.SourceWorkflowID || out.matter != scope.MatterID || out.court != scope.CourtCaseID {
		return out, collectionreview.ErrNotFound
	}
	return out, nil
}

// EnsureSourceUnit mints one new logical UUID per actual registration and appends preserved revisions of observed producer pins.
// Inputs: owner scope, verified registration, expected unit revision, key and trusted pins. Outputs: exact unit revision.
// Effects: append-only source-unit metadata transaction; expected zero enrolls before processing is complete.
func (s *ContextCollectionUnits) EnsureSourceUnit(ctx context.Context, scope collectionreview.Scope, r collectionreview.SourceRegistration, expected collectionreview.Revision, key string, pins collectionreview.SourceUnitPins) (collectionreview.SourceUnit, error) {
	var zero collectionreview.SourceUnit
	var out collectionreview.SourceUnit
	if e := collectionreview.ValidateSourceRegistration(r); e != nil {
		return zero, e
	}
	if collectionreview.ValidateSourceUnitRequest(expected, key, pins) != nil {
		return zero, collectionreview.ErrInvalid
	}
	tx, e := s.beginSourceUnits(ctx, scope, false)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	registered, e := verifyUnitRegistration(ctx, tx, scope, r)
	if e != nil {
		return zero, e
	}
	versionID, _ := uuid.Parse(r.SourceVersionRef)
	// A transaction-scoped advisory lock serializes enrollment without UPDATE privilege on historical source rows.
	if _, e = tx.Exec(ctx, `SELECT pg_advisory_xact_lock(hashtextextended($1,0))`, r.SourceVersionRef); e != nil {
		return zero, unitStoreError(e)
	}
	var unitID string
	var current collectionreview.Revision
	e = tx.QueryRow(ctx, `SELECT unit_id::text,current_revision FROM context_review.source_unit WHERE source_version_id=$1::uuid FOR UPDATE`, versionID).Scan(&unitID, &current)
	if errors.Is(e, pgx.ErrNoRows) {
		if expected != 0 {
			return zero, collectionreview.ErrConflict
		}
		newID := uuid.NewString()
		generation, support := nullablePin(pins.Generation), nullablePin(pins.SupportRef)
		digest := unitRequestDigest(r, expected, pins)
		_, e = tx.Exec(ctx, `INSERT INTO context_review.source_unit(unit_id,actor_subject_uid,matter_id,court_case_id,source_version_id,source_workflow_id,source_ref,registration_receipt_id,declared_format,current_revision) VALUES($1::uuid,$2,$3::uuid,$4::uuid,$5::uuid,$6,$7,$8::uuid,$9,1)`, newID, scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID, versionID, r.SourceWorkflowID, r.SourceRef, r.RegistrationReceiptRef, registered.format)
		if e != nil {
			return zero, unitStoreError(e)
		}
		_, e = tx.Exec(ctx, `INSERT INTO context_review.source_unit_revision(unit_id,revision,expected_revision,request_key,request_sha256,generation_ref,support_ref) VALUES($1::uuid,1,0,$2,$3,$4,$5)`, newID, key, digest, generation, support)
		if e != nil {
			return zero, unitStoreError(e)
		}
		out, e = readSourceUnitRevision(ctx, tx, newID, 1)
		if e != nil {
			return zero, e
		}
		if e = tx.Commit(ctx); e != nil {
			return zero, unitStoreError(e)
		}
		return out, nil
	}
	if e != nil {
		return zero, unitStoreError(e)
	}
	var stored collectionreview.SourceRegistration
	var format string
	e = tx.QueryRow(ctx, `SELECT source_workflow_id,source_ref,source_version_id::text,registration_receipt_id::text,declared_format FROM context_review.source_unit WHERE unit_id=$1::uuid AND actor_subject_uid=$2 AND matter_id=$3::uuid AND court_case_id=$4::uuid`, unitID, scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID).Scan(&stored.SourceWorkflowID, &stored.SourceRef, &stored.SourceVersionRef, &stored.RegistrationReceiptRef, &format)
	if e != nil {
		return zero, unitStoreError(e)
	}
	if !sourceUnitRegistrationEqual(stored, r) || format != registered.format {
		return zero, collectionreview.ErrConflict
	}
	digest := unitRequestDigest(r, expected, pins)
	var replayRev collectionreview.Revision
	var replayExpected collectionreview.Revision
	e = tx.QueryRow(ctx, `SELECT revision,expected_revision FROM context_review.source_unit_revision WHERE unit_id=$1::uuid AND request_key=$2`, unitID, key).Scan(&replayRev, &replayExpected)
	if e == nil {
		// Producer observations can advance after a lost acknowledgement. The client
		// request identifies registration + expected revision, not those observed pins.
		if replayExpected != expected {
			return zero, collectionreview.ErrConflict
		}
		out, e = readSourceUnitRevision(ctx, tx, unitID, replayRev)
		return out, e
	}
	if !errors.Is(e, pgx.ErrNoRows) {
		return zero, unitStoreError(e)
	}
	if expected == 0 || expected != current {
		return zero, collectionreview.ErrConflict
	}
	var priorGeneration, priorSupport *string
	e = tx.QueryRow(ctx, `SELECT generation_ref,support_ref FROM context_review.source_unit_revision WHERE unit_id=$1::uuid AND revision=$2`, unitID, current).Scan(&priorGeneration, &priorSupport)
	if e != nil {
		return zero, unitStoreError(e)
	}
	if !preservesKnownPin(priorGeneration, pins.Generation) || !preservesKnownPin(priorSupport, pins.SupportRef) {
		return zero, collectionreview.ErrConflict
	}
	_, e = tx.Exec(ctx, `INSERT INTO context_review.source_unit_revision(unit_id,revision,expected_revision,request_key,request_sha256,generation_ref,support_ref) VALUES($1::uuid,$2,$3,$4,$5,$6,$7)`, unitID, current+1, current, key, digest, nullablePin(pins.Generation), nullablePin(pins.SupportRef))
	if e != nil {
		return zero, unitStoreError(e)
	}
	_, e = tx.Exec(ctx, `UPDATE context_review.source_unit SET current_revision=$2 WHERE unit_id=$1::uuid`, unitID, current+1)
	if e != nil {
		return zero, unitStoreError(e)
	}
	out, e = readSourceUnitRevision(ctx, tx, unitID, current+1)
	if e != nil {
		return zero, e
	}
	if e = tx.Commit(ctx); e != nil {
		return zero, unitStoreError(e)
	}
	return out, nil
}

// ReadSourceUnit opens one explicit actor-owned unit revision without selecting the latest implicitly.
// Inputs: owner scope, minted unit ID and positive revision. Outputs: immutable metadata snapshot. Effects: read-only SQL.
func (s *ContextCollectionUnits) ReadSourceUnit(ctx context.Context, scope collectionreview.Scope, id string, revision collectionreview.Revision) (collectionreview.SourceUnit, error) {
	var zero collectionreview.SourceUnit
	if _, e := uuid.Parse(id); e != nil || revision < 1 {
		return zero, collectionreview.ErrInvalid
	}
	tx, e := s.beginSourceUnits(ctx, scope, true)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	return readSourceUnitRevision(ctx, tx, id, revision)
}

// readSourceUnitRevision assembles one source unit and exact revision inside its caller transaction.
// Inputs: transaction, unit ID and revision. Outputs: snapshot. Effects: SELECT only.
func readSourceUnitRevision(ctx context.Context, tx pgx.Tx, id string, revision collectionreview.Revision) (collectionreview.SourceUnit, error) {
	var out collectionreview.SourceUnit
	var generation, support *string
	e := tx.QueryRow(ctx, `SELECT u.unit_id::text,r.revision,u.source_workflow_id,u.source_ref,u.source_version_id::text,u.registration_receipt_id::text,u.declared_format,r.generation_ref,r.support_ref,r.created_at FROM context_review.source_unit u JOIN context_review.source_unit_revision r ON r.unit_id=u.unit_id WHERE u.unit_id=$1::uuid AND r.revision=$2`, id, revision).Scan(&out.UnitID, &out.Revision, &out.SourceWorkflowID, &out.SourceRef, &out.SourceVersionRef, &out.RegistrationReceiptRef, &out.DeclaredFormat, &generation, &support, &out.CreatedAt)
	if e != nil {
		return out, unitStoreError(e)
	}
	if generation != nil {
		out.Generation = *generation
	}
	if support != nil {
		out.SupportRef = *support
	}
	out.SourceVersionID = out.SourceVersionRef // Selected from context_review.source_unit.source_version_id, whose registration was verified.
	if collectionreview.ValidateSourceUnit(out) != nil {
		return collectionreview.SourceUnit{}, collectionreview.ErrUnavailable
	}
	return out, nil
}

// unitRequestDigest records the registration and producer observation used to create a revision.
// Replay compares the verified registration and expected revision, since observations may advance.
// Inputs: verified source registration, expected revision and producer pins. Outputs: lowercase SHA-256.
// Effects: none; raw source content is never included.
func unitRequestDigest(r collectionreview.SourceRegistration, expected collectionreview.Revision, p collectionreview.SourceUnitPins) string {
	raw, _ := json.Marshal(struct {
		Source   collectionreview.SourceRegistration
		Expected collectionreview.Revision
		Pins     collectionreview.SourceUnitPins
	}{r, expected, p})
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

// nullablePin maps absent producer references to SQL NULL while preserving exact nonempty refs.
// Inputs: workflow pin. Outputs: SQL argument. Effects: none.
func nullablePin(v string) any {
	if v == "" {
		return nil
	}
	return v
}

// preservesKnownPin permits new observations in new revisions but rejects erasing a known pin.
// Earlier revisions retain their exact original generation and support references.
// Inputs: prior nullable pin and current trusted pin. Outputs: whether append-only progression is valid. Effects: none.
func preservesKnownPin(old *string, next string) bool { return old == nil || next != "" }

// sourceUnitRegistrationEqual compares exact registration references without normalization.
// Inputs: caller and persisted references. Outputs: equality. Effects: none.
func sourceUnitRegistrationEqual(a, b collectionreview.SourceRegistration) bool {
	return strings.Join([]string{a.SourceWorkflowID, a.SourceRef, a.SourceVersionRef, a.RegistrationReceiptRef}, "\x00") == strings.Join([]string{b.SourceWorkflowID, b.SourceRef, b.SourceVersionRef, b.RegistrationReceiptRef}, "\x00")
}

// ResolveMembers reopens exact issued unit revisions from the authenticated metadata registry.
// Inputs: original workflow handles, issued unit IDs and explicit revisions. Outputs: exact members.
// Effects: bounded database reads only; unsupported/unregistered native units cannot become membership.
func (s *ContextCollectionUnits) ResolveMembers(ctx context.Context, scope collectionreview.Scope, selections []collectionreview.Selection) ([]collectionreview.Member, error) {
	if len(selections) > 200 {
		return nil, collectionreview.ErrInvalid
	}
	out := make([]collectionreview.Member, 0, len(selections))
	for _, p := range selections {
		if p.Kind != "" && p.Kind != collectionreview.MemberDocument {
			return nil, collectionreview.ErrInvalid
		}
		u, e := s.ReadSourceUnit(ctx, scope, p.UnitID, p.UnitRevision)
		if e != nil {
			return nil, e
		}
		if p.SourceHandle != u.SourceWorkflowID {
			return nil, collectionreview.ErrNotFound
		}
		member := u.Member()
		member.Kind = p.Kind
		out = append(out, member)
	}
	if e := collectionreview.ValidateMembers(out); e != nil {
		return nil, e
	}
	return out, nil
}
