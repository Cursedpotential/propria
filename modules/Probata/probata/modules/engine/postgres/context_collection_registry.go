package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"reflect"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

// ContextCollectionRegistry stores optional review metadata in independent append-only tables.
// Inputs: scoped transaction provider. Outputs: collectionreview.Registry. Effects: SQL only.
// Choose for collection revisions; never mutate historical placement or store source/result bodies.
type ContextCollectionRegistry struct {
	db     SourcePlacementDB
	native *NativeReviewStore
}

var _ collectionreview.Registry = (*ContextCollectionRegistry)(nil)

// NewContextCollectionRegistry constructs a repository without applying its additive migration.
// Inputs: dedicated context_collection_writer pool. Outputs: adapter/error. Effects: none.
func NewContextCollectionRegistry(db SourcePlacementDB) (*ContextCollectionRegistry, error) {
	if db == nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &ContextCollectionRegistry{db: db}, nil
}

// collectionError classifies bounded database errors without disclosing query or connection text.
// Inputs: error. Output: stable public error. Effects: none; uncertain commits remain unavailable.
func collectionError(e error) error {
	if e == nil {
		return nil
	}
	if errors.Is(e, pgx.ErrNoRows) {
		return collectionreview.ErrNotFound
	}
	for _, known := range []error{collectionreview.ErrInvalid, collectionreview.ErrNotFound, collectionreview.ErrConflict, collectionreview.ErrUnavailable, context.Canceled, context.DeadlineExceeded} {
		if errors.Is(e, known) {
			return e
		}
	}
	var p *pgconn.PgError
	if errors.As(e, &p) {
		switch p.Code {
		case "23505", "40001", "40P01":
			return collectionreview.ErrConflict
		case "23514", "22P02":
			return collectionreview.ErrInvalid
		}
	}
	return collectionreview.ErrUnavailable
}

// beginCollection binds RLS identity transaction-locally and bounds server work.
// Inputs: trusted canonical scope and read policy. Outputs: transaction/error. Effects: BEGIN/SET LOCAL.
// Choose for every registry operation, including cold readback; pooled sessions never retain actor scope.
func (s *ContextCollectionRegistry) beginCollection(ctx context.Context, scope collectionreview.Scope, read bool) (pgx.Tx, error) {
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
		return nil, collectionError(e)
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
		return nil, collectionError(e)
	}
	return tx, nil
}

// readCollectionSnapshot decodes one exact historical revision within an actor-scoped transaction.
// Inputs: transaction and explicit ID/revision. Outputs: snapshot. Effects: SELECT only.
func readCollectionSnapshot(ctx context.Context, tx pgx.Tx, id string, revision collectionreview.Revision) (collectionreview.Snapshot, error) {
	var out collectionreview.Snapshot
	var raw []byte
	e := tx.QueryRow(ctx, `SELECT collection_id::text,revision,title,members,created_at FROM context_review.collection_revision WHERE collection_id=$1::uuid AND revision=$2`, id, revision).Scan(&out.CollectionID, &out.Revision, &out.Title, &raw, &out.CreatedAt)
	if e != nil {
		return out, collectionError(e)
	}
	if json.Unmarshal(raw, &out.Members) != nil || collectionreview.ValidateMembers(out.Members) != nil {
		return out, collectionreview.ErrUnavailable
	}
	if e = readNativeCollectionBindings(ctx, tx, out); e != nil {
		return out, e
	}
	return out, nil
}

