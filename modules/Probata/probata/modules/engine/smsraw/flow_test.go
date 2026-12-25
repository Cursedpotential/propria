// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C).

package smsraw

import (
	"context"
	"errors"
	"github.com/Cursedpotential/probata/engine/chatshistory"
	"github.com/stretchr/testify/mock"
	"testing"

	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// TestStartFlowAnswersThePreparedRun: the start prepares, starts the copy workflow and answers the run.
func TestStartFlowAnswersThePreparedRun(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	prepared := Prepared{Key: "k", Started: Started{RunID: "run_0123456789ab", Status: "running"}}
	env.RegisterActivityWithOptions(func(context.Context, StartRequest) (*Prepared, error) { return &prepared, nil },
		activity.RegisterOptions{Name: Names.PrepareActivity})
	env.RegisterActivityWithOptions(func(context.Context, Prepared) error { return nil }, activity.RegisterOptions{Name: Names.CopyActivity})
	env.RegisterWorkflowWithOptions(CopyFlow, workflow.RegisterOptions{Name: Names.CopyWorkflow})
	env.RegisterWorkflowWithOptions(func(workflow.Context, string) error { return nil }, workflow.RegisterOptions{Name: chatshistory.AcceptedMessageRunWorkflowName})
	env.ExecuteWorkflow(StartFlow, StartRequest{SourceID: "s", ThreadKeys: []string{"t"}, CellID: "ctr_0a", MessageIndexQueue: "fixture-index-queue"}, 60)
	var out Started
	if err := env.GetWorkflowResult(&out); err != nil || out.RunID != "run_0123456789ab" {
		t.Fatalf("started = %+v, %v", out, err)
	}
}

// TestNewKeepsOnlyTheSurrealHost: the shared websocket URL (ws://host:port/rpc) becomes the HTTP root.
func TestNewKeepsOnlyTheSurrealHost(t *testing.T) {
	svc, err := New(Config{Scheme: "b2", Bucket: "b", Surreal: rawcopy.Target{URL: "ws://100.0.0.1:8479/rpc", Namespace: "n", Database: "d", User: "u", Pass: "p"}}, &fakeS3{})
	if err != nil || svc.cfg.Surreal.URL != "http://100.0.0.1:8479" {
		t.Fatalf("url = %q, %v", svc.cfg.Surreal.URL, err)
	}
}

type fakeS3 struct{}

func (f *fakeS3) GetObject(context.Context, *s3.GetObjectInput, ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	return nil, errors.New("not used")
}

func TestCopyFlowSemanticChildAfterSuccessAndOldVersion(t *testing.T) {
	for _, old := range []bool{false, true} {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		run := "run_fixture123456"
		prep := Prepared{Started: Started{RunID: run}, MessageIndexQueue: "fixture-index-queue"}
		env.RegisterActivityWithOptions(func(context.Context, Prepared) error { return nil }, activity.RegisterOptions{Name: Names.CopyActivity})
		env.RegisterWorkflowWithOptions(func(workflow.Context, string) error { return nil }, workflow.RegisterOptions{Name: chatshistory.AcceptedMessageRunWorkflowName})
		if old {
			env.OnGetVersion("human-message-sms-post-accept", workflow.DefaultVersion, workflow.Version(1)).Return(workflow.DefaultVersion)
		} else {
			env.OnWorkflow(chatshistory.AcceptedMessageRunWorkflowName, mock.Anything, run).Return(nil).Once()
		}
		env.ExecuteWorkflow(CopyFlow, prep, 60)
		if err := env.GetWorkflowError(); err != nil {
			t.Fatal(err)
		}
		env.AssertExpectations(t)
	}
}

func TestAcceptedNativeRunUsesConfiguredQueueAndPreservesOldRoute(t *testing.T) {
	for _, test := range []struct {
		name, configured, expected string
		legacy                     bool
	}{
		{name: "configured", configured: "fixture-index-a", expected: "fixture-index-a"},
		{name: "different deployment", configured: "fixture-index-b", expected: "fixture-index-b"},
		{name: "historical route", expected: "fixture-vault", legacy: true},
		{name: "missing configured route"},
	} {
		t.Run(test.name, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			env.SetStartWorkflowOptions(client.StartWorkflowOptions{TaskQueue: "fixture-vault"})
			run := "native_0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
			env.RegisterActivityWithOptions(func(context.Context, ProcessRequest) (*Processed, error) {
				return &Processed{Native: &NativeReceipt{RunID: run}}, nil
			}, activity.RegisterOptions{Name: Names.ProcessActivity})
			env.RegisterWorkflowWithOptions(func(workflow.Context, string) error { return nil }, workflow.RegisterOptions{Name: chatshistory.AcceptedMessageRunWorkflowName})
			var observed string
			env.SetOnChildWorkflowStartedListener(func(info *workflow.Info, _ workflow.Context, _ converter.EncodedValues) {
				observed = info.TaskQueueName
			})
			if test.legacy {
				env.OnGetVersion("human-message-index-target-queue", workflow.DefaultVersion, workflow.Version(1)).Return(workflow.DefaultVersion).Once()
			}
			env.ExecuteWorkflow(ProcessFlow, ProcessRequest{MessageIndexQueue: test.configured})
			if err := env.GetWorkflowError(); err != nil {
				t.Fatal(err)
			}
			if observed != test.expected {
				t.Fatalf("index child queue %q, expected %q", observed, test.expected)
			}
			env.AssertExpectations(t)
		})
	}
}
