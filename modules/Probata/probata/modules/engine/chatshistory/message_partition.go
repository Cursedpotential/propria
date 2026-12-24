package chatshistory

import (
	"context"
	"errors"
	"strings"
	"time"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"github.com/surrealdb/surrealdb.go/v2/pkg/models"
)

const MessageFinalizeActivityName = "FinalizeHumanMessagePartition"

// Re-plan only this conversation day with no model requests. Activate a
// complete replacement atomically, and retire only obsolete derived rows in
// that exact corpus/day. Any missing vector leaves the old active set intact.
var errPartitionConflict = errors.New("derived partition transaction conflict")

func (s *Store) finalizeMessagePartition(ctx context.Context, req MessageIndexRequest) error {
	for attempt := 0; attempt < 3; attempt++ {
		err := s.finalizeMessagePartitionOnce(ctx, req)
		if !errors.Is(err, errPartitionConflict) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Duration(attempt+1) * 100 * time.Millisecond):
		}
	}
	return errPartitionConflict
}
func (s *Store) finalizeMessagePartitionOnce(ctx context.Context, req MessageIndexRequest) error {
	if req.PartitionStart == "" {
		return errors.New("partition required")
	}
	req.AfterID, req.AfterDate = "", ""
	cfg := s.embeddings.settings
	ids := make([]models.RecordID, 0)
	for {
		if err := ctx.Err(); err != nil {
			return err
		}
		passages, r, err := s.readMessagePage(ctx, req)
		if err != nil {
			return err
		}
		for _, p := range passages {
			key := messageDigest([]any{req.SourceTable, req.Thread, req.PartitionStart, req.recipe(), cfg.Space, cfg.Dimensions, p.Text, p.Pieces})
			rid := models.NewRecordID(req.passageTable(), key)
			prior, err := s.messagePassageHash(ctx, rid)
			if err != nil || prior != key {
				return errors.New("partition waiting for complete current passage set")
			}
			ids = append(ids, rid)
		}
		if r.Done {
			break
		}
		req.AfterID, req.AfterDate = r.NextID, r.NextDate
	}
	// A source hash is the exact derived record ID and includes all source
	// pins. Check expected rows again inside the transaction before retiring.
	condition := "thread_ref=type::record($thread)"
	if req.SourceTable != "" {
		condition = "source_table=$source_table AND thread_key=$thread"
	}
	condition += " AND partition_start=<datetime>$partition"
	table := req.passageTable()
	sql := "BEGIN TRANSACTION; LET $existing=SELECT VALUE id FROM " + table + " WHERE " + condition + " AND id INSIDE $ids AND embedding_space=$space AND embedding_dim=$dim; IF array::len($existing)!=array::len($ids) { THROW 'incomplete derived partition'; }; UPDATE " + table + " SET active=true WHERE " + condition + " AND id INSIDE $ids; DELETE " + table + " WHERE " + condition + " AND id NOTINSIDE $ids; COMMIT TRANSACTION;"
	values := map[string]any{"thread": req.Thread, "source_table": req.SourceTable, "partition": req.PartitionStart, "ids": ids, "space": cfg.Space, "dim": cfg.Dimensions}
	results, err := surrealdb.Query[any](ctx, s.db, sql, values)
	if err != nil && strings.Contains(err.Error(), "Transaction conflict") {
		return errPartitionConflict
	}
	if err != nil || results == nil || len(*results) == 0 {
		return errors.New("derived partition finalization failed")
	}
	for _, r := range *results {
		if r.Status != "OK" {
			return errors.New("derived partition finalization failed")
		}
	}
	return nil
}

func MessageFinalizeActivity(ctx context.Context, req MessageIndexRequest) error {
	req.Finalize = true
	if err := req.validate(); err != nil {
		return err
	}
	if req.PlanOnly {
		return errors.New("read-only plan cannot finalize")
	}
	store, closeDB, err := OpenMessageRuntime(ctx, true)
	if err != nil {
		return err
	}
	defer closeDB()
	return store.finalizeMessagePartition(ctx, req)
}
