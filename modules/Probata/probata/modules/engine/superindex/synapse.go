package superindex

import (
	"fmt"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
	"time"
)

// SynapseRequest carries exact authenticated selection without source bodies or credentials.
// Inputs: trusted API refs. Outputs: two separately retried Activities. Effects: none on construction.
type SynapseRequest struct {
	Subject      string `json:"subject"`
	MatterID     string `json:"matter_id"`
	UnitID       string `json:"unit_id"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	GenerationID string `json:"generation_id"`
	Mode         string `json:"mode"`
}

// SynapseReceipt identifies an independently reopened hosted derivative payload.
// Inputs: Activity readback. Outputs: bounded references/counts; no source or model content.
type SynapseReceipt struct {
	Status         string `json:"status"`
	Path           string `json:"path"`
	OperationKey   string `json:"operation_key"`
	SHA256         string `json:"sha256"`
	NodeCount      int    `json:"node_count"`
	AssertionCount int    `json:"assertion_count"`
}

// SynapseContextWorkflow projects then independently verifies an exact context generation.
// Inputs: authenticated source refs. Outputs: verified payload receipt. Effects: existing
// Python worker Activities on superindex; choose for durable projection, not inference/admission.
func SynapseContextWorkflow(ctx workflow.Context, in SynapseRequest) (SynapseReceipt, error) {
	var empty SynapseReceipt
	if in.Mode != "LIVE" || in.Subject == "" || in.MatterID == "" || in.UnitID == "" || in.OccurrenceID == "" || in.VersionID == "" || in.GenerationID == "" {
		return empty, temporal.NewNonRetryableApplicationError("Exact LIVE source selection required", "SynapseSelection", nil)
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{TaskQueue: TaskQueue,
		StartToCloseTimeout: 2 * time.Minute, ScheduleToCloseTimeout: 5 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 10 * time.Second, MaximumAttempts: 3}})
	var published, verified SynapseReceipt
	if err := workflow.ExecuteActivity(ctx, "synapse_project_context_activity", in).Get(ctx, &published); err != nil {
		return empty, err
	}
	if err := workflow.ExecuteActivity(ctx, "synapse_verify_context_activity", in).Get(ctx, &verified); err != nil {
		return empty, err
	}
	if published != verified || verified.Status != "verified" || verified.SHA256 == "" {
		return empty, fmt.Errorf("independent Synapse payload readback differs")
	}
	return verified, nil
}
