package nativeextraction

import (
	"context"
	"errors"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

// workflowFixture supplies metadata only for deterministic orchestration fault tests; SQL proof is separate.
func workflowFixture() Request {
	return Request{Scope: collectionreview.Scope{OperatingMode: caseidentity.ModeLive, ActorSubjectUID: "synthetic", MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID}, CollectionID: "11111111-1111-4111-8111-111111111111", CollectionRevision: 1, RequestID: "stable-operation", Selections: []collectionreview.Selection{{Kind: collectionreview.MemberNativeAI, UnitID: "22222222-2222-4222-8222-222222222222", UnitRevision: 1}}}
}

// TestNativeWorkflowFailures verifies retry identity, separate attempt metadata and honest partial observations.
// Inputs: controlled Activity outcomes. Outputs: fixed workflow states. Effects: SDK simulation only; no producer substitutes in SQL tests.
func TestNativeWorkflowFailures(t *testing.T) {
	for _, scenario := range []string{"retry", "association_unknown", "verification_unavailable", "cancel"} {
		t.Run(scenario, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			in := workflowFixture()
			calls := 0
			verify := 0
			var attempts []int32
			env.SetOnActivityStartedListener(func(info *activity.Info, _ context.Context, args converter.EncodedValues) {
				if info.ActivityType.Name != AssociateActivityName {
					return
				}
				var got Request
				if args.Get(&got) != nil || OperationID(got) != OperationID(in) || info.ActivityID != OperationID(in)+"-associate" {
					t.Fatal("retry changed identity")
				}
				attempts = append(attempts, info.Attempt)
			})
			env.RegisterActivityWithOptions(func(ctx context.Context, r Request) (Receipt, error) {
				calls++
				if scenario == "cancel" {
					return Receipt{}, temporal.NewCanceledError()
				}
				if scenario == "association_unknown" || (scenario == "retry" && calls == 1) {
					return Receipt{}, safeActivityError(errors.New("PRIVATE body in database failure"))
				}
				return Receipt{Profile: Profile, ResultRef: "file:///fixture/result.json", ResultVersion: strings.Repeat("a", 64)}, nil
			}, activity.RegisterOptions{Name: AssociateActivityName})
			env.RegisterActivityWithOptions(func(ctx context.Context, r VerifyRequest) (Receipt, error) {
				verify++
				if scenario == "verification_unavailable" {
					return Receipt{}, safeActivityError(errors.New("PRIVATE file content"))
				}
				return Receipt{Profile: Profile, ResultRef: r.Selection.ResultRef, ResultVersion: r.Selection.ResultVersion}, nil
			}, activity.RegisterOptions{Name: VerifyActivityName})
			env.ExecuteWorkflow(Workflow, in)
			if scenario == "cancel" {
				if !temporal.IsCanceledError(env.GetWorkflowError()) {
					t.Fatal("cancellation lost")
				}
				return
			}
			if env.GetWorkflowError() != nil {
				t.Fatal(env.GetWorkflowError())
			}
			var out Progress
			if env.GetWorkflowResult(&out) != nil {
				t.Fatal("missing result")
			}
			switch scenario {
			case "retry":
				if calls != 2 || len(attempts) != 2 || attempts[0] != 1 || attempts[1] != 2 || out.Verification != "verified" {
					t.Fatal(calls, attempts, out)
				}
			case "association_unknown":
				if calls != 3 || verify != 0 || out.Association != "unconfirmed" || out.Receipt != nil {
					t.Fatal(calls, verify, out)
				}
			case "verification_unavailable":
				if calls != 1 || verify != 3 || out.Association != "acknowledged" || out.Verification != "unavailable" || out.Receipt == nil {
					t.Fatal(calls, verify, out)
				}
			}
		})
	}
}

// TestNativeBoundaryErrorsAndIdentity verifies no arbitrary cause/details cross Temporal and exact metadata affects identity.
func TestNativeBoundaryErrorsAndIdentity(t *testing.T) {
	dc := temporal.GetDefaultFailureConverter()
	f := dc.ErrorToFailure(safeActivityError(errors.New("PRIVATE-NATIVE-REVIEW-FIXTURE")))
	if strings.Contains(f.String(), "PRIVATE") || f.Cause != nil {
		t.Fatal("private failure escaped")
	}
	in := workflowFixture()
	id := OperationID(in)
	if ValidateRequest(in) != nil {
		t.Fatal("valid request refused")
	}
	for _, field := range []string{"actor", "revision", "request", "member"} {
		changed := in
		changed.Selections = append([]collectionreview.Selection{}, in.Selections...)
		switch field {
		case "actor":
			changed.Scope.ActorSubjectUID = "other"
		case "revision":
			changed.CollectionRevision++
		case "request":
			changed.RequestID = "different"
		case "member":
			changed.Selections[0].UnitRevision++
		}
		if OperationID(changed) == id {
			t.Fatal("identity omitted", field)
		}
	}
	in.Scope.OperatingMode = caseidentity.ModeDev
	if ValidateRequest(in) == nil {
		t.Fatal("Dev accepted")
	}
	in = workflowFixture()
	in.Selections = append(in.Selections, in.Selections[0])
	if ValidateRequest(in) == nil {
		t.Fatal("duplicate selected")
	}
}
