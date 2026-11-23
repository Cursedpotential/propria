// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
//
// Container Studio's detection workflows in Temporal's test environment, with recording stand-ins registered under the
// Activity names (as workflow_test.go does for the approval workflow). The real Activities and their steps are tested
// in activities_test.go and server/tests/test_studio_steps.py.
package studioproposal

import (
	"context"
	"errors"
	"testing"

	"github.com/Cursedpotential/probata/engine/sbvsummary"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

func TestSmsProposeWorkflowRunsTheActivityAndReturnsItsSummary(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	var got map[string]string
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (map[string]any, error) {
		got = in
		return map[string]any{"candidate_container_id": "ctr_sms", "packages": []string{"pkg_a"}, "files": 1,
			"attachments": 0, "saved": 3}, nil
	}, activity.RegisterOptions{Name: SmsProposeActivity})
	env.ExecuteWorkflow(SmsProposeWorkflow, SmsProposeRequest{RootID: "vault-v1", Folder: "Evidence/SMS"})
	if !env.IsWorkflowCompleted() || env.GetWorkflowError() != nil {
		t.Fatalf("workflow did not complete: %v", env.GetWorkflowError())
	}
	var summary map[string]any
	if err := env.GetWorkflowResult(&summary); err != nil {
		t.Fatal(err)
	}
	if got["root_id"] != "vault-v1" || got["folder"] != "Evidence/SMS" || len(got) != 2 {
		t.Fatalf("activity input %v", got)
	}
	if summary["candidate_container_id"] != "ctr_sms" {
		t.Fatalf("summary %v", summary)
	}
}

func TestSmsProposeWorkflowRefusesABadRequestWithoutRunningAnything(t *testing.T) {
	for _, request := range []SmsProposeRequest{{RootID: ""}, {RootID: "vault v1"}, {RootID: "vault-v1", Folder: "a/../b"}} {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		ran := false
		env.RegisterActivityWithOptions(func(_ context.Context, _ map[string]string) (map[string]any, error) {
			ran = true
			return nil, nil
		}, activity.RegisterOptions{Name: SmsProposeActivity})
		env.ExecuteWorkflow(SmsProposeWorkflow, request)
		if env.GetWorkflowError() == nil || ran {
			t.Fatalf("request %+v: error %v, ran %v", request, env.GetWorkflowError(), ran)
		}
	}
}

func TestRescanWorkflowPassesApplyAndRefusesARequestWithoutIt(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	var got map[string]any
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]any) (map[string]any, error) {
		got = in
		return map[string]any{"applied": false, "totals": map[string]any{"containers": 1}}, nil
	}, activity.RegisterOptions{Name: RescanActivity})
	dry := false
	env.ExecuteWorkflow(RescanWorkflow, RescanRequest{Apply: &dry, ContainerIDs: []string{"ctr_abc"}})
	if !env.IsWorkflowCompleted() || env.GetWorkflowError() != nil {
		t.Fatalf("workflow did not complete: %v", env.GetWorkflowError())
	}
	if got["apply"] != false || len(got["container_ids"].([]any)) != 1 || got["unity"] != nil {
		t.Fatalf("activity input %v", got)
	}

	env = suite.NewTestWorkflowEnvironment()
	ran := false
	env.RegisterActivityWithOptions(func(_ context.Context, _ map[string]any) (map[string]any, error) {
		ran = true
		return nil, nil
	}, activity.RegisterOptions{Name: RescanActivity})
	env.ExecuteWorkflow(RescanWorkflow, RescanRequest{})
	if env.GetWorkflowError() == nil || ran {
		t.Fatalf("a rescan without apply must be refused before anything runs (ran %v)", ran)
	}
}

func TestRescanReferenceAcceptsOnlyTheRescanShape(t *testing.T) {
	for _, good := range []string{`{"apply":true}`, `{"apply":false,"container_ids":["ctr_1"],"unity":false}`} {
		if _, err := RescanReference([]byte(good)); err != nil {
			t.Errorf("%s: %v", good, err)
		}
	}
	for _, bad := range []string{`{}`, `{"apply":"yes"}`, `{"apply":true,"unity":1}`, `{"apply":true,"other":1}`,
		`{"apply":true,"container_ids":"ctr_1"}`, `{"apply":true,"container_ids":["a b"]}`, `null`} {
		if _, err := RescanReference([]byte(bad)); err == nil {
			t.Errorf("%s was accepted", bad)
		}
	}
}

