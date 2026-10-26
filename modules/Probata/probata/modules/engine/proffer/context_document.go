package proffer

import (
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/stagegraph"
	"go.temporal.io/sdk/workflow"
)

const contextDocumentChangeID = "proffer-context-document-v1"
const DocumentContextContract = "document-context-v1"
const DocumentContextV2Recipe = "document-scan-split-chonkie/v2"
const contextDocumentV2ChangeID = "proffer-document-scan-split-chonkie-v2"

// isDocumentContextFormat selects explicit prose formats, never provider detection by file suffix.
// Inputs: declared format. Outputs: selection flag. Effects: none.
func isDocumentContextFormat(format string) bool {
	return format == "plain_text" || format == "markdown"
}

// ValidateDocumentMetadata validates context attribution without requiring an original or verified facts.
// Inputs: kind, optional title and attribution. Outputs: error or nil. Effects: none; use before registration.
func ValidateDocumentMetadata(kind, title, attribution string) error {
	return validateDocumentMetadata(kind, title, attribution)
}

func validateDocumentMetadata(kind, title, attribution string) error {
	if kind != "narrative" && kind != "document" && kind != "ai_derived_document" {
		return errors.New("document context requires narrative, document or ai_derived_document source_kind")
	}
	if len(title) > 512 || strings.ContainsAny(title, "\x00\r\n") {
		return errors.New("document title exceeds bounds")
	}
	switch attribution {
	case "", "unspecified", "owner_account", "ai_derived", "mixed":
	default:
		return errors.New("unsupported document attribution")
	}
	return nil
}

// DocumentContextRequest carries references to independently retryable document Activities.
// Inputs: registered source, operational limits and prior stage references. Outputs: bounded JSON.
// Effects: none; narrative bodies and vectors never enter workflow history.
type DocumentContextRequest struct {
	PipelineRecipe     string `json:"pipeline_recipe,omitempty"`
	GenerationRef      string `json:"generation_ref,omitempty"`
	ChunkerID          string `json:"chunker_id,omitempty"`
	SourceWorkflowID   string `json:"source_workflow_id,omitempty"`
	ScanTagRef         string `json:"scan_tag_ref,omitempty"`
	SplitRef           string `json:"split_ref,omitempty"`
	ContractVersion    string `json:"contract_version"`
	SourceRef          string `json:"source_ref"`
	SourceSHA256       string `json:"source_sha256,omitempty"`
	ProviderVersionID  string `json:"provider_version_id,omitempty"`
	SourceKind         string `json:"source_kind"`
	SourceFormat       string `json:"source_format"`
	SourceVersionID    string `json:"source_version_id"`
	RequestID          string `json:"request_id"`
	WorkflowID         string `json:"workflow_id"`
	TemporalRunID      string `json:"temporal_run_id"`
	TemporalActivityID string `json:"temporal_activity_id"`
	Title              string `json:"title,omitempty"`
	Attribution        string `json:"attribution"`
	RetainedRef        string `json:"retained_ref,omitempty"`
	DecodedRef         string `json:"decoded_ref,omitempty"`
	PreparedRef        string `json:"prepared_ref,omitempty"`
	EmbeddingsRef      string `json:"embeddings_ref,omitempty"`
	PublicationRef     string `json:"publication_ref,omitempty"`
	ContextResourceBounds
}

// DocumentContextReceipt describes one completed atomic stage, not an assumed downstream success.
// Inputs: Activity result. Outputs: safe counters/references. Effects: none; validate before continuing.
type DocumentContextReceipt struct {
	PipelineRecipe   string `json:"pipeline_recipe,omitempty"`
	GenerationRef    string `json:"generation_ref,omitempty"`
	SourceWorkflowID string `json:"source_workflow_id,omitempty"`
	ContractVersion  string `json:"contract_version"`
	Stage            string `json:"stage"`
	Status           string `json:"status"`
	BundleRef        string `json:"bundle_ref"`
	BodyRef          string `json:"body_ref,omitempty"`
	ChunkerID        string `json:"chunker_id,omitempty"`
	Records          int    `json:"records"`
	Chunks           int    `json:"chunks"`
	Vectors          int    `json:"vectors,omitempty"`
	Dimensions       int    `json:"dimensions,omitempty"`
	ModelID          string `json:"model_id,omitempty"`
	ModelCalls       int    `json:"model_calls,omitempty"`
	ObjectsWritten   int    `json:"objects_written,omitempty"`
	ObjectsVerified  int    `json:"objects_verified,omitempty"`
}

