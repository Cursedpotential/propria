package postgres

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/aicontextsource"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/extraction/entities"
	"github.com/Cursedpotential/probata/engine/extraction/flow"
	"github.com/Cursedpotential/probata/engine/extraction/service"
	"github.com/Cursedpotential/probata/engine/sourcemeta"
	"github.com/jackc/pgx/v5/pgxpool"
)

// testNativePackageCandidate proves real working edits, held acceptance and canonical decision commit in disposable PostgreSQL.
// Inputs: the verified backend_package_review_* fixture pool. Output: replacement/hash/ledger/provenance assertions.
// Effects: synthetic native files and tables in that isolated test database only. Pick after base correction fixtures exist.
func testNativePackageCandidate(t *testing.T, pool *pgxpool.Pool) {
	ctx := context.Background()
	ddl := `CREATE SCHEMA working; CREATE SCHEMA analysis;
ALTER TABLE context.source_version ADD COLUMN declared_format text,ADD COLUMN original_object_id uuid;
ALTER TABLE context.source_metadata ADD COLUMN source_version_id uuid,ADD COLUMN metadata_class text,ADD COLUMN extractor_id text,ADD COLUMN metadata jsonb,ADD COLUMN generated_at timestamptz DEFAULT now();
CREATE TABLE working.extraction_run(id uuid PRIMARY KEY,extractor text,extractor_version text,source_summary text,status text,finished_at timestamptz,stats jsonb);
CREATE TABLE working.candidate_fact(id uuid PRIMARY KEY,extraction_run_id uuid,source_raw_table text,source_raw_id text,attrs jsonb,content_sha256 bytea,review_state text,confidence double precision,
 statement text,predicate text,evidence_quote text,domain text,ontology_version text,created_at timestamptz DEFAULT now(),promoted_to_table text,promoted_to_id uuid,promoted_at timestamptz);
CREATE TABLE working.candidate_entity(LIKE working.candidate_fact INCLUDING ALL);
CREATE TABLE working.candidate_event(LIKE working.candidate_fact INCLUDING ALL);
ALTER TABLE working.candidate_event ADD COLUMN summary text,ADD COLUMN event_type text,ADD COLUMN occurred_at timestamptz,ADD COLUMN temporal_confidence double precision;
CREATE TABLE analysis.review_decision(decision_id uuid PRIMARY KEY,target_kind text,target_id uuid,reviewer text,decision text,court_readiness text,rationale text,decided_at timestamptz);`
	if _, err := pool.Exec(ctx, ddl); err != nil {
		t.Fatal(err)
	}
	base := os.Getenv("AI_NATIVE_REPAIR_TEST_ROOT")
	if base == "" {
		t.Fatal("native edit test requires an explicit retained VPS fixture root")
	}
	root, err := os.MkdirTemp(base, "native-package-edit-*")
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv("AI_CONTEXT_ROOT", root)
	original := []byte("A source statement.")
	originalPath, preparedPath := filepath.Join(root, "original.md"), filepath.Join(root, "prepared.json")
	if err := os.WriteFile(originalPath, original, 0600); err != nil {
		t.Fatal(err)
	}
	ref := "b2://synthetic/SourceCorpus/documents/native.md"
	version := "66666666-6666-4666-8666-666666666666"
	preparedRef := "file://" + filepath.ToSlash(preparedPath)
	identity := aicontextsource.Identity{SourceRef: ref, SourceVersionID: version, SourceFormat: "gemini_markdown", SourceSHA256: aicontextsource.Hash(original)}
	prepared, _ := json.Marshal(aicontextsource.Prepared{ContractVersion: "ai-context-v1", Stage: "prepared",
		Source:      identity,
		OriginalRef: "file://" + filepath.ToSlash(originalPath), OriginalSHA256: aicontextsource.Hash(original)})
	if err := os.WriteFile(preparedPath, prepared, 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := pool.Exec(ctx, `INSERT INTO registry.matter VALUES($1::uuid)`, caseidentity.AuthoritativeMatterID); err != nil {
		t.Fatal(err)
	}
	if _, err := pool.Exec(ctx, `INSERT INTO registry.court_case VALUES($1::uuid,$2::uuid)`, caseidentity.AuthoritativeCourtCaseID, caseidentity.AuthoritativeMatterID); err != nil {
		t.Fatal(err)
	}
	if _, err := pool.Exec(ctx, `INSERT INTO context.source VALUES('77777777-7777-4777-8777-777777777777',$1)`, ref); err != nil {
		t.Fatal(err)
	}
	if _, err := pool.Exec(ctx, `INSERT INTO context.source_version VALUES($1::uuid,'77777777-7777-4777-8777-777777777777',$2::uuid,$3::uuid,'gemini_markdown',NULL)`, version, caseidentity.AuthoritativeMatterID, caseidentity.AuthoritativeCourtCaseID); err != nil {
		t.Fatal(err)
	}
	metadata, _ := json.Marshal(map[string]any{"source_ref": ref, "declared_format": "gemini_markdown", "source_sha256": identity.SourceSHA256})
	if _, err := pool.Exec(ctx, `INSERT INTO context.source_metadata(source_version_id,metadata_class,extractor_id,metadata) VALUES($1::uuid,'record_native','context-source-registration',$2::jsonb)`, version, metadata); err != nil {
		t.Fatal(err)
	}
	occurred := time.Date(2026, 10, 24, 12, 0, 0, 0, time.UTC)
	bundlePath := filepath.Join(root, "candidates.json")
	bundle, _ := json.Marshal(map[string]any{"contract_version": "ai-context-v1", "stage": "candidates", "source": identity, "prepared_ref": preparedRef,
		"candidates": []any{map[string]any{"kind": "event", "statement": "Source assertion", "event_type": "observation", "occurred_at": occurred,
			"quote": "source", "status": "unreviewed_context_candidate", "confidence": 0.5,
			"occurrences": []any{map[string]any{"native_json_pointer": "", "start": 2, "end": 8, "unit": "unicode_codepoint"}}}}})
	if err := os.WriteFile(bundlePath, bundle, 0600); err != nil {
		t.Fatal(err)
	}
	fullCandidate := service.AICandidate{AISourcePin: service.AISourcePin{SourceVersionID: version, SourceRef: ref, PreparedRef: preparedRef, SourceSHA256: aicontextsource.Hash(original)},
		SourceSpan: service.AISourceSpan{Start: 2, End: 8, SHA256: aicontextsource.Hash([]byte("source"))}, SpanUnit: "unicode_codepoint",
		Kind: "event", ReportedKind: "event", ReviewDomain: "ai_chat_content", EventType: "observation", OccurredAt: &occurred,
		Statement: "Source assertion", EvidenceQuote: "source", Confidence: 0.5,
		EvidenceBundleRef: "file://" + filepath.ToSlash(bundlePath), EvidenceBundleSHA256: aicontextsource.Hash(bundle)}
	candidate, err := aiCandidateForPersistence(fullCandidate)
	if err != nil {
		t.Fatal(err)
	}
	hash := service.AICandidateDigest(candidate)
	id := flow.DeterministicID("ai_candidate", version, hex.EncodeToString(hash[:]))
	attrs, _ := json.Marshal(map[string]any{"candidate": candidate, "reported_kind": "event", "review_domain": "ai_chat_content", "graph_promotion": "held", "projection_scope": "none",
		"placement": map[string]any{"category": "documents", "package_ref": "b2://synthetic/unit"}})
	if _, err := pool.Exec(ctx, `INSERT INTO working.candidate_event(id,extraction_run_id,source_raw_table,source_raw_id,attrs,content_sha256,review_state,confidence,summary,event_type,occurred_at,evidence_quote,domain,ontology_version)
 VALUES($1::uuid,'88888888-8888-4888-8888-888888888888','context.source_version',$2,$3::jsonb,$4,'pending',0.5,'Source assertion','observation',$5,'','context','probata.ai_content/v1')`, id, version, attrs, hash[:], occurred); err != nil {
		t.Fatal(err)
	}
	store, _ := NewSourceMetadataStore(pool)
	spec := PackageReviewSpec{SourceVersionRef: version, ItemID: "candidate_event:" + id, Operation: "edit", CandidateContentSHA256: hex.EncodeToString(hash[:]),
		Fields: map[string]any{"statement": "Owner corrected assertion"}, SourceRefs: []map[string]any{{"source_ref": ref, "source_version_ref": version, "locator": map[string]any{"prepared_ref": preparedRef, "start": 2, "end": 8}}},
		Reason: "Owner correction", ActorSubjectUID: "synthetic-owner", ActorUsername: "owner", IdempotencyKey: "native-edit"}
	// Every failed verification must leave both the candidate and correction chain untouched.
	for _, scenario := range []string{"stale-digest", "bundle-missing", "bundle-tampered", "original-tampered", "saved-candidate-tampered"} {
		t.Run(scenario, func(t *testing.T) {
			bad := spec
			bad.IdempotencyKey = scenario
			switch scenario {
			case "stale-digest":
				bad.CandidateContentSHA256 = strings.Repeat("a", 64)
			case "bundle-missing":
				if err := os.Rename(bundlePath, bundlePath+".held"); err != nil {
					t.Fatal(err)
				}
				defer func() {
					if err := os.Rename(bundlePath+".held", bundlePath); err != nil {
						t.Fatal(err)
					}
				}()
			case "bundle-tampered", "original-tampered":
				path, restored := bundlePath, bundle
				if scenario == "original-tampered" {
					path, restored = originalPath, original
				}
				if err := os.WriteFile(path, []byte("tampered synthetic fixture"), 0600); err != nil {
					t.Fatal(err)
				}
				defer func() {
					if err := os.WriteFile(path, restored, 0600); err != nil {
						t.Fatal(err)
					}
				}()
			case "saved-candidate-tampered":
				if _, err := pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=jsonb_set(attrs,'{candidate,statement}','"tampered assertion"') WHERE id=$1::uuid`, id); err != nil {
					t.Fatal(err)
				}
				defer func() {
					if _, err := pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=$2::jsonb WHERE id=$1::uuid`, id, attrs); err != nil {
						t.Fatal(err)
					}
				}()
			}
			if _, err := store.PersistPackageReview(ctx, bad); err == nil {
				t.Fatal("invalid edit succeeded")
			}
			var count int
			if err := pool.QueryRow(ctx, `SELECT count(*) FROM context.source_metadata_correction WHERE source_version_id=$1::uuid`, version).Scan(&count); err != nil || count != 0 {
				t.Fatalf("failed edit persisted: %d %v", count, err)
			}
		})
	}
	first, err := store.PersistPackageReview(ctx, spec)
	if err != nil {
		t.Fatal(err)
	}
	var newID, newHash, originalState, originalStatement, category string
	if err := pool.QueryRow(ctx, `SELECT corrected_value->'canonical'->>'candidate_id',corrected_value->'canonical'->>'content_sha256' FROM context.source_metadata_correction WHERE correction_ref=$1::uuid`, first.CorrectionRef).Scan(&newID, &newHash); err != nil {
		t.Fatal(err)
	}
	if newID == id || newHash == spec.CandidateContentSHA256 {
		t.Fatal("edit did not create a real replacement candidate")
	}
	if err := pool.QueryRow(ctx, `SELECT review_state,summary FROM working.candidate_event WHERE id=$1::uuid`, id).Scan(&originalState, &originalStatement); err != nil || originalState != "superseded" || originalStatement != "Source assertion" {
		t.Fatalf("original changed: %s %s %v", originalState, originalStatement, err)
	}
	if err := pool.QueryRow(ctx, `SELECT attrs->'placement'->>'category' FROM working.candidate_event WHERE id=$1::uuid`, newID).Scan(&category); err != nil || category != "documents" {
		t.Fatal("replacement lost category inheritance")
	}
	listed := assertNativePackageCandidateListed(t, pool, version, newID, newHash, "pending", 0.5)
	testNativePackageReadRefusals(t, pool, version, newID, id, newHash, bundlePath, originalPath)
	editReplay, err := store.PersistPackageReview(ctx, spec)
	if err != nil || editReplay.CorrectionRef != first.CorrectionRef {
		t.Fatalf("edit replay changed receipt: %+v %v", editReplay, err)
	}
	assertNativePackageCandidateListed(t, pool, version, newID, newHash, "pending", 0.5)
	stale := spec
	stale.IdempotencyKey = "new-stale-edit"
	if _, err := store.PersistPackageReview(ctx, stale); !errors.Is(err, sourcemeta.ErrStaleRevision) {
		t.Fatalf("stale edit = %v", err)
	}
	changedReplay := spec
	changedReplay.Fields = map[string]any{"statement": "changed retry"}
	if _, err := store.PersistPackageReview(ctx, changedReplay); !errors.Is(err, sourcemeta.ErrIdempotencyConflict) {
		t.Fatalf("changed replay = %v", err)
	}
	// A second edit uses the original immutable bundle although the current assertion digest has changed.
	spec.Revision, spec.CandidateContentSHA256, spec.IdempotencyKey = first.CorrectionRef, listed.ContentSHA256, "native-edit-again"
	spec.Fields = map[string]any{"confidence": 0.8}
	// A failure after candidate replacement must roll back that replacement and its supersession together.
	if _, err := pool.Exec(ctx, `ALTER TABLE context.source_metadata_correction ADD CONSTRAINT synthetic_edit_failure CHECK(change_reason<>'force edit rollback')`); err != nil {
		t.Fatal(err)
	}
	failed := spec
	failed.Reason, failed.IdempotencyKey = "force edit rollback", "native-edit-rollback"
	if _, err := store.PersistPackageReview(ctx, failed); err == nil {
		t.Fatal("forced correction insert failure succeeded")
	}
	var rowCount, correctionCount int
	var currentState string
	if err := pool.QueryRow(ctx, `SELECT review_state,(SELECT count(*) FROM working.candidate_event WHERE source_raw_id=$2),(SELECT count(*) FROM context.source_metadata_correction WHERE source_version_id=$2::uuid) FROM working.candidate_event WHERE id=$1::uuid`, newID, version).Scan(&currentState, &rowCount, &correctionCount); err != nil || currentState != "pending" || rowCount != 2 || correctionCount != 1 {
		t.Fatalf("failed edit was not atomic: %s %d %d %v", currentState, rowCount, correctionCount, err)
	}
	assertNativePackageCandidateListed(t, pool, version, newID, newHash, "pending", 0.5)
	// Even a self-consistent changed digest cannot move an edited candidate to another occurrence.
	var savedAttrs []byte
	if err := pool.QueryRow(ctx, `SELECT attrs FROM working.candidate_event WHERE id=$1::uuid`, newID).Scan(&savedAttrs); err != nil {
		t.Fatal(err)
	}
	var changedAttrs map[string]json.RawMessage
	if err := json.Unmarshal(savedAttrs, &changedAttrs); err != nil {
		t.Fatal(err)
	}
	var changedCandidate service.AICandidate
	if err := json.Unmarshal(changedAttrs["candidate"], &changedCandidate); err != nil {
		t.Fatal(err)
	}
	changedCandidate.SourceSpan.Start = 1
	changedDigest := service.AICandidateDigest(changedCandidate)
	changedAttrs["candidate"], _ = json.Marshal(changedCandidate)
	changedRaw, _ := json.Marshal(changedAttrs)
	if _, err := pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=$2::jsonb,content_sha256=$3 WHERE id=$1::uuid`, newID, changedRaw, changedDigest[:]); err != nil {
		t.Fatal(err)
	}
	changedSupport := spec
	changedSupport.CandidateContentSHA256, changedSupport.IdempotencyKey = hex.EncodeToString(changedDigest[:]), "changed-support"
	if _, err := store.PersistPackageReview(ctx, changedSupport); !errors.Is(err, sourcemeta.ErrStaleRevision) {
		t.Fatalf("changed support = %v", err)
	}
	savedDigest, _ := hex.DecodeString(newHash)
	if _, err := pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=$2::jsonb,content_sha256=$3 WHERE id=$1::uuid`, newID, savedAttrs, savedDigest); err != nil {
		t.Fatal(err)
	}
	second, err := store.PersistPackageReview(ctx, spec)
	if err != nil {
		t.Fatal(err)
	}
	if err := pool.QueryRow(ctx, `SELECT corrected_value->'canonical'->>'candidate_id',corrected_value->'canonical'->>'content_sha256' FROM context.source_metadata_correction WHERE correction_ref=$1::uuid`, second.CorrectionRef).Scan(&newID, &newHash); err != nil {
		t.Fatal(err)
	}
	assertNativePackageCandidateListed(t, pool, version, newID, newHash, "pending", 0.8)
	secondReplay, err := store.PersistPackageReview(ctx, spec)
	if err != nil || secondReplay.CorrectionRef != second.CorrectionRef {
		t.Fatalf("second edit replay: %v %v", secondReplay, err)
	}
	assertNativePackageCandidateListed(t, pool, version, newID, newHash, "pending", 0.8)
	var leaked int
	if err := pool.QueryRow(ctx, `SELECT count(*) FROM working.candidate_event WHERE evidence_quote<>'' OR attrs->'candidate' ? 'evidence_quote'`).Scan(&leaked); err != nil || leaked != 0 {
		t.Fatalf("native quote persisted: %d %v", leaked, err)
	}
	var editedJSON []byte
	if err := pool.QueryRow(ctx, `SELECT attrs->'candidate' FROM working.candidate_event WHERE id=$1::uuid`, newID).Scan(&editedJSON); err != nil {
		t.Fatal(err)
	}
	var persistedEdit service.AICandidate
	if err := json.Unmarshal(editedJSON, &persistedEdit); err != nil {
		t.Fatal(err)
	}
	persistedDigest := service.AICandidateDigest(persistedEdit)
	if persistedEdit.Statement != "Owner corrected assertion" || persistedEdit.Confidence != 0.8 || hex.EncodeToString(persistedDigest[:]) != newHash {
		t.Fatalf("replacement content or digest drift: %+v", persistedEdit)
	}
	spec.Operation, spec.Revision, spec.IdempotencyKey, spec.Fields, spec.CandidateContentSHA256 = "accept", second.CorrectionRef, "native-accept", nil, newHash
	accepted, err := store.PersistPackageReview(ctx, spec)
	if err != nil {
		t.Fatal(err)
	}
	var promotion string
	var decisions int
	if err := pool.QueryRow(ctx, `SELECT attrs->>'graph_promotion',(SELECT count(*) FROM analysis.review_decision) FROM working.candidate_event WHERE id=$1::uuid`, newID).Scan(&promotion, &decisions); err != nil || promotion != "held" || decisions != 0 {
		t.Fatal("accept crossed canonical commit boundary")
	}
	spec.Operation, spec.Revision, spec.IdempotencyKey = "commit", accepted.CorrectionRef, "native-commit"
	if _, err := pool.Exec(ctx, `CREATE FUNCTION analysis.refuse_test_decision() RETURNS trigger LANGUAGE plpgsql AS 'BEGIN RAISE EXCEPTION ''synthetic decision failure''; END'; CREATE TRIGGER refuse_test_decision BEFORE INSERT ON analysis.review_decision FOR EACH ROW EXECUTE FUNCTION analysis.refuse_test_decision()`); err != nil {
		t.Fatal(err)
	}
	if _, err := store.PersistPackageReview(ctx, spec); err == nil {
		t.Fatal("forced canonical writer failure succeeded")
	}
	var head string
	if err := pool.QueryRow(ctx, `SELECT correction_ref::text FROM context.source_metadata_correction WHERE source_version_id=$1::uuid ORDER BY revision DESC LIMIT 1`, version).Scan(&head); err != nil || head != accepted.CorrectionRef {
		t.Fatal("failed decision advanced the correction chain")
	}
	if err := pool.QueryRow(ctx, `SELECT attrs->>'graph_promotion' FROM working.candidate_event WHERE id=$1::uuid`, newID).Scan(&promotion); err != nil || promotion != "held" {
		t.Fatal("failed transaction changed canonical eligibility")
	}
	if _, err := pool.Exec(ctx, `DROP TRIGGER refuse_test_decision ON analysis.review_decision`); err != nil {
		t.Fatal(err)
	}
	committed, err := store.PersistPackageReview(ctx, spec)
	if err != nil {
		t.Fatal(err)
	}
	if err := pool.QueryRow(ctx, `SELECT attrs->>'graph_promotion',(SELECT count(*) FROM analysis.review_decision) FROM working.candidate_event WHERE id=$1::uuid`, newID).Scan(&promotion, &decisions); err != nil || promotion != "approved_context" || decisions != 1 {
		t.Fatalf("canonical decision not written: %s %d %v", promotion, decisions, err)
	}
	replay, err := store.PersistPackageReview(ctx, spec)
	if err != nil || replay.CorrectionRef != committed.CorrectionRef {
		t.Fatalf("canonical replay %v %v", replay, err)
	}
	assertNativePackageCandidateListed(t, pool, version, newID, newHash, "approved", 0.8)
	// An exact original-attempt replay cannot revive owner-superseded content.
	stageStore := &EntityExtractionStore{db: pool}
	attemptID := "88888888-8888-4888-8888-888888888888"
	ids, err := stageStore.StageAICandidates(ctx, "", attemptID, strings.Repeat("c", 64), []service.AICandidate{fullCandidate})
	if err != nil || len(ids) != 1 || ids[0] != id {
		t.Fatalf("repeat model occurrence lost: %v %v", ids, err)
	}
	var attemptCandidate string
	if err := pool.QueryRow(ctx, `SELECT c.id::text FROM working.extraction_run r JOIN working.candidate_event c ON c.extraction_run_id=r.id
 WHERE r.id=$1::uuid AND r.stats->>'source_version_id'=$2 AND r.stats->>'request_digest'=$3 AND c.id=$4::uuid`, attemptID, version, strings.Repeat("c", 64), id).Scan(&attemptCandidate); err != nil || attemptCandidate != id {
		t.Fatalf("retry run-to-candidate binding was not durably retained: %s %v", attemptCandidate, err)
	}
	if err := pool.QueryRow(ctx, `SELECT review_state FROM working.candidate_event WHERE id=$1::uuid`, id).Scan(&originalState); err != nil || originalState != "superseded" {
		t.Fatal("model retry revived owner-superseded candidate")
	}
	if _, err := stageStore.StageAICandidates(ctx, "", flow.DeterministicID("different-model-attempt", version), strings.Repeat("c", 64), []service.AICandidate{fullCandidate}); !errors.Is(err, entities.ErrConflict) {
		t.Fatalf("different extraction attempt bypassed current run binding: %v", err)
	}
	for path, expected := range map[string][]byte{originalPath: original, preparedPath: prepared, bundlePath: bundle} {
		actual, err := os.ReadFile(path)
		if err != nil || string(actual) != string(expected) {
			t.Fatalf("original evidence changed: %s %v", path, err)
		}
	}
}