// After the proposal each backup is summarized by SBV and the summary saved on its candidate package; a backup whose
// summary fails is listed and the run goes on (Claude Code · Opus 5.5 · 2026-11-23, task sbvsummary).
func TestSmsProposeWorkflowSummarizesEachBackupAndSavesTheSummary(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterActivityWithOptions(func(_ context.Context, _ map[string]string) (map[string]any, error) {
		return map[string]any{"candidate_container_id": "ctr_sms", "packages": []string{"pkg_a", "pkg_b"},
			"backups": []map[string]any{
				{"package_id": "pkg_a", "path": "SMS/sms-1.xml", "source_ref": "b2://bucket/v/SMS/sms-1.xml", "format": "smsbackuprestore_sms_xml"},
				{"package_id": "pkg_b", "path": "SMS/calls-1.xml", "source_ref": "b2://bucket/v/SMS/calls-1.xml", "format": "smsbackuprestore_calls_xml"},
				{"package_id": "pkg_b", "path": "SMS/broken.xml", "source_ref": "b2://bucket/v/SMS/broken.xml", "format": "smsbackuprestore_sms_xml"},
			}}, nil
	}, activity.RegisterOptions{Name: SmsProposeActivity})
	var summarized []sbvsummary.SummaryRequest
	env.RegisterActivityWithOptions(func(_ context.Context, in sbvsummary.SummaryRequest) (sbvsummary.SummaryResult, error) {
		summarized = append(summarized, in)
		if in.SourceRef == "b2://bucket/v/SMS/broken.xml" {
			return sbvsummary.SummaryResult{}, temporal.NewNonRetryableApplicationError("not SMS", sbvsummary.ErrorInvalid, errors.New("x"))
		}
		return sbvsummary.SummaryResult{Source: sbvsummary.SourcePins{SourceRef: in.SourceRef, ByteLength: 10},
			Summary: sbvsummary.Summary{Format: in.Format, RecordsSeen: 7}}, nil
	}, activity.RegisterOptions{Name: sbvsummary.SummaryActivityName})
	var saves []map[string]any
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]any) (map[string]any, error) {
		saves = append(saves, in)
		return map[string]any{"saved": true}, nil
	}, activity.RegisterOptions{Name: SmsSummarySaveActivity})
	env.ExecuteWorkflow(SmsProposeWorkflow, SmsProposeRequest{RootID: "vault-v1", Folder: "SMS"})
	if !env.IsWorkflowCompleted() || env.GetWorkflowError() != nil {
		t.Fatalf("workflow did not complete: %v", env.GetWorkflowError())
	}
	var result map[string]any
	if err := env.GetWorkflowResult(&result); err != nil {
		t.Fatal(err)
	}
	if len(summarized) != 3 || summarized[1].Format != "smsbackuprestore_calls_xml" || len(saves) != 2 {
		t.Fatalf("summarized %v, saves %v", summarized, saves)
	}
	if saves[0]["package_id"] != "pkg_a" || saves[0]["path"] != "SMS/sms-1.xml" || len(saves[0]) != 4 {
		t.Fatalf("save input %v", saves[0])
	}
	if summary, ok := saves[0]["summary"].(map[string]any); !ok || summary["records_seen"] != float64(7) {
		t.Fatalf("saved summary %v", saves[0]["summary"])
	}
	counts := result["summaries"].(map[string]any)
	failed := counts["failed"].([]any)
	if counts["saved"] != float64(2) || counts["backups"] != float64(3) || len(failed) != 1 ||
		failed[0].(map[string]any)["path"] != "SMS/broken.xml" || result["candidate_container_id"] != "ctr_sms" {
		t.Fatalf("result %v", result)
	}
}
