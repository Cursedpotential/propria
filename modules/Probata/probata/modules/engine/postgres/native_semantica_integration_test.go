package postgres

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"net/url"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"sync"
	"sync/atomic"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativeextraction"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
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

// nativeResultAckDB wraps only actual commits to exercise an unknown acknowledgment after persistence.
// Inputs: real fixture DB. Outputs: real transaction wrapper. Effects: one injected error after successful Commit.
type nativeResultAckDB struct {
	SourcePlacementDB
	committed atomic.Bool
}

// BeginTx delegates real PostgreSQL transaction creation; inputs context/options, outputs wrapped transaction.
func (d *nativeResultAckDB) BeginTx(ctx context.Context, o pgx.TxOptions) (pgx.Tx, error) {
	tx, e := d.SourcePlacementDB.BeginTx(ctx, o)
	if e != nil {
		return nil, e
	}
	return &nativeResultAckTx{Tx: tx, db: d}, nil
}

// nativeResultAckTx retains all real SQL behavior and changes only the first successful commit acknowledgment.
type nativeResultAckTx struct {
	pgx.Tx
	db *nativeResultAckDB
}

// Commit commits first, then injects uncertainty; inputs context, output error, actual persistent SQL effects.
func (tx *nativeResultAckTx) Commit(ctx context.Context) error {
	if e := tx.Tx.Commit(ctx); e != nil {
		return e
	}
	if tx.db.committed.CompareAndSwap(false, true) {
		return errors.New("synthetic lost commit acknowledgment")
	}
	return nil
}

// nativeResultBeginDB changes controlled fixture authority after preflight and before the real SQL transaction.
type nativeResultBeginDB struct {
	SourcePlacementDB
	before func()
}

// BeginTx invokes the fixture seam then starts the real transaction; outputs actual tx, effects fixture SQL only.
func (d *nativeResultBeginDB) BeginTx(ctx context.Context, o pgx.TxOptions) (pgx.Tx, error) {
	if o.AccessMode != pgx.ReadOnly && d.before != nil {
		d.before()
	}
	return d.SourcePlacementDB.BeginTx(ctx, o)
}

// changedNativeReceipt preserves actual production and changes one receipt field to exercise independent inspection.
type changedNativeReceipt struct {
	nativeextraction.Producer
	change func(*nativeextraction.Receipt)
}

// Produce invokes real extraction/replay before fixture corruption; inputs authority, outputs changed metadata only.
func (p changedNativeReceipt) Produce(ctx context.Context, a nativeextraction.Authorized) (nativeextraction.Receipt, error) {
	r, e := p.Producer.Produce(ctx, a)
	if e == nil {
		p.change(&r)
	}
	return r, e
}

