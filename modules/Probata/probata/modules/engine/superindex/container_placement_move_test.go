package superindex

// The placement move's order on Temporal's workflow test environment: copy, verify, publish, relocate, then
// delete-source per member; a refused delete fails the workflow with the file named; a published re-run skips copy
// and verify. The Activities are the Platform's HTTP steps, stood in for here by functions with the same names.
// Byline: Claude Code · Opus 5.5 · 2026-11-23 (Matt: "ITS A MOVE").

import (
	"context"
	"strings"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

type moveFixture struct {
	members   int64
	published bool
	refuse    int64 // member index whose delete-source is refused; -1 for none
	home      int64 // member index already at its home (no source to hide); -1 for none
	calls     []string
}

func (f *moveFixture) register(env *testsuite.TestWorkflowEnvironment) {
	ref := func(stage string, in ContainerPlacementActivityInput) {
		name := stage
		if in.MemberIndex != nil {
			name += ":" + string(rune('0'+*in.MemberIndex))
		}
		f.calls = append(f.calls, name)
	}
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerPlacementActivityInput) (placementPrepared, error) {
		ref("prepare", in)
		state := ""
		if f.published {
			state = "published"
		}
		return placementPrepared{PlanID: in.PlanID, PlanDigest: in.PlanDigest, MemberCount: f.members, State: state}, nil
	}, activity.RegisterOptions{Name: prepareContainerPlacementActivity})
	member := func(stage, state string) func(context.Context, ContainerPlacementActivityInput) (placementMemberReceipt, error) {
		return func(_ context.Context, in ContainerPlacementActivityInput) (placementMemberReceipt, error) {
			ref(stage, in)
			return placementMemberReceipt{PlanID: in.PlanID, PlanDigest: in.PlanDigest, MemberIndex: in.MemberIndex,
				State: state, ReceiptKey: "receipt/" + stage, ReceiptVersion: "v1"}, nil
		}
	}
	env.RegisterActivityWithOptions(member("copy", "copied_unverified"), activity.RegisterOptions{Name: copyContainerPlacementActivity})
	env.RegisterActivityWithOptions(member("verify", "verified"), activity.RegisterOptions{Name: verifyContainerPlacementActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerPlacementActivityInput) (ContainerPlacementReceipt, error) {
		ref("publish", in)
		return ContainerPlacementReceipt{PlanID: in.PlanID, PlanDigest: in.PlanDigest, State: "published",
			PublicationReceiptID: "pub", ReceiptKey: "receipt/publication.json", ReceiptVersion: "v1", SourceRetained: true}, nil
	}, activity.RegisterOptions{Name: publishContainerPlacementActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerPlacementActivityInput) (placementRelocated, error) {
		ref("relocate", in)
		return placementRelocated{PlanID: in.PlanID, PlanDigest: in.PlanDigest, State: "relocated", RelocationReceiptID: "reloc"}, nil
	}, activity.RegisterOptions{Name: relocateContainerPlacementActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in ContainerPlacementActivityInput) (placementSourceRemoval, error) {
		ref("delete", in)
		if *in.MemberIndex == f.refuse {
			// The Platform's 409 reaches the workflow as a non-retryable step failure naming the file.
			return placementSourceRemoval{}, temporal.NewNonRetryableApplicationError(
				"b.txt: vault/propria-containers/x/b.txt no longer has the verified version and size; nothing deleted, source kept at archive/b.txt",
				"PlacementActivityFailed", nil)
		}
		state := "source_deleted"
		if *in.MemberIndex == f.home {
			state = "already_home"
		}
		return placementSourceRemoval{PlanID: in.PlanID, PlanDigest: in.PlanDigest, MemberIndex: in.MemberIndex, State: state}, nil
	}, activity.RegisterOptions{Name: deleteContainerPlacementSourceActivity})
}

func runMove(t *testing.T, f *moveFixture) (*testsuite.TestWorkflowEnvironment, ContainerPlacementReceipt, error) {
	t.Helper()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	f.register(env)
	env.ExecuteWorkflow(ContainerPlacementWorkflow, placementTestRequest())
	if !env.IsWorkflowCompleted() {
		t.Fatal("workflow did not complete")
	}
	var receipt ContainerPlacementReceipt
	err := env.GetWorkflowError()
	if err == nil {
		if getErr := env.GetWorkflowResult(&receipt); getErr != nil {
			t.Fatal(getErr)
		}
	}
	return env, receipt, err
}

func TestContainerPlacementMovesAfterVerifiedPublication(t *testing.T) {
	f := &moveFixture{members: 2, refuse: -1, home: 1}
	_, receipt, err := runMove(t, f)
	if err != nil {
		t.Fatal(err)
	}
	want := "prepare copy:0 verify:0 copy:1 verify:1 publish relocate delete:0 delete:1"
	if got := strings.Join(f.calls, " "); got != want {
		t.Fatalf("stage order\n got %s\nwant %s", got, want)
	}
	if receipt.SourceRetained || receipt.SourcesRemoved != 1 || receipt.RelocationReceiptID != "reloc" || receipt.State != "published" {
		t.Fatalf("final receipt %+v", receipt)
	}
}

func TestContainerPlacementRefusedDeleteFailsVisiblyAndStops(t *testing.T) {
	f := &moveFixture{members: 3, refuse: 1, home: -1}
	_, _, err := runMove(t, f)
	if err == nil || !strings.Contains(err.Error(), "b.txt") || !strings.Contains(err.Error(), "source kept") {
		t.Fatalf("refused delete must fail the workflow naming the file: %v", err)
	}
	if got := strings.Join(f.calls, " "); strings.Contains(got, "delete:2") || !strings.HasSuffix(got, "relocate delete:0 delete:1") {
		t.Fatalf("no delete may run after a refusal: %s", got)
	}
}

func TestContainerPlacementPublishedRerunSkipsCopyAndVerify(t *testing.T) {
	f := &moveFixture{members: 2, published: true, refuse: -1, home: -1}
	_, receipt, err := runMove(t, f)
	if err != nil {
		t.Fatal(err)
	}
	if got := strings.Join(f.calls, " "); got != "prepare publish relocate delete:0 delete:1" {
		t.Fatalf("published re-run stages: %s", got)
	}
	if receipt.SourcesRemoved != 2 || receipt.SourceRetained {
		t.Fatalf("final receipt %+v", receipt)
	}
}

func TestContainerPlacementDeleteCursorRules(t *testing.T) {
	base := placementTestRequest()
	initial := base
	initial.NextDelete = 1
	if _, err := initial.normalized(false); err == nil {
		t.Fatal("initial run accepted a delete cursor")
	}
	deleting := base
	deleting.NextMember, deleting.ExpectedMemberCount, deleting.NextDelete, deleting.RemovedSources = 5, 5, 3, 2
	if _, err := deleting.normalized(true); err != nil {
		t.Fatalf("valid delete continuation rejected: %v", err)
	}
	early := deleting
	early.NextMember = 4
	if _, err := early.normalized(true); err == nil {
		t.Fatal("delete cursor accepted before every member was copied and verified")
	}
	overcount := deleting
	overcount.RemovedSources = 4
	if _, err := overcount.normalized(true); err == nil {
		t.Fatal("more removed sources than deleted members accepted")
	}
}
