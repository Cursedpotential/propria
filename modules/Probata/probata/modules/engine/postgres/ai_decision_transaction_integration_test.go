package postgres

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/extraction/entities"
	"github.com/Cursedpotential/probata/engine/extraction/service"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

// TestAIDecisionTransactionOwnership verifies the restored helper against isolated PostgreSQL.
// Inputs: U01_DECISION_TEST_DSN for a new u01_decision_* database. Outputs: visibility/rollback/replay assertions.
// Effects: retained synthetic tables only; no files, case data, source opening or fixture deletion.
// Choose to prove caller-owned transactions independently of the older package-review fixture contract.
func TestAIDecisionTransactionOwnership(t *testing.T) {
	dsn := os.Getenv("U01_DECISION_TEST_DSN")
	if dsn == "" {
		t.Skip("explicit isolated transaction database required")
	}
	ctx := context.Background()
	pool, e := pgxpool.New(ctx, dsn)
	if e != nil {
		t.Fatal(e)
	}
	defer pool.Close()
	var db string
	if e = pool.QueryRow(ctx, "SELECT current_database()").Scan(&db); e != nil || !strings.HasPrefix(db, "u01_decision_") {
		t.Fatal("refusing non-fixture database")
	}
	_, e = pool.Exec(ctx, `CREATE SCHEMA working; CREATE SCHEMA analysis;
CREATE TABLE working.candidate_fact(id uuid PRIMARY KEY,source_raw_table text,source_raw_id text,review_state text,content_sha256 bytea,attrs jsonb);
CREATE TABLE working.candidate_entity(LIKE working.candidate_fact INCLUDING ALL);
CREATE TABLE working.candidate_event(LIKE working.candidate_fact INCLUDING ALL);
CREATE TABLE analysis.review_decision(decision_id uuid PRIMARY KEY,target_kind text,target_id uuid,reviewer text,decision text,court_readiness text,rationale text,decided_at timestamptz);
CREATE TABLE analysis.fixture_package_revision(id integer PRIMARY KEY);`)
	if e != nil {
		t.Fatal(e)
	}
	candidate := service.AICandidate{AISourcePin: service.AISourcePin{SourceVersionID: "11111111-1111-4111-8111-111111111111", SourceRef: "b2://synthetic/reference", PreparedRef: "file:///synthetic/prepared.json", SourceSHA256: strings.Repeat("a", 64)}, Kind: "fact", ReportedKind: "fact", ReviewDomain: "ai_chat_content", Statement: "Synthetic derived assertion", Predicate: "reports", Confidence: 0.5}
	hash := service.AICandidateDigest(candidate)
	attrs, _ := json.Marshal(map[string]any{"candidate": candidate, "reported_kind": "fact", "review_domain": "ai_chat_content", "graph_promotion": "held", "projection_scope": "none"})
	id := "22222222-2222-4222-8222-222222222222"
	_, e = pool.Exec(ctx, `INSERT INTO working.candidate_fact VALUES($1::uuid,'context.source_version',$2,'pending',$3,$4::jsonb)`, id, candidate.SourceVersionID, hash[:], attrs)
	if e != nil {
		t.Fatal(e)
	}
	store := &EntityExtractionStore{db: pool}
	actor := entities.Actor{SubjectUID: "synthetic-owner", Username: "fixture"}
	digest := strings.Repeat("b", 64)
	at := time.Date(2026, 10, 24, 0, 0, 0, 0, time.UTC)
	assertState := func(wantState string, wantCount int) {
		t.Helper()
		var state string
		var count, markers int
		if e := pool.QueryRow(ctx, `SELECT review_state,(SELECT count(*) FROM analysis.review_decision),(SELECT count(*) FROM analysis.fixture_package_revision) FROM working.candidate_fact WHERE id=$1::uuid`, id).Scan(&state, &count, &markers); e != nil || state != wantState || count != wantCount || markers != 0 {
			t.Fatalf("transaction state %s/%d/%d: %v", state, count, markers, e)
		}
	}
	tx, e := pool.BeginTx(ctx, pgx.TxOptions{})
	if e != nil {
		t.Fatal(e)
	}
	defer tx.Rollback(ctx)
	if _, e = tx.Exec(ctx, "INSERT INTO analysis.fixture_package_revision VALUES(1)"); e != nil {
		t.Fatal(e)
	}
	decisionID, e := store.decideAICandidateTx(ctx, tx, candidate.AISourcePin, id, hex.EncodeToString(hash[:]), "rejected", actor, digest, at, nil)
	if e != nil || decisionID == "" {
		t.Fatal(e)
	}
	assertState("pending", 0)
	if e = tx.Rollback(ctx); e != nil {
		t.Fatal(e)
	}
	assertState("pending", 0)
	for i := 0; i < 2; i++ {
		got, e := store.DecideAICandidateWithCorrection(ctx, candidate.AISourcePin, id, hex.EncodeToString(hash[:]), "rejected", actor, digest, at, nil)
		if e != nil || got != decisionID {
			t.Fatalf("standalone commit/replay %s: %v", got, e)
		}
		assertState("rejected", 1)
	}
	if _, e = store.DecideAICandidateWithCorrection(ctx, candidate.AISourcePin, id, strings.Repeat("c", 64), "rejected", actor, digest, at, nil); e == nil {
		t.Fatal("changed content accepted")
	}
	assertState("rejected", 1)
}