// verifyNativeResultRegistration proves actual source/byte authority and the separate external/SQL failure boundaries.
// Inputs: owned isolated PostgreSQL, real native inspector/producer and issued units. Outputs: retained proof files.
// Effects: synthetic append-only result metadata and controlled fixture fault injections; no production DDL or deletes.
func verifyNativeResultRegistration(t *testing.T, ctx context.Context, admin *pgxpool.Pool, scope collectionreview.Scope, registry *ContextCollectionRegistry, native *NativeReviewStore, resolver *MixedCollectionMembership, first, second nativereview.Snapshot, doc collectionreview.Member, inspector *nativereview.PythonInspector) {
	t.Helper()
	// Earlier fault receipts are complete; retain their named triggers but disable them for this distinct fixture.
	if _, e := admin.Exec(ctx, `ALTER TABLE context_review.native_contributor DISABLE TRIGGER synthetic_fail_second; ALTER TABLE context_review.collection_native_member DISABLE TRIGGER synthetic_collection_second`); e != nil {
		t.Fatal(e)
	}
	pin := first.Observation.Pin
	pin.NativeUnitID = second.Observation.Pin.NativeUnitID
	observation, e := inspector.Inspect(ctx, pin, second.Observation.Originals)
	if e != nil {
		t.Fatal(e)
	}
	aligned, e := native.Enroll(ctx, scope, observation, second.Revision, "native-result-same-pin")
	if e != nil {
		t.Fatal(e)
	}
	collection, e := registry.Append(ctx, scope, collectionreview.Change{Title: "Native result association fixture", IdempotencyKey: "native-result-collection", Members: []collectionreview.Member{doc, nativeCollectionMember(first), nativeCollectionMember(aligned)}})
	if e != nil {
		t.Fatal(e)
	}
	root := filepath.Join(inspector.OriginalRoot, "registered-semantica-results")
	producer := &nativeextraction.PythonProducer{Executable: inspector.Executable, ModuleRoot: inspector.ModuleRoot, MasterRoot: inspector.MasterRoot, OriginalRoot: inspector.OriginalRoot, ResultRoot: root}
	worker := &nativeextraction.Worker{Registry: registry, Members: resolver, Native: native, Workflows: native.workflows, Producer: producer}
	request := nativeextraction.Request{Scope: scope, CollectionID: collection.CollectionID, CollectionRevision: collection.Revision, RequestID: "native-registration-rollback", Selections: []collectionreview.Selection{{Kind: collectionreview.MemberNativeAI, UnitID: first.UnitID, UnitRevision: first.Revision}, {Kind: collectionreview.MemberNativeAI, UnitID: aligned.UnitID, UnitRevision: aligned.Revision}}}
	count := func() int {
		var n int
		if e := admin.QueryRow(ctx, `SELECT count(*) FROM context_review.collection_result WHERE collection_id=$1::uuid`, collection.CollectionID).Scan(&n); e != nil {
			t.Fatal(e)
		}
		return n
	}
	if _, e = admin.Exec(ctx, `CREATE FUNCTION context_review.synthetic_result_after_insert() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'synthetic result failure after insertion';END$$; CREATE TRIGGER synthetic_result_after_insert AFTER INSERT ON context_review.collection_result FOR EACH ROW EXECUTE FUNCTION context_review.synthetic_result_after_insert();`); e != nil {
		t.Fatal(e)
	}
	if _, e = associateNativeActivity(ctx, worker, request, producer); e == nil || count() != 0 {
		t.Fatal("AFTER INSERT did not roll back", e)
	}
	files, e := filepath.Glob(filepath.Join(root, "retained_extraction", "*.json"))
	if e != nil || len(files) != 1 {
		t.Fatal("external artifact missing after SQL rollback", e, files)
	}
	before, e := os.ReadFile(files[0])
	if e != nil {
		t.Fatal(e)
	}
	if _, e = admin.Exec(ctx, `ALTER TABLE context_review.collection_result DISABLE TRIGGER synthetic_result_after_insert`); e != nil {
		t.Fatal(e)
	}
	receipt, e := associateNativeActivity(ctx, worker, request, producer)
	if e != nil || count() != 1 {
		t.Fatal("retry registration", e)
	}
	after, _ := os.ReadFile(files[0])
	if !bytes.Equal(before, after) {
		t.Fatal("retry changed external artifact")
	}
	changedSameKey := request
	changedSameKey.Selections = request.Selections[:1]
	if _, e = associateNativeActivity(ctx, worker, changedSameKey, producer); e == nil || count() != 1 {
		t.Fatal("changed same-key selection accepted", e)
	}
	selection := collectionreview.ResultSelection{CollectionID: collection.CollectionID, CollectionRevision: 1, ResultRef: receipt.ResultRef, ResultVersion: receipt.ResultVersion}
	cold, _ := NewMixedContextCollectionRegistry(native)
	coldWorker := *worker
	coldWorker.Registry = cold
	binding, e := cold.ResolveResult(ctx, scope, selection)
	if e != nil || binding.Native == nil || len(binding.Members) != 2 {
		t.Fatal("cold registered metadata", e)
	}
	var stored []byte
	if e = admin.QueryRow(ctx, `SELECT binding FROM context_review.collection_result WHERE collection_id=$1::uuid AND result_ref=$2`, collection.CollectionID, receipt.ResultRef).Scan(&stored); e != nil {
		t.Fatal(e)
	}
	var decoded collectionreview.ResultBinding
	if json.Unmarshal(stored, &decoded) != nil || !reflect.DeepEqual(decoded, binding) {
		t.Fatal("actual SQL JSON differs")
	}
	for _, sentinel := range []string{"PRIVATE-NATIVE-REVIEW-FIXTURE", `"observation"`, `"evidence_quote"`, `"source_support"`, `"entities"`, `"content"`} {
		if bytes.Contains(stored, []byte(sentinel)) {
			t.Fatal("body/support in PostgreSQL", sentinel)
		}
	}
	if e = os.WriteFile(filepath.Join(root, "registered-native-binding.json"), stored, 0600); e != nil {
		t.Fatal(e)
	}
	if e = os.WriteFile(filepath.Join(root, "registered-native-receipt.json"), func() []byte { raw, _ := json.Marshal(receipt); return raw }(), 0600); e != nil {
		t.Fatal(e)
	}
	verified, e := verifyNativeActivity(ctx, &coldWorker, scope, selection, producer)
	if e != nil || !reflect.DeepEqual(verified, receipt) {
		t.Fatal("cold exact byte verification", e)
	}
	if !errors.Is(collectionreview.ValidateResult(binding), collectionreview.ErrNativeResultUnavailable) {
		t.Fatal("association enabled graph")
	}
	ackDB := &nativeResultAckDB{SourcePlacementDB: native.db}
	ackRegistry := &ContextCollectionRegistry{db: ackDB, native: native}
	ackWorker := *worker
	ackWorker.Registry = ackRegistry
	ackRequest := request
	ackRequest.RequestID = "native-registration-lost-ack"
	if _, e = associateNativeActivity(ctx, &ackWorker, ackRequest, producer); e == nil || !ackDB.committed.Load() || count() != 2 {
		t.Fatal("lost acknowledgment was not after real commit", e)
	}
	var ackBindingRaw []byte
	if e = admin.QueryRow(ctx, `SELECT binding FROM context_review.collection_result WHERE collection_id=$1::uuid AND binding->>'request_id'=$2`, collection.CollectionID, ackRequest.RequestID).Scan(&ackBindingRaw); e != nil {
		t.Fatal(e)
	}
	var ackBinding collectionreview.ResultBinding
	_ = json.Unmarshal(ackBindingRaw, &ackBinding)
	ackSelection := collectionreview.ResultSelection{CollectionID: collection.CollectionID, CollectionRevision: 1, ResultRef: ackBinding.ResultRef, ResultVersion: ackBinding.ResultVersion}
	ackVerified, e := verifyNativeActivity(ctx, &coldWorker, scope, ackSelection, producer)
	if e != nil {
		t.Fatal("lostack cold read", e)
	}
	ackReplay, e := associateNativeActivity(ctx, worker, ackRequest, producer)
	if e != nil || !reflect.DeepEqual(ackVerified, ackReplay) || count() != 2 {
		t.Fatal("lostack retry duplicated/changed result", e)
	}
	raceRequest := request
	raceRequest.RequestID = "native-registration-identical-race"
	var wg sync.WaitGroup
	results := make(chan error, 2)
	for i := 0; i < 2; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			_, e := associateNativeActivity(ctx, worker, raceRequest, producer)
			results <- e
		}()
	}
	wg.Wait()
	close(results)
	for e := range results {
		if e != nil {
			t.Fatal("identical actual producer race", e)
		}
	}
	if count() != 3 {
		t.Fatal("identical race duplicated rows")
	}
	bad := binding
	bad.Bytes++
	if e = registry.RegisterResult(ctx, scope, bad); !errors.Is(e, collectionreview.ErrConflict) || count() != 3 {
		t.Fatal("changed binding overwrote", e)
	}
	for _, name := range []string{"digest", "length", "pointer", "ref", "version"} {
		corrupt := *worker
		corrupt.Producer = changedNativeReceipt{Producer: producer, change: func(r *nativeextraction.Receipt) {
			switch name {
			case "digest":
				r.SHA256 = strings.Repeat("f", 64)
			case "length":
				r.Bytes++
			case "pointer":
				r.Support.Pointer = "/entities"
			case "ref":
				r.ResultRef = "file:///outside.json"
			case "version":
				r.ResultVersion = "invented"
			}
		}}
		if _, e = associateNativeActivity(ctx, &corrupt, request, producer); e == nil || count() != 3 {
			t.Fatal("forged producer receipt accepted", name, e)
		}
	}
	for _, name := range []string{"dev", "actor", "case", "revision", "member"} {
		badRequest := request
		badRequest.Selections = append([]collectionreview.Selection{}, request.Selections...)
		switch name {
		case "dev":
			badRequest.Scope.OperatingMode = caseidentity.ModeDev
		case "actor":
			badRequest.Scope.ActorSubjectUID = "foreign"
		case "case":
			badRequest.Scope.MatterID = uuid.NewString()
		case "revision":
			badRequest.CollectionRevision = 999
		case "member":
			badRequest.Selections[1].UnitID = uuid.NewString()
		}
		if _, e = associateNativeActivity(ctx, worker, badRequest, producer); e == nil || count() != 3 {
			t.Fatal("bad registration authority accepted", name, e)
		}
	}
	// Mutate the SECOND original's existing registration after external preflight, then restore exact fixture metadata.
	original := aligned.Observation.Originals[1]
	var savedMetadata []byte
	if e = admin.QueryRow(ctx, `SELECT metadata FROM context.source_metadata WHERE source_version_id=$1::uuid AND metadata_class='record_native' AND extractor_id='context-source-registration'`, original.SourceVersionID).Scan(&savedMetadata); e != nil {
		t.Fatal(e)
	}
	changeOriginal := func() {
		if _, e := admin.Exec(ctx, `UPDATE context.source_metadata SET metadata=jsonb_set(metadata,'{provider_version_id}','"synthetic-reassociated"'::jsonb) WHERE source_version_id=$1::uuid AND metadata_class='record_native' AND extractor_id='context-source-registration'`, original.SourceVersionID); e != nil {
			t.Fatal(e)
		}
	}
	restoreOriginal := func() {
		if _, e := admin.Exec(ctx, `UPDATE context.source_metadata SET metadata=$2::jsonb WHERE source_version_id=$1::uuid AND metadata_class='record_native' AND extractor_id='context-source-registration'`, original.SourceVersionID, savedMetadata); e != nil {
			t.Fatal(e)
		}
	}
	hook := &ContextCollectionRegistry{db: &nativeResultBeginDB{SourcePlacementDB: native.db, before: changeOriginal}, native: native}
	hookWorker := *worker
	hookWorker.Registry = hook
	_, e = associateNativeActivity(ctx, &hookWorker, request, producer)
	restoreOriginal()
	if e == nil || count() != 3 {
		t.Fatal("same-tx second-original recheck missing")
	}
	changeOriginal()
	_, coldErr := cold.ResolveResult(ctx, scope, selection)
	_, workerErr := associateNativeActivity(ctx, worker, request, producer)
	restoreOriginal()
	if coldErr == nil || workerErr == nil || count() != 3 {
		t.Fatal("changed second original survived replay/cold reopen")
	}
	contributor := binding.Members[1].Native.Contributors[1]
	if _, e = admin.Exec(ctx, `UPDATE context_review.native_contributor SET component_sha256=repeat('f',64) WHERE unit_id=$1::uuid AND revision=$2 AND ordinal=1`, aligned.UnitID, aligned.Revision); e != nil {
		t.Fatal(e)
	}
	_, coldErr = cold.ResolveResult(ctx, scope, selection)
	if _, e = admin.Exec(ctx, `UPDATE context_review.native_contributor SET component_sha256=$3 WHERE unit_id=$1::uuid AND revision=$2 AND ordinal=1`, aligned.UnitID, aligned.Revision, contributor.ComponentSHA256); e != nil {
		t.Fatal(e)
	}
	if coldErr == nil {
		t.Fatal("changed relational contributor accepted")
	}
	// Preserve both original and corrupted files; never delete fixture bytes.
	if e = os.Rename(files[0], files[0]+".retained-original"); e != nil {
		t.Fatal(e)
	}
	if _, e = verifyNativeActivity(ctx, &coldWorker, scope, selection, producer); e == nil {
		t.Fatal("missing file accepted")
	}
	if e = os.WriteFile(files[0], []byte("synthetic corrupt bytes"), 0600); e != nil {
		t.Fatal(e)
	}
	if _, e = verifyNativeActivity(ctx, &coldWorker, scope, selection, producer); e == nil {
		t.Fatal("tampered file accepted")
	}
	if e = os.Rename(files[0], files[0]+".retained-corrupt"); e != nil {
		t.Fatal(e)
	}
	if e = os.Rename(files[0]+".retained-original", files[0]); e != nil {
		t.Fatal(e)
	}
	next, e := registry.Append(ctx, scope, collectionreview.Change{CollectionID: collection.CollectionID, ExpectedRevision: 1, IdempotencyKey: "native-result-head-advance", Title: "Document-only later revision", Members: []collectionreview.Member{doc}})
	if e != nil || next.Revision != 2 {
		t.Fatal("head advance", e)
	}
	if _, e = verifyNativeActivity(ctx, &coldWorker, scope, selection, producer); e != nil {
		t.Fatal("historical exact result lost", e)
	}
	changedRequest := request
	changedRequest.CollectionRevision = 2
	if _, e = associateNativeActivity(ctx, worker, changedRequest, producer); e == nil {
		t.Fatal("new head silently rebound result")
	}
	final, _ := os.ReadFile(files[0])
	if !bytes.Equal(final, before) || count() != 3 {
		t.Fatal("preserved external bytes/association changed")
	}
	verifyNativeWorkflow(t, worker, request, producer, root, receipt)
	t.Log("actual two-unit/multi-original native result, metadata-only SQL readback, pool1, AFTER INSERT rollback with retained artifact/retry, AFTER REAL COMMIT lostack/coldread, identical race, same-tx second-original recheck, corruption refusals and historical head independence passed")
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
	if _, e := associateNativeActivity(ctx, worker, request, producer); e == nil {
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
