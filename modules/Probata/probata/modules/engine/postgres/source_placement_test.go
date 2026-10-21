package postgres

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

// TestSourcePlacementErrorClassification distinguishes confirmed absence from connection/commit uncertainty.
// Inputs: synthetic database failures. Outputs: assertions. Effects: none; choose without database access.
func TestSourcePlacementErrorClassification(t *testing.T) {
	for _, tc := range []struct {
		in   error
		want error
	}{
		{&pgconn.PgError{Code: "P0002"}, placement.ErrNotFound},
		{&pgconn.PgError{Code: "23505"}, placement.ErrConflict},
		{&pgconn.PgError{Code: "40001"}, placement.ErrConflict},
		{&pgconn.PgError{Code: "08006", Message: "private credential"}, placement.ErrUnavailable},
		{pgx.ErrNoRows, placement.ErrUnavailable},
		{context.Canceled, context.Canceled},
	} {
		if got := sourcePlacementError(tc.in); !errors.Is(got, tc.want) {
			t.Fatalf("classification %T: %v", tc.in, got)
		}
	}
	if _, err := NewSourcePlacementCatalog(nil); !errors.Is(err, placement.ErrUnavailable) {
		t.Fatal("nil connection admitted")
	}
}

// sourcePlacementTestDB exposes only a transaction seam and records the repository's privilege/isolation choices.
// Inputs: bounded response and injected admission/commit failures. Outputs: fake transactions.
// Effects: process memory only; choose to exercise outages without any database connection.
type sourcePlacementTestDB struct {
	admitted    bool
	response    []byte
	queryError  error
	commitError error
	options     []pgx.TxOptions
	queries     []string
}

// BeginTx records explicit isolation while keeping test metadata in process memory.
// Inputs: caller transaction policy. Outputs: fake transaction. Effects: observation only; choose without credentials.
func (d *sourcePlacementTestDB) BeginTx(_ context.Context, o pgx.TxOptions) (pgx.Tx, error) {
	d.options = append(d.options, o)
	return &sourcePlacementTestTx{db: d}, nil
}

// sourcePlacementTestTx refuses unknown SQL and supplies only narrow API responses.
// Inputs: repository calls. Outputs: finite synthetic rows. Effects: no database/filesystem access.
type sourcePlacementTestTx struct {
	pgx.Tx
	db *sourcePlacementTestDB
}

// QueryRow admits only privilege checks and pinned API calls, detecting accidental direct table access.
// Inputs: static SQL. Outputs: admission or metadata row. Effects: query observations; choose seam regression tests.
func (tx *sourcePlacementTestTx) QueryRow(_ context.Context, q string, _ ...any) pgx.Row {
	tx.db.queries = append(tx.db.queries, q)
	if strings.HasPrefix(q, "SELECT pg_has_role(") {
		return sourcePlacementTestRow{value: tx.db.admitted}
	}
	if !strings.HasPrefix(q, "SELECT source_placement_api.") {
		return sourcePlacementTestRow{err: errors.New("unexpected SQL")}
	}
	return sourcePlacementTestRow{value: tx.db.response, err: tx.db.queryError}
}

// Commit injects an uncertain commit outcome independently from a successful SQL result.
// Inputs: context. Outputs: configured error. Effects: none; choose lost-response classification tests.
func (tx *sourcePlacementTestTx) Commit(context.Context) error { return tx.db.commitError }

// Rollback closes the synthetic transaction without destructive fixture cleanup.
// Inputs: context. Outputs: nil. Effects: none; choose repository deferred rollback.
func (tx *sourcePlacementTestTx) Rollback(context.Context) error { return nil }

// sourcePlacementTestRow carries one explicit bool or JSON scalar for fake Scan.
// Inputs: value/error. Outputs: one scan assignment. Effects: test memory only.
type sourcePlacementTestRow struct {
	value any
	err   error
}

// Scan copies exactly the repository's admission/JSON result types and rejects any other shape.
// Inputs: one destination. Outputs: scan result. Effects: assignment; choose fail-closed decoding tests.
func (r sourcePlacementTestRow) Scan(dst ...any) error {
	if r.err != nil {
		return r.err
	}
	if len(dst) != 1 {
		return errors.New("scan arity")
	}
	switch p := dst[0].(type) {
	case *bool:
		*p = r.value.(bool)
	case *[]byte:
		*p = append([]byte(nil), r.value.([]byte)...)
	default:
		return errors.New("unexpected scan type")
	}
	return nil
}