// Append creates a stable collection or atomically appends a compare-and-swap membership revision.
// Inputs: trusted owner/case and source-authority resolved members. Outputs: exact committed snapshot.
// Effects: metadata transaction only; same key/body replays the original revision after unknown commit.
func (s *ContextCollectionRegistry) Append(ctx context.Context, scope collectionreview.Scope, c collectionreview.Change) (collectionreview.Snapshot, error) {
	var zero collectionreview.Snapshot
	if e := collectionreview.ValidateChange(c); e != nil {
		return zero, e
	}
	if c.Members == nil {
		c.Members = []collectionreview.Member{}
	}
	if c.CollectionID == "" {
		c.CollectionID = uuid.NewSHA1(uuid.NameSpaceURL, []byte("propria:context-collection:v1\x00"+scope.ActorSubjectUID+"\x00"+scope.MatterID+"\x00"+c.IdempotencyKey)).String()
	}
	payload, _ := json.Marshal(c)
	digest := sha256.Sum256(payload)
	fingerprint := hex.EncodeToString(digest[:])
	// Resolve external workflow/receipt authority before holding the collection transaction.
	// SQL identity, revision and every contributor are checked again inside that transaction.
	for _, member := range c.Members {
		if member.Kind != collectionreview.MemberNativeAI {
			continue
		}
		if e := collectionreview.ValidateScope(scope); e != nil {
			return zero, e
		}
		if e := caseidentity.RequireCanonicalWrite(scope.OperatingMode); e != nil {
			return zero, e
		}
		if s.native == nil {
			return zero, collectionreview.ErrUnavailable
		}
		snapshot, e := s.native.Read(ctx, scope, member.UnitID, member.UnitRevision)
		if e != nil {
			return zero, e
		}
		if !collectionreview.EqualMember(nativeCollectionMember(snapshot), member) {
			return zero, collectionreview.ErrConflict
		}
		if e = s.native.checkNativeCollectionOriginals(ctx, scope, snapshot); e != nil {
			return zero, e
		}
	}
	tx, e := s.beginCollection(ctx, scope, false)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	if c.ExpectedRevision == 0 {
		_, e = tx.Exec(ctx, `INSERT INTO context_review.collection(collection_id,actor_subject_uid,matter_id,court_case_id) VALUES($1::uuid,$2,$3::uuid,$4::uuid) ON CONFLICT DO NOTHING`, c.CollectionID, scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID)
		if e != nil {
			return zero, collectionError(e)
		}
	}
	var current collectionreview.Revision
	e = tx.QueryRow(ctx, `SELECT current_revision FROM context_review.collection WHERE collection_id=$1::uuid AND actor_subject_uid=$2 AND matter_id=$3::uuid AND court_case_id=$4::uuid FOR UPDATE`, c.CollectionID, scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID).Scan(&current)
	if e != nil {
		return zero, collectionError(e)
	}
	var replayRevision collectionreview.Revision
	var priorDigest string
	e = tx.QueryRow(ctx, `SELECT revision,request_sha256 FROM context_review.collection_revision WHERE collection_id=$1::uuid AND request_key=$2`, c.CollectionID, c.IdempotencyKey).Scan(&replayRevision, &priorDigest)
	if e == nil {
		if priorDigest != fingerprint {
			return zero, collectionreview.ErrConflict
		}
		for _, member := range c.Members {
			if member.Kind == collectionreview.MemberNativeAI {
				if e = s.verifyNativeCollectionAuthority(ctx, tx, scope, member); e != nil {
					return zero, e
				}
			}
		}
		out, e := readCollectionSnapshot(ctx, tx, c.CollectionID, replayRevision)
		return out, e
	}
	if !errors.Is(e, pgx.ErrNoRows) {
		return zero, collectionError(e)
	}
	if current != c.ExpectedRevision {
		return zero, collectionreview.ErrConflict
	}
	for _, member := range c.Members {
		if member.Kind == collectionreview.MemberNativeAI {
			if e = s.verifyNativeCollectionAuthority(ctx, tx, scope, member); e != nil {
				return zero, e
			}
			continue
		}
		unit, e := readSourceUnitRevision(ctx, tx, member.UnitID, member.UnitRevision)
		if e != nil {
			return zero, e
		}
		expected := unit.Member()
		expected.Kind = member.Kind
		if !collectionreview.EqualMember(expected, member) {
			return zero, collectionreview.ErrConflict
		}
	}
	members, _ := json.Marshal(c.Members)
	_, e = tx.Exec(ctx, `INSERT INTO context_review.collection_revision(collection_id,revision,expected_revision,request_key,request_sha256,title,members) VALUES($1::uuid,$2,$3,$4,$5,$6,$7::jsonb)`, c.CollectionID, current+1, current, c.IdempotencyKey, fingerprint, c.Title, members)
	if e != nil {
		return zero, collectionError(e)
	}
	for ordinal, member := range c.Members {
		if member.Kind != collectionreview.MemberNativeAI {
			continue
		}
		_, e = tx.Exec(ctx, `INSERT INTO context_review.collection_native_member(collection_id,revision,ordinal,native_unit_id,native_revision,observation_sha256) VALUES($1::uuid,$2,$3,$4::uuid,$5,$6)`, c.CollectionID, current+1, ordinal, member.UnitID, member.UnitRevision, member.Native.ObservationSHA256)
		if e != nil {
			return zero, collectionError(e)
		}
	}
	_, e = tx.Exec(ctx, `UPDATE context_review.collection SET current_revision=$2 WHERE collection_id=$1::uuid`, c.CollectionID, current+1)
	if e != nil {
		return zero, collectionError(e)
	}
	out, e := readCollectionSnapshot(ctx, tx, c.CollectionID, current+1)
	if e != nil {
		return zero, e
	}
	if e = tx.Commit(ctx); e != nil {
		return zero, collectionError(e)
	}
	return out, nil
}

