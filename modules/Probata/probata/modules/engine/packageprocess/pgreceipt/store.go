// Package pgreceipt stores the package processing receipt in PostgreSQL (intake.package_process_receipt).
package pgreceipt

import (
	"context"
	"encoding/json"
	"errors"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/jackc/pgx/v5"
)

// DB is the one pool call the receipt store needs; *pgxpool.Pool satisfies it.
type DB interface {
	QueryRow(context.Context, string, ...any) pgx.Row
}

// Store upserts intake.package_process_receipt, keyed by workflow ID.
// Inputs: the worker's platform database pool (PLATFORM_DATABASE_URL_FILE). Outputs: packageprocess.ReceiptStore.
// Effects: one INSERT ... ON CONFLICT per call, so an Activity retry rewrites the same row. The table comes from
// sql/bootstrap/package_process_receipt_20261031.sql, which a DBA applies; this store never creates it.
type Store struct{ db DB }

var _ packageprocess.ReceiptStore = (*Store)(nil)

// NewStore binds the store to a pool.
// Inputs: the platform pool. Outputs: the store, or an error naming PLATFORM_DATABASE_URL_FILE when there is no pool. Effects: none.
func NewStore(db DB) (*Store, error) {
	if db == nil {
		return nil, errors.New("package process receipt store needs the platform database; set PLATFORM_DATABASE_URL_FILE")
	}
	return &Store{db: db}, nil
}

const upsertPackageProcessReceiptSQL = `
INSERT INTO intake.package_process_receipt
 (workflow_id, run_id, package_id, state, member_count, verified_count, failed_count, record_count, error, members)
VALUES ($1,$2,$3,$4,$5,$6,$7,$8,NULLIF($9,''),$10::jsonb)
ON CONFLICT (workflow_id) DO UPDATE SET
 run_id=EXCLUDED.run_id, package_id=EXCLUDED.package_id, state=EXCLUDED.state, member_count=EXCLUDED.member_count,
 verified_count=EXCLUDED.verified_count, failed_count=EXCLUDED.failed_count, record_count=EXCLUDED.record_count,
 error=EXCLUDED.error, members=EXCLUDED.members, recorded_at=clock_timestamp()
RETURNING workflow_id`

// UpsertPackageProcessReceipt writes or rewrites the receipt for one workflow ID.
// Inputs: the receipt. Outputs: error (the table missing is reported with the migration to apply). Effects: one upsert.
func (s *Store) UpsertPackageProcessReceipt(ctx context.Context, r packageprocess.ReceiptRequest) error {
	members, err := json.Marshal(r.Members)
	if err != nil {
		return err
	}
	verified, failed, records := 0, 0, int64(0)
	for _, m := range r.Members {
		if m.Step == packageprocess.StepVerified {
			verified++
		}
		if m.Step == packageprocess.StepFailed {
			failed++
		}
		if m.RecordCount != nil {
			records += int64(*m.RecordCount)
		}
	}
	var stored string
	err = s.db.QueryRow(ctx, upsertPackageProcessReceiptSQL, r.WorkflowID, r.RunID, r.PackageID, r.State,
		len(r.Members), verified, failed, records, r.Error, string(members)).Scan(&stored)
	if err != nil {
		return errors.New("write intake.package_process_receipt (apply sql/bootstrap/package_process_receipt_20261031.sql if the table is missing): " + err.Error())
	}
	return nil
}
