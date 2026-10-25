package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/activities"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

// nativeWorkflowFixture supplies controlled existing workflow statuses while actual SQL/file authority executes.
// Inputs: synthetic memo-equivalent progress. Outputs: exact progress/error. Effects: none; no live Temporal claim.
type nativeWorkflowFixture map[string]proffer.ContextProgress

// Status returns a controlled fixture progress value; input workflow ID, output progress/error, no effects.
func (f nativeWorkflowFixture) Status(_ context.Context, id string) (proffer.ContextProgress, error) {
	p, ok := f[id]
	if !ok {
		return p, errors.New("missing synthetic workflow")
	}
	return p, nil
}

// nativeFixtureCatalogSchema installs the actual fixed catalog functions over a minimal synthetic table fixture.
// Inputs: guarded isolated admin/repository. Outputs: actual functions. Effects: additive fixture-only DDL.
func nativeFixtureCatalogSchema(t *testing.T, ctx context.Context, db *pgxpool.Pool, repo string) {
	t.Helper()
	ddl := `CREATE SCHEMA raw_duck;CREATE SCHEMA source_occurrence_api;
 DO $$BEGIN IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='casebible_toolkit_recovery_service') THEN CREATE ROLE casebible_toolkit_recovery_service NOLOGIN;END IF;END$$;
 CREATE TABLE raw_duck.source_occurrences(source text,scope text,path text,source_id text,size bigint,native_hash_kind text,native_hash text,disposition text,b2_key text,metadata jsonb,modtime timestamptz,md5 text,matched_origin text,integrity_status text,integrity_reason text,PRIMARY KEY(source,scope,path,source_id));
 CREATE TABLE raw_duck.atomic_units(unit_id bigint PRIMARY KEY,unit_type text,source text,export_root text,service text,unit_root text,member_count bigint,total_bytes numeric,member_manifest text,content_manifest text,members_without_sha1 bigint,parent_unit_id bigint);
 CREATE TABLE raw_duck.atomic_unit_members(unit_id bigint,key text,PRIMARY KEY(unit_id,key));
 CREATE TABLE raw_duck.casevault_placement(plan_id text,src_key text,dst_key text,src_size bigint,dst_size bigint,src_sha1 text,dst_sha1 text,status text,method text,placed_at timestamptz,proof_level text,verified_at timestamptz,PRIMARY KEY(plan_id,dst_key));`
	if _, e := db.Exec(ctx, ddl); e != nil {
		t.Fatal(e)
	}
	file := filepath.Join(repo, "modules/Consignatio/casebible/tools/ai_workproduct_source_occurrence_api.sql")
	raw, e := os.ReadFile(file)
	if e != nil {
		t.Fatal(e)
	}
	start := strings.Index(string(raw), "CREATE OR REPLACE FUNCTION source_occurrence_api.decode_component(")
	if start < 0 {
		t.Fatal("actual decoder source missing")
	}
	tail := string(raw)[start:]
	end := strings.Index(tail, "END $$;") + len("END $$;")
	if start < 0 || end < 8 {
		t.Fatal("actual decoder source missing")
	}
	if _, e = db.Exec(ctx, tail[:end]); e != nil {
		t.Fatal(e)
	}
	raw, e = os.ReadFile(filepath.Join(repo, "modules/Consignatio/casebible/tools/ai_context_package_catalog_api.sql"))
	if e != nil {
		t.Fatal(e)
	}
	if _, e = db.Exec(ctx, string(raw)); e != nil {
		t.Fatal(e)
	}
}

