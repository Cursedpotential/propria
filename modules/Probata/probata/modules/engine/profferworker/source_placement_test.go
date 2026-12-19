package profferworker

import (
	"context"
	"errors"
	"testing"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/proffer"
	"go.temporal.io/sdk/temporal"
)

// failedPlacementGate preserves dependency outage classification at the real worker Activity boundary.
// Inputs: exact admission pins; outputs: injected service error. Effects: none; choose for retry-classification tests.
type failedPlacementGate struct{ failure error }

// Admit returns the injected failure; inputs: proof; outputs: error. Effects: none; choose without provider/database connections.
func (g failedPlacementGate) Admit(context.Context, placement.AdmissionRequest) (placement.Admission, error) {
	return placement.Admission{}, g.failure
}

// TestSourcePlacementAdmissionRegistrationAndFailureClassification checks nil wiring and retryable outages.
// Inputs: worker recorder and synthetic failures; outputs: one gate registration and proper Temporal classification. Effects: registry/test memory only.
func TestSourcePlacementAdmissionRegistrationAndFailureClassification(t *testing.T) {
	r := &registrationRecorder{}
	RegisterSourcePlacement(r, nil)
	if len(r.names) != 1 || r.names[0] != proffer.SourcePlacementAdmissionActivityName || r.workflowCount != 0 {
		t.Fatalf("nil wiring hidden or native workflow broadened %#v", r)
	}
	a := SourcePlacementAdmissionActivities{}
	e := a.Admit(context.Background(), proffer.SourcePlacementAdmissionInput{})
	var app *temporal.ApplicationError
	if !errors.As(e, &app) || !app.NonRetryable() || app.Type() != "needs_placement" {
		t.Fatalf("missing proof not actionable nonretryable %v", e)
	}
	t.Setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
	t.Setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "derivatives")
	in := proffer.SourcePlacementAdmissionInput{SourceRef: "gdrive://derivatives/SourceCorpus/documents/unit/file.txt?versionId=version-1", Proof: &placement.AdmissionRequest{UnitID: "unit", ContentVersion: "received-v1", MemberRevision: 1, ReceiptID: "receipt:1", MemberIDs: []string{"file"}}}
	e = a.Admit(context.Background(), in)
	if !errors.Is(e, placement.ErrUnavailable) {
		t.Fatalf("nil gate not explicitly unavailable %v", e)
	}
	a.Service = failedPlacementGate{failure: &placement.Blocker{Code: "service_unavailable", Message: "outage", Action: "dependency-status-retry", Cause: placement.ErrUnavailable}}
	e = a.Admit(context.Background(), in)
	if !errors.Is(e, placement.ErrUnavailable) || errors.As(e, &app) {
		t.Fatalf("outage incorrectly permanent %v", e)
	}
}
