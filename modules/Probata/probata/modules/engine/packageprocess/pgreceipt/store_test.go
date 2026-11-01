package pgreceipt

import (
	"context"
	"errors"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/jackc/pgx/v5"
)

// fakeRow answers the RETURNING workflow_id scan.
type fakeRow struct {
	id  string
	err error
}

func (r fakeRow) Scan(dest ...any) error {
	if r.err != nil {
		return r.err
	}
	*(dest[0].(*string)) = r.id
	return nil
}

// fakeDB stands in for the pool: it upserts by the first argument (workflow_id), like ON CONFLICT does.
type fakeDB struct {
	rows map[string][]any
	err  error
}

func (d *fakeDB) QueryRow(_ context.Context, sql string, args ...any) pgx.Row {
	if !strings.Contains(sql, "ON CONFLICT (workflow_id) DO UPDATE") {
		return fakeRow{err: errors.New("not an upsert keyed by workflow_id")}
	}
	if d.err != nil {
		return fakeRow{err: d.err}
	}
	d.rows[args[0].(string)] = args
	return fakeRow{id: args[0].(string)}
}

// TestStoreUpsertsByWorkflowIDAndCountsMembers proves a repeated write keeps one row with the computed counts.
func TestStoreUpsertsByWorkflowIDAndCountsMembers(t *testing.T) {
	db := &fakeDB{rows: map[string][]any{}}
	store, err := NewStore(db)
	if err != nil {
		t.Fatal(err)
	}
	two := 2
	receipt := packageprocess.ReceiptRequest{WorkflowID: "w", RunID: "r", PackageID: "p", State: packageprocess.StateCompletedWithIssues, Members: []packageprocess.ReceiptMember{
		{Path: "a", Step: packageprocess.StepVerified, RecordCount: &two}, {Path: "b", Step: packageprocess.StepFailed, Error: "boom"},
	}}
	for i := 0; i < 2; i++ {
		if err := store.UpsertPackageProcessReceipt(t.Context(), receipt); err != nil {
			t.Fatal(err)
		}
	}
	args := db.rows["w"]
	if len(db.rows) != 1 || args[4] != 2 || args[5] != 1 || args[6] != 1 || args[7] != int64(2) {
		t.Fatalf("stored args: %v", args)
	}
}

// TestStoreErrorsNameTheMigrationAndTheSetting proves failures are explicit.
func TestStoreErrorsNameTheMigrationAndTheSetting(t *testing.T) {
	if _, err := NewStore(nil); err == nil || !strings.Contains(err.Error(), "PLATFORM_DATABASE_URL_FILE") {
		t.Fatalf("NewStore(nil) error = %v", err)
	}
	store, _ := NewStore(&fakeDB{rows: map[string][]any{}, err: errors.New(`relation "intake.package_process_receipt" does not exist`)})
	err := store.UpsertPackageProcessReceipt(t.Context(), packageprocess.ReceiptRequest{WorkflowID: "w"})
	if err == nil || !strings.Contains(err.Error(), "package_process_receipt_20261031.sql") {
		t.Fatalf("error = %v, want the migration named", err)
	}
}
