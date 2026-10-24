package proffer

import (
	"errors"
	"strings"

	"go.temporal.io/sdk/workflow"
)

const DocumentContextResumeWorkflowName = "document_context_resume_workflow_v1"

var documentStages = []string{"retained", "decoded", "prepared", "embedded", "published", "verified"}

// DocumentContextResumeInput carries a completed run's authoritative request and receipt prefix.
// Inputs: server-read Temporal history and result, never caller-supplied source replacements.
// Outputs: reference-only continuation pins. Effects: none; choose for terminal document partials.
type DocumentContextResumeInput struct {
	ParentWorkflowID string                   `json:"parent_workflow_id"`
	ParentRunID      string                   `json:"parent_run_id"`
	Request          DocumentContextRequest   `json:"request"`
	Prior            ContextSummary           `json:"prior"`
	Completed        []DocumentContextReceipt `json:"completed"`
}

// Validate checks the exact successful prefix against the terminal partial result.
// Inputs: original request, retained receipts and prior result. Outputs: error or nil.
// Effects: none; use before starting and again inside the continuation workflow.
func (in DocumentContextResumeInput) Validate() error {
	r := in.Request
	if !strings.HasPrefix(in.ParentWorkflowID, ContextWorkflowIDPrefix) || len(in.ParentWorkflowID) > 160 ||
		in.ParentRunID == "" || len(in.ParentRunID) > 128 || r.ContractVersion != DocumentContextContract ||
		!strings.HasPrefix(r.RequestID, ContextWorkflowIDPrefix) || len(r.RequestID) > 160 ||
		r.SourceRef == "" || len(r.SourceRef) > 2048 || len(r.ProviderVersionID) > 512 ||
		r.SourceVersionID == "" || len(r.SourceVersionID) > 512 || len(r.SourceSHA256) > 128 ||
		!isDocumentContextFormat(r.SourceFormat) || in.Prior.ActorSubjectUID == "" ||
		in.Prior.SourceVersionRef != r.SourceVersionID || in.Prior.Status != "partial" ||
		len(in.Completed) >= len(documentStages) || r.RetainedRef != "" || r.DecodedRef != "" ||
		r.PreparedRef != "" || r.EmbeddingsRef != "" || r.PublicationRef != "" {
		return errors.New("document continuation requires the original bounded terminal partial")
	}
	if err := validateDocumentMetadata(r.SourceKind, r.Title, r.Attribution); err != nil {
		return err
	}
	if err := r.ContextResourceBounds.Validate(); err != nil {
		return err
	}
	if r.ContextResourceBounds != r.ContextResourceBounds.defaults() {
		return errors.New("document continuation requires the original resolved bounds")
	}
	chunks := 0
	refs := []string{in.Prior.RetainedRef, in.Prior.DecodedRef, in.Prior.PreparedRef, in.Prior.EmbeddingsRef, in.Prior.PublicationRef, in.Prior.VerificationRef}
	for i, stage := range documentStages {
		if i >= len(in.Completed) {
			if refs[i] != "" {
				return errors.New("document partial contains an unconfirmed downstream reference")
			}
			continue
		}
		receipt := in.Completed[i]
		if err := receipt.validate(stage, r.ContextResourceBounds, chunks); err != nil {
			return err
		}
		if refs[i] != receipt.BundleRef {
			return errors.New("document receipt prefix differs from the terminal result")
		}
		if stage == "prepared" {
			chunks = receipt.Chunks
		}
	}
	if in.Prior.Reason != "document_"+documentStages[len(in.Completed)]+"_failed" {
		return errors.New("document partial reason does not identify the missing stage")
	}
	return nil
}

// ResumeBlockReason identifies uncertain operations without claiming that a retry is exactly once.
// Inputs: a validated partial receipt prefix. Outputs: a stable recovery reason or empty string.
// Effects: none; choose before dispatch until provider checkpoints and publication target pins exist.
func (in DocumentContextResumeInput) ResumeBlockReason() string {
	switch len(in.Completed) {
	case 2, 3:
		return "document_provider_outcome_unknown"
	case 4:
		return "document_publication_target_unpinned"
	}
	return ""
}

// DocumentContextResumeWorkflow continues an exact document generation without registration or extraction retry.
// Inputs: history-derived original request and successful receipt prefix. Outputs: retained partial or verified result.
// Effects: missing bounded document Activities only; uncertain provider/publication attempts dispatch nothing.
func DocumentContextResumeWorkflow(ctx workflow.Context, in DocumentContextResumeInput) (WorkflowResult, error) {
	if err := in.Validate(); err != nil {
		return WorkflowResult{}, err
	}
	summary := in.Prior
	info := workflow.GetInfo(ctx)
	summary.ParentWorkflowID, summary.WorkflowID, summary.RunID = in.ParentWorkflowID, info.WorkflowExecution.ID, info.WorkflowExecution.RunID
	summary.Operation = "document_resume"
	if err := workflow.SetQueryHandler(ctx, ContextStatusQueryName, func() (ContextProgress, error) {
		return ContextProgress{summary}, nil
	}); err != nil {
		return WorkflowResult{}, err
	}
	if reason := in.ResumeBlockReason(); reason != "" {
		// Preserve the original failed-stage reason and all partial/unknown outcomes.
		return WorkflowResult{SourceVersionRef: Ref(summary.SourceVersionRef), Status: StatusNotApplicable, Context: &summary}, nil
	}
	request := in.Request
	request.WorkflowID, request.TemporalRunID = info.WorkflowExecution.ID, info.WorkflowExecution.RunID
	return runDocumentStages(ctx, request, &summary, in.Completed, true)
}
