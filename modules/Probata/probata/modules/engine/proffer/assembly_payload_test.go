package proffer

import (
	"encoding/json"
	"os"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/extraction/flow"
	"go.temporal.io/sdk/converter"
)

// TestAssemblyBaselinePayloads compares actual SDK encoding with independently executed baseline DTO fixtures.
// Inputs: synthetic old request/result values, including default-name and embedded fields.
// Outputs: exact JSON keys/values and SDK round-trip assertions. Effects: optional private fixture output only.
// Choose for compatibility proof; bodies and vectors never enter the fixture.
func TestAssemblyBaselinePayloads(t *testing.T) {
	values := map[string]interface{}{
		"WorkflowInput":                    WorkflowInput{RequestID: "fixture-request", OperatingMode: "LIVE", MatterID: "fixture-matter", CourtCaseID: "fixture-case", SourceRef: "b2://fixture/native", DeclaredFormat: "chatgpt", ContextContract: ContextContractVersion},
		"WorkflowResult":                   WorkflowResult{Context: &ContextSummary{Status: "partial", SourceVersionRef: "fixture-version", ReceiptRef: "fixture-receipt"}},
		"AIContentRequest":                 AIContentRequest{RequestID: "fixture-request", SourceVersionID: "fixture-version", NormalizedGenerationID: "fixture-generation", VerificationID: "fixture-verification", OriginalRef: "b2://fixture/native", NativeSourceOnly: true, OperatingMode: "LIVE"},
		"AIContentResult":                  AIContentResult{RequestID: "fixture-request", Stage: "embedded", BundleRef: "file:///fixture/bundle", SourceVersionID: "fixture-version", Records: 3, Chunks: 2},
		"ContextSourceRegistrationRequest": ContextSourceRegistrationRequest{RequestID: "fixture-request", WorkflowID: "fixture-workflow", SourceRef: "b2://fixture/native", ProviderVersionID: "fixture-provider-version", DeclaredFormat: "chatgpt"},
		"ContextSourceRegistrationResult":  ContextSourceRegistrationResult{SourceVersionRef: "fixture-version", ReceiptRef: "fixture-receipt", Status: "registered"},
		"ContextPackageRequest":            ContextPackageRequest{RequestID: "fixture-request", WorkflowID: "fixture-workflow", RunID: "fixture-run", SourceRef: "b2://fixture/native", PreparedRef: "file:///fixture/prepared"},
		"ContextPackageResult":             ContextPackageResult{ManifestRef: "b2://fixture/manifest", ManifestSHA256: "fixture-digest", Files: 3, Bytes: 42, Complete: true, CatalogStatus: "pending"},
		"RunRef":                           flow.RunRef{MatterMode: "LIVE", PreviewHandle: "fixture-preview", SourceVersionID: "fixture-version", GenerationID: "fixture-generation"},
		"RequestInput":                     flow.RequestInput{OperatingMode: "LIVE", RequestID: "fixture-request", MatterID: "fixture-matter", Runs: []flow.RunRef{{MatterMode: "LIVE", PreviewHandle: "fixture-preview"}}, RequestedAt: time.Date(2026, 10, 25, 0, 0, 0, 0, time.UTC)},
		"Progress":                         flow.Progress{Outcome: flow.OutcomeCompleted, Steps: []flow.StepResult{{Step: "extract", Status: flow.StepCompleted, Detail: "fixture"}}},
	}
	actual := map[string]json.RawMessage{}
	dc := converter.GetDefaultDataConverter()
	for name, value := range values {
		payload, err := dc.ToPayload(value)
		if err != nil {
			t.Fatal(err)
		}
		if string(payload.Metadata["encoding"]) != "json/plain" {
			t.Fatalf("%s changed encoding", name)
		}
		var decoded interface{}
		if err := dc.FromPayload(payload, &decoded); err != nil {
			t.Fatal(err)
		}
		canonical, err := json.Marshal(decoded)
		if err != nil {
			t.Fatal(err)
		}
		actual[name] = canonical
	}
	data, err := json.MarshalIndent(actual, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if output := os.Getenv("ASSEMBLY_PAYLOAD_OUTPUT"); output != "" {
		if err := os.WriteFile(output, append(data, '\n'), 0600); err != nil {
			t.Fatal(err)
		}
	}
	golden := os.Getenv("ASSEMBLY_PAYLOAD_BASELINE")
	if golden == "" && os.Getenv("ASSEMBLY_PAYLOAD_OUTPUT") == "" {
		golden = "testdata/assembly_baseline_payloads.json"
	}
	if golden != "" {
		expectedData, err := os.ReadFile(golden)
		if err != nil {
			t.Fatal(err)
		}
		var expected map[string]json.RawMessage
		if err := json.Unmarshal(expectedData, &expected); err != nil {
			t.Fatal(err)
		}
		for name, want := range expected {
			var wanted, got interface{}
			if err := json.Unmarshal(want, &wanted); err != nil {
				t.Fatal(err)
			}
			if err := json.Unmarshal(actual[name], &got); err != nil {
				t.Fatal(err)
			}
			wantJSON, _ := json.Marshal(wanted)
			gotJSON, _ := json.Marshal(got)
			if string(wantJSON) != string(gotJSON) {
				t.Errorf("%s baseline JSON changed\nwant %s\n got %s", name, wantJSON, gotJSON)
			}
		}
		if len(expected) != len(actual) {
			t.Fatal("payload fixture membership changed")
		}
	}
	t.Logf("ASSEMBLY_PAYLOAD %s", data)
}
