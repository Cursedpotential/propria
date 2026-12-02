// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 2).

package smsraw

import (
	"context"
	"encoding/json"
	"errors"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// TestQueryFlowAnswersAndNotFoundKeepsItsType runs the read workflow with a stand-in Activity: an answer passes through
// unchanged, and an unknown run fails with the SMSRawNotFound type the platform API turns into 404.
func TestQueryFlowAnswersAndNotFoundKeepsItsType(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterActivityWithOptions(func(_ context.Context, r Request) (json.RawMessage, error) {
		if r.RunID == "run_missing0000" {
			return nil, wrap(ErrNotFound)
		}
		return json.RawMessage(`{"items":[]}`), nil
	}, activity.RegisterOptions{Name: QueryActivity})
	env.ExecuteWorkflow(QueryFlow, Request{Op: "runs"})
	var out json.RawMessage
	if err := env.GetWorkflowResult(&out); err != nil || string(out) != `{"items":[]}` {
		t.Fatalf("answer = %s, %v", out, err)
	}

	env = suite.NewTestWorkflowEnvironment()
	env.RegisterActivityWithOptions(func(_ context.Context, r Request) (json.RawMessage, error) {
		return nil, wrap(ErrNotFound)
	}, activity.RegisterOptions{Name: QueryActivity})
	env.ExecuteWorkflow(QueryFlow, Request{Op: "run", RunID: "run_missing0000"})
	var appErr *temporal.ApplicationError
	if err := env.GetWorkflowError(); !errors.As(err, &appErr) || appErr.Type() != NotFoundType {
		t.Fatalf("error = %v, want type %s", err, NotFoundType)
	}
}

// TestStartFlowAnswersThePreparedRun checks that the start prepares, starts the copy workflow and answers the run.
func TestStartFlowAnswersThePreparedRun(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	prepared := Prepared{Key: "k", Started: Started{RunID: "run_0123456789ab", Status: "running"}}
	env.RegisterActivityWithOptions(func(context.Context, StartRequest) (*Prepared, error) { return &prepared, nil },
		activity.RegisterOptions{Name: PrepareActivity})
	env.RegisterActivityWithOptions(func(context.Context, Prepared) error { return nil }, activity.RegisterOptions{Name: CopyActivity})
	env.RegisterWorkflowWithOptions(CopyFlow, workflow.RegisterOptions{Name: CopyWorkflow})
	env.ExecuteWorkflow(StartFlow, StartRequest{SourceID: "s", ThreadKeys: []string{"t"}})
	var out Started
	if err := env.GetWorkflowResult(&out); err != nil || out.RunID != "run_0123456789ab" {
		t.Fatalf("started = %+v, %v", out, err)
	}
}
