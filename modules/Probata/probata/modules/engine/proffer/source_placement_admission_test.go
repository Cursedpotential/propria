package proffer

import (
	"context"
	"errors"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/stagegraph"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// admissionFixture supplies an independently pinned exact selected member with a controllable outage.
// Inputs: explicit AdmissionRequest; outputs: synthetic backend proof. Effects: test call count only; choose to test SourceRef binding without storage mutation.
type admissionFixture struct {
	calls   int
	failure error
}

// Admit returns synthetic exact proof; inputs: selected source revision; outputs: one member or dependency failure. Effects: test call count only; choose for HTTP/worker helper tests.
func (f *admissionFixture) Admit(_ context.Context, in placement.AdmissionRequest) (placement.Admission, error) {
	f.calls++
	if f.failure != nil {
		return placement.Admission{}, f.failure
	}
	return placement.Admission{Receipt: placement.Receipt{OperationID: "op-synthetic"}, Members: []placement.MemberResult{{MemberID: in.MemberIDs[0], Verified: true, Location: placement.Location{Provider: "gdrive", Bucket: "derivatives", Key: "SourceCorpus/documents/unit/a b.txt", VersionID: "version +/2"}}}}, nil
}

// placedInput builds an exact one-member ordinary processing selection.
// Inputs: none; outputs: fixture WorkflowInput. Effects: none; choose instead of an unverified upload URI in new-history tests.
func placedInput() WorkflowInput {
	in := testInput()
	in.SourceRef = "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=version+%2B%2F2"
	in.PlacementProof = &placement.AdmissionRequest{UnitID: "catalog-unit", ContentVersion: "received-v1", MemberRevision: 1, ReceiptID: "receipt:synthetic", MemberIDs: []string{"member-1"}}
	return in
}

// TestRequirePlacedSourceBindsExactSelectedProviderVersion rejects member/URI bypasses while accepting equivalent URL escaping.
// Inputs: valid receipt selection and malformed/foreign locators; outputs: specific blockers and preserved outage classification. Effects: synthetic backend reads only.
func TestRequirePlacedSourceBindsExactSelectedProviderVersion(t *testing.T) {
	t.Setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
	t.Setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "derivatives")
	for _, ref := range []string{string(placedInput().SourceRef), "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=version%20%2B%2F2"} {
		gate := &admissionFixture{}
		in := placedInput()
		in.SourceRef = Ref(ref)
		if e := RequirePlacedSource(context.Background(), gate, in); e != nil {
			t.Fatalf("equivalent exact URI failed %v", e)
		}
		if gate.calls != 1 {
			t.Fatal("backend proof was not independently checked")
		}
	}
	for _, ref := range []string{"upload://received", "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt", "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=wrong", "gdrive://foreign/SourceCorpus/documents/unit/a%20b.txt?versionId=version+%2B%2F2", "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=version+%2B%2F2&latest=true", "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=version+%2B%2F2&versionId=version+%2B%2F2", "gdrive://user@derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=version+%2B%2F2", "gdrive://derivatives/SourceCorpus/documents/unit/a%20b.txt?versionId=version+%2B%2F2#other"} {
		in := placedInput()
		in.SourceRef = Ref(ref)
		var b *placement.Blocker
		if e := RequirePlacedSource(context.Background(), &admissionFixture{}, in); !errors.As(e, &b) || b.Code != "source_selection_conflict" || b.Action != "compare-location" {
			t.Fatalf("URI bypass %q: %v", ref, e)
		}
	}
	in := placedInput()
	in.PlacementProof.MemberIDs = []string{"one", "two"}
	if e := RequirePlacedSource(context.Background(), &admissionFixture{}, in); e == nil {
		t.Fatal("multi-member SourceRef bypass")
	}
	if e := RequirePlacedSource(context.Background(), nil, placedInput()); !errors.Is(e, placement.ErrUnavailable) {
		t.Fatalf("nil service not failclosed: %v", e)
	}
	outage := &admissionFixture{failure: &placement.Blocker{Code: "service_unavailable", Message: "fixture outage", Action: "dependency-status-retry", Cause: placement.ErrUnavailable}}
	if e := RequirePlacedSource(context.Background(), outage, placedInput()); !errors.Is(e, placement.ErrUnavailable) {
		t.Fatalf("outage lost distinction %v", e)
	}
}

