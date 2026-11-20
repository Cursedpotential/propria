// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
//
// Container Studio's detection workflows in Temporal's test environment, with recording stand-ins registered under the
// Activity names (as workflow_test.go does for the approval workflow). The real Activities and their steps are tested
// in activities_test.go and server/tests/test_studio_steps.py.
package studioproposal

import (
	"context"
	"testing"

	"go.temporal.io/sdk/activity"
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