// TestSourcePlacementRestrictedTransactions checks privilege admission, independent read isolation and outage handling.
// Inputs: controlled transaction responses. Outputs: assertions. Effects: none; choose before disposable integration.
func TestSourcePlacementRestrictedTransactions(t *testing.T) {
	ctx := context.Background()
	unit := sourcePlacementFixture("restricted")
	raw, _ := json.Marshal(unit)
	db := &sourcePlacementTestDB{admitted: true, response: raw}
	repo, _ := NewSourcePlacementCatalog(db)
	if _, err := repo.ReadUnit(ctx, unit.UnitID); err != nil {
		t.Fatal(err)
	}
	if len(db.options) != 1 || db.options[0].AccessMode != pgx.ReadOnly || db.options[0].IsoLevel != pgx.RepeatableRead || len(db.queries) != 2 {
		t.Fatal("readback omitted its independent admitted read-only transaction")
	}
	if _, err := repo.RegisterUnit(ctx, unit); err != nil {
		t.Fatal(err)
	}
	if db.options[1].AccessMode == pgx.ReadOnly || db.options[1].IsoLevel != pgx.Serializable {
		t.Fatal("write omitted serializable admission")
	}
	db.admitted = false
	before := len(db.queries)
	if _, err := repo.ReadUnit(ctx, unit.UnitID); !errors.Is(err, placement.ErrUnavailable) || len(db.queries) != before+1 {
		t.Fatal("failed admission performed API call or reported false absence")
	}
	db.admitted = true
	db.response = []byte(`{"unit_id":"synthetic","unexpected_authority":true}`)
	if _, err := repo.ReadUnit(ctx, unit.UnitID); !errors.Is(err, placement.ErrUnavailable) {
		t.Fatal("unknown stored authority silently dropped")
	}
	db.response = raw
	db.commitError = errors.New("commit response lost")
	if _, err := repo.RegisterUnit(ctx, unit); !errors.Is(err, placement.ErrUnavailable) {
		t.Fatal("uncertain commit reported successful registration")
	}
	db.commitError = nil
	db.queryError = &pgconn.PgError{Code: "P0002"}
	if _, err := repo.ReadUnit(ctx, unit.UnitID); !errors.Is(err, placement.ErrNotFound) {
		t.Fatal("confirmed missing API record misclassified")
	}
	db.queryError = errors.New("connection refused")
	if _, err := repo.ReadUnit(ctx, unit.UnitID); !errors.Is(err, placement.ErrUnavailable) {
		t.Fatal("outage misreported absent")
	}
}

// TestSourcePlacementWriteIntentTransactions verifies commit-before-PUT claims and fail-closed unknown outcomes.
// Inputs: synthetic restricted API results. Outputs: first/replay/error assertions. Effects: process memory only.
// Choose before disposable SQL validation; no test issues provider writes.
func TestSourcePlacementWriteIntentTransactions(t *testing.T) {
	db := &sourcePlacementTestDB{admitted: true, response: []byte(`{"first":true}`)}
	repo, _ := NewSourcePlacementCatalog(db)
	dest := placement.Location{Provider: "b2", Bucket: "synthetic", Key: "SourceCorpus/documents/unit/main.txt"}
	first, err := repo.ClaimWriteAttempt(context.Background(), "operation-member", dest, strings.Repeat("a", 64), 4)
	if err != nil || !first || db.options[0].IsoLevel != pgx.Serializable || db.options[0].AccessMode == pgx.ReadOnly || db.queries[len(db.queries)-1] != "SELECT source_placement_api.claim_write_attempt($1::jsonb)" {
		t.Fatalf("first admitted write claim: %v %v", first, err)
	}
	db.response = []byte(`{"first":false}`)
	if first, err = repo.ClaimWriteAttempt(context.Background(), "operation-member", dest, strings.Repeat("a", 64), 4); err != nil || first {
		t.Fatalf("replayed uncertain intent authorized another PUT: %v %v", first, err)
	}
	db.response = []byte(`{"first":true}`)
	db.commitError = errors.New("claim commit response lost")
	if first, err = repo.ClaimWriteAttempt(context.Background(), "operation-member", dest, strings.Repeat("a", 64), 4); !errors.Is(err, placement.ErrUnavailable) || first {
		t.Fatalf("uncertain claim commit authorized PUT: %v %v", first, err)
	}
	db.commitError = nil
	db.queryError = &pgconn.PgError{Code: "23505"}
	if first, err = repo.ClaimWriteAttempt(context.Background(), "changed-operation", dest, strings.Repeat("a", 64), 4); !errors.Is(err, placement.ErrConflict) || first {
		t.Fatalf("destination/token conflict authorized PUT: %v %v", first, err)
	}
}

