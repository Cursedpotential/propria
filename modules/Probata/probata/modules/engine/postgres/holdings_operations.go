// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
// Holdings operational persistence only; no database connection creation or automatic DDL.
package postgres

import (
	"context"
	"encoding/json"
	"errors"
	"time"

	"github.com/Cursedpotential/probata/engine/holdingsops"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

// HoldingsOperationStore reuses the existing operational DB injection and pgx transactions.
type HoldingsOperationStore struct{ db DB }

var _ holdingsops.Store = (*HoldingsOperationStore)(nil)

func NewHoldingsOperationStore(db DB) (*HoldingsOperationStore, error) {
	if db == nil {
		return nil, holdingsops.ErrUnavailable
	}
	return &HoldingsOperationStore{db: db}, nil
}
func holdingsError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, context.Canceled) || errors.Is(err, context.DeadlineExceeded) {
		return err
	}
	if errors.Is(err, pgx.ErrNoRows) {
		return holdingsops.ErrNotFound
	}
	var pe *pgconn.PgError
	if errors.As(err, &pe) {
		switch pe.Code {
		case "23505":
			return holdingsops.ErrConflict
		case "40001", "40P01":
			return holdingsops.ErrUnavailable
		case "23514", "22023":
			return holdingsops.ErrInvalid
		}
	}
	return holdingsops.ErrUnavailable
}
func holdingsRollback(ctx context.Context, tx pgx.Tx) {
	cleanup, cancel := context.WithTimeout(context.WithoutCancel(ctx), 5*time.Second)
	defer cancel()
	_ = tx.Rollback(cleanup)
}
func holdingsJSON(value any) ([]byte, error) {
	raw, e := json.Marshal(value)
	if e != nil || len(raw) > holdingsops.MaxPayload {
		return nil, holdingsops.ErrInvalid
	}
	return raw, nil
}
func holdingsEqual(a, b any) bool {
	x, e := holdingsJSON(a)
	if e != nil {
		return false
	}
	y, e := holdingsJSON(b)
	return e == nil && string(x) == string(y)
}
func readHoldingsOperation(row pgx.Row) (holdingsops.Operation, error) {
	var op holdingsops.Operation
	var raw []byte
	if e := row.Scan(&raw, &op.DispatchPending, &op.DispatchVersion); e != nil {
		return op, holdingsError(e)
	}
	pending, version := op.DispatchPending, op.DispatchVersion
	if len(raw) > holdingsops.MaxPayload || json.Unmarshal(raw, &op) != nil {
		return op, holdingsops.ErrUnavailable
	}
	op.DispatchPending, op.DispatchVersion = pending, version
	return op, nil
}

const holdingsOperationSelect = `SELECT payload,dispatch_pending,dispatch_version FROM intake.holdings_operation
 WHERE operation_id=$1::uuid AND owner_subject=$2 AND producer=$3`

// Reserve commits the first immutable intent or returns the exact existing replay record.
func (s *HoldingsOperationStore) Reserve(ctx context.Context, candidate holdingsops.Operation) (holdingsops.Operation, error) {
	raw, e := holdingsJSON(candidate)
	if e != nil {
		return holdingsops.Operation{}, e
	}
	tx, e := s.db.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.Serializable})
	if e != nil {
		return holdingsops.Operation{}, holdingsError(e)
	}
	defer holdingsRollback(ctx, tx)
	_, e = tx.Exec(ctx, `INSERT INTO intake.holdings_operation
 (operation_id,owner_subject,producer,client_operation_id,fingerprint,revision,effect_state,payload,dispatch_pending,dispatch_version,created_at,updated_at)
 VALUES($1::uuid,$2,$3,$4::uuid,$5,1,'reserved',$6::jsonb,false,0,($6::jsonb->>'created_at')::timestamptz,($6::jsonb->>'updated_at')::timestamptz)
 ON CONFLICT(owner_subject,producer,client_operation_id) DO NOTHING`,
		candidate.OperationID, candidate.Scope.Owner, candidate.Scope.Producer, candidate.Intent.ClientOperationID, candidate.Fingerprint, raw)
	if e != nil {
		return holdingsops.Operation{}, holdingsError(e)
	}
	stored, e := readHoldingsOperation(tx.QueryRow(ctx, `SELECT payload,dispatch_pending,dispatch_version FROM intake.holdings_operation
 WHERE owner_subject=$1 AND producer=$2 AND client_operation_id=$3::uuid FOR UPDATE`,
		candidate.Scope.Owner, candidate.Scope.Producer, candidate.Intent.ClientOperationID))
	if e != nil {
		return holdingsops.Operation{}, e
	}
	if stored.Fingerprint != candidate.Fingerprint || stored.Scope != candidate.Scope || !holdingsEqual(stored.Intent, candidate.Intent) {
		return holdingsops.Operation{}, holdingsops.ErrConflict
	}
	if e = tx.Commit(ctx); e != nil {
		return holdingsops.Operation{}, holdingsError(e)
	}
	return stored, nil
}
func (s *HoldingsOperationStore) Read(ctx context.Context, scope holdingsops.Scope, id string) (holdingsops.Operation, error) {
	return readHoldingsOperation(s.db.QueryRow(ctx, holdingsOperationSelect, id, scope.Owner, scope.Producer))
}

