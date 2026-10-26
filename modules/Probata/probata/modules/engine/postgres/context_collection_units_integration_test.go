package postgres

import (
	"context"
	"errors"
	"os"
	"testing"

	"github.com/Cursedpotential/probata/engine/activities"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgxpool"
)

// prepareCollectionSourceFixture creates only the source-registration schema subset in the guarded test database.
// Inputs: isolated admin pool. Outputs: fixture schema. Effects: retained synthetic DDL, never live schema changes.
func prepareCollectionSourceFixture(t *testing.T, ctx context.Context, admin *pgxpool.Pool) {
	t.Helper()
	_, e := admin.Exec(ctx, `CREATE SCHEMA context;
 CREATE TABLE context.source(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),source_key text UNIQUE,provenance_class text);
 CREATE TABLE context.source_version(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),source_id uuid REFERENCES context.source,version_ordinal bigint,workflow_id text UNIQUE,submission_idempotency_key text UNIQUE,declared_format text,acquired_at timestamptz,matter_id uuid,court_case_id uuid);
 CREATE TABLE context.activity_execution(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),source_version_id uuid REFERENCES context.source_version,workflow_id text,activity_name text,idempotency_key text,request_digest bytea,UNIQUE(source_version_id,activity_name,idempotency_key));
 CREATE TABLE context.activity_receipt(id uuid PRIMARY KEY,activity_execution_id uuid REFERENCES context.activity_execution,attempt integer,status text,started_at timestamptz,completed_at timestamptz,result_ref jsonb);
 CREATE TABLE context.source_metadata(source_version_id uuid REFERENCES context.source_version,metadata_class text,metadata jsonb,extractor_id text,extractor_version text,extraction_activity_receipt_id uuid REFERENCES context.activity_receipt,generated_at timestamptz);`)
	if e != nil {
		t.Fatal(e)
	}
}

