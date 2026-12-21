// Shared Proffer context/AI-content summary and bound contracts retained for
// WorkflowResult JSON compatibility and context_document*.go.
// Restored from pre-18f167af context_first.go and ai_content.go without dead
// AI-content or context-first Temporal workflows.
package proffer

import (
	"errors"

	"go.temporal.io/sdk/workflow"
)

const (
	ContextContractVersion        = "context-v1"
	ContextStatusQueryName        = "context_status"
	ContextWorkflowIDPrefix       = "context-source:"
	contextRegisterActivityName   = "context_register_source_activity"
	contextFirstChangeID          = "proffer-context-first-source-v1"
	aiContentChangeID             = "proffer-ai-conversation-content-v1"
	aiContentVersion              = workflow.Version(1)
	aiContentNativeSourceChangeID = "proffer-ai-native-source-only-v1"
)

// ContextSummary reports a registered context source and compact derivative references.
// Inputs: registration and bounded Activity receipts. Outputs: reference-only status.
// Effects: none; choose for context-first imports, not legacy custody results.
type ContextSummary struct {
	SourceRef                 string                       `json:"source_ref,omitempty"`
	Title                     string                       `json:"title,omitempty"`
	Attribution               string                       `json:"attribution,omitempty"`
	SourceWorkflowID          string                       `json:"source_workflow_id,omitempty"`
	PipelineRecipe            string                       `json:"pipeline_recipe,omitempty"`
	GenerationRef             string                       `json:"generation_ref,omitempty"`
	ScanTagRef                string                       `json:"scan_tag_ref,omitempty"`
	SplitRef                  string                       `json:"split_ref,omitempty"`
	RetainedRef               string                       `json:"retained_ref,omitempty"`
	BodyRef                   string                       `json:"body_ref,omitempty"`
	ChunkerID                 string                       `json:"chunker_id,omitempty"`
	SearchStatus              string                       `json:"search_status,omitempty"`
	Human                     *HumanContextSummary         `json:"human,omitempty"`
	ReviewSource              *ContextVerifiedReviewSource `json:"review_source,omitempty"`
	CandidateStage            *ContextCandidateStage       `json:"candidate_stage,omitempty"`
	Review                    *ContextReviewResult         `json:"candidate_review,omitempty"`
	Package                   *ContextPackageResult        `json:"package,omitempty"`
	ActorSubjectUID           string                       `json:"actor_subject_uid"`
	Status                    string                       `json:"status"`
	Reason                    string                       `json:"reason,omitempty"`
	SourceVersionRef          string                       `json:"source_version_ref,omitempty"`
	HistoricalSourceVersionID string                       `json:"historical_source_version_id,omitempty"`
	SourceSHA256              string                       `json:"source_sha256,omitempty"`
	ModelID                   string                       `json:"model_id,omitempty"`
	ModelCalls                int                          `json:"model_calls,omitempty"`
	EmbeddingModelID          string                       `json:"embedding_model_id,omitempty"`
	EmbeddingCalls            int                          `json:"embedding_calls,omitempty"`
	EnrichmentStatus          string                       `json:"enrichment_status,omitempty"`
	GroundedCandidates        int                          `json:"grounded_candidates,omitempty"`
	TypedCandidates           int                          `json:"typed_candidates,omitempty"`
	HeldCandidates            int                          `json:"held_candidates,omitempty"`
	RejectedCandidates        int                          `json:"rejected_candidates,omitempty"`
	ReceiptRef                string                       `json:"receipt_ref,omitempty"`
	DecodedRef                string                       `json:"decoded_ref,omitempty"`
	PreparedRef               string                       `json:"prepared_ref,omitempty"`
	WorkProductsRef           string                       `json:"work_products_ref,omitempty"`
	CandidatesRef             string                       `json:"candidates_ref,omitempty"`
	EmbeddingsRef             string                       `json:"embeddings_ref,omitempty"`
	Conversations             int                          `json:"conversations,omitempty"`
	Records                   int                          `json:"records,omitempty"`
	Chunks                    int                          `json:"chunks,omitempty"`
	WorkProducts              int                          `json:"work_products,omitempty"`
	Candidates                int                          `json:"candidates,omitempty"`
	Operation                 string                       `json:"operation,omitempty"`
	WorkflowID                string                       `json:"workflow_id,omitempty"`
	RunID                     string                       `json:"run_id,omitempty"`
	ParentWorkflowID          string                       `json:"parent_workflow_id,omitempty"`
	ExtractionWorkflowID      string                       `json:"extraction_workflow_id,omitempty"`
	ExtractionRunID           string                       `json:"extraction_run_id,omitempty"`
	StagingWorkflowID         string                       `json:"staging_workflow_id,omitempty"`
	StagingRunID              string                       `json:"staging_run_id,omitempty"`
}

// ContextProgress exposes the actor-bound source state while its Proffer run is open.
// Inputs: current context summary. Outputs: compact Temporal query value.
// Effects: none; choose for polling, not source-content retrieval.
type ContextProgress struct{ ContextSummary }

// ContextStarted identifies the existing Temporal execution for one context import.
// Inputs: a successful starter call. Outputs: actual workflow and run IDs.
// Effects: none; choose for the context HTTP start response.
type ContextStarted struct {
	WorkflowID string `json:"workflow_id"`
	RunID      string `json:"run_id"`
}