// ReadByClient uses the existing scoped replay key; recovery does not reserve or dispatch work.
func (s *HoldingsOperationStore) ReadByClient(ctx context.Context, scope holdingsops.Scope, clientOperationID string) (holdingsops.Operation, error) {
	return readHoldingsOperation(s.db.QueryRow(ctx, `SELECT payload,dispatch_pending,dispatch_version FROM intake.holdings_operation
 WHERE owner_subject=$1 AND producer=$2 AND client_operation_id=$3::uuid`, scope.Owner, scope.Producer, clientOperationID))
}

type holdingsImmutable struct {
	ID          string
	Scope       holdingsops.Scope
	Fingerprint string
	Intent      holdingsops.Intent
	CreatedAt   time.Time
}

func immutableHoldings(op holdingsops.Operation) holdingsImmutable {
	return holdingsImmutable{op.OperationID, op.Scope, op.Fingerprint, op.Intent, op.CreatedAt}
}
func holdingsMemberKey(event holdingsops.Event) string {
	if event.Verification.MemberRef != "" {
		return event.Verification.MemberRef
	}
	return "single_object"
}

// Mutate locks one owner/producer operation, appends immutable events, checks stored member evidence,
// and commits the revision atomically. The local transition is never automatically retried.
func (s *HoldingsOperationStore) Mutate(ctx context.Context, scope holdingsops.Scope, id string, change holdingsops.Mutation) (holdingsops.Operation, error) {
	if change == nil {
		return holdingsops.Operation{}, holdingsops.ErrInvalid
	}
	tx, e := s.db.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.Serializable})
	if e != nil {
		return holdingsops.Operation{}, holdingsError(e)
	}
	defer holdingsRollback(ctx, tx)
	current, e := readHoldingsOperation(tx.QueryRow(ctx, holdingsOperationSelect+" FOR UPDATE", id, scope.Owner, scope.Producer))
	if e != nil {
		return holdingsops.Operation{}, e
	}
	before, e := holdingsJSON(current)
	if e != nil {
		return holdingsops.Operation{}, e
	}
	immutable, e := holdingsJSON(immutableHoldings(current))
	if e != nil {
		return holdingsops.Operation{}, e
	}
	priorRevision, priorSequence, dispatchVersion := current.Revision, current.LastEventSequence, current.DispatchVersion
	next, events, e := change(current)
	if e != nil {
		return holdingsops.Operation{}, e
	}
	afterImmutable, e := holdingsJSON(immutableHoldings(next))
	if e != nil || string(immutable) != string(afterImmutable) {
		return holdingsops.Operation{}, holdingsops.ErrConflict
	}
	if next.Revision == priorRevision && len(events) == 0 {
		after, e := holdingsJSON(next)
		if e != nil || string(before) != string(after) {
			return holdingsops.Operation{}, holdingsops.ErrConflict
		}
		if e = tx.Commit(ctx); e != nil {
			return holdingsops.Operation{}, holdingsError(e)
		}
		return next, nil
	}
	if next.Revision != priorRevision+1 || len(events) > holdingsops.MaxEvents || next.LastEventSequence != priorSequence+int64(len(events)) {
		return holdingsops.Operation{}, holdingsops.ErrConflict
	}
	for i, event := range events {
		if event.OperationID != id || event.Fingerprint != next.Fingerprint || event.Event.Sequence != priorSequence+int64(i)+1 || event.Publication.Revision != 1 ||
			event.Publication.Normalization != nil || event.Publication.Import != nil || event.Publication.Projection != nil {
			return holdingsops.Operation{}, holdingsops.ErrConflict
		}
		digest, e := holdingsops.HashJSON(event.Event)
		if e != nil || digest != event.EventDigest {
			return holdingsops.Operation{}, holdingsops.ErrConflict
		}
		body, e := holdingsJSON(event.Event)
		if e != nil {
			return holdingsops.Operation{}, e
		}
		publication, e := holdingsJSON(event.Publication)
		if e != nil {
			return holdingsops.Operation{}, e
		}
		_, e = tx.Exec(ctx, `INSERT INTO intake.holdings_operation_event
 (operation_id,event_sequence,step_id,event_kind,member_key,event_digest,event_payload,observed_at,publication_revision,publication,publication_pending,created_at,updated_at)
 VALUES($1::uuid,$2,$3,$4,$5,$6,$7::jsonb,($7::jsonb->>'observed_at')::timestamptz,1,$8::jsonb,true,($8::jsonb->>'updated_at')::timestamptz,($8::jsonb->>'updated_at')::timestamptz)`,
			id, event.Event.Sequence, event.Event.StepID, event.Event.Kind, holdingsMemberKey(event.Event), event.EventDigest, body, publication)
		if e != nil {
			return holdingsops.Operation{}, holdingsError(e)
		}
	}
	// A complete copy stage must have actual committed destination results, not only caller counts.
	// The unique member key forbids a second conflicting present/removed result for one manifest member.
	if next.ActiveStep >= 0 {
		if next.ActiveStep >= len(next.Intent.Steps) || next.ActiveStep >= len(next.Steps) {
			return holdingsops.Operation{}, holdingsops.ErrInvalid
		}
		step := next.Intent.Steps[next.ActiveStep]
		progress := &next.Steps[next.ActiveStep]
		var count int64
		e = tx.QueryRow(ctx, `SELECT count(DISTINCT member_key) FROM intake.holdings_operation_event
 WHERE operation_id=$1::uuid AND step_id=$2 AND event_kind=$3`,
			id, step.StepID, holdingsops.RequiredEventKind(step)).Scan(&count)
		if e != nil {
			return holdingsops.Operation{}, holdingsError(e)
		}
		progress.VerifiedResultCount = count
		if progress.Coverage.VerifiedMembers != count || count > step.ExpectedMembers ||
			(progress.Complete && count != step.ExpectedMembers) {
			return holdingsops.Operation{}, holdingsops.ErrConflict
		}
		// Replacing an existing B2 key must also retire the exact predecessor in catalog history.
		if progress.Complete && step.Target == "destination" && holdingsops.RequiredEventKind(step) == "present" && next.Intent.Destination.Provider == "b2" && next.Intent.Destination.Expected.State == "exact" {
			priorRemoved := false
			for i := 0; i < next.ActiveStep; i++ {
				old := next.Intent.Steps[i]
				if old.Target == "destination" && holdingsops.RequiredEventKind(old) == "removed" && next.Steps[i].Complete {
					priorRemoved = true
				}
			}
			if !priorRemoved {
				var retired int64
				e = tx.QueryRow(ctx, `SELECT count(*) FROM intake.holdings_operation_event
 WHERE operation_id=$1::uuid AND step_id=$2 AND event_kind='removed'
 AND event_payload->'verification'->>'removal'='verified_superseded'
 AND event_payload->'before'->>'native_id'=$3`, id, step.StepID, next.Intent.Destination.Expected.Object.NativeID).Scan(&retired)
				if e != nil {
					return holdingsops.Operation{}, holdingsError(e)
				}
				if retired != 1 {
					return holdingsops.Operation{}, holdingsops.ErrConflict
				}
			}
		}
	}
	raw, e := holdingsJSON(next)
	if e != nil {
		return holdingsops.Operation{}, e
	}
	tag, e := tx.Exec(ctx, `UPDATE intake.holdings_operation SET
 revision=$4,effect_state=$5,payload=$6::jsonb,dispatch_pending=true,dispatch_version=dispatch_version+1,updated_at=($6::jsonb->>'updated_at')::timestamptz
 WHERE operation_id=$1::uuid AND owner_subject=$2 AND producer=$3 AND revision=$7`,
		id, scope.Owner, scope.Producer, next.Revision, next.EffectState, raw, priorRevision)
	if e != nil {
		return holdingsops.Operation{}, holdingsError(e)
	}
	if tag.RowsAffected() != 1 {
		return holdingsops.Operation{}, holdingsops.ErrConflict
	}
	if e = tx.Commit(ctx); e != nil {
		return holdingsops.Operation{}, holdingsError(e)
	}
	next.DispatchPending, next.DispatchVersion = true, dispatchVersion+1
	return next, nil
}