// validate rejects incomplete chunks, placeholder vectors and count-only publication claims.
// Inputs: expected stage and limits. Outputs: error or nil. Effects: none.
func (r DocumentContextReceipt) validate(stage string, limits ContextResourceBounds, chunks int) error {
	if r.ContractVersion != DocumentContextContract || r.Stage != stage || r.Status != "complete" ||
		r.BundleRef == "" || len(r.BundleRef) > 4096 || len(r.BodyRef) > 4096 ||
		r.Records < 0 || r.Records > 1 || r.Chunks < 0 || r.Chunks > limits.MaxChunks ||
		r.ModelCalls < 0 || len(r.ModelID) > 512 || len(r.ChunkerID) > 2048 {
		return fmt.Errorf("document %s returned an incomplete or invalid receipt", stage)
	}
	if stage == "retained" && r.BodyRef == "" {
		return errors.New("retention omitted durable body reference")
	}
	if stage != "retained" && r.Records != 1 {
		return errors.New("document stage lost complete record")
	}
	if stage == "prepared" && (r.Chunks < 1 || r.ChunkerID == "") {
		return errors.New("document chunker omitted chunks or identity")
	}
	if stage == "embedded" && (r.Chunks != chunks || r.Vectors != chunks || r.Dimensions != 2048 || r.ModelID == "") {
		return errors.New("document embedding coverage or model differs")
	}
	if stage == "published" && (r.Chunks != chunks || r.ObjectsWritten != chunks) {
		return errors.New("document publication coverage differs")
	}
	if stage == "verified" && (r.Chunks != chunks || r.ObjectsVerified != chunks) {
		return errors.New("document publication readback differs")
	}
	return nil
}

// contextDocumentWorkflow owns every narrative processing transition through Temporal Activities.
// Inputs: registered source and bounds. Outputs: stage references, truthful search state and receipt counts.
// Effects: durable retention, Chonkie, provider embedding and existing document publication via Activities only.
// Optional model enrichment cannot become a prerequisite for retained/searchable narrative context.
func contextDocumentWorkflow(ctx workflow.Context, in WorkflowInput, registered ContextSourceRegistrationResult, summary *ContextSummary, limits ContextResourceBounds) (WorkflowResult, error) {
	info := workflow.GetInfo(ctx)
	attribution := in.DocumentAttribution
	if attribution == "" {
		attribution = "unspecified"
	}
	request := DocumentContextRequest{ContractVersion: DocumentContextContract, SourceRef: string(in.SourceRef), ProviderVersionID: in.ProviderVersionID, SourceKind: in.SourceKind, SourceFormat: in.DeclaredFormat, SourceVersionID: registered.SourceVersionRef, RequestID: in.RequestID, WorkflowID: info.WorkflowExecution.ID, TemporalRunID: info.WorkflowExecution.RunID, Title: in.DocumentTitle, Attribution: attribution, ContextResourceBounds: limits}
	request.SourceSHA256 = in.SourceSHA256
	summary.SourceRef, summary.Title, summary.Attribution, summary.SourceWorkflowID = request.SourceRef, request.Title, request.Attribution, request.WorkflowID
	if workflow.GetVersion(ctx, contextDocumentV2ChangeID, workflow.DefaultVersion, 1) != workflow.DefaultVersion {
		request.PipelineRecipe, request.SourceWorkflowID = DocumentContextV2Recipe, request.WorkflowID
		summary.PipelineRecipe = request.PipelineRecipe
	}
	return runDocumentStages(ctx, request, summary, nil, false)
}

