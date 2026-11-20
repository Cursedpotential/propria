// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild).
package studioproposal

import (
	"context"
	"errors"
	"testing"

	"go.temporal.io/sdk/temporal"
)

// TestMembershipReadRefusesBeforeTheStep: a malformed read never reaches the child step.
func TestMembershipReadRefusesBeforeTheStep(t *testing.T) {
	stub := &stepStub{answer: `{}`}
	for _, request := range []MembershipReadRequest{
		{}, {Read: "write"}, {Read: MembershipReadQueue, Limit: 5}, {Read: MembershipReadContainer},
		{Read: MembershipReadContainer, ContainerID: "a b"}, {Read: MembershipReadContainers, Limit: 1001},
	} {
		_, err := (&Activities{Runner: stub}).ReadMembership(context.Background(), request)
		var app *temporal.ApplicationError
		if !errors.As(err, &app) || app.Type() != ErrorInvalid || !app.NonRetryable() {
			t.Fatalf("%+v: %v; want a final ProposalInvalid", request, err)
		}
	}
	if len(stub.calls) != 0 {
		t.Fatalf("step called for a refused read: %v", stub.calls)
	}
}

// TestQueueReadSendsOnlyTheReadAndAddsTheBudget: the queue read sends {"read":"queue"} and decodes.
func TestQueueReadSendsOnlyTheReadAndAddsTheBudget(t *testing.T) {
	stub := &stepStub{answer: `{"defined": true, "packages": [{"package_id": "pkg_a", "container_id": "ctr_1", "processing_queued_by": "matt", "processing_queue_order": 1, "processing_queued_at": "2026-11-20T16:50:00Z"}], "truncated": false}`}
	out, err := (&Activities{Runner: stub}).ReadMembership(context.Background(), MembershipReadRequest{Read: MembershipReadQueue})
	if err != nil || len(stub.calls) != 1 || stub.calls[0] != MembershipReadStep+` {"read":"queue"}` {
		t.Fatalf("calls %v, %v", stub.calls, err)
	}
	queue, err := DecodeQueueRead(out)
	if err != nil || !queue.Defined || len(queue.Packages) != 1 || queue.Packages[0].ProcessingQueueOrder != 1 || queue.StepBudgetMB != 0 {
		t.Fatalf("decoded %+v, %v", queue, err)
	}
}
