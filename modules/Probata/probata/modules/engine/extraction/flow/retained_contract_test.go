package flow

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestRetainedContractIsAdditiveAndReferenceOnly(t *testing.T) {
	spec, ok := ExtractorByID("semantica")
	if !ok || spec.Activity != SemanticaExtractActivity || spec.RetainedActivity != RetainedSemanticaActivity {
		t.Fatal("legacy or retained Semantica binding changed")
	}
	lx, _ := ExtractorByID("langextract")
	if lx.RetainedActivity != "" {
		t.Fatal("unimplemented retained adapter advertised")
	}
	request := RetainedPageRequest{
		OperatingMode: "LIVE",
		RequestID:     "operation-1", Extractor: "semantica", UnitIDs: []string{"unit:0", "unit:2"},
		Source: RetainedSourceRef{Closure: "conversation-1", MasterID: "master:synthetic", Generation: 1,
			ManifestSHA256: strings.Repeat("a", 64), ManifestBytes: 1234},
	}
	raw, err := json.Marshal(request)
	if err != nil {
		t.Fatal(err)
	}
	var wire map[string]json.RawMessage
	if err := json.Unmarshal(raw, &wire); err != nil || len(wire) != 5 {
		t.Fatalf("unexpected request shape: %s, %v", raw, err)
	}
	for _, key := range []string{"request_id", "source", "extractor", "unit_ids", "operating_mode"} {
		if _, ok := wire[key]; !ok {
			t.Fatalf("Python contract field missing: %s", key)
		}
	}
	var result RetainedPageResult
	err = json.Unmarshal([]byte(`{"request_id":"operation-1","extractor":"semantica","status":"partial","selected":2,"processed":1,"unsupported":1,"result_ref":"file:///retained/result.json","receipt_ref":"file:///retained/result.json","result_bytes":100}`), &result)
	if err != nil || result.Status != "partial" || result.Selected != result.Processed+result.Unsupported || result.ResultBytes != 100 {
		t.Fatalf("partial result contract: %+v, %v", result, err)
	}
}
