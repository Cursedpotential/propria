package collectionreview

import (
	"encoding/json"
	"errors"
	"strings"
	"testing"
)

// TestCollectionLegacyMemberJSON pins the pre-discriminator document serialization used by stored replay digests.
// Inputs: legacy member/change. Outputs: exact byte assertions. Effects: none; no semantic normalization of historical JSON.
func TestCollectionLegacyMemberJSON(t *testing.T) {
	m := Member{UnitID: "11111111-1111-4111-8111-111111111111", UnitRevision: 2, SourceRef: "source", SourceVersionRef: "22222222-2222-4222-8222-222222222222", SourceVersionID: "22222222-2222-4222-8222-222222222222", Generation: "generation", SupportRef: "support"}
	want := `{"collection_id":"33333333-3333-4333-8333-333333333333","expected_revision":"1","title":"Legacy","members":[{"unit_id":"11111111-1111-4111-8111-111111111111","unit_revision":"2","source_ref":"source","source_version_ref":"22222222-2222-4222-8222-222222222222","source_version_id":"22222222-2222-4222-8222-222222222222","generation":"generation","support_ref":"support"}]}`
	change := Change{CollectionID: "33333333-3333-4333-8333-333333333333", ExpectedRevision: 1, IdempotencyKey: "unchanged-key", Title: "Legacy", Members: []Member{m}}
	raw, e := json.Marshal(change)
	if e != nil || string(raw) != want {
		t.Fatalf("legacy replay bytes changed: %s %v", raw, e)
	}
	var recovered Change
	if json.Unmarshal([]byte(want), &recovered) != nil || !EqualMember(recovered.Members[0], m) {
		t.Fatal("legacy member did not cold reopen unchanged")
	}
}

// TestCollectionTypedNativeMembers proves explicit domains, lossless quoted revisions and no implicit result authority.
// Inputs: metadata-only typed examples. Outputs: positive/negative contract assertions. Effects: none.
func TestCollectionTypedNativeMembers(t *testing.T) {
	m := Member{Kind: MemberNativeAI, UnitID: "11111111-1111-4111-8111-111111111111", UnitRevision: 9007199254740993, Native: &NativeMember{ObservationSHA256: strings.Repeat("a", 64), Contributors: []NativeContributor{{SourceVersionID: "22222222-2222-4222-8222-222222222222", RegistrationReceiptRef: "33333333-3333-4333-8333-333333333333", SourceLabel: "opaque:source", NativeLocator: "/mapping/node", ComponentSHA256: strings.Repeat("b", 64)}}}}
	if ValidateMembers([]Member{m}) != nil {
		t.Fatal("valid typed member rejected")
	}
	raw, _ := json.Marshal(m)
	var restored Member
	if json.Unmarshal(raw, &restored) != nil || !EqualMember(m, restored) || !strings.Contains(string(raw), `"unit_revision":"9007199254740993"`) {
		t.Fatal("typed cold wire changed")
	}
	for _, kind := range []MemberKind{"", MemberDocument, "unknown"} {
		bad := m
		bad.Kind = kind
		if ValidateMembers([]Member{bad}) == nil {
			t.Fatal("native shape accepted under wrong kind", kind)
		}
	}
	bad := m
	bad.Native = nil
	if ValidateMembers([]Member{bad}) == nil {
		t.Fatal("unbound native kind accepted")
	}
	bad = m
	bad.SourceVersionID = m.Native.Contributors[0].SourceVersionID
	if ValidateMembers([]Member{bad}) == nil {
		t.Fatal("native member gained singular document anchor")
	}
	if ValidateMembers([]Member{m, m}) == nil {
		t.Fatal("duplicate native identity accepted")
	}
	if !errors.Is(ValidateResult(ResultBinding{Members: []Member{m}}), ErrNativeResultUnavailable) {
		t.Fatal("membership enabled native result authority")
	}
	valid := Selection{Kind: MemberNativeAI, UnitID: m.UnitID, UnitRevision: m.UnitRevision}
	if ValidateMembershipSelection(valid) != nil {
		t.Fatal("typed native selection rejected")
	}
	valid.SourceHandle = "document-workflow"
	if ValidateMembershipSelection(valid) == nil {
		t.Fatal("document handle accepted on native selection")
	}
	var numeric Selection
	if json.Unmarshal([]byte(`{"kind":"native_ai","unit_id":"11111111-1111-4111-8111-111111111111","unit_revision":1}`), &numeric) == nil {
		t.Fatal("numeric revision accepted")
	}
}
