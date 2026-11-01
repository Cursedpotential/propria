package superindex

import (
	"context"
	"errors"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

func processRequest(ids ...string) ProcessUnitRequest {
	in := ProcessUnitRequest{Mode: "LIVE", Subject: "owner", MatterID: "matter", RequestKey: "k", UnitID: "unit"}
	for _, id := range ids {
		in.Sources = append(in.Sources, ProcessUnitSource{OccurrenceID: id, VersionID: "v-" + id, Format: "chatgpt_json_array", GenerationID: "g-" + id})
	}
	return in
}

// registerDuckDB registers stand-ins for the two Python Activities; extract may inject a failure or a side check.
func registerDuckDB(env *testsuite.TestWorkflowEnvironment, extract func(DuckDBContextRequest) error) {
	receipt := func(r DuckDBContextRequest) DuckDBContextReceipt {
		return DuckDBContextReceipt{Status: "verified", GenerationKey: r.GenerationID, RecordCount: 7, SHA256: "d", DuckDBVersion: "2.0.0"}
	}
	env.RegisterActivityWithOptions(func(_ context.Context, r DuckDBContextRequest) (DuckDBContextReceipt, error) {
		if extract != nil {
			if err := extract(r); err != nil {
				return DuckDBContextReceipt{}, err
			}
		}
		return receipt(r), nil
	}, activity.RegisterOptions{Name: "duckdb_extract_context_activity"})
	env.RegisterActivityWithOptions(func(_ context.Context, r DuckDBContextRequest) (DuckDBContextReceipt, error) {
		return receipt(r), nil
	}, activity.RegisterOptions{Name: "duckdb_verify_context_activity"})
}

// TestProcessUnitAllVerified runs every source through extract then verify and reports completed.
func TestProcessUnitAllVerified(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerDuckDB(env, nil)
	env.ExecuteWorkflow(ProcessUnitWorkflow, processRequest("a", "b"))
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var out ProcessUnitProgress
	if err := env.GetWorkflowResult(&out); err != nil {
		t.Fatal(err)
	}
	if out.State != ProcessStateCompleted || len(out.Sources) != 2 {
		t.Fatalf("unexpected result %+v", out)
	}
	for _, s := range out.Sources {
		if s.Step != ProcessStepVerified || s.RecordCount == nil || *s.RecordCount != 7 || s.Error != "" {
			t.Fatalf("source not verified: %+v", s)
		}
	}
}

// TestProcessUnitOneFailingSourceContinues records the failure and still verifies the others.
func TestProcessUnitOneFailingSourceContinues(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerDuckDB(env, func(r DuckDBContextRequest) error {
		if r.OccurrenceID == "b" {
			return temporal.NewNonRetryableApplicationError("template cannot parse", "x", errors.New("boom"))
		}
		return nil
	})
	env.ExecuteWorkflow(ProcessUnitWorkflow, processRequest("a", "b", "c"))
	var out ProcessUnitProgress
	if err := env.GetWorkflowResult(&out); err != nil {
		t.Fatal(err)
	}
	if out.State != ProcessStateCompletedWithErrors {
		t.Fatalf("state %s", out.State)
	}
	if out.Sources[0].Step != ProcessStepVerified || out.Sources[2].Step != ProcessStepVerified {
		t.Fatalf("other sources did not continue: %+v", out.Sources)
	}
	if out.Sources[1].Step != ProcessStepFailed || out.Sources[1].Error != "template cannot parse" || out.Sources[1].RecordCount != nil {
		t.Fatalf("failure not recorded: %+v", out.Sources[1])
	}
}

// TestProcessUnitAllFailedIsFailed reports failed when no source verified.
func TestProcessUnitAllFailedIsFailed(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerDuckDB(env, func(DuckDBContextRequest) error {
		return temporal.NewNonRetryableApplicationError("nope", "x", nil)
	})
	env.ExecuteWorkflow(ProcessUnitWorkflow, processRequest("a"))
	var out ProcessUnitProgress
	if err := env.GetWorkflowResult(&out); err != nil || out.State != ProcessStateFailed {
		t.Fatalf("state %s err %v", out.State, err)
	}
}

// TestProcessUnitRejectsNonLiveAndBadSelection never reaches an Activity for invalid input.
func TestProcessUnitRejectsNonLiveAndBadSelection(t *testing.T) {
	bad := []ProcessUnitRequest{processRequest("a"), processRequest("a"), processRequest(), processRequest("a", "a")}
	bad[0].Mode = "DEV"
	bad[1].Sources[0].Format = ""
	bad[3].Sources[1].VersionID, bad[3].Sources[1].GenerationID = bad[3].Sources[0].VersionID, bad[3].Sources[0].GenerationID
	for i, in := range bad {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		registerDuckDB(env, func(DuckDBContextRequest) error {
			t.Error("Activity ran for invalid input")
			return nil
		})
		env.ExecuteWorkflow(ProcessUnitWorkflow, in)
		if env.GetWorkflowError() == nil {
			t.Fatalf("case %d accepted", i)
		}
	}
}

// TestProcessUnitProgressQueryMidRun queries while source b is extracting: a is verified, c pending.
func TestProcessUnitProgressQueryMidRun(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	var mid ProcessUnitProgress
	var queryErr error
	registerDuckDB(env, func(r DuckDBContextRequest) error {
		if r.OccurrenceID == "b" {
			raw, err := env.QueryWorkflow(ProcessProgressQuery)
			if err != nil {
				queryErr = err
				return nil
			}
			queryErr = raw.Get(&mid)
		}
		return nil
	})
	env.ExecuteWorkflow(ProcessUnitWorkflow, processRequest("a", "b", "c"))
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if queryErr != nil {
		t.Fatal(queryErr)
	}
	if mid.State != ProcessStateRunning || len(mid.Sources) != 3 {
		t.Fatalf("mid-run progress %+v", mid)
	}
	if mid.Sources[0].Step != ProcessStepVerified || mid.Sources[1].Step != ProcessStepExtracting || mid.Sources[2].Step != ProcessStepPending {
		t.Fatalf("mid-run steps %+v", mid.Sources)
	}
	if mid.Sources[0].RecordCount == nil || *mid.Sources[0].RecordCount != 7 {
		t.Fatalf("record count missing mid-run: %+v", mid.Sources[0])
	}
}
