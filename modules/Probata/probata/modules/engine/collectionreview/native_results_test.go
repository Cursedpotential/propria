package collectionreview

import (
	"encoding/json"
	"errors"
	"strings"
	"testing"
)

// TestCollectionNativeResultContracts preserves legacy result wire order and the separate graph refusal.
// Inputs: metadata fixtures. Outputs: contract assertions. Effects: none; actual bytes/SQL tested separately.
func TestCollectionNativeResultContracts(t *testing.T) {
	raw, _ := json.Marshal(ResultBinding{})
	want := `{"collection_id":"","collection_revision":"0","result_ref":"","result_version":"","profile":"","sha256":"","bytes":0,"generation":"","support_ref":"","extractor":"","extractor_version":"","tool_revision":"","request_id":"","members":null}`
	if string(raw) != want {
		t.Fatal("legacy result serialization changed", string(raw))
	}
	id := "11111111-1111-4111-8111-111111111111"
	sha := strings.Repeat("a", 64)
	ref := "file:///private/result.json"
	m := Member{Kind: MemberNativeAI, UnitID: id, UnitRevision: 9007199254740993, Native: &NativeMember{ObservationSHA256: sha, Contributors: []NativeContributor{{SourceVersionID: id, RegistrationReceiptRef: id, SourceLabel: "source:one", NativeLocator: "/mapping/n", ComponentSHA256: sha}}}}
	b := ResultBinding{CollectionID: id, CollectionRevision: 9007199254740993, ResultRef: ref, ResultVersion: sha, Profile: NativeSemanticaProfile, SHA256: sha, Bytes: 200, Extractor: "semantica", ExtractorVersion: "actual-v1", ToolRevision: sha, RequestID: "operation", Members: []Member{m}, Native: &NativeResultMetadata{Request: ResultSectionReference{ref, "/request"}, Support: ResultSectionReference{ref, "/support"}, Coverage: ResultSectionReference{ref, "/coverage"}, ConfigSHA256: sha, Python: "3.12.3", Pydantic: "2.13.4"}}
	if e := ValidateRegisteredResult(b); e != nil {
		t.Fatal(e)
	}
	if !errors.Is(ValidateResult(b), ErrNativeResultUnavailable) {
		t.Fatal("native registration enabled graph validator")
	}
	for _, name := range []string{"missing", "profile", "singular", "pointer", "producer", "version", "mixed"} {
		encoded, _ := json.Marshal(b)
		var bad ResultBinding
		_ = json.Unmarshal(encoded, &bad)
		switch name {
		case "missing":
			bad.Native = nil
		case "profile":
			bad.Profile = "retained-window/v2"
		case "singular":
			bad.Generation = "fake-document"
		case "pointer":
			bad.Native.Support.Pointer = "/entities"
		case "producer":
			bad.ToolRevision = "unknown"
		case "version":
			bad.ResultVersion = "other"
		case "mixed":
			bad.Members[0].Kind = MemberDocument
		}
		if ValidateRegisteredResult(bad) == nil {
			t.Fatal("invalid native registration", name)
		}
	}
	raw, _ = json.Marshal(b)
	var roundtrip ResultBinding
	if json.Unmarshal(raw, &roundtrip) != nil || ValidateRegisteredResult(roundtrip) != nil || !strings.Contains(string(raw), `"collection_revision":"9007199254740993"`) {
		t.Fatal("native quoted revision roundtrip failed")
	}
}