func readHoldingsEvent(row pgx.Row) (holdingsops.RecordedEvent, error) {
	var event holdingsops.RecordedEvent
	var body, publication []byte
	if e := row.Scan(&event.OperationID, &event.Fingerprint, &event.EventDigest, &body, &publication); e != nil {
		return event, holdingsError(e)
	}
	if len(body) > holdingsops.MaxPayload || len(publication) > holdingsops.MaxPayload ||
		json.Unmarshal(body, &event.Event) != nil || json.Unmarshal(publication, &event.Publication) != nil {
		return event, holdingsops.ErrUnavailable
	}
	digest, e := holdingsops.HashJSON(event.Event)
	if e != nil || digest != event.EventDigest {
		return event, holdingsops.ErrUnavailable
	}
	return event, nil
}

const holdingsEventsSelect = `SELECT e.operation_id::text,o.fingerprint,e.event_digest,e.event_payload,e.publication
 FROM intake.holdings_operation_event e JOIN intake.holdings_operation o USING(operation_id)
 WHERE e.operation_id=$1::uuid AND o.owner_subject=$2 AND o.producer=$3`

func (s *HoldingsOperationStore) Events(ctx context.Context, scope holdingsops.Scope, id string, after int64, limit int) ([]holdingsops.RecordedEvent, error) {
	if after < 0 || limit < 1 || limit > holdingsops.MaxEvents {
		return nil, holdingsops.ErrInvalid
	}
	rows, e := s.db.Query(ctx, holdingsEventsSelect+" AND e.event_sequence>$4 ORDER BY e.event_sequence LIMIT $5", id, scope.Owner, scope.Producer, after, limit)
	if e != nil {
		return nil, holdingsError(e)
	}
	defer rows.Close()
	result := []holdingsops.RecordedEvent{}
	for rows.Next() {
		event, e := readHoldingsEvent(rows)
		if e != nil {
			return nil, e
		}
		result = append(result, event)
	}
	if e = rows.Err(); e != nil {
		return nil, holdingsError(e)
	}
	return result, nil
}

