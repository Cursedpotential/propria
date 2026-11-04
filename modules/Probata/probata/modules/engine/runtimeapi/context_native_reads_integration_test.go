// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package runtimeapi

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

// nativeReadNoWorkflow fails any accidental processing-authority call from a metadata GET.
// Inputs: any workflow ID. Outputs: refusal. Effects: records calls, never contacts Temporal.
type nativeReadNoWorkflow struct{ calls int }

func (f *nativeReadNoWorkflow) Status(context.Context, string) (proffer.ContextProgress, error) {
	f.calls++
	return proffer.ContextProgress{}, errors.New("GET must not read workflow history")
}

// nativeReadSQL observes production transaction policy while executing real PostgreSQL queries.
// Inputs: real isolated pool. Outputs: actual transactions. Effects: records read-only policy.
type nativeReadSQL struct {
	pool    *pgxpool.Pool
	calls   int
	nonRead int
}

func (f *nativeReadSQL) BeginTx(ctx context.Context, opts pgx.TxOptions) (pgx.Tx, error) {
	f.calls++
	if opts.AccessMode != pgx.ReadOnly || opts.IsoLevel != pgx.RepeatableRead {
		f.nonRead++
	}
	return f.pool.BeginTx(ctx, opts)
}

// TestNativeMetadataReadsIsolated proves production HTTP and SQL over a retained synthetic database clone.
// Inputs: explicit u01_native_read_ database containing prior public fixture registrations.
// Outputs: historical/RLS/zero-one-many/privacy/no-write assertions. Effects: isolated fixture edits only.
func TestNativeMetadataReadsIsolated(t *testing.T) {
	dsn := os.Getenv("U01_NATIVE_READ_DSN")
	if dsn == "" {
		t.Skip("explicit isolated native read fixture required")
	}
	ctx := context.Background()
	admin, err := pgxpool.New(ctx, dsn)
	if err != nil {
		t.Fatal(err)
	}
	defer admin.Close()
	var name string
	if err = admin.QueryRow(ctx, "SELECT current_database()").Scan(&name); err != nil || !strings.HasPrefix(name, "u01_native_read_") {
		t.Fatal("refusing non-fixture database")
	}
	cfg, err := pgxpool.ParseConfig(dsn)
	if err != nil {
		t.Fatal(err)
	}
	cfg.MaxConns = 1
	cfg.AfterConnect = func(ctx context.Context, c *pgx.Conn) error {
		_, err := c.Exec(ctx, "SET ROLE context_collection_writer")
		return err
	}
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		t.Fatal(err)
	}
	defer pool.Close()
	db := &nativeReadSQL{pool: pool}
	workflows := &nativeReadNoWorkflow{}
	native, err := platformpostgres.NewNativeReviewStore(db, workflows, "/unmounted-native-read-proof")
	if err != nil {
		t.Fatal(err)
	}
	registry, err := platformpostgres.NewMixedContextCollectionRegistry(native)
	if err != nil {
		t.Fatal(err)
	}
	var raw []byte
	// Deterministic selection of a synthetic fixture row is setup, never the production version lookup.
	if err = admin.QueryRow(ctx, `SELECT binding FROM context_review.collection_result WHERE binding->>'profile'=$1 ORDER BY collection_id,revision,result_version LIMIT 1`, collectionreview.NativeSemanticaProfile).Scan(&raw); err != nil {
		t.Fatal(err)
	}
	var binding collectionreview.ResultBinding
	if json.Unmarshal(raw, &binding) != nil || collectionreview.ValidateRegisteredResult(binding) != nil {
		t.Fatal("invalid retained public fixture")
	}
	var actor string
	if err = admin.QueryRow(ctx, `SELECT actor_subject_uid FROM context_review.collection WHERE collection_id=$1::uuid`, binding.CollectionID).Scan(&actor); err != nil {
		t.Fatal(err)
	}
	scope := collectionreview.Scope{ActorSubjectUID: actor, MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID, OperatingMode: caseidentity.ModeLive}
	scopes := &collectionAPIFixture{}
	h, err := NewContextNativeReadsHTTPHandler(native, registry, scopes, serviceTokenPath(t))
	if err != nil {
		t.Fatal(err)
	}
	routes := h.Routes()
	resultPath := fmt.Sprintf("/reference-import/context/native-results/%s/revisions/%d/versions/%s", binding.CollectionID, binding.CollectionRevision, binding.ResultVersion)
	member := binding.Members[0]
	unitPath := fmt.Sprintf("/reference-import/context/native-units/%s/revisions/%d", member.UnitID, member.UnitRevision)
	request := func(path string) *http.Request {
		r := newPreviewRequest(http.MethodGet, path, nil)
		r.Header.Set("X-authentik-uid", actor)
		r.Header.Set("X-authentik-username", "synthetic-native-reader")
		return r
	}
	check := func(t *testing.T, path string, want int) string {
		t.Helper()
		out := servePreviewRequest(routes, request(path))
		if out.Code != want {
			t.Fatalf("status %d want %d: %s", out.Code, want, out.Body)
		}
		for _, private := range []string{"file:", "/home/", "observation", "source_label", "native_locator", "result_ref", "support", "extractor_version"} {
			if strings.Contains(out.Body.String(), private) {
				t.Fatalf("private field leaked: %s", private)
			}
		}
		return out.Body.String()
	}
	t.Run("exact_unit_and_result", func(t *testing.T) {
		check(t, unitPath+"?mode=LIVE", 200)
		body := check(t, resultPath+"?mode=LIVE", 200)
		var got NativeResultRead
		if json.Unmarshal([]byte(body), &got) != nil || got.CollectionRevision != binding.CollectionRevision || got.ResultVersion != binding.ResultVersion || len(got.Selections) != len(binding.Members) {
			t.Fatal("compact result mismatch")
		}
	})
	t.Run("historical_after_current_advances", func(t *testing.T) {
		// Append actual fixture revisions and their relational members before advancing heads.
		var uc, cc int64
		if err := admin.QueryRow(ctx, `SELECT current_revision FROM context_review.native_unit WHERE unit_id=$1::uuid`, member.UnitID).Scan(&uc); err != nil {
			t.Fatal(err)
		}
		if err := admin.QueryRow(ctx, `SELECT current_revision FROM context_review.collection WHERE collection_id=$1::uuid`, binding.CollectionID).Scan(&cc); err != nil {
			t.Fatal(err)
		}
		for _, statement := range []string{
			`INSERT INTO context_review.native_unit_revision(unit_id,revision,expected_revision,request_key,request_sha256,observation) SELECT unit_id,$2::bigint,$2::bigint-1,'native-read-history',request_sha256,observation FROM context_review.native_unit_revision WHERE unit_id=$1::uuid AND revision=$3`,
			`INSERT INTO context_review.native_contributor(unit_id,revision,ordinal,source_version_id,registration_receipt_id,source_label,native_locator,component_sha256) SELECT unit_id,$2,ordinal,source_version_id,registration_receipt_id,source_label,native_locator,component_sha256 FROM context_review.native_contributor WHERE unit_id=$1::uuid AND revision=$3`,
		} {
			if _, err := admin.Exec(ctx, statement, member.UnitID, uc+1, member.UnitRevision); err != nil {
				t.Fatal(err)
			}
		}
		for _, statement := range []string{
			`INSERT INTO context_review.collection_revision(collection_id,revision,expected_revision,request_key,request_sha256,title,members) SELECT collection_id,$2::bigint,$2::bigint-1,'native-read-history',request_sha256,title,members FROM context_review.collection_revision WHERE collection_id=$1::uuid AND revision=$3`,
			`INSERT INTO context_review.collection_native_member(collection_id,revision,ordinal,native_unit_id,native_revision,observation_sha256) SELECT collection_id,$2,ordinal,native_unit_id,native_revision,observation_sha256 FROM context_review.collection_native_member WHERE collection_id=$1::uuid AND revision=$3`,
		} {
			if _, err := admin.Exec(ctx, statement, binding.CollectionID, cc+1, binding.CollectionRevision); err != nil {
				t.Fatal(err)
			}
		}
		if _, err := admin.Exec(ctx, `UPDATE context_review.native_unit SET current_revision=$2 WHERE unit_id=$1::uuid`, member.UnitID, uc+1); err != nil {
			t.Fatal(err)
		}
		if _, err := admin.Exec(ctx, `UPDATE context_review.collection SET current_revision=$2 WHERE collection_id=$1::uuid`, binding.CollectionID, cc+1); err != nil {
			t.Fatal(err)
		}
		check(t, unitPath+"?mode=LIVE", 200)
		check(t, resultPath+"?mode=LIVE", 200)
	})
	t.Run("zero_and_scope_isolation", func(t *testing.T) {
		check(t, strings.Replace(resultPath, binding.ResultVersion, strings.Repeat("0", 64), 1)+"?mode=LIVE", 404)
		r := request(resultPath + "?mode=LIVE")
		r.Header.Set("X-authentik-uid", "foreign-native-reader")
		if out := servePreviewRequest(routes, r); out.Code != 404 {
			t.Fatalf("foreign result %d", out.Code)
		}
		r = request(unitPath + "?mode=LIVE")
		r.Header.Set("X-authentik-uid", "foreign-native-reader")
		if out := servePreviewRequest(routes, r); out.Code != 404 {
			t.Fatalf("foreign unit %d", out.Code)
		}
		other := scope
		other.MatterID = "11111111-1111-4111-8111-111111111111"
		if _, err := registry.ResolveNativeResultVersion(ctx, other, binding.CollectionID, binding.CollectionRevision, binding.ResultVersion); !errors.Is(err, collectionreview.ErrInvalid) {
			t.Fatalf("wrong canonical matter: %v", err)
		}
		other = scope
		other.CourtCaseID = "11111111-1111-4111-8111-111111111111"
		if _, err := native.Read(ctx, other, member.UnitID, member.UnitRevision); !errors.Is(err, collectionreview.ErrInvalid) {
			t.Fatalf("wrong canonical court: %v", err)
		}
	})
	t.Run("mode_query_body_and_admission", func(t *testing.T) {
		for _, query := range []string{"", "?mode=", "?mode=%20", "?mode=invalid", "?mode=LIVE&mode=DEV", "?mode=LIVE&result_ref=file:///private", "?mode=LIVE&actor_subject_uid=other", "?mode=LIVE&matter_id=other"} {
			check(t, resultPath+query, 422)
		}
		check(t, resultPath+"?mode=DEV", 200)
		r := request(resultPath + "?mode=LIVE")
		r.Header.Del("X-authentik-uid")
		if out := servePreviewRequest(routes, r); out.Code != 401 {
			t.Fatalf("actor %d", out.Code)
		}
		r = request(resultPath + "?mode=LIVE")
		r.RemoteAddr = "203.0.113.7:1234"
		if out := servePreviewRequest(routes, r); out.Code != 401 {
			t.Fatalf("peer %d", out.Code)
		}
		r = request(resultPath + "?mode=LIVE")
		r.Header.Set("Authorization", "Bearer wrong")
		if out := servePreviewRequest(routes, r); out.Code != 401 {
			t.Fatalf("token %d", out.Code)
		}
		r = request(resultPath + "?mode=LIVE")
		r.ContentLength = 2
		if out := servePreviewRequest(routes, r); out.Code != 422 {
			t.Fatalf("body %d", out.Code)
		}
		check(t, strings.Replace(unitPath, fmt.Sprintf("/revisions/%d", member.UnitRevision), "/revisions/01", 1)+"?mode=LIVE", 422)
		check(t, strings.Replace(resultPath, binding.ResultVersion, strings.ToUpper(binding.ResultVersion), 1)+"?mode=LIVE", 422)
	})
	t.Run("private_binding_identity_and_validation", func(t *testing.T) {
		for _, mutation := range []string{
			`jsonb_set(binding,'{collection_revision}','"999"')`,
			`jsonb_set(binding,'{sha256}','"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"')`,
			`binding || '{"unexpected_content":"must never be returned"}'::jsonb`,
			`jsonb_set(binding,'{members}','[]')`,
		} {
			if _, err := admin.Exec(ctx, `UPDATE context_review.collection_result SET binding=`+mutation+` WHERE collection_id=$1::uuid AND revision=$2 AND result_version=$3 AND result_ref=$4`, binding.CollectionID, binding.CollectionRevision, binding.ResultVersion, binding.ResultRef); err != nil {
				t.Fatal(err)
			}
			out := servePreviewRequest(routes, request(resultPath+"?mode=LIVE"))
			if out.Code != 409 && out.Code != 503 {
				t.Fatalf("corrupt binding accepted %d: %s", out.Code, out.Body)
			}
			if _, err := admin.Exec(ctx, `UPDATE context_review.collection_result SET binding=$5::jsonb WHERE collection_id=$1::uuid AND revision=$2 AND result_version=$3 AND result_ref=$4`, binding.CollectionID, binding.CollectionRevision, binding.ResultVersion, binding.ResultRef, raw); err != nil {
				t.Fatal(err)
			}
		}
	})
	t.Run("missing_original_registration_is_unavailable", func(t *testing.T) {
		id := binding.Members[0].Native.Contributors[0].RegistrationReceiptRef
		var status string
		if err := admin.QueryRow(ctx, `SELECT status FROM context.activity_receipt WHERE id=$1::uuid`, id).Scan(&status); err != nil {
			t.Fatal(err)
		}
		defer admin.Exec(ctx, `UPDATE context.activity_receipt SET status=$2 WHERE id=$1::uuid`, id, status)
		if _, err := admin.Exec(ctx, `UPDATE context.activity_receipt SET status='failed' WHERE id=$1::uuid`, id); err != nil {
			t.Fatal(err)
		}
		check(t, resultPath+"?mode=LIVE", 503)
	})
	t.Run("two_native_candidates_conflict", func(t *testing.T) {
		second := binding
		second.ResultRef = "file:///unmounted-native-read-proof/never-open.json"
		second.Native = &collectionreview.NativeResultMetadata{Request: collectionreview.ResultSectionReference{ResultRef: second.ResultRef, Pointer: "/request"}, Support: collectionreview.ResultSectionReference{ResultRef: second.ResultRef, Pointer: "/support"}, Coverage: collectionreview.ResultSectionReference{ResultRef: second.ResultRef, Pointer: "/coverage"}, ConfigSHA256: binding.Native.ConfigSHA256, Python: binding.Native.Python, Pydantic: binding.Native.Pydantic}
		b, _ := json.Marshal(second)
		sum := sha256.Sum256([]byte(second.ResultRef + "\x00" + second.ResultVersion))
		if _, err := admin.Exec(ctx, `INSERT INTO context_review.collection_result(collection_id,revision,result_ref,result_version,result_key,binding) VALUES($1::uuid,$2,$3,$4,$5,$6::jsonb)`, second.CollectionID, second.CollectionRevision, second.ResultRef, second.ResultVersion, hex.EncodeToString(sum[:]), b); err != nil {
			t.Fatal(err)
		}
		check(t, resultPath+"?mode=LIVE", 409)
		// Retain this ambiguity fixture; agents do not delete it.
	})
	t.Run("missing_dependency_and_absent_mutations", func(t *testing.T) {
		if _, err := NewContextNativeReadsHTTPHandler(nil, registry, scopes, serviceTokenPath(t)); err == nil {
			t.Fatal("nil unit dependency admitted")
		}
		legacy, _ := platformpostgres.NewContextCollectionRegistry(db)
		if _, err := legacy.ResolveNativeResultVersion(ctx, scope, binding.CollectionID, binding.CollectionRevision, binding.ResultVersion); !errors.Is(err, collectionreview.ErrUnavailable) {
			t.Fatalf("missing native authority %v", err)
		}
		for _, path := range []string{unitPath, resultPath, "/reference-import/context/native-extractions", "/reference-import/context/native-verifications", "/reference-import/context/native-operations/unissued"} {
			r := request(path + "?mode=LIVE")
			r.Method = http.MethodPost
			if out := servePreviewRequest(routes, r); out.Code != 404 && out.Code != 405 {
				t.Fatalf("mutation route exposed %d", out.Code)
			}
		}
	})
	if db.calls == 0 || db.nonRead != 0 || workflows.calls != 0 {
		t.Fatalf("GET effects: SQL=%d non-read=%d workflows=%d", db.calls, db.nonRead, workflows.calls)
	}
	t.Logf("real PostgreSQL fixture=%s collection=%s revision=%d; all %d store transactions READ ONLY REPEATABLE READ; workflow calls=0", name, binding.CollectionID, binding.CollectionRevision, db.calls)
}
