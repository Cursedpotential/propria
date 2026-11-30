package flow

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// portableFixture reads actual Python wrapper receipts from the isolated server run.
// Inputs: test. Output: exact receipt sequence. Effects: file reads only; no invented body schema.
func portableFixture(t *testing.T) []PortableAIReceipt {
	t.Helper()
	raw, err := os.ReadFile("../../../../docs/handoffs/u01-portable-stages-20261021/actual-receipts.json")
	if err != nil {
		t.Fatal(err)
	}
	var rows []struct {
		Receipt PortableAIReceipt `json:"receipt"`
	}
	if err = json.Unmarshal(raw, &rows); err != nil {
		t.Fatal(err)
	}
	out := []PortableAIReceipt{}
	for _, row := range rows {
		out = append(out, row.Receipt)
	}
	return out
}

// portableInput builds a synthetic internal workflow request using the real wrapper's pins.
// Inputs: fixture receipt. Output: bounded request. Effects: none; never dispatches a real workflow.
func portableInput(r PortableAIReceipt) PortableAIInput {
	return PortableAIInput{ContractVersion: PortableAIContract, RequestID: "synthetic-operation", OperatingMode: "LIVE", Selections: []PortableAISelection{{SelectionID: "one", MasterRef: r.MasterRef}}}
}

func TestPortableStagesUseSeparateActivitiesAndPreserveActualPartialCoverage(t *testing.T) {
	env, log := requestEnv()
	receipts := portableFixture(t)
	for i, stage := range []string{"scan_tag", "split", "chunk"} {
		fixture := receipts[i]
		env.RegisterActivityWithOptions(func(_ context.Context, req PortableAIRequest) (PortableAIReceipt, error) {
			if fixture.Stage == "split" && req.ScanTagRef != receipts[0].BundleRef {
				t.Fatal("split predecessor lost")
			}
			if fixture.Stage == "chunk" && req.SplitRef != receipts[1].BundleRef {
				t.Fatal("chunk predecessor lost")
			}
			fixture.RequestID = req.RequestID
			fixture.MasterRef = req.MasterRef
			return fixture, nil
		}, activity.RegisterOptions{Name: "portable_ai_" + stage + "_activity"})
	}
	env.ExecuteWorkflow(PortableAIWorkflowName, portableInput(receipts[0]))
	var result Progress
	if err := env.GetWorkflowResult(&result); err != nil || result.Outcome != OutcomeCompletedFlagged || len(result.PortableResults) != 3 {
		t.Fatalf("%+v %v", result, err)
	}
	if len(log.starts) != 3 {
		t.Fatalf("unexpected dispatch %+v", log)
	}
	for _, stage := range []string{"scan_tag", "split", "chunk"} {
		if log.queues["portable_ai_"+stage+"_activity"] == "evidence-pipeline" {
			t.Fatal("scheduled on the retired Python queue")
		}
	}
	if result.PortableResults[0].Coverage.FullBodyScan {
		t.Fatal("coverage inflated")
	}
}

func TestPortableRetryUsesSameOperationAndDoesNotRepeatPreviousStage(t *testing.T) {
	env, log := requestEnv()
	receipts := portableFixture(t)
	attempts := 0
	id := ""
	for i, stage := range []string{"scan_tag", "split", "chunk"} {
		fixture := receipts[i]
		env.RegisterActivityWithOptions(func(_ context.Context, req PortableAIRequest) (PortableAIReceipt, error) {
			if fixture.Stage == "split" {
				attempts++
				if id == "" {
					id = req.RequestID
					return fixture, errors.New("lost reply")
				}
				if req.RequestID != id {
					t.Fatal("retry changed operation")
				}
			}
			fixture.RequestID = req.RequestID
			return fixture, nil
		}, activity.RegisterOptions{Name: "portable_ai_" + stage + "_activity"})
	}
	env.ExecuteWorkflow(PortableAIWorkflowName, portableInput(receipts[0]))
	if env.GetWorkflowError() != nil || attempts != 2 || log.count("portable_ai_scan_tag_activity") != 1 || log.count("portable_ai_chunk_activity") != 1 {
		t.Fatal(env.GetWorkflowError(), log)
	}
}

func TestPortableFailedPredecessorSkipsDependentStagesButContinuesOtherSelection(t *testing.T) {
	env, _ := requestEnv()
	receipts := portableFixture(t)
	in := portableInput(receipts[0])
	other := in.Selections[0]
	other.SelectionID = "two"
	in.Selections = append(in.Selections, other)
	bad := DeterministicID("portable_ai", in.RequestID, "one")
	for i, stage := range []string{"scan_tag", "split", "chunk"} {
		fixture := receipts[i]
		env.RegisterActivityWithOptions(func(_ context.Context, req PortableAIRequest) (PortableAIReceipt, error) {
			if req.RequestID == bad {
				return fixture, temporal.NewNonRetryableApplicationError("unsupported synthetic master", "PortableAIInvalid", nil)
			}
			fixture.RequestID = req.RequestID
			return fixture, nil
		}, activity.RegisterOptions{Name: "portable_ai_" + stage + "_activity"})
	}
	env.ExecuteWorkflow(PortableAIWorkflowName, in)
	var result Progress
	if err := env.GetWorkflowResult(&result); err != nil || result.Outcome != OutcomeCompletedFlagged || len(result.PortableResults) != 3 {
		t.Fatal(result, err)
	}
	if len(result.Steps) != 6 || result.Steps[1].Status != StepSkipped || result.Steps[2].Status != StepSkipped {
		t.Fatal(result.Steps)
	}
}

func TestPortableInvalidInputAndUnsupportedVersionDoNotDispatch(t *testing.T) {
	for _, kind := range []string{"mode", "contract", "path", "version"} {
		t.Run(kind, func(t *testing.T) {
			env, log := requestEnv()
			in := portableInput(portableFixture(t)[0])
			switch kind {
			case "mode":
				in.OperatingMode = "DEV"
			case "contract":
				in.ContractVersion = "unknown/v2"
			case "path":
				in.Selections[0].MasterRef.URI = "file:///x/../other"
			case "version":
				env.OnGetVersion(portableAIChangeID, workflow.DefaultVersion, 1).Return(workflow.DefaultVersion)
			}
			env.ExecuteWorkflow(PortableAIWorkflowName, in)
			if env.GetWorkflowError() == nil || len(log.starts) != 0 {
				t.Fatal("invalid request dispatched")
			}
		})
	}
}

func TestPortableReceiptDriftStopsDependentDispatch(t *testing.T) {
	for _, kind := range []string{"identity", "coverage", "count", "status"} {
		t.Run(kind, func(t *testing.T) {
			env, log := requestEnv()
			fixture := portableFixture(t)[0]
			env.RegisterActivityWithOptions(func(_ context.Context, req PortableAIRequest) (PortableAIReceipt, error) {
				fixture.RequestID = req.RequestID
				switch kind {
				case "identity":
					fixture.MasterRef.Generation++
				case "coverage":
					fixture.Coverage.FullBodyScan = true
				case "count":
					fixture.Counts["records"] = -1
				case "status":
					fixture.Status = "unsupported"
				}
				return fixture, nil
			}, activity.RegisterOptions{Name: "portable_ai_scan_tag_activity"})
			env.ExecuteWorkflow(PortableAIWorkflowName, portableInput(portableFixture(t)[0]))
			if env.GetWorkflowError() == nil || len(log.starts) != 1 {
				t.Fatal("invalid receipt continued")
			}
		})
	}
}