// runDocumentStages executes the missing suffix of the immutable document receipt graph.
// Inputs: original request, summary and validated completed prefix. Outputs: truthful terminal state.
// Effects: one bounded Activity per missing stage; resume attempts never automatically repeat provider calls.
func runDocumentStages(ctx workflow.Context, request DocumentContextRequest, summary *ContextSummary, completed []DocumentContextReceipt, resume bool) (WorkflowResult, error) {
	limits := request.ContextResourceBounds
	summary.EnrichmentStatus, summary.SearchStatus = "not_run", "pending"
	summary.Reason = ""
	stages, descriptors, err := DocumentContextPipeline(request.PipelineRecipe)
	if err != nil {
		return WorkflowResult{}, err
	}
	for index, descriptor := range descriptors {
		stage := stages[index]
		summary.Status = stage + "_pending"
		request.TemporalActivityID = string(descriptor.ID)
		options := chunkActivityOptions(30 * time.Minute)
		options.ActivityID = request.TemporalActivityID
		options.ScheduleToCloseTimeout = 3 * time.Hour
		var receipt DocumentContextReceipt
		var err error
		if index < len(completed) {
			receipt = completed[index]
		} else {
			if resume || request.PipelineRecipe == DocumentContextV2Recipe {
				options.RetryPolicy.MaximumAttempts = 1
			}
			err = workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), request.TemporalActivityID, request).Get(ctx, &receipt)
		}
		if err == nil {
			err = receipt.validate(stage, limits, summary.Chunks)
		}
		if err == nil {
			err = validateDocumentRecipeReceipt(request, receipt)
		}
		if err != nil {
			summary.Status, summary.Reason = "partial", "document_"+stage+"_failed"
			summary.SearchStatus = "not_searchable"
			if stage == "published" {
				summary.SearchStatus = "publication_partial_or_unknown"
			}
			if summary.PublicationRef != "" {
				summary.SearchStatus = "verification_pending"
			}
			return WorkflowResult{SourceVersionRef: Ref(summary.SourceVersionRef), Status: StatusNotApplicable, Context: summary}, nil
		}
		switch stage {
		case "retained":
			request.RetainedRef, summary.RetainedRef, summary.BodyRef = receipt.BundleRef, receipt.BundleRef, receipt.BodyRef
			if request.PipelineRecipe == DocumentContextV2Recipe {
				request.GenerationRef, request.ChunkerID = receipt.GenerationRef, receipt.ChunkerID
				summary.GenerationRef, summary.ChunkerID = receipt.GenerationRef, receipt.ChunkerID
			}
		case "decoded":
			request.DecodedRef, summary.DecodedRef, summary.Records = receipt.BundleRef, receipt.BundleRef, receipt.Records
		case "prepared":
			request.PreparedRef, summary.PreparedRef, summary.Chunks, summary.ChunkerID = receipt.BundleRef, receipt.BundleRef, receipt.Chunks, receipt.ChunkerID
		case "embedded":
			request.EmbeddingsRef, summary.EmbeddingsRef, summary.EmbeddingModelID, summary.EmbeddingCalls = receipt.BundleRef, receipt.BundleRef, receipt.ModelID, receipt.ModelCalls
		case "published":
			request.PublicationRef, summary.PublicationRef, summary.ObjectsWritten = receipt.BundleRef, receipt.BundleRef, receipt.ObjectsWritten
		case "verified":
			summary.VerificationRef, summary.ObjectsVerified = receipt.BundleRef, receipt.ObjectsVerified
		case "scan_tag":
			request.ScanTagRef, summary.ScanTagRef = receipt.BundleRef, receipt.BundleRef
		case "split":
			request.SplitRef, summary.SplitRef = receipt.BundleRef, receipt.BundleRef
		}
	}
	summary.Status, summary.SearchStatus = "complete", "verified"
	return WorkflowResult{SourceVersionRef: Ref(summary.SourceVersionRef), Status: StatusSuccess, Context: summary}, nil
}

// DocumentContextPipeline selects the exact receipt graph recorded by a document request.
// Inputs: explicit recipe, or empty for legacy histories. Outputs: ordered stage names and descriptors.
// Effects: none; unknown recipes fail instead of inheriting the newest parser configuration.
func DocumentContextPipeline(recipe string) ([]string, []stagegraph.Descriptor, error) {
	switch recipe {
	case "":
		return documentStages, stagegraph.DocumentContextStages, nil
	case DocumentContextV2Recipe:
		return []string{"retained", "decoded", "scan_tag", "split", "prepared", "embedded", "published", "verified"}, stagegraph.DocumentContextV2Stages, nil
	default:
		return nil, nil, errors.New("unsupported document pipeline recipe")
	}
}

// validateDocumentRecipeReceipt prevents stage output from changing the retained generation or recipe.
// Inputs: exact Activity request and returned receipt. Outputs: error or nil. Effects: none.
// Choose before forwarding any v2 receipt to another tool; legacy receipts keep their original contract.
func validateDocumentRecipeReceipt(request DocumentContextRequest, receipt DocumentContextReceipt) error {
	if request.PipelineRecipe == "" {
		return nil
	}
	if request.PipelineRecipe != DocumentContextV2Recipe || receipt.PipelineRecipe != request.PipelineRecipe ||
		receipt.GenerationRef == "" || len(receipt.GenerationRef) > 4096 || receipt.ChunkerID == "" || len(receipt.ChunkerID) > 2048 ||
		request.SourceWorkflowID == "" || len(request.SourceWorkflowID) > 160 || receipt.SourceWorkflowID != request.SourceWorkflowID ||
		(request.GenerationRef != "" && receipt.GenerationRef != request.GenerationRef) ||
		(request.ChunkerID != "" && receipt.ChunkerID != request.ChunkerID) {
		return errors.New("document receipt changed generation, recipe, chunker or original workflow")
	}
	return nil
}