// TestNativeReviewIsolated exercises actual original registration, fixed catalog, Python reopen and atomic native metadata.
// Inputs: explicit isolated DSN/root/Python executable. Outputs: assertions. Effects: retained synthetic fixture only.
func TestNativeReviewIsolated(t *testing.T) {
	dsn := os.Getenv("U01_NATIVE_TEST_DSN")
	repo := os.Getenv("U01_NATIVE_REPO")
	python := os.Getenv("U01_NATIVE_PYTHON")
	root := os.Getenv("U01_NATIVE_TEST_ROOT")
	if dsn == "" || repo == "" || python == "" || root == "" {
		t.Skip("explicit isolated native fixture required")
	}
	ctx := context.Background()
	admin, e := pgxpool.New(ctx, dsn)
	if e != nil {
		t.Fatal(e)
	}
	defer admin.Close()
	var dbname string
	if e = admin.QueryRow(ctx, "SELECT current_database()").Scan(&dbname); e != nil || !strings.HasPrefix(dbname, "u01_native_") {
		t.Fatal("refusing non-fixture database")
	}
	prepareCollectionSourceFixture(t, ctx, admin)
	nativeFixtureCatalogSchema(t, ctx, admin, repo)
	for _, name := range []string{"context_collection_registry.sql", "native_review.sql"} {
		raw, e := os.ReadFile(name)
		if e != nil {
			t.Fatal(e)
		}
		if _, e = admin.Exec(ctx, string(raw)); e != nil {
			t.Fatal(e)
		}
	}
	config, e := pgxpool.ParseConfig(dsn)
	if e != nil {
		t.Fatal(e)
	}
	config.AfterConnect = func(ctx context.Context, c *pgx.Conn) error {
		_, e := c.Exec(ctx, "SET ROLE context_collection_writer")
		return e
	}
	pool, e := pgxpool.NewWithConfig(ctx, config)
	if e != nil {
		t.Fatal(e)
	}
	defer pool.Close()
	module := filepath.Join(repo, "modules/Probata/probata")
	fixtureRoot := filepath.Join(root, uuid.NewString())
	cmd := exec.CommandContext(ctx, python, filepath.Join(module, "tests/native_review_fixture.py"), fixtureRoot)
	cmd.Dir = module
	cmd.Env = append(os.Environ(), "PYTHONPATH="+module+":"+filepath.Join(module, "tests"))
	raw, e := cmd.Output()
	if e != nil {
		t.Fatalf("actual native fixture producer: %v", e)
	}
	var fixture struct {
		MasterRoot   string                      `json:"master_root"`
		OriginalRoot string                      `json:"original_root"`
		Pin          nativereview.Pin            `json:"pin"`
		SecondPin    nativereview.Pin            `json:"second_pin"`
		LaterPin     nativereview.Pin            `json:"later_pin"`
		DigestPins   map[string]nativereview.Pin `json:"digest_pins"`
		Originals    []nativereview.Original     `json:"originals"`
	}
	if json.Unmarshal(raw, &fixture) != nil {
		t.Fatal("invalid actual fixture receipt")
	}
	scope := collectionreview.Scope{OperatingMode: caseidentity.ModeLive, ActorSubjectUID: "native-owner", MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID}
	workflows := nativeWorkflowFixture{}
	registration, _ := NewContextSourceRegistrationStore(admin)
	catalogStore, _ := NewToolkitRecoveryCatalog(admin)
	var selections []nativereview.SourceSelection
	for i, original := range fixture.Originals {
		workflow := fmt.Sprintf("context-source:native-%d", i)
		sourceRef := fmt.Sprintf("b2://salem-data/synthetic/original-%d.json", i)
		provider := fmt.Sprintf("provider-%d", i)
		registered, e := registration.RegisterContextSource(ctx, activities.ContextSourceRegistrationRequest{RequestID: workflow, WorkflowID: workflow, SourceRef: sourceRef, ProviderVersionID: provider, PackageRef: "synthetic-package", SourceKind: "ai_chat", DeclaredFormat: "chatgpt", MatterID: scope.MatterID, CourtCaseID: scope.CourtCaseID})
		if e != nil {
			t.Fatal(e)
		}
		manifestSHA := nativeDigest(workflow)
		prefix := "b2://salem-data/consignatio/casevault/KnowledgeBase/ai-chats/_Incoming/context-" + manifestSHA + "/"
		c := nativeCatalog{Contract: "ai-context-catalog/v1", Operation: "context-" + manifestSHA, SourceVersionID: registered.SourceVersionRef, SourceRef: sourceRef, ProviderVersionID: provider, SourceFormat: "chatgpt", OriginalSHA256: original.OriginalSHA256, PackageRef: "synthetic-package", ManifestRef: prefix + "package-manifest.json?versionId=manifest", ManifestSHA256: manifestSHA, ReceiptRef: "file:///synthetic/package-receipt.json", ReceiptSHA256: nativeDigest("package-receipt")}
		for _, name := range []string{"original.json", "prepared.json", "work_products.json", "package-manifest.json"} {
			member := nativeCatalogMember{Path: name, SourceRef: "file:///synthetic/" + name, ObjectRef: prefix + name + "?versionId=" + name, VersionID: name, SHA256: nativeDigest(name), Bytes: 2}
			if name == "original.json" {
				member.SourceRef = original.OriginalRef
				member.SHA256 = original.OriginalSHA256
				member.Bytes = original.OriginalBytes
			}
			if name == "package-manifest.json" {
				member.SHA256 = manifestSHA
				member.ObjectRef = c.ManifestRef
				member.VersionID = "manifest"
			}
			c.Members = append(c.Members, member)
		}
		payload, _ := json.Marshal(c)
		payloadSHA := nativeDigestBytes(payload)
		if _, e = catalogStore.RegisterAIContextPackage(ctx, payload, payloadSHA); e != nil {
			t.Fatal(e)
		}
		receipt, _ := json.Marshal(struct {
			Payload       nativeCatalog `json:"payload"`
			PayloadSHA256 string        `json:"payload_sha256"`
			Status        string        `json:"status"`
		}{c, payloadSHA, "complete"})
		receiptPath := filepath.Join(fixtureRoot, fmt.Sprintf("catalog-%d.json", i))
		if e = os.WriteFile(receiptPath, receipt, 0600); e != nil {
			t.Fatal(e)
		}
		workflows[workflow] = proffer.ContextProgress{ContextSummary: proffer.ContextSummary{ActorSubjectUID: scope.ActorSubjectUID, SourceVersionRef: registered.SourceVersionRef, ReceiptRef: registered.ReceiptRef, Package: &proffer.ContextPackageResult{Complete: true, CatalogStatus: "complete", ManifestRef: c.ManifestRef, ManifestSHA256: c.ManifestSHA256, ReceiptRef: c.ReceiptRef, ReceiptSHA256: c.ReceiptSHA256, CatalogReceiptRef: "file://" + receiptPath, CatalogReceiptSHA256: nativeDigestBytes(receipt)}}}
		selections = append(selections, nativereview.SourceSelection{SourceLabel: original.SourceLabel, WorkflowID: workflow})
	}
	store, e := NewNativeReviewStore(pool, workflows, fixtureRoot)
	if e != nil {
		t.Fatal(e)
	}
	inspector := &nativereview.PythonInspector{Executable: python, ModuleRoot: module, MasterRoot: fixture.MasterRoot, OriginalRoot: fixture.OriginalRoot}
	enrollment := &nativereview.Enrollment{Workflows: workflows, Store: store, Inspector: inspector}
	request := nativereview.Request{Scope: scope, Pin: fixture.DigestPins["matching"], Sources: selections, IdempotencyKey: "native-first"}
	// Every invalid declared original pin must fail through the real inspector before even the first native row.
	for variant, pin := range fixture.DigestPins {
		if variant == "matching" {
			continue
		}
		invalid := request
		invalid.Pin = pin
		invalid.IdempotencyKey = "native-invalid-digest-" + variant
		code := "portable_original_digest_invalid"
		if variant == "different_export_same_component" || variant == "wrong_length" {
			code = "portable_original_digest_mismatch"
		} else if variant == "unsupported_algorithm" {
			code = "portable_original_digest_algorithm_unsupported"
		}
		if _, e = enrollment.Enroll(ctx, invalid); !errors.Is(e, nativereview.Dependency(code)) {
			t.Fatalf("optional original receipt %s: expected %s, got %v", variant, code, e)
		}
		var nativeRows, registeredOriginals int
		if e = admin.QueryRow(ctx, `SELECT (SELECT count(*) FROM context_review.native_unit)+(SELECT count(*) FROM context_review.native_unit_revision)+(SELECT count(*) FROM context_review.native_contributor),(SELECT count(*) FROM context.source_version)`).Scan(&nativeRows, &registeredOriginals); e != nil {
			t.Fatal(e)
		}
		if nativeRows != 0 || registeredOriginals != 2 {
			t.Fatalf("failed optional receipt %s changed enrollment/source state: %d %d", variant, nativeRows, registeredOriginals)
		}
	}
	first, e := enrollment.Enroll(ctx, request)
	if e != nil {
		t.Fatal(e)
	}
	if first.Revision != 1 || len(first.Observation.Contributions) != 2 || len(first.Observation.Originals) != 2 {
		t.Fatalf("native cardinality %+v", first)
	}
	replay, e := enrollment.Enroll(ctx, request)
	if e != nil || !reflect.DeepEqual(first, replay) {
		t.Fatalf("replay %v", e)
	}
	secondRequest := request
	secondRequest.Pin = fixture.SecondPin
	secondRequest.IdempotencyKey = "native-second-unit"
	second, e := enrollment.Enroll(ctx, secondRequest)
	if e != nil || second.UnitID == first.UnitID {
		t.Fatalf("many native units per export failed %v", e)
	}
	next := request
	next.Pin = fixture.LaterPin
	next.ExpectedRevision = 1
	next.IdempotencyKey = "native-next-generation"
	later, e := enrollment.Enroll(ctx, next)
	if e != nil || later.UnitID != first.UnitID || later.Revision != 2 {
		t.Fatalf("CAS generation %v", e)
	}
	cold, _ := NewNativeReviewStore(pool, workflows, fixtureRoot)
	old, e := cold.Read(ctx, scope, first.UnitID, 1)
	if e != nil || !reflect.DeepEqual(old, first) {
		t.Fatal("old native revision changed", e)
	}
	next.IdempotencyKey = "native-stale"
	if _, e = enrollment.Enroll(ctx, next); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatal("stale CAS", e)
	}
	changedReplay := request
	changedReplay.Pin = fixture.LaterPin
	if _, e = enrollment.Enroll(ctx, changedReplay); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatal("same key with changed native selection accepted", e)
	}
	other := request
	other.Scope.OperatingMode = caseidentity.ModeDev
	if _, e = enrollment.Enroll(ctx, other); e == nil {
		t.Fatal("Dev mutation accepted")
	}
	other = request
	other.Scope.ActorSubjectUID = "foreign-owner"
	if _, e = enrollment.Enroll(ctx, other); e == nil {
		t.Fatal("cross actor enrollment accepted")
	}
	if _, e = cold.Read(ctx, other.Scope, first.UnitID, 1); !errors.Is(e, collectionreview.ErrNotFound) {
		t.Fatal("foreign cold read", e)
	}
	other = request
	other.Scope.MatterID = uuid.NewString()
	if _, e = enrollment.Enroll(ctx, other); e == nil {
		t.Fatal("foreign case accepted")
	}
	other = request
	other.Sources = other.Sources[:1]
	if _, e = enrollment.Enroll(ctx, other); e == nil {
		t.Fatal("missing contribution accepted")
	}
	originalStatus := workflows[selections[1].WorkflowID]
	bad := originalStatus
	bad.SourceVersionRef = uuid.NewString()
	workflows[selections[1].WorkflowID] = bad
	if _, e = enrollment.Enroll(ctx, request); e == nil {
		t.Fatal("unregistered UUID accepted")
	}
	workflows[selections[1].WorkflowID] = originalStatus
	bad = originalStatus
	bad.ReceiptRef = uuid.NewString()
	workflows[selections[1].WorkflowID] = bad
	if _, e = enrollment.Enroll(ctx, request); e == nil {
		t.Fatal("wrong successful receipt accepted")
	}
	workflows[selections[1].WorkflowID] = originalStatus
	// A real database failure on the second contributor must roll back the revision and head together.
	for _, field := range []string{"provider_version_id", "package_ref"} {
		var before string
		if e = admin.QueryRow(ctx, `SELECT metadata->>$2 FROM context.source_metadata WHERE source_version_id=$1::uuid AND extractor_id='context-source-registration'`, originalStatus.SourceVersionRef, field).Scan(&before); e != nil {
			t.Fatal(e)
		}
		if _, e = admin.Exec(ctx, `UPDATE context.source_metadata SET metadata=jsonb_set(metadata,ARRAY[$2::text],to_jsonb($3::text)) WHERE source_version_id=$1::uuid AND extractor_id='context-source-registration'`, originalStatus.SourceVersionRef, field, "synthetic-wrong-coordinate"); e != nil {
			t.Fatal(e)
		}
		if _, e = enrollment.Enroll(ctx, request); !errors.Is(e, nativereview.Dependency("original_registration_coordinates_mismatch")) {
			t.Fatalf("changed registered %s accepted or misclassified: %v", field, e)
		}
		if _, e = admin.Exec(ctx, `UPDATE context.source_metadata SET metadata=jsonb_set(metadata,ARRAY[$2::text],to_jsonb($3::text)) WHERE source_version_id=$1::uuid AND extractor_id='context-source-registration'`, originalStatus.SourceVersionRef, field, before); e != nil {
			t.Fatal(e)
		}
	}
	var unitsBeforeFailure, revisionsBeforeFailure, contributorsBeforeFailure int
	if e = admin.QueryRow(ctx, `SELECT (SELECT count(*) FROM context_review.native_unit),(SELECT count(*) FROM context_review.native_unit_revision),(SELECT count(*) FROM context_review.native_contributor)`).Scan(&unitsBeforeFailure, &revisionsBeforeFailure, &contributorsBeforeFailure); e != nil {
		t.Fatal(e)
	}
	if unitsBeforeFailure != 2 || revisionsBeforeFailure != 3 || contributorsBeforeFailure != 6 {
		t.Fatal("failed authority checks left partial native state")
	}
	_, e = admin.Exec(ctx, `CREATE FUNCTION context_review.synthetic_fail_second() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN IF NEW.ordinal=1 AND NEW.native_locator='/mapping/n2' THEN RAISE EXCEPTION 'synthetic contributor persistence failure';END IF;RETURN NEW;END$$;CREATE TRIGGER synthetic_fail_second BEFORE INSERT ON context_review.native_contributor FOR EACH ROW EXECUTE FUNCTION context_review.synthetic_fail_second();`)
	if e != nil {
		t.Fatal(e)
	}
	secondRequest.ExpectedRevision = 1
	secondRequest.IdempotencyKey = "native-atomic-failure"
	if _, e = enrollment.Enroll(ctx, secondRequest); e == nil {
		t.Fatal("injected contributor failure did not fail")
	}
	var revisions, contributors int
	var head int64
	if e = admin.QueryRow(ctx, `SELECT current_revision FROM context_review.native_unit WHERE unit_id=$1::uuid`, second.UnitID).Scan(&head); e != nil {
		t.Fatal(e)
	}
	_ = admin.QueryRow(ctx, `SELECT count(*) FROM context_review.native_unit_revision WHERE unit_id=$1::uuid`, second.UnitID).Scan(&revisions)
	_ = admin.QueryRow(ctx, `SELECT count(*) FROM context_review.native_contributor WHERE unit_id=$1::uuid`, second.UnitID).Scan(&contributors)
	if head != 1 || revisions != 1 || contributors != 2 {
		t.Fatalf("partial native transaction persisted: %d %d %d", head, revisions, contributors)
	}
	encoded, _ := json.Marshal(first)
	if strings.Contains(string(encoded), "PRIVATE-NATIVE-REVIEW-FIXTURE") {
		t.Fatal("native body leaked into persisted observation")
	}
	t.Run("MixedCollectionMembership", func(t *testing.T) {
		verifyMixedNativeCollection(t, ctx, admin, pool, scope, workflows, fixtureRoot, first, second, later, inspector)
	})
	t.Log("actual source registration + unchanged catalog SQL + real portable reopen/original comparison + optional original digest authority with nine zero-write refusals + multi-contributor native RLS/CAS/replay/atomic rollback passed; workflow status and catalog B2 placement metadata are synthetic")
}

// nativeDigestBytes describes exact fixture receipt bytes; input bytes, output SHA, no effects.
func nativeDigestBytes(raw []byte) string { return fmt.Sprintf("%x", sha256.Sum256(raw)) }