// Read reopens an explicit revision with owner/case RLS and no implicit latest selection.
// Inputs: authenticated scope, collection ID and positive revision. Outputs: exact snapshot.
// Effects: bounded read-only transaction; choose for cold reopen and saved review references.
func (s *ContextCollectionRegistry) Read(ctx context.Context, scope collectionreview.Scope, id string, revision collectionreview.Revision) (collectionreview.Snapshot, error) {
	var zero collectionreview.Snapshot
	if _, e := uuid.Parse(id); e != nil || revision < 1 {
		return zero, collectionreview.ErrInvalid
	}
	tx, e := s.beginCollection(ctx, scope, true)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	return readCollectionSnapshot(ctx, tx, id, revision)
}

// RegisterResult binds an actual producer receipt to an exact immutable member subset.
// Inputs: trusted worker receipt and owner scope. Outputs: error. Effects: append-only metadata INSERT.
// No HTTP route exposes this writer; callers must verify actual result bytes/producer attribution first.
func (s *ContextCollectionRegistry) RegisterResult(ctx context.Context, scope collectionreview.Scope, b collectionreview.ResultBinding) error {
	if e := collectionreview.ValidateRegisteredResult(b); e != nil {
		return e
	}
	if b.Native != nil {
		if e := s.preflightNativeResult(ctx, scope, b); e != nil {
			return e
		}
	}
	tx, e := s.beginCollection(ctx, scope, false)
	if e != nil {
		return e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	snapshot, e := readCollectionSnapshot(ctx, tx, b.CollectionID, b.CollectionRevision)
	if e != nil {
		return e
	}
	for _, m := range b.Members {
		found := false
		for _, registered := range snapshot.Members {
			if collectionreview.EqualMember(m, registered) {
				found = true
				break
			}
		}
		if !found {
			return collectionreview.ErrConflict
		}
	}
	if b.Native != nil {
		if e = s.verifyNativeResultTx(ctx, tx, scope, b, snapshot); e != nil {
			return e
		}
	}
	raw, _ := json.Marshal(b)
	key := sha256.Sum256([]byte(b.ResultRef + "\x00" + b.ResultVersion))
	_, e = tx.Exec(ctx, `INSERT INTO context_review.collection_result(collection_id,revision,result_ref,result_version,result_key,binding) VALUES($1::uuid,$2,$3,$4,$5,$6::jsonb) ON CONFLICT DO NOTHING`, b.CollectionID, b.CollectionRevision, b.ResultRef, b.ResultVersion, hex.EncodeToString(key[:]), raw)
	if e != nil {
		return collectionError(e)
	}
	var prior []byte
	e = tx.QueryRow(ctx, `SELECT binding FROM context_review.collection_result WHERE collection_id=$1::uuid AND revision=$2 AND result_ref=$3 AND result_version=$4`, b.CollectionID, b.CollectionRevision, b.ResultRef, b.ResultVersion).Scan(&prior)
	var stored collectionreview.ResultBinding
	if e != nil {
		return collectionError(e)
	}
	if json.Unmarshal(prior, &stored) != nil || !reflect.DeepEqual(stored, b) {
		return collectionreview.ErrConflict
	}
	return collectionError(tx.Commit(ctx))
}

// ResolveResult resolves only an exact registered result under the actor's collection revision.
// Inputs: authenticated scope and immutable result selection. Outputs: authoritative metadata.
// Effects: read-only SQL; file opening remains inside the worker Activity boundary.
func (s *ContextCollectionRegistry) ResolveResult(ctx context.Context, scope collectionreview.Scope, p collectionreview.ResultSelection) (collectionreview.ResultBinding, error) {
	var out collectionreview.ResultBinding
	if !collectionreview.ValidSelection(p) {
		return out, collectionreview.ErrInvalid
	}
	tx, e := s.beginCollection(ctx, scope, true)
	if e != nil {
		return out, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	var raw []byte
	e = tx.QueryRow(ctx, `SELECT binding FROM context_review.collection_result WHERE collection_id=$1::uuid AND revision=$2 AND result_ref=$3 AND result_version=$4`, p.CollectionID, p.CollectionRevision, p.ResultRef, p.ResultVersion).Scan(&raw)
	if e != nil {
		return out, collectionError(e)
	}
	if json.Unmarshal(raw, &out) != nil {
		return out, collectionreview.ErrUnavailable
	}
	if e = collectionreview.ValidateRegisteredResult(out); e != nil {
		return out, collectionreview.ErrUnavailable
	}
	if out.Native != nil {
		if out.CollectionID != p.CollectionID || out.CollectionRevision != p.CollectionRevision || out.ResultRef != p.ResultRef || out.ResultVersion != p.ResultVersion {
			return out, collectionreview.ErrConflict
		}
		snapshot, e := readCollectionSnapshot(ctx, tx, p.CollectionID, p.CollectionRevision)
		if e != nil {
			return out, e
		}
		if e = s.verifyNativeResultTx(ctx, tx, scope, out, snapshot); e != nil {
			return out, e
		}
	}
	return out, nil
}
