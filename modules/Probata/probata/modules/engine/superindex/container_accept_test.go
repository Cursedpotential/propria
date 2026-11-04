package superindex

import (
	"context"
	"errors"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

func acceptCommand() ContainerAcceptCommand {
	return ContainerAcceptCommand{Subject: "owner", MatterID: "m", OutboxID: "o1", BundleHash: "h1",
		BundleVersion: "bundle-version", ContainerID: "ctr_1", ActivityTaskQueue: "superindex"}
}

type acceptStubs struct {
	order  []string
	failOn string
	err    error
}

// register exercises the Temporal scheduling contract independently of provider I/O.
func (s *acceptStubs) register(env *testsuite.TestWorkflowEnvironment) {
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerAcceptCommand) (containerAcceptRows, error) {
		s.order = append(s.order, containerAcceptRowsActivity)
		if s.failOn == containerAcceptRowsActivity {
			return containerAcceptRows{}, s.err
		}
		return containerAcceptRows{CatalogRevision: 1, UnitIDs: map[string]string{"pkg": "u1"}, MemberCount: 5,
			Destination: "consignatio/casevault/containers/messaging/phone-transcripts/+1__1/"}, nil
	}, activity.RegisterOptions{Name: containerAcceptRowsActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerAcceptCommand) (containerAcceptMark, error) {
		s.order = append(s.order, containerAcceptMarkActivity)
		if s.failOn == containerAcceptMarkActivity {
			return containerAcceptMark{}, s.err
		}
		return containerAcceptMark{Marked: 5, Detail: "5 copies marked"}, nil
	}, activity.RegisterOptions{Name: containerAcceptMarkActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerAcceptCommand) (string, error) {
		s.order = append(s.order, containerAcceptMoveActivity)
		if s.failOn == containerAcceptMoveActivity {
			return "", s.err
		}
		return "receipt-version", nil
	}, activity.RegisterOptions{Name: containerAcceptMoveActivity})
}

func TestContainerAcceptMarksMovesAndThenPublishesCatalog(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	stubs := &acceptStubs{}
	stubs.register(env)
	env.ExecuteWorkflow(ContainerAcceptWorkflow, acceptCommand())
	if !env.IsWorkflowCompleted() || env.GetWorkflowError() != nil {
		t.Fatalf("workflow did not complete: %v", env.GetWorkflowError())
	}
	var receipt ContainerAcceptReceipt
	if err := env.GetWorkflowResult(&receipt); err != nil {
		t.Fatal(err)
	}
	if len(stubs.order) != 3 || stubs.order[0] != containerAcceptMarkActivity || stubs.order[1] != containerAcceptMoveActivity || stubs.order[2] != containerAcceptRowsActivity {
		t.Fatalf("wrong order: %v", stubs.order)
	}
	// The kit acknowledges only a receipt echoing the exact hash and a platform record ID.
	if receipt.BundleHash != "h1" || receipt.PlatformRecordID != "ctr_1" || receipt.UnitIDs["pkg"] != "u1" ||
		receipt.SuperindexMarked != 5 || receipt.SuperindexSkip != 0 || receipt.MemberCount != 5 ||
		receipt.TransferVersion != "receipt-version" {
		t.Fatalf("unexpected receipt: %+v", receipt)
	}
}

func TestContainerAcceptRefusesMissingFields(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	stubs := &acceptStubs{}
	stubs.register(env)
	command := acceptCommand()
	command.BundleHash = " "
	env.ExecuteWorkflow(ContainerAcceptWorkflow, command)
	var appErr *temporal.ApplicationError
	if !errors.As(env.GetWorkflowError(), &appErr) || !appErr.NonRetryable() {
		t.Fatalf("expected a non-retryable refusal, got %v", env.GetWorkflowError())
	}
	if len(stubs.order) != 0 {
		t.Fatalf("no Activity may run for a refused command: %v", stubs.order)
	}
}

func TestContainerAcceptStopsBeforeCatalogWhenMoveRefuses(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	stubs := &acceptStubs{failOn: containerAcceptMoveActivity,
		err: temporal.NewNonRetryableApplicationError("hash verification failed", "ContainerAcceptRefused", nil)}
	stubs.register(env)
	env.ExecuteWorkflow(ContainerAcceptWorkflow, acceptCommand())
	if env.GetWorkflowError() == nil {
		t.Fatal("expected the refusal to fail the workflow")
	}
	if len(stubs.order) != 2 || stubs.order[1] != containerAcceptMoveActivity {
		t.Fatalf("catalog publication ran after a failed move: %v", stubs.order)
	}
}
