package temporal

import (
	"context"
	"reflect"
	"testing"

	"github.com/Cursedpotential/probata/engine/proffer"
	"go.temporal.io/sdk/converter"
)

// TestStarterAssemblyV2ResumeStagePolicy exercises real starter recovery for every recorded document stage.
// Inputs: synthetic SDK-encoded eight-stage histories and exact actor/execution/source pins.
// Outputs: safe suffix starts or explicit uncertain-provider/publication refusal, with immutable earlier receipts.
// Effects: transport recorder only; choose to distinguish local suffix recovery from lost verification acknowledgement.
func TestStarterAssemblyV2ResumeStagePolicy(t *testing.T) {
	stages, _, err := proffer.DocumentContextPipeline(proffer.DocumentContextV2Recipe)
	if err != nil {
		t.Fatal(err)
	}
	for missing, stage := range stages {
		t.Run(stage, func(t *testing.T) {
			base, summary, events := resumeHistoryRecipeFixture(t, missing, proffer.DocumentContextV2Recipe)
			c := &documentClient{summary: summary, events: events, owner: "owner"}
			s, err := NewContextStarter(c, "proffer-v1")
			if err != nil {
				t.Fatal(err)
			}
			started, err := s.ResumeDocument(context.Background(), "owner", base.WorkflowID, base.TemporalRunID, base.SourceVersionID)
			blocked := stage == "scan_tag" || stage == "embedded" || stage == "published"
			if blocked {
				if err == nil || len(c.starts) != 0 {
					t.Fatalf("uncertain %s dispatched: %v", stage, err)
				}
				return
			}
			if err != nil || len(c.inputs) != 1 {
				t.Fatalf("safe %s refused: %v", stage, err)
			}
			in := c.inputs[0]
			if len(in.Completed) != missing || !reflect.DeepEqual(in.Prior, summary) {
				t.Fatal("settled prefix changed")
			}
			original := in.Request
			original.TemporalActivityID = ""
			if !reflect.DeepEqual(original, base) {
				t.Fatalf("original source/generation changed: %+v", original)
			}
			payloads, err := converter.GetDefaultDataConverter().ToPayloads(in)
			if err != nil {
				t.Fatal(err)
			}
			var decoded proffer.DocumentContextResumeInput
			if err = converter.GetDefaultDataConverter().FromPayloads(payloads, &decoded); err != nil || !reflect.DeepEqual(decoded, in) {
				t.Fatal("SDK continuation payload drift", err)
			}
			retry, err := s.ResumeDocument(context.Background(), "owner", base.WorkflowID, base.TemporalRunID, base.SourceVersionID)
			if err != nil || retry != started || !reflect.DeepEqual(c.inputs[0], c.inputs[1]) || !reflect.DeepEqual(c.starts[0], c.starts[1]) {
				t.Fatal("retry changed source, receipts or continuation identity", err)
			}
			if stage == "verified" && (len(in.Completed) != 7 || in.Completed[6].Stage != "published") {
				t.Fatal("verification recovery lost completed publication")
			}
		})
	}
}