// sourcePlacementFixture constructs distinct acquisitions with byte-identical synthetic originals.
// Inputs: stable suffix. Outputs: explicit ordinary package. Effects: none; choose to disprove hash-based identity merging.
func sourcePlacementFixture(suffix string) placement.Unit {
	return placement.Unit{UnitID: "unit-" + suffix, UnitSlug: "package-" + suffix, IdentityRef: "acquisition:" + suffix,
		IdentityProvenance: placement.IdentityProvenance{Kind: "new-upload", AcquisitionID: suffix, AcquisitionRef: "upload://synthetic-" + suffix, ValidationRef: "authenticated-upload-receipt:" + suffix},
		ContentVersion:     "content-v1", MemberRevision: 1, Revision: 1, Boundary: "atomic-package", Category: "exports", DecisionRef: "synthetic:declare",
		Members: []placement.Member{
			{MemberID: "main", NativePath: "native/main.txt", Required: true, SHA256: strings.Repeat("a", 64), Bytes: 4, Source: placement.Location{Provider: "upload", Bucket: "landing", Key: suffix + "/main.txt", VersionID: "received-main-v1"}},
			{MemberID: "sidecar", NativePath: "native/sidecar.json", Required: true, SHA256: strings.Repeat("b", 64), Bytes: 2, Source: placement.Location{Provider: "upload", Bucket: "landing", Key: suffix + "/sidecar.json", VersionID: "received-sidecar-v1"}},
		},
	}
}

// sourcePlacementFixturePlan freezes the exact registered unit into deterministic destination members.
// Inputs: unit and operation ID. Outputs: plan. Effects: none; choose catalog tests without provider writes.
func sourcePlacementFixturePlan(u placement.Unit, id string) placement.Plan {
	p := placement.Plan{OperationID: id, Fingerprint: strings.Repeat("c", 64), Unit: u,
		Request: placement.PlanRequest{OperationID: id, UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ExpectedRevision: u.Revision},
		Home:    placement.Location{Provider: "b2", Bucket: "synthetic-only", Key: "test/SourceCorpus/" + u.Category + "/" + u.UnitSlug}}
	for _, m := range u.Members {
		p.Members = append(p.Members, placement.PlannedMember{Member: m, Destination: placement.Location{Provider: p.Home.Provider, Bucket: p.Home.Bucket, Key: p.Home.Key + "/" + m.NativePath}})
	}
	return p
}

// sourcePlacementFixtureResult supplies exact independently verified retained-version metadata.
// Inputs: planned member. Outputs: result. Effects: none; choose fault-injection catalog finalization fixtures.
func sourcePlacementFixtureResult(pm placement.PlannedMember) placement.MemberResult {
	l := pm.Destination
	l.VersionID = "retained-" + pm.Member.MemberID
	return placement.MemberResult{MemberID: pm.Member.MemberID, Location: l, SHA256: pm.Member.SHA256, Bytes: pm.Member.Bytes, Verified: true}
}

