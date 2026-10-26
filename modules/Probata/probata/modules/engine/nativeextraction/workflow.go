package nativeextraction

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"reflect"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const WorkflowName = "native_extraction_workflow_v1"
const StatusQuery = "native_extraction_status_v1"

// Progress distinguishes acknowledged association from a later independent verification.
// Inputs/outputs: fixed operation states and compact receipt. Effects: none; coverage and candidate counts remain external.
type Progress struct {
	OperationID  string   `json:"operation_id"`
	Association  string   `json:"association"`
	Verification string   `json:"verification"`
	Receipt      *Receipt `json:"receipt,omitempty"`
}

// ValidateRequest bounds public metadata before scheduling private authority resolution.
// Inputs: trusted request. Outputs: validity error. Effects: none; UUID/revision checks do not confer source authority.
func ValidateRequest(in Request) error {
	if collectionreview.ValidateScope(in.Scope) != nil || in.Scope.OperatingMode != caseidentity.ModeLive || !nativereview.ValidUUID(in.CollectionID) || in.CollectionRevision < 1 || !nativereview.Bounded(in.RequestID, 200) || len(in.Selections) < 1 || len(in.Selections) > 200 {
		return collectionreview.ErrInvalid
	}
	seen := map[string]bool{}
	for _, s := range in.Selections {
		if s.Kind != collectionreview.MemberNativeAI || s.SourceHandle != "" || collectionreview.ValidateMembershipSelection(s) != nil || seen[s.UnitID] {
			return collectionreview.ErrInvalid
		}
		seen[s.UnitID] = true
	}
	return nil
}

// OperationID derives a deterministic operation identity from the complete immutable request.
// Inputs: scope, exact revision, ordered selectors and request key. Outputs: opaque hash identity. Effects: none.
// Retries retain this identity; Temporal's Activity attempt field separately identifies each execution attempt.
func OperationID(in Request) string {
	raw, _ := json.Marshal(in)
	sum := sha256.Sum256(raw)
	return "native-extraction-" + hex.EncodeToString(sum[:])
}

// Workflow associates one native master group and then independently verifies its registered bytes.
// Inputs: reference-only trusted Request. Outputs: association and verification observations, no extraction-count assertion.
// Effects: two bounded Activities on this existing worker queue; no database, file, provider or source-body work in workflow code.
func Workflow(ctx workflow.Context, in Request) (Progress, error) {
	out := Progress{OperationID: OperationID(in), Association: "not_started", Verification: "not_started"}
	if ValidateRequest(in) != nil {
		return out, temporal.NewNonRetryableApplicationError("native_request_invalid", "native_request_invalid", nil)
	}
	if err := workflow.SetQueryHandler(ctx, StatusQuery, func() (Progress, error) { return out, nil }); err != nil {
		return out, err
	}
	options := workflow.ActivityOptions{TaskQueue: workflow.GetInfo(ctx).TaskQueueName, ActivityID: out.OperationID + "-associate", StartToCloseTimeout: 6 * time.Minute, ScheduleToCloseTimeout: 20 * time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, BackoffCoefficient: 2, MaximumInterval: 10 * time.Second, MaximumAttempts: 3}}
	out.Association = "pending"
	var receipt Receipt
	err := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), AssociateActivityName, in).Get(ctx, &receipt)
	if err != nil {
		// A failed completion does not prove that SQL did not commit.
		out.Association = "unconfirmed"
		if temporal.IsCanceledError(err) {
			return out, err
		}
		return out, nil
	}
	out.Association = "acknowledged"
	out.Receipt = &receipt
	out.Verification = "pending"
	options.ActivityID = out.OperationID + "-verify"
	selection := collectionreview.ResultSelection{CollectionID: in.CollectionID, CollectionRevision: in.CollectionRevision, ResultRef: receipt.ResultRef, ResultVersion: receipt.ResultVersion}
	var verified Receipt
	err = workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), VerifyActivityName, VerifyRequest{Scope: in.Scope, Selection: selection}).Get(ctx, &verified)
	if err != nil {
		out.Verification = "unavailable"
		if temporal.IsCanceledError(err) {
			return out, err
		}
	} else if !reflect.DeepEqual(receipt, verified) {
		out.Verification = "conflict"
	} else {
		out.Verification = "verified"
	}
	return out, nil
}
