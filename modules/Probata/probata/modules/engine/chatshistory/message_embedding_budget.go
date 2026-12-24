package chatshistory

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"errors"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

const messageBudgetID = "message_embedding_budget:human"
const messageBudgetCap = 8000000

// Every synchronous request first reserves a conservative byte bound in a
// shared persistent budget. A missing ledger fails closed. Failed/uncertain
// requests retain their reservation and cannot be silently retried.
func (s *Store) reserveMessageTokens(ctx context.Context, charge string, upper int) error {
	if upper <= 0 || upper > messageBudgetCap {
		return errors.New("invalid message token reservation")
	}
	sql := `BEGIN TRANSACTION;
        LET $budget = SELECT * FROM ONLY type::record($budget_id);
        IF $budget=NONE OR $budget.embedding_space!=$space OR $budget.limit>8000000 OR $budget.used+$budget.reserved+$upper>$budget.limit { THROW 'message free-token budget unavailable'; };
        IF (SELECT VALUE id FROM ONLY type::record($charge_id)) != NONE { THROW 'message embedding charge already exists'; };
        UPDATE type::record($budget_id) SET reserved += $upper;
        CREATE type::record($charge_id) SET budget_ref=type::record($budget_id), upper=$upper, used=0, state='reserved', created_at=time::now();
        COMMIT TRANSACTION;`
	return s.messageBudgetTransaction(ctx, sql, map[string]any{"budget_id": messageBudgetID, "space": s.embeddings.settings.Space, "charge_id": "message_embedding_charge:" + charge, "upper": upper})
}

func (s *Store) settleMessageTokens(ctx context.Context, charge string, used, upper int) error {
	if used <= 0 || used > upper {
		return errors.New("invalid message usage receipt")
	}
	sql := `BEGIN TRANSACTION;
        LET $charge = SELECT * FROM ONLY type::record($charge_id);
        LET $budget = SELECT * FROM ONLY type::record($budget_id);
        IF $charge=NONE OR $charge.state!='reserved' OR $charge.upper!=$upper OR $budget=NONE OR $budget.reserved<$upper { THROW 'message embedding reservation is not current'; };
        UPDATE type::record($budget_id) SET reserved -= $upper, used += $used;
        UPDATE type::record($charge_id) SET state='settled', used=$used, settled_at=time::now();
        COMMIT TRANSACTION;`
	return s.messageBudgetTransaction(ctx, sql, map[string]any{"budget_id": messageBudgetID, "charge_id": "message_embedding_charge:" + charge, "upper": upper, "used": used})
}

func (s *Store) messageBudgetTransaction(ctx context.Context, sql string, vars map[string]any) error {
	results, err := surrealdb.Query[any](ctx, s.db, sql, vars)
	if err != nil || results == nil {
		return errors.New("message embedding budget transaction failed; no automatic retry")
	}
	for _, r := range *results {
		if r.Status != "OK" {
			return errors.New("message embedding budget transaction failed; no automatic retry")
		}
	}
	if len(*results) == 0 {
		return errors.New("message embedding budget transaction missing receipt")
	}
	return nil
}

func newQueryCharge() (string, error) {
	var b [24]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", err
	}
	return "query_" + hex.EncodeToString(b[:]), nil
}

// A retry is an explicit human recovery of one otherwise unresolved reservation.
// The original remains fully held; this separately reserved, deterministic ID
// can never be retried a second time, even if the provider result is lost.
func validRetryCharge(charge string) bool {
	if len(charge) != 64 {
		return false
	}
	decoded, err := hex.DecodeString(charge)
	return err == nil && hex.EncodeToString(decoded) == charge
}
func (s *Store) reserveMessageRetryTokens(ctx context.Context, original string, upper int) (string, error) {
	if !validRetryCharge(original) || upper <= 0 || upper > messageBudgetCap {
		return "", errors.New("invalid manual embedding retry charge")
	}
	charge := "retry_" + original
	sql := `BEGIN TRANSACTION;
        LET $budget = SELECT * FROM ONLY type::record($budget_id);
        LET $old = SELECT * FROM ONLY type::record($original_id);
        IF $budget=NONE OR $budget.embedding_space!=$space OR $budget.limit>8000000 OR $budget.used+$budget.reserved+$upper>$budget.limit { THROW 'message free-token budget unavailable'; };
        IF $old=NONE OR $old.state!='reserved' OR $old.upper!=$upper OR $old.used!=0 OR $old.budget_ref!=type::record($budget_id) OR $budget.reserved<$upper { THROW 'original uncertain charge is not current'; };
        IF (SELECT VALUE id FROM ONLY type::record($charge_id)) != NONE { THROW 'message embedding retry charge already exists'; };
        UPDATE type::record($budget_id) SET reserved += $upper;
        CREATE type::record($charge_id) SET budget_ref=type::record($budget_id), upper=$upper, used=0, state='reserved', created_at=time::now();
        COMMIT TRANSACTION;`
	err := s.messageBudgetTransaction(ctx, sql, map[string]any{"budget_id": messageBudgetID, "space": s.embeddings.settings.Space, "original_id": "message_embedding_charge:" + original, "charge_id": "message_embedding_charge:" + charge, "upper": upper})
	if err != nil {
		return "", err
	}
	return charge, nil
}