// verifyCollectionSourceUnit exercises the actual registration writer then enrolls a document before processing.
// Inputs: isolated schema/admin and restricted registry writer. Outputs: verified member with real registered UUID.
// Effects: synthetic metadata only; proves unknown producer pins, exact replay, historical revisions and invalid-source refusal.
func verifyCollectionSourceUnit(t *testing.T, ctx context.Context, admin, writer *pgxpool.Pool, scope collectionreview.Scope) collectionreview.Member {
	t.Helper()
	ddl, e := os.ReadFile("context_collection_units.sql")
	if e != nil {
		t.Fatal(e)
	}
	if _, e = admin.Exec(ctx, string(ddl)); e != nil {
		t.Fatal(e)
	}
	registration, _ := NewContextSourceRegistrationStore(admin)
	req := activities.ContextSourceRegistrationRequest{RequestID: "synthetic-registration", WorkflowID: "context-source:fixture-document", SourceRef: "b2://synthetic/document.md", SourceKind: "document", DeclaredFormat: "markdown", MatterID: scope.MatterID, CourtCaseID: scope.CourtCaseID}
	receipt, e := registration.RegisterContextSource(ctx, req)
	if e != nil {
		t.Fatal(e)
	}
	if _, e = uuid.Parse(receipt.SourceVersionRef); e != nil {
		t.Fatal("actual registration did not return UUID")
	}
	r := collectionreview.SourceRegistration{SourceWorkflowID: req.WorkflowID, SourceRef: req.SourceRef, SourceVersionRef: receipt.SourceVersionRef, RegistrationReceiptRef: receipt.ReceiptRef}
	units, _ := NewContextCollectionUnits(writer)
	first, e := units.EnsureSourceUnit(ctx, scope, r, 0, "unit-create", collectionreview.SourceUnitPins{})
	if e != nil {
		t.Fatal(e)
	}
	if first.SourceVersionID != receipt.SourceVersionRef || first.SourceVersionRef != first.SourceVersionID || first.Generation != "" || first.SupportRef != "" || first.Revision != 1 || first.UnitID == first.SourceVersionID {
		t.Fatalf("identity/pending pins %+v", first)
	}
	replay, e := units.EnsureSourceUnit(ctx, scope, r, 0, "unit-create", collectionreview.SourceUnitPins{})
	if e != nil || replay != first {
		t.Fatalf("lost acknowledgement replay %+v %v", replay, e)
	}
	pins := collectionreview.SourceUnitPins{Generation: "fixture-producer-generation", SupportRef: "file:///synthetic/decoded-document.txt"}
	second, e := units.EnsureSourceUnit(ctx, scope, r, 1, "unit-attach", pins)
	if e != nil || second.Revision != 2 || second.UnitID != first.UnitID {
		t.Fatalf("producer attachment %+v %v", second, e)
	}
	replay, e = units.EnsureSourceUnit(ctx, scope, r, 1, "unit-attach", pins)
	if e != nil || replay != second {
		t.Fatalf("producer replay %+v %v", replay, e)
	}
	newPins := collectionreview.SourceUnitPins{Generation: "fixture-next-generation", SupportRef: "file:///synthetic/next-document.txt"}
	replay, e = units.EnsureSourceUnit(ctx, scope, r, 1, "unit-attach", newPins)
	if e != nil || replay != second {
		t.Fatalf("lost acknowledgement after producer advanced %+v %v", replay, e)
	}
	if _, e = units.EnsureSourceUnit(ctx, scope, r, 2, "unit-attach", newPins); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatalf("same key changed client expectation: %v", e)
	}
	third, e := units.EnsureSourceUnit(ctx, scope, r, 2, "unit-next-generation", newPins)
	if e != nil || third.Revision != 3 || third.Generation != newPins.Generation {
		t.Fatalf("new generation revision %+v %v", third, e)
	}
	cold, _ := NewContextCollectionUnits(writer)
	prior, e := cold.ReadSourceUnit(ctx, scope, second.UnitID, 2)
	if e != nil || prior != second {
		t.Fatalf("previous generation changed %+v %v", prior, e)
	}
	if _, e = units.EnsureSourceUnit(ctx, scope, r, 3, "unit-erase", collectionreview.SourceUnitPins{}); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatalf("known pins erased: %v", e)
	}
	old, e := units.ReadSourceUnit(ctx, scope, first.UnitID, 1)
	if e != nil || old != first {
		t.Fatalf("original unit revision changed %+v %v", old, e)
	}
	opaque := r
	opaque.SourceVersionRef = "source-version:opaque"
	if _, e = units.EnsureSourceUnit(ctx, scope, opaque, 0, "opaque", pins); !errors.Is(e, collectionreview.ErrUnsupportedSourceUnit) {
		t.Fatalf("opaque version became UUID: %v", e)
	}
	wrong := r
	wrong.RegistrationReceiptRef = uuid.NewString()
	if _, e = units.EnsureSourceUnit(ctx, scope, wrong, 0, "bad-receipt", pins); !errors.Is(e, collectionreview.ErrUnsupportedSourceUnit) {
		t.Fatalf("unregistered receipt: %v", e)
	}
	other := scope
	other.ActorSubjectUID = "another-owner"
	if _, e = units.ReadSourceUnit(ctx, other, first.UnitID, 1); !errors.Is(e, collectionreview.ErrNotFound) {
		t.Fatalf("foreign actor unit read: %v", e)
	}
	selected, e := units.ResolveMembers(ctx, scope, []collectionreview.Selection{{SourceHandle: req.WorkflowID, UnitID: second.UnitID, UnitRevision: 2}})
	if e != nil || len(selected) != 1 || selected[0] != second.Member() {
		t.Fatalf("membership resolution %+v %v", selected, e)
	}
	t.Log("actual source-registration writer UUID/receipt -> pre-processing logical unit -> append-only producer attachment -> exact member resolution passed")
	return selected[0]
}