// MutatePublication advances independent checkpoints without changing the effect revision.
// Existing normalized bytes/import receipts/projection receipts cannot be overwritten.
func (s *HoldingsOperationStore) MutatePublication(ctx context.Context, scope holdingsops.Scope, id string, sequence int64, change holdingsops.PublicationMutation) (holdingsops.RecordedEvent, error) {
	if change == nil || sequence < 1 {
		return holdingsops.RecordedEvent{}, holdingsops.ErrInvalid
	}
	tx, e := s.db.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.Serializable})
	if e != nil {
		return holdingsops.RecordedEvent{}, holdingsError(e)
	}
	defer holdingsRollback(ctx, tx)
	event, e := readHoldingsEvent(tx.QueryRow(ctx, holdingsEventsSelect+" AND e.event_sequence=$4 FOR UPDATE OF e", id, scope.Owner, scope.Producer, sequence))
	if e != nil {
		return holdingsops.RecordedEvent{}, e
	}
	previous := event.Publication
	next, e := change(event)
	if e != nil {
		return holdingsops.RecordedEvent{}, e
	}
	if holdingsEqual(previous, next) {
		if e = tx.Commit(ctx); e != nil {
			return holdingsops.RecordedEvent{}, holdingsError(e)
		}
		return event, nil
	}
	if next.Revision != previous.Revision+1 ||
		(previous.Normalization != nil && !holdingsEqual(previous.Normalization, next.Normalization)) ||
		(previous.Import != nil && !holdingsEqual(previous.Import, next.Import)) ||
		(previous.Projection != nil && !holdingsEqual(previous.Projection, next.Projection)) ||
		(next.Import != nil && next.Normalization == nil) || (next.Projection != nil && next.Import == nil) {
		return holdingsops.RecordedEvent{}, holdingsops.ErrConflict
	}
	raw, e := holdingsJSON(next)
	if e != nil {
		return holdingsops.RecordedEvent{}, e
	}
	tag, e := tx.Exec(ctx, `UPDATE intake.holdings_operation_event SET
 publication_revision=$3,publication=$4::jsonb,publication_pending=$5,updated_at=($4::jsonb->>'updated_at')::timestamptz
 WHERE operation_id=$1::uuid AND event_sequence=$2 AND publication_revision=$6`,
		id, sequence, next.Revision, raw, next.Projection == nil, previous.Revision)
	if e != nil {
		return holdingsops.RecordedEvent{}, holdingsError(e)
	}
	if tag.RowsAffected() != 1 {
		return holdingsops.RecordedEvent{}, holdingsops.ErrConflict
	}
	if e = tx.Commit(ctx); e != nil {
		return holdingsops.RecordedEvent{}, holdingsError(e)
	}
	event.Publication = next
	return event, nil
}

