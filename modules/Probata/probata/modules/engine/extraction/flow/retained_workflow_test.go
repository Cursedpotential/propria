package flow

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"strings"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// retainedFixture reuses the real Python Activity's synthetic receipt for Go transport checks.
// Inputs: test; output: exact saved reference receipt. Effects: fixture read only.
// Choose over a second invented schema; this does not invoke Python from the Go SDK test server.
func retainedFixture(t *testing.T) RetainedPageResult {
	t.Helper()
	raw, err := os.ReadFile("../../../../docs/handoffs/u01-receipts-20261021/u01-fixture-final/receipt.json")
	if err != nil {
		t.Fatal(err)
	}
	var result RetainedPageResult
	if err := json.Unmarshal(raw, &result); err != nil {
		t.Fatal(err)
	}
	return result
}

// retainedInput supplies the existing canonical identity with synthetic master selections.
// Inputs: test; output: isolated request. Effects: none beyond fixture read; never starts a real workflow.
func retainedInput(t *testing.T) RequestInput {
	in := request("semantica")
	in.Conversations = nil
	in.RetainedSources = []RetainedSelection{{SelectionID: "selection-1", Source: retainedFixture(t).Source, UnitIDs: []string{"unit:0", "unit:2"}}}
	return in
}

// receiptFor binds an unchanged synthetic file receipt to the test's scheduled operation.
// Inputs: fixture/request; output: transport receipt; effects: none. Choose for SDK test Activities only.
func receiptFor(fixture RetainedPageResult, request RetainedPageRequest) RetainedPageResult {
	fixture.RequestID, fixture.OperatingMode, fixture.Source, fixture.Extractor = request.RequestID, request.OperatingMode, request.Source, request.Extractor
	return fixture
}

func TestRetainedWorkflowUsesRegisteredActivityWithoutNormalizedStaging(t *testing.T) {
	env, log := requestEnv()
	fixture := retainedFixture(t)
	env.RegisterActivityWithOptions(func(_ context.Context, in RetainedPageRequest) (RetainedPageResult, error) {
		raw, _ := json.Marshal(in)
		if strings.Contains(string(raw), "Alice Smith") || in.OperatingMode != "LIVE" {
			return RetainedPageResult{}, errors.New("unsafe test input")
		}
		return receiptFor(fixture, in), nil
	}, activity.RegisterOptions{Name: RetainedSemanticaActivity})
	env.ExecuteWorkflow(RequestWorkflowName, retainedInput(t))
	var progress Progress
	if err := env.GetWorkflowResult(&progress); err != nil || progress.Outcome != OutcomeCompleted || len(progress.RetainedResults) != 1 {
		t.Fatalf("progress=%+v err=%v", progress, err)
	}
	if log.count(RetainedSemanticaActivity) != 1 || len(log.starts) != 1 || log.queues[RetainedSemanticaActivity] == "evidence-pipeline" {
		t.Fatalf("dispatch=%+v", log)
	}
	if progress.Steps[0].Ref != fixture.ReceiptRef || progress.RetainedResults[0].ResultSHA256 != fixture.ResultSHA256 {
		t.Fatal("receipt lost")
	}
	raw, _ := json.Marshal(progress)
	if strings.Contains(string(raw), "Alice Smith") {
		t.Fatal("source body in workflow result")
	}
}

func TestRetainedWorkflowRejectsInvalidInputBeforeAnyActivity(t *testing.T) {
	cases := map[string]func(*RequestInput){
		"dev":                 func(in *RequestInput) { in.OperatingMode = "DEV" },
		"missing mode":        func(in *RequestInput) { in.OperatingMode = "" },
		"wrong case":          func(in *RequestInput) { in.MatterID = "alternate" },
		"legacy mix":          func(in *RequestInput) { in.Runs = []RunRef{{GenerationID: "g"}} },
		"automatic":           func(in *RequestInput) { in.Auto = true },
		"no extractor":        func(in *RequestInput) { in.Extractors = nil },
		"unknown extractor":   func(in *RequestInput) { in.Extractors = []string{"unknown"} },
		"bad digest":          func(in *RequestInput) { in.RetainedSources[0].Source.ManifestSHA256 = "" },
		"traversal":           func(in *RequestInput) { in.RetainedSources[0].Source.Closure = "../outside" },
		"empty units":         func(in *RequestInput) { in.RetainedSources[0].UnitIDs = nil },
		"duplicate units":     func(in *RequestInput) { in.RetainedSources[0].UnitIDs = []string{"u", "u"} },
		"duplicate selection": func(in *RequestInput) { in.RetainedSources = append(in.RetainedSources, in.RetainedSources[0]) },
	}
	for name, change := range cases {
		t.Run(name, func(t *testing.T) {
			env, log := requestEnv()
			in := retainedInput(t)
			change(&in)
			env.ExecuteWorkflow(RequestWorkflowName, in)
			if env.GetWorkflowError() == nil || len(log.starts) != 0 {
				t.Fatalf("error=%v starts=%v", env.GetWorkflowError(), log.starts)
			}
		})
	}
}

