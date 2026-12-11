package proffer

import (
	"context"
	"net/url"
	"reflect"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/placement"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// Source placement admission names identify the new-history ordinary-source gate.
// Inputs: workflow versioning/registration; outputs: stable marker/Activity name. Effects: none; choose without changing distinct native AI v1 workflows.
const (
	SourcePlacementAdmissionActivityName = "source_placement_admission_activity"
	sourcePlacementAdmissionChangeID     = "proffer-exact-source-placement-admission-v1"
	sourcePlacementAdmissionVersion      = workflow.Version(1)
)

// SourcePlacementAdmission is the exact shared service gate consumed by HTTP and Temporal entry points.
// Inputs: explicit selected unit/content/member/receipt pins; outputs: verified provider locators. Effects: service reads only; choose instead of UI-only eligibility checks.
type SourcePlacementAdmission interface {
	Admit(context.Context, placement.AdmissionRequest) (placement.Admission, error)
}

// SourcePlacementAdmissionInput carries compact proof/selection references into the first Activity.
// Inputs: exact final SourceRef and receipt selection; outputs: gate request. Effects: none; choose without serializing source bytes or the placement plan into history.
type SourcePlacementAdmissionInput struct {
	SourceRef Ref                         `json:"source_ref"`
	Proof     *placement.AdmissionRequest `json:"placement_proof"`
}

// RequirePlacedSource enforces exact receipt proof and one exact selected native member for application processing.
// Inputs: shared backend admission service and WorkflowInput; outputs: actionable error or nil. Effects: independent catalog/provider reads only.
// Choose at HTTP admission and the worker Activity; missing services/proof never fall back to upload/latest-object processing.
func RequirePlacedSource(ctx context.Context, gate SourcePlacementAdmission, in WorkflowInput) error {
	if e := ValidatePlacementProofShape(in); e != nil {
		return e
	}
	proof := in.PlacementProof
	if gate == nil || reflect.ValueOf(gate).Kind() == reflect.Pointer && reflect.ValueOf(gate).IsNil() {
		return &placement.Blocker{Code: "service_unavailable", Message: "The shared placement admission service is unavailable; preserve this selection and retry its dependency status.", Action: "dependency-status-retry", UnitID: proof.UnitID, Cause: placement.ErrUnavailable}
	}
	admitted, e := gate.Admit(ctx, *proof)
	if e != nil {
		return e
	}
	if len(admitted.Members) != 1 || admitted.Members[0].MemberID != proof.MemberIDs[0] || !sourceRefMatches(in.SourceRef, admitted.Members[0].Location) {
		return &placement.Blocker{Code: "source_selection_conflict", Message: "The requested processing source does not match the exact retained provider version of the selected native member.", Action: "compare-location", UnitID: proof.UnitID, OperationID: admitted.Receipt.OperationID, MemberID: proof.MemberIDs[0], Cause: placement.ErrConflict}
	}
	return nil
}

// ValidatePlacementProofShape rejects unpinned requests before a starter schedules any ordinary processing.
// Inputs: compact WorkflowInput proof/source refs; outputs: actionable missing/malformed-proof error. Effects: none; choose early at starters, then RequirePlacedSource for independent backend readback.
func ValidatePlacementProofShape(in WorkflowInput) error {
	proof := in.PlacementProof
	if proof == nil || proof.UnitID == "" || proof.ContentVersion == "" || proof.MemberRevision == 0 || proof.ReceiptID == "" {
		return &placement.Blocker{Code: "needs_placement", Message: "Place this source or verify its existing final home before requesting application processing.", Action: "place-or-verify-existing"}
	}
	if len(proof.MemberIDs) != 1 || proof.MemberIDs[0] == "" {
		return &placement.Blocker{Code: "missing_selection", Message: "Each processing request must select exactly one native member from its completed placement receipt.", Action: "review-members", UnitID: proof.UnitID}
	}
	u, e := url.Parse(string(in.SourceRef))
	if e != nil || !objectstores.IsSupportedPrimaryScheme(u.Scheme) || u.Host == "" || u.User != nil || u.Fragment != "" || u.Opaque != "" || u.Path == "" || u.Path == "/" {
		return &placement.Blocker{Code: "source_selection_conflict", Message: "Select the exact final object-store member with its retained provider version before processing.", Action: "compare-location", UnitID: proof.UnitID, MemberID: proof.MemberIDs[0], Cause: placement.ErrConflict}
	}
	q, e := url.ParseQuery(u.RawQuery)
	if e != nil || len(q) != 1 || len(q["versionId"]) != 1 || q.Get("versionId") == "" || q.Get("versionId") == "null" {
		return &placement.Blocker{Code: "source_selection_conflict", Message: "Processing requires one exact retained provider version and no additional source selectors.", Action: "compare-location", UnitID: proof.UnitID, MemberID: proof.MemberIDs[0], Cause: placement.ErrConflict}
	}
	return nil
}

// sourceRefMatches compares semantic provider coordinates and exactly one retained VersionID.
// Inputs: processing URI and admitted locator; outputs: exact pin equality. Effects: none; choose over comparing latest paths or accepting extra URI selectors.
func sourceRefMatches(ref Ref, l placement.Location) bool {
	u, e := url.Parse(string(ref))
	if e != nil || u.User != nil || u.Fragment != "" || u.Opaque != "" || u.Scheme != l.Provider || u.Host != l.Bucket || strings.TrimPrefix(u.Path, "/") != l.Key || l.VersionID == "" || l.VersionID == "null" {
		return false
	}
	q, e := url.ParseQuery(u.RawQuery)
	if e != nil || len(q) != 1 || len(q["versionId"]) != 1 || q.Get("versionId") != l.VersionID {
		return false
	}
	return true
}

// requireSourcePlacementWorkflow schedules the admission Activity only for newly versioned histories.
// Inputs: workflow context and source/proof references; outputs: gate outcome. Effects: one named read-only Activity; choose DefaultVersion solely to preserve existing histories.
func requireSourcePlacementWorkflow(ctx workflow.Context, in WorkflowInput) error {
	if in.PlacementProof == nil {
		return nil
	}
	if workflow.GetVersion(ctx, sourcePlacementAdmissionChangeID, workflow.DefaultVersion, sourcePlacementAdmissionVersion) == workflow.DefaultVersion {
		return nil
	}
	opts := workflow.ActivityOptions{StartToCloseTimeout: 10 * time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, BackoffCoefficient: 2, MaximumInterval: time.Minute, MaximumAttempts: 5}}
	return workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, opts), SourcePlacementAdmissionActivityName, SourcePlacementAdmissionInput{SourceRef: in.SourceRef, Proof: in.PlacementProof}).Get(ctx, nil)
}
