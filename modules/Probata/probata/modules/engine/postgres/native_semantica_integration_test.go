package postgres

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/url"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativeextraction"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgxpool"
)

// nativeJSONEqual compares every JSON value without mistaking JSONB key order for lost contributor metadata.
// Inputs: typed native snapshots. Outputs: exact semantic equality including quoted revisions. Effects: memory only.
func nativeJSONEqual(a, b any) bool {
	decode := func(v any) any {
		raw, _ := json.Marshal(v)
		d := json.NewDecoder(bytes.NewReader(raw))
		d.UseNumber()
		var out any
		if d.Decode(&out) != nil {
			return nil
		}
		return out
	}
	return reflect.DeepEqual(decode(a), decode(b))
}

// verifyNativeSemanticaResult uses actual issued native revisions and collection SQL for a real external result.
// Inputs: guarded synthetic PostgreSQL fixture, actual private native roots. Outputs: byte/authority assertions.
// Effects: retained synthetic external files only beyond preexisting fixture metadata; no result registration.
func verifyNativeSemanticaResult(t *testing.T, ctx context.Context, admin *pgxpool.Pool, scope collectionreview.Scope, registry *ContextCollectionRegistry, resolver *MixedCollectionMembership, native *NativeReviewStore, workflows nativeWorkflowFixture, collection collectionreview.Snapshot, selections []collectionreview.Selection, inspector *nativereview.PythonInspector) {
	t.Helper()
	root := filepath.Join(inspector.OriginalRoot, "semantica-results")
	producer := &nativeextraction.PythonProducer{Executable: inspector.Executable, ModuleRoot: inspector.ModuleRoot, MasterRoot: inspector.MasterRoot, OriginalRoot: inspector.OriginalRoot, ResultRoot: root}
	worker := &nativeextraction.Worker{Registry: registry, Members: resolver, Native: native, Workflows: workflows, Producer: producer}
	request := nativeextraction.Request{Scope: scope, CollectionID: collection.CollectionID, CollectionRevision: collection.Revision, RequestID: "native-semantica-real-issued", Selections: selections}
	for _, kind := range []string{"dev", "actor", "case", "revision", "unknown", "kind"} {
		bad := request
		bad.Selections = append([]collectionreview.Selection{}, selections...)
		switch kind {
		case "dev":
			bad.Scope.OperatingMode = caseidentity.ModeDev
		case "actor":
			bad.Scope.ActorSubjectUID = "foreign"
		case "case":
			bad.Scope.MatterID = uuid.NewString()
		case "revision":
			bad.CollectionRevision = 999
		case "unknown":
			bad.Selections[0].UnitID = uuid.NewString()
		case "kind":
			bad.Selections[0].Kind = collectionreview.MemberDocument
		}
		if _, e := worker.Run(ctx, bad); e == nil {
			t.Fatal("invalid issued authority accepted", kind)
		}
		if _, e := os.Stat(root); !os.IsNotExist(e) {
			t.Fatal("authority refusal performed result I/O", kind, e)
		}
	}
	before := collectionFixtureCounts(t, ctx, admin)
	// The first enrollment uses a present-original-digest manifest; the second uses
	// the original manifest. They must remain separate exact-pin groups.
	if _, e := worker.Run(ctx, request); e == nil {
		t.Fatal("different exact manifest pins were merged")
	}
	if _, e := os.Stat(root); !os.IsNotExist(e) {
		t.Fatal("mixed pin refusal performed external I/O", e)
	}
	request.Selections = selections[:1]
	result, e := worker.Run(ctx, request)
	if e != nil {
		t.Fatal("actual native Semantica producer", e)
	}
	if result.Profile != nativeextraction.Profile {
		t.Fatal("wrong native result profile")
	}
	location, e := url.Parse(result.ResultRef)
	if e != nil {
		t.Fatal(e)
	}
	raw, e := os.ReadFile(location.Path)
	if e != nil {
		t.Fatal(e)
	}
	hash := sha256.Sum256(raw)
	if int64(len(raw)) != result.Bytes || hex.EncodeToString(hash[:]) != result.SHA256 || result.ResultVersion != result.SHA256 {
		t.Fatal("external byte pin mismatch")
	}
	compact, _ := json.Marshal(result)
	if strings.Contains(string(compact), "PRIVATE-NATIVE-REVIEW-FIXTURE") || !strings.Contains(string(raw), "PRIVATE-NATIVE-REVIEW-FIXTURE") {
		t.Fatal("source body transport boundary failed")
	}
	var bundle struct {
		Profile string `json:"profile"`
		Request struct {
			Authority nativeextraction.Authorized `json:"authority"`
		} `json:"request"`
		Support map[string]struct {
			Observation nativereview.Observation `json:"observation"`
		} `json:"support"`
	}
	if json.Unmarshal(raw, &bundle) != nil || len(bundle.Support) != 1 || len(bundle.Request.Authority.Units) != 1 {
		t.Fatal("missing actual native units")
	}
	for _, u := range bundle.Request.Authority.Units {
		actual, e := native.Read(ctx, scope, u.UnitID, u.Revision)
		if e != nil || !nativeJSONEqual(actual, u) || !nativeJSONEqual(bundle.Support[u.UnitID].Observation, u.Observation) {
			t.Fatal("issued native observation not preserved", e)
		}
	}
	replay, e := worker.Run(ctx, request)
	if e != nil || !reflect.DeepEqual(result, replay) {
		t.Fatal("real issued external replay differs", e)
	}
	second := request
	second.RequestID = "native-semantica-second-pin-group"
	second.Selections = selections[1:]
	secondResult, e := worker.Run(ctx, second)
	if e != nil || secondResult.ResultRef == result.ResultRef {
		t.Fatal("independent exact pin group failed", e)
	}
	var registered int
	if e = admin.QueryRow(ctx, `SELECT count(*) FROM context_review.collection_result`).Scan(&registered); e != nil || registered != 0 {
		t.Fatal("native producer registered result prematurely", e)
	}
	if after := collectionFixtureCounts(t, ctx, admin); after != before {
		t.Fatal("producer changed collection metadata")
	}
	t.Log("actual actor-owned collection/native SQL authority -> real original/native reopen -> real Semantica -> immutable external bytes -> exact cold replay; no result registration or body in compact receipt")
}