// PendingDispatch is the existing restart-safe dispatch pattern, bounded for the trusted worker.
// A provider claim/event/final outcome sets the flag in its own commit, before Temporal is contacted.
func (s *HoldingsOperationStore) PendingDispatch(ctx context.Context, limit int) ([]holdingsops.DispatchRef, error) {
	if limit < 1 || limit > 100 {
		return nil, holdingsops.ErrInvalid
	}
	rows, e := s.db.Query(ctx, `SELECT operation_id::text,owner_subject,producer,dispatch_version
 FROM intake.holdings_operation WHERE dispatch_pending ORDER BY updated_at,operation_id LIMIT $1`, limit)
	if e != nil {
		return nil, holdingsError(e)
	}
	defer rows.Close()
	out := []holdingsops.DispatchRef{}
	for rows.Next() {
		var r holdingsops.DispatchRef
		if e = rows.Scan(&r.OperationID, &r.Scope.Owner, &r.Scope.Producer, &r.DispatchVersion); e != nil {
			return nil, holdingsError(e)
		}
		out = append(out, r)
	}
	if e = rows.Err(); e != nil {
		return nil, holdingsError(e)
	}
	return out, nil
}

// MarkDispatched is called only after the existing Temporal start/signal is accepted.
// The independent dispatch revision cannot erase work committed during that network call.
func (s *HoldingsOperationStore) MarkDispatched(ctx context.Context, ref holdingsops.DispatchRef, workflowID string) error {
	if workflowID == "" || len(workflowID) > 1024 || ref.DispatchVersion < 1 {
		return holdingsops.ErrInvalid
	}
	tx, e := s.db.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.Serializable})
	if e != nil {
		return holdingsError(e)
	}
	defer holdingsRollback(ctx, tx)
	tag, e := tx.Exec(ctx, `UPDATE intake.holdings_operation SET dispatch_pending=false,workflow_id=$5,dispatch_updated_at=clock_timestamp()
 WHERE operation_id=$1::uuid AND owner_subject=$2 AND producer=$3 AND dispatch_version=$4`,
		ref.OperationID, ref.Scope.Owner, ref.Scope.Producer, ref.DispatchVersion, workflowID)
	if e != nil {
		return holdingsError(e)
	}
	if tag.RowsAffected() != 1 {
		return holdingsops.ErrConflict
	}
	return holdingsError(tx.Commit(ctx))
}
