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
		ContainerID: "ctr_1", ActivityTaskQueue: "superindex"}
}

type acceptStubs struct {
	order  []string
	failOn string
	err    error
}

// register installs stand-ins for the two Python Activities, recording their order.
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
		return containerAcceptMark{Marked: 4, Unmarked: 1, Detail: "4 copies marked"}, nil
	}, activity.RegisterOptions{Name: containerAcceptMarkActivity})
}

func TestContainerAcceptWritesCatalogThenMarksSuperindex(t *testing.T) {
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
	if len(stubs.order) != 2 || stubs.order[0] != containerAcceptRowsActivity || stubs.order[1] != containerAcceptMarkActivity {
		t.Fatalf("wrong order: %v", stubs.order)
	}
	// The kit acknowledges only a receipt echoing the exact hash and a platform record ID.
	if receipt.BundleHash != "h1" || receipt.PlatformRecordID != "ctr_1" || receipt.UnitIDs["pkg"] != "u1" ||
		receipt.SuperindexMarked != 4 || receipt.SuperindexSkip != 1 || receipt.MemberCount != 5 {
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

func TestContainerAcceptStopsBeforeMarkWhenCatalogRefuses(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	stubs := &acceptStubs{failOn: containerAcceptRowsActivity,
		err: temporal.NewNonRetryableApplicationError("no type folder", "ContainerAcceptRefused", nil)}
	stubs.register(env)
	env.ExecuteWorkflow(ContainerAcceptWorkflow, acceptCommand())
	if env.GetWorkflowError() == nil {
		t.Fatal("expected the refusal to fail the workflow")
	}
	if len(stubs.order) != 1 {
		t.Fatalf("the si mark must not run after a catalog refusal: %v", stubs.order)
	}
}
