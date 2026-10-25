package postgres

import (
	"context"
	"encoding/json"
	"errors"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgxpool"
	"os"
	"reflect"
	"strings"
	"testing"
)

// collectionFixtureCounts reads all membership persistence counts to detect partial writes after rejected commands.
// Inputs: guarded isolated admin. Outputs: table counts. Effects: SELECT only; source tables are never changed here.
func collectionFixtureCounts(t *testing.T, ctx context.Context, db *pgxpool.Pool) [3]int {
	t.Helper()
	var out [3]int
	if e := db.QueryRow(ctx, `SELECT (SELECT count(*) FROM context_review.collection),(SELECT count(*) FROM context_review.collection_revision),(SELECT count(*) FROM context_review.collection_native_member)`).Scan(&out[0], &out[1], &out[2]); e != nil {
		t.Fatal(e)
	}
	return out
}

// cloneCollectionMembers isolates negative fixture edits without mutating another immutable snapshot.
// Inputs: metadata members. Outputs: deep copy. Effects: in-memory JSON only.
func cloneCollectionMembers(in []collectionreview.Member) []collectionreview.Member {
	raw, _ := json.Marshal(in)
	var out []collectionreview.Member
	_ = json.Unmarshal(raw, &out)
	return out
}

// verifyMixedNativeCollection exercises the existing collection path with actual registered document/native units.
// Inputs: guarded native fixture and issued revisions. Outputs: membership/RLS/atomicity assertions.
// Effects: retained synthetic metadata and test triggers only; no alternate collection store or real case data.
func verifyMixedNativeCollection(t *testing.T, ctx context.Context, admin, writer *pgxpool.Pool, scope collectionreview.Scope, workflows nativeWorkflowFixture, root string, first, second, later nativereview.Snapshot, inspector *nativereview.PythonInspector) {
	t.Helper()
	ddl, e := os.ReadFile("context_collection_native.sql")
	if e != nil {
		t.Fatal(e)
	}
	if _, e = admin.Exec(ctx, string(ddl)); e != nil {
		t.Fatal(e)
	}
	doc := verifyCollectionSourceUnit(t, ctx, admin, writer, scope)
	// One connection proves authority checks do not open nested transactions while holding the collection lock.
	cfg := writer.Config()
	cfg.MaxConns = 1
	single, e := pgxpool.NewWithConfig(ctx, cfg)
	if e != nil {
		t.Fatal(e)
	}
	defer single.Close()
	native, e := NewNativeReviewStore(single, workflows, root)
	if e != nil {
		t.Fatal(e)
	}
	registry, e := NewMixedContextCollectionRegistry(native)
	if e != nil {
		t.Fatal(e)
	}
	resolver, e := NewMixedCollectionMembership(native)
	if e != nil {
		t.Fatal(e)
	}
	adapter := &collectionreview.MembershipActivity{Registry: registry, Resolver: resolver}
	legacy, _ := NewContextCollectionRegistry(single)
	legacyChange := collectionreview.Change{Title: "Existing document selection", IdempotencyKey: "legacy-document-collection", Members: []collectionreview.Member{doc}}
	original, e := legacy.Append(ctx, scope, legacyChange)
	if e != nil {
		t.Fatal(e)
	}
	var originalFingerprint string
	if e = admin.QueryRow(ctx, `SELECT request_sha256 FROM context_review.collection_revision WHERE collection_id=$1::uuid AND revision=1`, original.CollectionID).Scan(&originalFingerprint); e != nil {
		t.Fatal(e)
	}
	legacyReplay, e := registry.Append(ctx, scope, legacyChange)
	if e != nil || !reflect.DeepEqual(original, legacyReplay) {
		t.Fatal("legacy create replay changed", e)
	}
	docSelection := collectionreview.Selection{SourceHandle: "context-source:fixture-document", UnitID: doc.UnitID, UnitRevision: doc.UnitRevision}
	legacyAlias := docSelection
	legacyAlias.UnitID = strings.ToUpper(doc.UnitID)
	legacyUnits, _ := NewContextCollectionUnits(single)
	if resolved, e := legacyUnits.ResolveMembers(ctx, scope, []collectionreview.Selection{legacyAlias}); e != nil || !collectionreview.EqualMember(resolved[0], doc) {
		t.Fatal("legacy document selector behavior changed", e)
	}
	one := collectionreview.Selection{Kind: collectionreview.MemberNativeAI, UnitID: first.UnitID, UnitRevision: first.Revision}
	two := collectionreview.Selection{Kind: collectionreview.MemberNativeAI, UnitID: second.UnitID, UnitRevision: second.Revision}
	request := collectionreview.MembershipRequest{Scope: scope, CollectionID: original.CollectionID, ExpectedRevision: 1, IdempotencyKey: "mixed-members", Title: "One logical collection", Selections: []collectionreview.Selection{docSelection, one, two}}
	mixed, e := adapter.Apply(ctx, request)
	if e != nil {
		t.Fatal(e)
	}
	if mixed.CollectionID != original.CollectionID || mixed.Revision != 2 || len(mixed.Members) != 3 || !collectionreview.EqualMember(mixed.Members[0], doc) {
		t.Fatal("native selection replaced unrelated document or collection")
	}
	for _, member := range mixed.Members[1:] {
		if member.Kind != collectionreview.MemberNativeAI || member.SourceVersionID != "" || member.Native == nil || len(member.Native.Contributors) != 2 {
			t.Fatal("native contributor set or independent identity lost")
		}
	}
	if mixed.Members[1].Native.Contributors[0].SourceVersionID != mixed.Members[2].Native.Contributors[0].SourceVersionID {
		t.Fatal("multiple units from same export lost association")
	}
	t.Run("NativeSemanticaExternalResult", func(t *testing.T) {
		verifyNativeSemanticaResult(t, ctx, admin, scope, registry, resolver, native, workflows, mixed, []collectionreview.Selection{one, two}, inspector)
	})
	replay, e := adapter.Apply(ctx, request)
	if e != nil || !reflect.DeepEqual(mixed, replay) {
		t.Fatal("mixed replay changed", e)
	}
	cold, e := legacy.Read(ctx, scope, mixed.CollectionID, 2)
	if e != nil || !reflect.DeepEqual(cold, mixed) {
		t.Fatal("mixed cold reopen changed", e)
	}
	prior, e := legacy.Read(ctx, scope, original.CollectionID, 1)
	if e != nil || !reflect.DeepEqual(prior, original) {
		t.Fatal("document history replaced", e)
	}
	explicitDoc := docSelection
	explicitDoc.Kind = collectionreview.MemberDocument
	selected, e := resolver.ResolveMembers(ctx, scope, []collectionreview.Selection{explicitDoc})
	if e != nil || selected[0].Kind != collectionreview.MemberDocument || selected[0].SourceVersionID != doc.SourceVersionID {
		t.Fatal("explicit document kind changed singular anchor", e)
	}
	exclude := request
	exclude.ExpectedRevision = 2
	exclude.IdempotencyKey = "exclude-native-by-omission"
	exclude.Selections = []collectionreview.Selection{docSelection, two}
	excluded, e := adapter.Apply(ctx, exclude)
	if e != nil || excluded.Revision != 3 || len(excluded.Members) != 2 {
		t.Fatal("native exclusion by omission failed", e)
	}
	retained, e := registry.Read(ctx, scope, mixed.CollectionID, 2)
	if e != nil || !reflect.DeepEqual(retained, mixed) {
		t.Fatal("omission changed old snapshot", e)
	}
	advanced := request
	advanced.ExpectedRevision = 3
	advanced.IdempotencyKey = "explicit-later-native-revision"
	advanced.Selections = []collectionreview.Selection{docSelection, {Kind: collectionreview.MemberNativeAI, UnitID: later.UnitID, UnitRevision: later.Revision}, two}
	current, e := adapter.Apply(ctx, advanced)
	if e != nil || current.Revision != 4 || current.Members[1].UnitRevision != later.Revision {
		t.Fatal("explicit native revision selection failed", e)
	}
	before := collectionFixtureCounts(t, ctx, admin)
	// Even the restricted SQL writer cannot attach a native reference to a document-only snapshot slot.
	tx, e := registry.beginCollection(ctx, scope, false)
	if e != nil {
		t.Fatal(e)
	}
	_, mismatchedSlot := tx.Exec(ctx, `INSERT INTO context_review.collection_native_member(collection_id,revision,ordinal,native_unit_id,native_revision,observation_sha256) VALUES($1::uuid,1,0,$2::uuid,$3,$4)`, original.CollectionID, first.UnitID, first.Revision, mixed.Members[1].Native.ObservationSHA256)
	_ = tx.Rollback(ctx)
	if !errors.Is(collectionError(mismatchedSlot), collectionreview.ErrInvalid) {
		t.Fatal("native association accepted in document snapshot slot", mismatchedSlot)
	}
	badRequests := map[string]collectionreview.MembershipRequest{}
	for _, name := range []string{"unknown-kind", "implicit-native", "native-document-id", "document-native-id", "native-handle", "unknown-id", "unknown-revision", "foreign-actor", "foreign-case", "dev", "duplicate", "stale-cas"} {
		bad := request
		bad.IdempotencyKey = "reject-" + name
		bad.CollectionID = ""
		bad.ExpectedRevision = 0
		bad.Selections = append([]collectionreview.Selection(nil), request.Selections...)
		switch name {
		case "unknown-kind":
			bad.Selections[1].Kind = "unapproved"
		case "implicit-native":
			bad.Selections[1].Kind = ""
			bad.Selections[1].SourceHandle = docSelection.SourceHandle
		case "native-document-id":
			bad.Selections[1].UnitID = doc.UnitID
		case "document-native-id":
			bad.Selections[0].UnitID = first.UnitID
		case "native-handle":
			bad.Selections[1].SourceHandle = docSelection.SourceHandle
		case "unknown-id":
			bad.Selections[1].UnitID = uuid.NewString()
		case "unknown-revision":
			bad.Selections[1].UnitRevision = 999
		case "foreign-actor":
			bad.Scope.ActorSubjectUID = "foreign-collection-owner"
		case "foreign-case":
			bad.Scope.MatterID = uuid.NewString()
		case "dev":
			bad.Scope.OperatingMode = caseidentity.ModeDev
		case "duplicate":
			bad.Selections = append(bad.Selections, one)
		case "stale-cas":
			bad.CollectionID = original.CollectionID
			bad.ExpectedRevision = 2
		}
		badRequests[name] = bad
	}
	for name, bad := range badRequests {
		if _, e = adapter.Apply(ctx, bad); e == nil {
			t.Fatal("invalid typed selection accepted", name)
		}
		if got := collectionFixtureCounts(t, ctx, admin); got != before {
			t.Fatal("rejected selection wrote partial rows", name, got, before)
		}
	}
	changedReplay := request
	changedReplay.Title = "changed replay body"
	if _, e = adapter.Apply(ctx, changedReplay); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatal("changed mixed replay accepted", e)
	}
	for _, name := range []string{"observation", "contributor-id", "contributor-receipt", "contributor-omitted", "singular-anchor", "kind-mismatch", "revision-mismatch"} {
		members := cloneCollectionMembers(mixed.Members)
		switch name {
		case "observation":
			members[1].Native.ObservationSHA256 = strings.Repeat("f", 64)
		case "contributor-id":
			members[1].Native.Contributors[1].SourceVersionID = uuid.NewString()
		case "contributor-receipt":
			members[1].Native.Contributors[1].RegistrationReceiptRef = uuid.NewString()
		case "contributor-omitted":
			members[1].Native.Contributors = members[1].Native.Contributors[:1]
		case "singular-anchor":
			members[1].SourceVersionID = members[1].Native.Contributors[0].SourceVersionID
		case "kind-mismatch":
			members[1].Kind = collectionreview.MemberDocument
		case "revision-mismatch":
			members[1].UnitRevision = later.Revision
		}
		if _, e = registry.Append(ctx, scope, collectionreview.Change{Title: "Forged native binding", IdempotencyKey: "forged-" + name, Members: members}); e == nil {
			t.Fatal("forged native member accepted", name)
		}
		if got := collectionFixtureCounts(t, ctx, admin); got != before {
			t.Fatal("forged binding persisted", name)
		}
	}
	if _, e = legacy.Append(ctx, scope, collectionreview.Change{Title: "Unconfigured native", IdempotencyKey: "unconfigured-native", Members: mixed.Members}); !errors.Is(e, collectionreview.ErrUnavailable) {
		t.Fatal("native kind accepted without native authority", e)
	}
	other := scope
	other.ActorSubjectUID = "foreign-collection-owner"
	if _, e = legacy.Read(ctx, other, mixed.CollectionID, 2); !errors.Is(e, collectionreview.ErrNotFound) {
		t.Fatal("cross-actor mixed read", e)
	}
	if _, e = resolver.ResolveMembers(ctx, other, []collectionreview.Selection{one}); !errors.Is(e, collectionreview.ErrNotFound) {
		t.Fatal("cross-actor native selector", e)
	}
	if e = registry.RegisterResult(ctx, scope, collectionreview.ResultBinding{CollectionID: mixed.CollectionID, CollectionRevision: 2, Members: mixed.Members[1:]}); !errors.Is(e, collectionreview.ErrNativeResultUnavailable) {
		t.Fatal("native membership enabled retained-result writer", e)
	}
	// Recheck a second original after resolution; no partial membership may survive changed actor/source authority.
	workflow := first.Observation.Originals[1].WorkflowID
	saved := workflows[workflow]
	changed := saved
	changed.ActorSubjectUID = "foreign-original-owner"
	workflows[workflow] = changed
	_, e = registry.Append(ctx, scope, collectionreview.Change{Title: "Changed original owner", IdempotencyKey: "changed-original-owner", Members: mixed.Members})
	workflows[workflow] = saved
	if e == nil {
		t.Fatal("changed original actor authority accepted")
	}
	version := first.Observation.Originals[1].SourceVersionID
	var provider string
	if e = admin.QueryRow(ctx, `SELECT metadata->>'provider_version_id' FROM context.source_metadata WHERE source_version_id=$1::uuid`, version).Scan(&provider); e != nil {
		t.Fatal(e)
	}
	if _, e = admin.Exec(ctx, `UPDATE context.source_metadata SET metadata=jsonb_set(metadata,'{provider_version_id}',to_jsonb('changed-provider'::text)) WHERE source_version_id=$1::uuid`, version); e != nil {
		t.Fatal(e)
	}
	_, rejected := registry.Append(ctx, scope, collectionreview.Change{Title: "Changed second contributor", IdempotencyKey: "changed-contributor-provider", Members: mixed.Members})
	if _, e = admin.Exec(ctx, `UPDATE context.source_metadata SET metadata=jsonb_set(metadata,'{provider_version_id}',to_jsonb($2::text)) WHERE source_version_id=$1::uuid`, version, provider); e != nil {
		t.Fatal(e)
	}
	if rejected == nil {
		t.Fatal("changed second contributor authority accepted")
	}
	if got := collectionFixtureCounts(t, ctx, admin); got != before {
		t.Fatal("authority failure wrote membership")
	}
	// Cold collection reopen must inspect every original native contributor row, not only the saved observation JSON.
	if _, e = admin.Exec(ctx, `UPDATE context_review.native_contributor SET component_sha256=$3 WHERE unit_id=$1::uuid AND revision=$2 AND ordinal=1`, second.UnitID, second.Revision, strings.Repeat("0", 64)); e != nil {
		t.Fatal(e)
	}
	_, corruptRead := legacy.Read(ctx, scope, mixed.CollectionID, 2)
	if _, e = admin.Exec(ctx, `UPDATE context_review.native_contributor SET component_sha256=$3 WHERE unit_id=$1::uuid AND revision=$2 AND ordinal=1`, second.UnitID, second.Revision, second.Observation.Contributions[1].ComponentSHA256); e != nil {
		t.Fatal(e)
	}
	if corruptRead == nil {
		t.Fatal("cold collection read ignored changed second native contributor")
	}
	if restored, e := legacy.Read(ctx, scope, mixed.CollectionID, 2); e != nil || !reflect.DeepEqual(restored, mixed) {
		t.Fatal("restored original contributor did not cold reopen", e)
	}
	// Fail a real second member INSERT after the first native association was written.
	if _, e = admin.Exec(ctx, `CREATE FUNCTION context_review.synthetic_collection_second() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN IF NEW.ordinal=1 THEN RAISE EXCEPTION 'synthetic second member write failure';END IF;RETURN NEW;END$$;CREATE TRIGGER synthetic_collection_second BEFORE INSERT ON context_review.collection_native_member FOR EACH ROW EXECUTE FUNCTION context_review.synthetic_collection_second();`); e != nil {
		t.Fatal(e)
	}
	fault := collectionreview.Change{Title: "Atomic native members", IdempotencyKey: "second-member-fault-create", Members: []collectionreview.Member{mixed.Members[1], mixed.Members[2], doc}}
	if _, e = registry.Append(ctx, scope, fault); e == nil {
		t.Fatal("second member insert failure did not fail")
	}
	if got := collectionFixtureCounts(t, ctx, admin); got != before {
		t.Fatal("partial collection creation survived second member failure")
	}
	fault.CollectionID = current.CollectionID
	fault.ExpectedRevision = 4
	fault.IdempotencyKey = "second-member-fault-append"
	if _, e = registry.Append(ctx, scope, fault); e == nil {
		t.Fatal("second member revision failure did not fail")
	}
	if got := collectionFixtureCounts(t, ctx, admin); got != before {
		t.Fatal("partial revision survived second member failure")
	}
	var head collectionreview.Revision
	var finalFingerprint string
	if e = admin.QueryRow(ctx, `SELECT current_revision FROM context_review.collection WHERE collection_id=$1::uuid`, current.CollectionID).Scan(&head); e != nil || head != 4 {
		t.Fatal("atomic failure changed collection head", e)
	}
	if e = admin.QueryRow(ctx, `SELECT request_sha256 FROM context_review.collection_revision WHERE collection_id=$1::uuid AND revision=1`, current.CollectionID).Scan(&finalFingerprint); e != nil || finalFingerprint != originalFingerprint {
		t.Fatal("legacy replay fingerprint changed", e)
	}
	raw, _ := json.Marshal(current)
	if strings.Contains(string(raw), "PRIVATE-NATIVE-REVIEW-FIXTURE") {
		t.Fatal("AI source body entered membership")
	}
	if _, e = single.Exec(ctx, `UPDATE context_review.collection_native_member SET observation_sha256=repeat('0',64)`); e == nil {
		t.Fatal("native membership UPDATE privilege exposed")
	}
	t.Log("actual mixed document/native collection, same exported originals across native units, exact contributor authority, legacy replay/history, omission, typed refusal, one-connection cold reopen, and second member SQL rollback passed")
	t.Run("NativeResultRegistration", func(t *testing.T) {
		verifyNativeResultRegistration(t, ctx, admin, scope, registry, native, resolver, first, second, doc, inspector)
	})
}
