package profferworker

import (
	"context"
	"fmt"
	"sync/atomic"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
)

func TestHumanMessagePreviewWorkflowUsesIsolatedActivity(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	var calls atomic.Int32
	env.RegisterActivityWithOptions(func(_ context.Context, pin map[string]any) (map[string]any, error) {
		calls.Add(1)
		if pin["run_id"] != "fixture-preview" || pin["matter_id"] != "fixture-matter" {
			return nil, fmt.Errorf("unexpected pinned request: %v", pin)
		}
		return map[string]any{"status": "preview"}, nil
	}, activity.RegisterOptions{Name: humanMessagePreviewActivity})
	env.ExecuteWorkflow(previewHumanMessageReadings, map[string]any{"run_id": "fixture-preview", "matter_id": "fixture-matter"})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var result map[string]any
	if err := env.GetWorkflowResult(&result); err != nil || result["status"] != "preview" || calls.Load() != 1 {
		t.Fatalf("isolated preview result=%v calls=%d err=%v", result, calls.Load(), err)
	}
}
