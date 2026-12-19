package proffer

import (
	"errors"

	"go.temporal.io/sdk/workflow"
)

const ContextExtractionRetryWorkflowName = "ContextExtractionRetryWorkflow"

// ContextExtractionRetryInput pins a new configured-model attempt to existing native source bundles.
// Inputs: actor, parent workflow, registered source version and immutable predecessor references.
// Output: reference-only retry workflow input. Effects: none; choose over reingesting or changing source IDs.
type ContextExtractionRetryInput struct {
	ParentWorkflowID string              `json:"parent_workflow_id"`
	ActorSubjectUID  string              `json:"actor_subject_uid"`
	Source           ContextReviewSource `json:"source"`
	PreparedRef      string              `json:"prepared_ref"`
	WorkProductsRef  string              `json:"work_products_ref"`
	SourceFormat     string              `json:"source_format"`
	PackageRef       string              `json:"package_ref"`
	MatterID         string              `json:"matter_id"`
	CourtCaseID      string              `json:"court_case_id"`
}

// ContextExtractionRetryWorkflow fails loudly because the legacy ai_context retry pipeline was retired in 18f167af.
func ContextExtractionRetryWorkflow(ctx workflow.Context, in ContextExtractionRetryInput) (WorkflowResult, error) {
	summary := ContextSummary{ActorSubjectUID: in.ActorSubjectUID, SourceVersionRef: in.Source.SourceVersionID,
		PreparedRef: in.PreparedRef, WorkProductsRef: in.WorkProductsRef, Status: "failed",
		Reason: "ContextExtractionRetryWorkflow was retired with ai_context in 18f167af"}
	return WorkflowResult{Context: &summary}, errors.New(summary.Reason)
}
