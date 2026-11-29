// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package postgres

import (
	"context"

	"github.com/Cursedpotential/probata/engine/holdingsops"
	"github.com/google/uuid"
)

var _ holdingsops.PublicationDispatchStore = (*HoldingsOperationStore)(nil)

// PendingPublications returns committed pending metadata, including an event
// whose earlier Temporal dispatch was acknowledged before a workflow stopped.
// Inputs: keyset cursor/limit. Effects: one read using the existing pending-event
// index and operation primary key; no schema, row state or dispatch mutation.
func (s *HoldingsOperationStore) PendingPublications(ctx context.Context, afterOperationID string, limit int) ([]holdingsops.DispatchRef, error) {
	return s.pendingPublicationRows(ctx, afterOperationID, limit, true)
}

// PendingOutbox keyset-pages the existing dispatch flag so retained blocked rows
// cannot monopolize an oldest-only page. It leaves the published Store unchanged.
func (s *HoldingsOperationStore) PendingOutbox(ctx context.Context, afterOperationID string, limit int) ([]holdingsops.DispatchRef, error) {
	return s.pendingPublicationRows(ctx, afterOperationID, limit, false)
}

// PublicationDispatchHistory retains stop/admission evidence beyond Temporal
// history retention using existing operation and per-event checkpoint columns.
// It does not infer that an unacknowledged dispatch was never accepted remotely.
func (s *HoldingsOperationStore) PublicationDispatchHistory(ctx context.Context, scope holdingsops.Scope, operationID string) (holdingsops.PublicationDispatchHistory, error) {
	var history holdingsops.PublicationDispatchHistory
	e := s.db.QueryRow(ctx, `SELECT COALESCE(o.workflow_id,''),
 (o.dispatch_updated_at IS NOT NULL OR (o.dispatch_version>0 AND NOT o.dispatch_pending)),
 EXISTS (SELECT 1 FROM intake.holdings_operation_event e
 WHERE e.operation_id=o.operation_id AND e.publication_revision>1)
 FROM intake.holdings_operation o
 WHERE o.operation_id=$1::uuid AND o.owner_subject=$2 AND o.producer=$3`,
		operationID, scope.Owner, scope.Producer).Scan(&history.WorkflowID, &history.DispatchAcknowledged, &history.PublicationStarted)
	if e != nil {
		return holdingsops.PublicationDispatchHistory{}, holdingsError(e)
	}
	return history, nil
}

func (s *HoldingsOperationStore) pendingPublicationRows(ctx context.Context, afterOperationID string, limit int, publication bool) ([]holdingsops.DispatchRef, error) {
	if limit < 1 || limit > 100 {
		return nil, holdingsops.ErrInvalid
	}
	var after any
	if afterOperationID != "" {
		id, e := uuid.Parse(afterOperationID)
		if e != nil || id.String() != afterOperationID {
			return nil, holdingsops.ErrInvalid
		}
		after = afterOperationID
	}
	predicate := "o.dispatch_pending"
	if publication {
		predicate = `EXISTS (SELECT 1 FROM intake.holdings_operation_event e
 WHERE e.operation_id=o.operation_id AND e.publication_pending)`
	}
	rows, e := s.db.Query(ctx, `SELECT o.operation_id::text,o.owner_subject,o.producer,o.dispatch_version
 FROM intake.holdings_operation o
 WHERE ($1::uuid IS NULL OR o.operation_id>$1::uuid) AND `+predicate+`
 ORDER BY o.operation_id LIMIT $2`, after, limit)
	if e != nil {
		return nil, holdingsError(e)
	}
	defer rows.Close()
	out := []holdingsops.DispatchRef{}
	for rows.Next() {
		var ref holdingsops.DispatchRef
		if e := rows.Scan(&ref.OperationID, &ref.Scope.Owner, &ref.Scope.Producer, &ref.DispatchVersion); e != nil {
			return nil, holdingsError(e)
		}
		out = append(out, ref)
	}
	if e := rows.Err(); e != nil {
		return nil, holdingsError(e)
	}
	return out, nil
}