// TestSourcePlacementDisposable exercises real PostgreSQL constraints behind an explicit disposable guard.
// Inputs: SOURCE_PLACEMENT_TEST_DSN_FILE containing a separately provisioned admin DSN.
// Outputs: identity/CAS/replay/member/lineage/security assertions. Effects: additive fixture DDL/data only in guarded disposable DB.
// Choose only after parent provisions the sentinel; unset configuration skips without discovering credentials or using production.
func TestSourcePlacementDisposable(t *testing.T) {
	file := os.Getenv("SOURCE_PLACEMENT_TEST_DSN_FILE")
	if file == "" {
		t.Skip("confirmed disposable PostgreSQL DSN file not supplied")
	}
	raw, err := os.ReadFile(file)
	if err != nil {
		t.Fatal("cannot read explicit disposable DSN file")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 75*time.Second)
	defer cancel()
	config, err := pgxpool.ParseConfig(strings.TrimSpace(string(raw)))
	if err != nil {
		t.Fatal("invalid disposable DSN")
	}
	if config.ConnConfig.Database != "probata_placement_test_20261011_01a12983" {
		t.Fatal("refusing non-disposable database name")
	}
	config.MaxConns = 2
	config.ConnConfig.ConnectTimeout = 5 * time.Second
	admin, err := pgxpool.NewWithConfig(ctx, config)
	if err != nil {
		t.Fatal("disposable connection failed")
	}
	defer admin.Close()
	var guard string
	if err = admin.QueryRow(ctx, `SELECT token FROM public.placement_test_guard`).Scan(&guard); err != nil || guard != "01a12983-e4c1-7cb3-934b-f3247e6225e6" {
		t.Fatal("disposable sentinel missing or mismatched; no schema changes attempted")
	}
	var writerRole bool
	if err = admin.QueryRow(ctx, `SELECT EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='source_placement_writer')`).Scan(&writerRole); err != nil || !writerRole {
		t.Fatal("dedicated writer role must be explicitly provisioned; this test never creates cluster-wide roles")
	}
	// A minimal original catalog fixture is created only after the explicit disposable guard.
	// This is not the legacy loader DDL, whose historical status constraint must never be rewritten here.
	if _, err = admin.Exec(ctx, `CREATE SCHEMA IF NOT EXISTS raw_duck;
	 CREATE TABLE IF NOT EXISTS raw_duck.source_occurrences(source text NOT NULL,scope text NOT NULL,path text NOT NULL,source_id text NOT NULL DEFAULT '',size bigint NOT NULL,metadata jsonb,b2_key text,recorded_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(source,scope,path,source_id))`); err != nil {
		t.Fatalf("guarded original-catalog fixture: %v", err)
	}
	ddl, err := os.ReadFile("../../../../../Consignatio/casebible/tools/source_placement_catalog.sql")
	if err != nil {
		t.Fatal(err)
	}
	for i := 0; i < 2; i++ {
		if _, err = admin.Exec(ctx, string(ddl)); err != nil {
			t.Fatalf("additive migration pass %d: %v", i+1, err)
		}
	}
	writerConfig := config.Copy()
	writerConfig.AfterConnect = func(ctx context.Context, conn *pgx.Conn) error {
		_, err := conn.Exec(ctx, `SET ROLE source_placement_writer`)
		return err
	}
	writer, err := pgxpool.NewWithConfig(ctx, writerConfig)
	if err != nil {
		t.Fatal("writer connection failed")
	}
	defer writer.Close()
	catalog, err := NewSourcePlacementCatalog(writer)
	if err != nil {
		t.Fatal(err)
	}
	// An elevated connection must fail admission even when it owns every table/function.
	elevated, _ := NewSourcePlacementCatalog(admin)
	if _, err = elevated.ReadUnit(ctx, "unknown"); !errors.Is(err, placement.ErrUnavailable) {
		t.Fatalf("privileged writer admitted: %v", err)
	}
	if _, err = catalog.ReadUnit(ctx, "unknown"); !errors.Is(err, placement.ErrNotFound) {
		t.Fatalf("absence classification: %v", err)
	}
	if _, err = writer.Exec(ctx, `SELECT * FROM raw_duck.source_placement_units LIMIT 1`); err == nil {
		t.Fatal("writer obtained direct table access")
	}
	stamp := fmt.Sprintf("%d", time.Now().UnixNano())
	u := sourcePlacementFixture(stamp)
	registered, err := catalog.RegisterUnit(ctx, u)
	if err != nil {
		t.Fatal(err)
	}
	if !registered.IdentityVerified {
		t.Fatal("trusted acquisition identity not verified")
	}
	if replay, err := catalog.RegisterUnit(ctx, u); err != nil || !reflect.DeepEqual(registered, replay) {
		t.Fatalf("registration replay: %v", err)
	}
	forged := u
	forged.IdentityProvenance = placement.IdentityProvenance{Kind: "legacy-occurrence", Source: "synthetic", Scope: "scope", Path: "same.txt", Generation: "g1", OriginalUnitID: "old", ValidationRef: "unproven"}
	forged.UnitID += "-forged"
	forged.IdentityRef = "legacy:unverified"
	forged.IdentityVerified = true
	if _, err = catalog.RegisterUnit(ctx, forged); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("self-asserted legacy identity admitted: %v", err)
	}
	second := sourcePlacementFixture(stamp + "-distinct")
	other, err := catalog.RegisterUnit(ctx, second)
	if err != nil || other.UnitID == registered.UnitID {
		t.Fatalf("equal bytes merged identity: %v", err)
	}
	// Missing required slots remain inspectable; filling an unknown pin creates member history without inventing new received bytes.
	missing := sourcePlacementFixture(stamp + "-missing")
	missing.Members[1].SHA256 = ""
	missing.Members[1].Bytes = 0
	missing.Members[1].Source = placement.Location{}
	missingUnit, err := catalog.RegisterUnit(ctx, missing)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = catalog.CreateOperation(ctx, sourcePlacementFixturePlan(missingUnit, "missing-"+stamp)); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("missing slot planned: %v", err)
	}
	associated := append([]placement.Member(nil), missingUnit.Members...)
	associated[1] = second.Members[1]
	missingRevision := missingUnit.MemberRevision
	if associatedUnit, err := catalog.EditUnit(ctx, placement.UnitEdit{UnitID: missingUnit.UnitID, ExpectedRevision: missingUnit.Revision, Members: &associated, ExpectedMemberRevision: &missingRevision, DecisionRef: "synthetic:associate-missing"}); err != nil || associatedUnit.MemberRevision != 2 || associatedUnit.ContentVersion != missingUnit.ContentVersion {
		t.Fatalf("unknown original association: %v", err)
	}
	// Optional unreceived slots remain explicit in the unit, while the immutable transfer plan includes every received member.
	optional := sourcePlacementFixture(stamp + "-optional")
	optional.Members[1].Required = false
	optional.Members[1].SHA256 = ""
	optional.Members[1].Source = placement.Location{}
	optionalUnit, err := catalog.RegisterUnit(ctx, optional)
	if err != nil {
		t.Fatal(err)
	}
	optionalPlan := sourcePlacementFixturePlan(optionalUnit, "optional-"+stamp)
	optionalPlan.Members = optionalPlan.Members[:1]
	optionalOp, err := catalog.CreateOperation(ctx, optionalPlan)
	if err != nil {
		t.Fatalf("declared unreceived optional slot: %v", err)
	}
	optionalOp.State = "running"
	optionalOp.Attempts = 1
	optionalOp.Members = []placement.MemberResult{sourcePlacementFixtureResult(optionalPlan.Members[0])}
	optionalOp, err = catalog.UpdateOperation(ctx, optionalOp, optionalOp.Revision)
	if err != nil {
		t.Fatal(err)
	}
	optionalReceipt, err := catalog.Finalize(ctx, optionalPlan.OperationID, optionalOp.Revision)
	if err != nil || len(optionalReceipt.Members) != 1 {
		t.Fatalf("optional-unreceived receipt: %v", err)
	}
	optionalRead, err := catalog.ReadUnit(ctx, optional.UnitID)
	if err != nil || len(optionalRead.Members) != 2 || optionalRead.Members[1].Required {
		t.Fatal("optional-unreceived declaration silently disappeared")
	}
	// A boundary edit racing the engine's last snapshot read must also fail inside atomic SQL finalization.
	racing, err := catalog.RegisterUnit(ctx, sourcePlacementFixture(stamp+"-boundary-race"))
	if err != nil {
		t.Fatal(err)
	}
	racePlan := sourcePlacementFixturePlan(racing, "boundary-race-"+stamp)
	raceOp, err := catalog.CreateOperation(ctx, racePlan)
	if err != nil {
		t.Fatal(err)
	}
	raceOp.State = "running"
	raceOp.Attempts = 1
	for _, pm := range racePlan.Members {
		raceOp.Members = append(raceOp.Members, sourcePlacementFixtureResult(pm))
	}
	raceOp, err = catalog.UpdateOperation(ctx, raceOp, raceOp.Revision)
	if err != nil {
		t.Fatal(err)
	}
	newBoundary := "independent"
	if _, err = catalog.EditUnit(ctx, placement.UnitEdit{UnitID: racing.UnitID, ExpectedRevision: racing.Revision, Boundary: &newBoundary, DecisionRef: "synthetic:boundary-race"}); err != nil {
		t.Fatal(err)
	}
	if _, err = catalog.Finalize(ctx, racePlan.OperationID, raceOp.Revision); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("racing boundary change finalized stale plan: %v", err)
	}
	if _, err = catalog.ReadReceipt(ctx, "receipt:"+racePlan.OperationID); !errors.Is(err, placement.ErrNotFound) {
		t.Fatalf("racing stale-boundary receipt persisted: %v", err)
	}
	// Reviewed legacy identity binds the original tuple (including blank provider ID), generation and exact full member map.
	legacy := sourcePlacementFixture(stamp + "-legacy")
	legacy.IdentityRef = "legacy:" + stamp
	legacy.IdentityProvenance = placement.IdentityProvenance{Kind: "legacy-occurrence", Source: "synthetic", Scope: "original", Path: "package-" + stamp, SourceID: "", Generation: "frozen-generation-1", OriginalUnitID: "legacy-row-number-7", ValidationRef: "independently-verified-member-map:" + stamp}
	for i := range legacy.Members {
		legacy.Members[i].Source = placement.Location{Provider: "b2", Bucket: "synthetic-only", Key: "old/" + stamp + "/" + legacy.Members[i].NativePath, VersionID: fmt.Sprintf("original-%d", i)}
		proof := legacy.IdentityProvenance
		legacy.Members[i].AcquisitionProvenance = &proof
	}
	if _, err = admin.Exec(ctx, `INSERT INTO raw_duck.source_occurrences(source,scope,path,source_id,size,metadata,b2_key) VALUES('synthetic','original',$1,'',6,'{"provenance":"original"}'::jsonb,$2)`, legacy.IdentityProvenance.Path, "old/"+stamp); err != nil {
		t.Fatal(err)
	}
	memberSnapshot, _ := json.Marshal(legacy.Members)
	if _, err = admin.Exec(ctx, `INSERT INTO raw_duck.source_placement_identity_mappings(identity_ref,unit_id,source,scope,path,source_id,original_unit_id,generation,validation_ref,content_version,unit_slug,member_snapshot,occurrence_snapshot,validated_at)
	 SELECT $1,$2,s.source,s.scope,s.path,s.source_id,$3,$4,$5,$6,$7,$8::jsonb,to_jsonb(s),now() FROM raw_duck.source_occurrences s WHERE s.source='synthetic' AND s.scope='original' AND s.path=$9`, legacy.IdentityRef, legacy.UnitID, legacy.IdentityProvenance.OriginalUnitID, legacy.IdentityProvenance.Generation, legacy.IdentityProvenance.ValidationRef, legacy.ContentVersion, legacy.UnitSlug, string(memberSnapshot), legacy.IdentityProvenance.Path); err != nil {
		t.Fatal(err)
	}
	legacyUnit, err := catalog.RegisterUnit(ctx, legacy)
	if err != nil || !legacyUnit.IdentityVerified || legacyUnit.UnitID != legacy.UnitID {
		t.Fatalf("reviewed legacy blank-ID mapping: %v", err)
	}
	uncheckedMembers := append([]placement.Member(nil), legacyUnit.Members...)
	uncheckedMembers[0].Source.VersionID = "unverified-replacement"
	legacyRevision := legacyUnit.MemberRevision
	if _, err = catalog.EditUnit(ctx, placement.UnitEdit{UnitID: legacy.UnitID, ExpectedRevision: legacyUnit.Revision, Members: &uncheckedMembers, ExpectedMemberRevision: &legacyRevision, DecisionRef: "unchecked-location"}); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("legacy association bypassed reviewed exact member provenance: %v", err)
	}
	changedReplay := u
	changedReplay.DecisionRef = "different-replay"
	if _, err = catalog.RegisterUnit(ctx, changedReplay); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("changed registration replay: %v", err)
	}
	plan := sourcePlacementFixturePlan(registered, "operation-"+stamp)
	op, err := catalog.CreateOperation(ctx, plan)
	if err != nil {
		t.Fatal(err)
	}
	firstWrite, err := catalog.ClaimWriteAttempt(ctx, "write-token-"+stamp, plan.Members[0].Destination, plan.Members[0].Member.SHA256, plan.Members[0].Member.Bytes)
	if err != nil || !firstWrite {
		t.Fatalf("initial exact reserved write-intent claim: %v %v", firstWrite, err)
	}
	if firstWrite, err = catalog.ClaimWriteAttempt(ctx, "write-token-"+stamp, plan.Members[0].Destination, plan.Members[0].Member.SHA256, plan.Members[0].Member.Bytes); err != nil || firstWrite {
		t.Fatalf("replayed write-intent claim: %v %v", firstWrite, err)
	}
	if firstWrite, err = catalog.ClaimWriteAttempt(ctx, "write-token-"+stamp, plan.Members[0].Destination, strings.Repeat("f", 64), plan.Members[0].Member.Bytes); !errors.Is(err, placement.ErrConflict) || firstWrite {
		t.Fatalf("changed write-intent content: %v %v", firstWrite, err)
	}
	if firstWrite, err = catalog.ClaimWriteAttempt(ctx, "different-token-"+stamp, plan.Members[0].Destination, plan.Members[0].Member.SHA256, plan.Members[0].Member.Bytes); !errors.Is(err, placement.ErrConflict) || firstWrite {
		t.Fatalf("different operation bypassed uncertain destination intent: %v %v", firstWrite, err)
	}
	if replay, err := catalog.CreateOperation(ctx, plan); err != nil || !reflect.DeepEqual(op, replay) {
		t.Fatalf("operation replay: %v", err)
	}
	changedPlan := plan
	changedPlan.Fingerprint = strings.Repeat("d", 64)
	if _, err = catalog.CreateOperation(ctx, changedPlan); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("changed replay admitted: %v", err)
	}
	foreign := sourcePlacementFixturePlan(other, "foreign-"+stamp)
	foreign.Home = plan.Home
	for i := range foreign.Members {
		foreign.Members[i].Destination = plan.Members[i].Destination
	}
	if _, err = catalog.CreateOperation(ctx, foreign); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("foreign equal-byte destination admitted: %v", err)
	}
	if _, err = catalog.ReadOperation(ctx, foreign.OperationID); !errors.Is(err, placement.ErrNotFound) {
		t.Fatalf("failed reservation left operation rows: %v", err)
	}
	category := "sms"
	edited, err := catalog.EditUnit(ctx, placement.UnitEdit{UnitID: registered.UnitID, ExpectedRevision: 1, Category: &category, DecisionRef: "synthetic:classify"})
	if err != nil {
		t.Fatal(err)
	}
	if edited.Boundary != registered.Boundary || edited.Category != "sms" || edited.MemberRevision != 1 {
		t.Fatal("classification conflated independent facts")
	}
	if _, err = catalog.EditUnit(ctx, placement.UnitEdit{UnitID: registered.UnitID, ExpectedRevision: 1, Category: &category, DecisionRef: "stale"}); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("stale category write: %v", err)
	}
	op.State = "running"
	op.Attempts = 1
	op.Members = []placement.MemberResult{sourcePlacementFixtureResult(plan.Members[0])}
	op, err = catalog.UpdateOperation(ctx, op, 1)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = catalog.Finalize(ctx, plan.OperationID, op.Revision); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("partial required package finalized: %v", err)
	}
	if _, err = catalog.ReadReceipt(ctx, "receipt:"+plan.OperationID); !errors.Is(err, placement.ErrNotFound) {
		t.Fatalf("partial receipt leaked: %v", err)
	}
	stale := op
	op.Members = append(op.Members, sourcePlacementFixtureResult(plan.Members[1]))
	op, err = catalog.UpdateOperation(ctx, op, op.Revision)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = catalog.UpdateOperation(ctx, stale, stale.Revision); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("stale operation update: %v", err)
	}
	receipt, err := catalog.Finalize(ctx, plan.OperationID, op.Revision)
	if err != nil {
		t.Fatal(err)
	}
	if replay, err := catalog.Finalize(ctx, plan.OperationID, 1); err != nil || !reflect.DeepEqual(receipt, replay) {
		t.Fatalf("finalize lost-response replay: %v", err)
	}
	readReceipt, err := catalog.ReadReceipt(ctx, receipt.ReceiptID)
	if err != nil || !reflect.DeepEqual(receipt, readReceipt) {
		t.Fatalf("independent receipt readback: %v", err)
	}
	readUnit, err := catalog.ReadUnit(ctx, registered.UnitID)
	if err != nil {
		t.Fatal(err)
	}
	readOp, err := catalog.ReadOperation(ctx, plan.OperationID)
	if err != nil {
		t.Fatal(err)
	}
	if readOp.State != "completed" || readOp.ReceiptID != receipt.ReceiptID || readUnit.Category != "sms" || readUnit.FinalHome == nil || *readUnit.FinalHome != plan.Home || !reflect.DeepEqual(readUnit.FinalMembers, receipt.Members) || !reflect.DeepEqual(readUnit.Members, registered.Members) {
		t.Fatal("independent catalog/home/receipt/source pins disagree")
	}
	var received, placed, membership, boundaryHistory, categoryHistory int
	if err = admin.QueryRow(ctx, `SELECT count(*) FILTER(WHERE location_kind='received'),count(*) FILTER(WHERE location_kind='placed') FROM raw_duck.source_placement_location_history WHERE unit_id=$1`, registered.UnitID).Scan(&received, &placed); err != nil || received != 2 || placed != 2 {
		t.Fatalf("original/new location lineage: %d/%d %v", received, placed, err)
	}
	if err = admin.QueryRow(ctx, `SELECT (SELECT count(*) FROM raw_duck.source_placement_membership_revisions WHERE unit_id=$1),(SELECT count(*) FROM raw_duck.source_placement_boundary_revisions WHERE unit_id=$1),(SELECT count(*) FROM raw_duck.source_placement_category_revisions WHERE unit_id=$1)`, registered.UnitID).Scan(&membership, &boundaryHistory, &categoryHistory); err != nil || membership != 1 || boundaryHistory != 1 || categoryHistory != 2 {
		t.Fatalf("separate declaration histories: %d/%d/%d %v", membership, boundaryHistory, categoryHistory, err)
	}
	// Association preserves prior required IDs/native paths, retains the final physical home, and invalidates older operation snapshots.
	members := append([]placement.Member(nil), readUnit.Members...)
	members[1].Source.VersionID = "received-sidecar-v2"
	mr := readUnit.MemberRevision
	newUnit, err := catalog.EditUnit(ctx, placement.UnitEdit{UnitID: readUnit.UnitID, ExpectedRevision: readUnit.Revision, Members: &members, ExpectedMemberRevision: &mr, DecisionRef: "synthetic:associate"})
	if err != nil {
		t.Fatal(err)
	}
	if newUnit.MemberRevision != 2 || newUnit.FinalHome == nil || *newUnit.FinalHome != *readUnit.FinalHome {
		t.Fatal("member edit lost final home or immutable revision")
	}
	waived := append([]placement.Member(nil), members...)
	waived[0].Required = false
	mr = newUnit.MemberRevision
	if _, err = catalog.EditUnit(ctx, placement.UnitEdit{UnitID: newUnit.UnitID, ExpectedRevision: newUnit.Revision, Members: &waived, ExpectedMemberRevision: &mr, DecisionRef: "waiver"}); !errors.Is(err, placement.ErrConflict) {
		t.Fatalf("required member waiver admitted: %v", err)
	}
	var count int
	if err = admin.QueryRow(ctx, `SELECT count(*) FROM raw_duck.source_placement_receipts WHERE operation_id=$1`, plan.OperationID).Scan(&count); err != nil || count != 1 {
		t.Fatalf("receipt count: %d %v", count, err)
	}
	encoded, _ := json.Marshal(readReceipt)
	if strings.Contains(string(encoded), "evidence") {
		t.Fatal("placement conferred evidence state")
	}
}