// TestNewWorkflowAdmissionPrecedesEveryProcessingStage checks that ordinary processing remains context-first while explicit placement proofs are gated before any processing stage.
// Inputs: ordinary/no-proof, invalid service, and valid proof starts; outputs: registration or exact admission blocker. Effects: SDK test environment only.
func TestNewWorkflowAdmissionPrecedesEveryProcessingStage(t *testing.T) {
	t.Setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
	t.Setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "derivatives")
	for _, tc := range []struct {
		name      string
		proof     bool
		gate      SourcePlacementAdmission
		want      string
		wantOrder []string
	}{
		{"ordinary-source-without-proof", false, nil, "stop-after-registration", []string{"register"}},
		{"unavailable-service-with-proof", true, nil, "service_unavailable", []string{"admission"}},
		{"valid-proof", true, &admissionFixture{}, "stop-after-registration", []string{"admission", "register"}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			var order []string
			env.RegisterActivityWithOptions(func(ctx context.Context, in SourcePlacementAdmissionInput) error {
				order = append(order, "admission")
				e := RequirePlacedSource(ctx, tc.gate, WorkflowInput{SourceRef: in.SourceRef, PlacementProof: in.Proof})
				if e != nil {
					var b *placement.Blocker
					_ = errors.As(e, &b)
					return temporal.NewNonRetryableApplicationError(e.Error(), b.Code, e)
				}
				return nil
			}, activity.RegisterOptions{Name: SourcePlacementAdmissionActivityName})
			env.RegisterActivityWithOptions(func(context.Context, StageRequest) (StageResult, error) {
				order = append(order, "register")
				return StageResult{}, temporal.NewNonRetryableApplicationError("stop-after-registration", "synthetic-stop", nil)
			}, activity.RegisterOptions{Name: string(stagegraph.RegisterSource)})
			in := placedInput()
			if !tc.proof {
				in.PlacementProof = nil
			}
			env.ExecuteWorkflow(ProfferWorkflow, in)
			e := env.GetWorkflowError()
			if e == nil || !strings.Contains(e.Error(), tc.want) {
				t.Fatalf("result %v want %s", e, tc.want)
			}
			if len(order) != len(tc.wantOrder) {
				t.Fatalf("activity order %#v want %#v", order, tc.wantOrder)
			}
			for i := range order {
				if order[i] != tc.wantOrder[i] {
					t.Fatalf("activity order %#v want %#v", order, tc.wantOrder)
				}
			}
		})
	}
}

// TestHistoricalWorkflowReplayMarkerPreservesPreAdmissionCommandSequence checks compatibility without enabling live bypass.
// Inputs: DefaultVersion historical marker; outputs: first original registration Activity with no admission Activity. Effects: SDK test environment only.
func TestHistoricalWorkflowReplayMarkerPreservesPreAdmissionCommandSequence(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.OnGetVersion(sourcePlacementAdmissionChangeID, workflow.DefaultVersion, sourcePlacementAdmissionVersion).Return(workflow.DefaultVersion)
	called := false
	env.RegisterActivityWithOptions(func(context.Context, StageRequest) (StageResult, error) {
		called = true
		return StageResult{}, temporal.NewNonRetryableApplicationError("historical-stop", "synthetic-stop", nil)
	}, activity.RegisterOptions{Name: string(stagegraph.RegisterSource)})
	env.ExecuteWorkflow(ProfferWorkflow, placedInput())
	if !called || !strings.Contains(env.GetWorkflowError().Error(), "historical-stop") {
		t.Fatalf("historical command sequence changed: %v", env.GetWorkflowError())
	}
}