func TestRetainedWorkflowReportsUnavailableAdaptersWithoutSuppressingSupportedTool(t *testing.T) {
	env, log := requestEnv()
	fixture := retainedFixture(t)
	in := retainedInput(t)
	in.Extractors = []string{DefaultExtractorID, "semantica", "langextract"}
	env.RegisterActivityWithOptions(func(_ context.Context, request RetainedPageRequest) (RetainedPageResult, error) {
		return receiptFor(fixture, request), nil
	}, activity.RegisterOptions{Name: RetainedSemanticaActivity})
	env.ExecuteWorkflow(RequestWorkflowName, in)
	var progress Progress
	if err := env.GetWorkflowResult(&progress); err != nil || progress.Outcome != OutcomeCompletedFlagged || len(log.starts) != 1 {
		t.Fatalf("progress=%+v err=%v", progress, err)
	}
	skipped := 0
	for _, step := range progress.Steps {
		if step.Status == StepSkipped {
			skipped++
		}
	}
	if skipped != 2 || len(progress.RetainedResults) != 1 {
		t.Fatal("unavailable tool coverage lost")
	}
}

func TestRetainedWorkflowRetriesSameReceiptIdentityAfterLostReply(t *testing.T) {
	env, log := requestEnv()
	fixture := retainedFixture(t)
	attempts, effects, savedID := 0, 0, ""
	env.RegisterActivityWithOptions(func(_ context.Context, in RetainedPageRequest) (RetainedPageResult, error) {
		attempts++
		if savedID == "" {
			savedID = in.RequestID
			effects++
			return RetainedPageResult{}, errors.New("synthetic lost reply after commit")
		}
		if savedID != in.RequestID {
			return RetainedPageResult{}, temporal.NewNonRetryableApplicationError("retry changed identity", "Invalid", nil)
		}
		return receiptFor(fixture, in), nil
	}, activity.RegisterOptions{Name: RetainedSemanticaActivity})
	env.ExecuteWorkflow(RequestWorkflowName, retainedInput(t))
	var progress Progress
	if err := env.GetWorkflowResult(&progress); err != nil || progress.Outcome != OutcomeCompleted || attempts != 2 || effects != 1 || log.count(RetainedSemanticaActivity) != 2 {
		t.Fatalf("attempts=%d effects=%d progress=%+v err=%v", attempts, effects, progress, err)
	}
}

func TestRetainedWorkflowFailureDoesNotCancelIndependentSelection(t *testing.T) {
	env, _ := requestEnv()
	fixture := retainedFixture(t)
	in := retainedInput(t)
	other := in.RetainedSources[0]
	other.SelectionID = "selection-2"
	in.RetainedSources = append(in.RetainedSources, other)
	badID := DeterministicID("retained_extraction", in.RequestID, "selection-1", "semantica")
	env.RegisterActivityWithOptions(func(_ context.Context, request RetainedPageRequest) (RetainedPageResult, error) {
		if request.RequestID == badID {
			return RetainedPageResult{}, temporal.NewNonRetryableApplicationError("synthetic failure", "Fixture", nil)
		}
		return receiptFor(fixture, request), nil
	}, activity.RegisterOptions{Name: RetainedSemanticaActivity})
	env.ExecuteWorkflow(RequestWorkflowName, in)
	var progress Progress
	if err := env.GetWorkflowResult(&progress); err != nil || progress.Outcome != OutcomeCompletedFlagged || len(progress.RetainedResults) != 1 {
		t.Fatalf("progress=%+v err=%v", progress, err)
	}
}

func TestRetainedWorkflowChecksCoverageAndKeepsPartialOrFailureReceipt(t *testing.T) {
	for _, status := range []string{"partial", "unsupported", "failed", "bad-pin", "bad-count"} {
		t.Run(status, func(t *testing.T) {
			env, _ := requestEnv()
			fixture := retainedFixture(t)
			env.RegisterActivityWithOptions(func(_ context.Context, request RetainedPageRequest) (RetainedPageResult, error) {
				result := receiptFor(fixture, request)
				switch status {
				case "partial":
					result.Status, result.Processed, result.Unsupported = status, 1, 1
				case "unsupported":
					result.Status, result.Processed, result.Unsupported, result.Entities = status, 0, 2, 0
				case "failed":
					result.Status, result.Processed, result.Failed, result.Entities = status, 0, 2, 0
				case "bad-pin":
					result.Source.Generation++
				case "bad-count":
					result.Processed = 3
				}
				return result, nil
			}, activity.RegisterOptions{Name: RetainedSemanticaActivity})
			env.ExecuteWorkflow(RequestWorkflowName, retainedInput(t))
			var progress Progress
			if status == "partial" || status == "unsupported" {
				if err := env.GetWorkflowResult(&progress); err != nil || progress.Outcome != OutcomeCompletedFlagged || len(progress.RetainedResults) != 1 {
					t.Fatalf("progress=%+v err=%v", progress, err)
				}
			} else {
				var ok bool
				progress, ok = extractionFailureProgress(env.GetWorkflowError())
				if !ok || progress.Outcome != OutcomeFailed {
					t.Fatalf("missing failed progress: %v", env.GetWorkflowError())
				}
				expected := 0
				if status == "failed" {
					expected = 1
				}
				if len(progress.RetainedResults) != expected {
					t.Fatal("invalid receipt retained, or valid failure receipt lost")
				}
			}
		})
	}
}

func TestRetainedWorkflowOldVersionCannotDispatchNewPayload(t *testing.T) {
	env, log := requestEnv()
	env.OnGetVersion("retained-source-extraction-v1", workflow.DefaultVersion, 1).Return(workflow.DefaultVersion)
	env.ExecuteWorkflow(RequestWorkflowName, retainedInput(t))
	if env.GetWorkflowError() == nil || len(log.starts) != 0 {
		t.Fatal("old version dispatched retained input")
	}
}