// ContextSourceRegistrationRequest identifies one source before parsing or custody work.
// Inputs: actual request and workflow IDs, source pointer, native version/package/kind, format and optional case scope.
// Outputs: a compact request for durable registration. Effects: none. Choose for context imports, not retained originals.
type ContextSourceRegistrationRequest struct {
	RequestID                 string `json:"request_id"`
	WorkflowID                string `json:"workflow_id"`
	SourceRef                 string `json:"source_ref"`
	ProviderVersionID         string `json:"provider_version_id"`
	PackageRef                string `json:"package_ref"`
	SourceKind                string `json:"source_kind"`
	DeclaredFormat            string `json:"declared_format"`
	HistoricalSourceVersionID string `json:"historical_source_version_id,omitempty"`
	SourceSHA256              string `json:"source_sha256,omitempty"`
	MatterID                  string `json:"matter_id"`
	CourtCaseID               string `json:"court_case_id"`
	// ByteLength and ETag preserve original source pins before any streaming Activity.
	// Omitted values assert no length or ETag; neither is a custody/hash admission gate.
	ByteLength int64  `json:"byte_length,omitempty"`
	ETag       string `json:"etag,omitempty"`
}

// ContextSourceRegistrationResult returns only the discoverable identity and its receipt.
// Inputs: the persisted registration. Outputs: source-version and receipt references with registration status.
// Effects: none. Choose as the Activity result; source content and native turns stay out of Temporal history.
type ContextSourceRegistrationResult struct {
	SourceVersionRef          string `json:"source_version_ref"`
	ReceiptRef                string `json:"receipt_ref"`
	Status                    string `json:"status"`
	HistoricalSourceVersionID string `json:"historical_source_version_id,omitempty"`
	SourceSHA256              string `json:"source_sha256,omitempty"`
}

// ContextResourceBounds carries the existing Python operation resource limits.
// Inputs: optional positive per-request ceilings. Outputs: unchanged JSON fields.
// Effects: none; choose for explicit small runs, never source slicing or policy admission.
type ContextResourceBounds struct {
	MaxSourceBytes int `json:"max_source_bytes,omitempty"`
	MaxRecords     int `json:"max_records,omitempty"`
	MaxTextBytes   int `json:"max_text_bytes,omitempty"`
	MaxChunks      int `json:"max_chunks,omitempty"`
	MaxModelCalls  int `json:"max_model_calls,omitempty"`
}

// Validate rejects invalid resource bounds without processing or truncating source content.
// Inputs: requested Python-compatible ceilings. Output: error or nil. Effects: none.
// Choose at HTTP and workflow boundaries before registration or provider calls.
func (b ContextResourceBounds) Validate() error {
	// There are no start ceilings (owner, 2026-10-31); only a negative bound is invalid.
	for _, value := range []int{b.MaxSourceBytes, b.MaxRecords, b.MaxTextBytes, b.MaxChunks, b.MaxModelCalls} {
		if value < 0 {
			return errors.New("context resource bound must not be negative")
		}
	}
	return nil
}

// defaults resolves omitted bounds while keeping model calls small by default.
// Inputs: validated request limits. Output: complete Python limits. Effects: none.
// Choose before scheduling; exceeding any bound is a partial result, not silent truncation.
func (b ContextResourceBounds) defaults() ContextResourceBounds {
	if b.MaxSourceBytes == 0 {
		b.MaxSourceBytes = 32 << 20
	}
	if b.MaxRecords == 0 {
		b.MaxRecords = 1024
	}
	if b.MaxTextBytes == 0 {
		b.MaxTextBytes = 2 << 20
	}
	if b.MaxChunks == 0 {
		b.MaxChunks = 256
	}
	if b.MaxModelCalls == 0 {
		b.MaxModelCalls = 8
	}
	return b
}

// AIContentSummary exposes retained output references for the workflow's completed AI path.
// Inputs: independently settled content results. Outputs: references and aggregate counts.
// Effects: retained in the workflow result. Choose to locate content without embedding payloads.
type AIContentSummary struct {
	PreparedRef         Ref     `json:"prepared_ref"`
	WorkProductsRef     Ref     `json:"work_products_ref"`
	CandidatesRef       Ref     `json:"candidates_ref"`
	EmbeddingsRef       Ref     `json:"embeddings_ref"`
	PreparedSHA256      string  `json:"prepared_sha256,omitempty"`
	WorkProductsSHA256  string  `json:"work_products_sha256,omitempty"`
	CandidatesSHA256    string  `json:"candidates_sha256,omitempty"`
	EmbeddingsSHA256    string  `json:"embeddings_sha256,omitempty"`
	SourceObjectID      string  `json:"source_object_id,omitempty"`
	SourceSHA256        string  `json:"source_sha256,omitempty"`
	VersionID           *string `json:"version_id,omitempty"`
	CandidateStageRunID string  `json:"candidate_stage_run_id,omitempty"`
	StagedOccurrences   int     `json:"staged_occurrences,omitempty"`
	HeldUnclassified    int     `json:"held_unclassified,omitempty"`
	HeldManifest        int     `json:"held_manifest,omitempty"`
	HeldDuplicate       int     `json:"held_duplicate,omitempty"`
	Conversations       int     `json:"conversations"`
	Chunks              int     `json:"chunks"`
	Candidates          int     `json:"candidates"`
	WorkProducts        int     `json:"work_products"`
}
