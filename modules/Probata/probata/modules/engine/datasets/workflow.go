// Package datasets durably sequences native dataset document processing by reference.
package datasets

import (
	"errors"
	"fmt"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	ContractVersion  = "datasets-v1"
	WorkflowName     = "DatasetDocumentWorkflow"
	WorkflowIDPrefix = "dataset-document:"
	StatusQueryName  = "dataset_status"
	ParseActivity    = "dataset_parse_activity"
	ScanTagActivity  = "dataset_scan_tag_activity"
	SplitActivity    = "dataset_split_activity"
	ChunkActivity    = "dataset_chunk_activity"
	EmbedActivity    = "dataset_embed_activity"
	EnrichActivity   = "dataset_enrich_activity"
	PublishActivity  = "dataset_publish_activity"
	VerifyActivity   = "dataset_verify_activity"
	CancelActivity   = "dataset_cancel_activity"
	FailActivity     = "dataset_fail_activity"
	CompileActivity  = "dataset_compile_activity"
)

// Input identifies one actor-owned versioned document and bounded processing limits.
// Inputs: native source coordinates and operation identity. Outputs: Activity request fields.
// Effects: none; choose for native dataset processing without source bytes in history.
type Input struct {
	ContractVersion   string `json:"contract_version"`
	Operation         string `json:"operation,omitempty"`
	DatasetID         string `json:"dataset_id"`
	DocumentID        string `json:"document_id"`
	SourceRef         string `json:"source_ref"`
	ProviderVersionID string `json:"provider_version_id"`
	MatterID          string `json:"matter_id"`
	ActorSubjectUID   string `json:"actor_subject_uid"`
	RequestID         string `json:"request_id"`
	ExpectedRevision  *int64 `json:"expected_revision,omitempty"`
	MaxSourceBytes    int    `json:"max_source_bytes,omitempty"`
	MaxTextBytes      int    `json:"max_text_bytes,omitempty"`
	MaxChunks         int    `json:"max_chunks,omitempty"`
	ActivityTaskQueue string `json:"activity_task_queue"`
}

// Validate checks bounded reference coordinates before any Activity is scheduled.
// Inputs: complete workflow input. Outputs: validation error or nil. Effects: none.
// Choose at HTTP and workflow boundaries; it introduces no evidence or custody gate.
func (in Input) Validate() error {
	if in.ContractVersion != ContractVersion {
		return errors.New("dataset contract_version must be datasets-v1")
	}
	if in.Operation != "" && in.Operation != "process" && in.Operation != "compile" {
		return errors.New("dataset operation must be process or compile")
	}
	for _, f := range []struct {
		name, value string
		limit       int
	}{
		{"dataset_id", in.DatasetID, 256},
		{"matter_id", in.MatterID, 512}, {"actor_subject_uid", in.ActorSubjectUID, 512},
		{"request_id", in.RequestID, 160}, {"activity_task_queue", in.ActivityTaskQueue, 256},
	} {
		if strings.TrimSpace(f.value) == "" || len(f.value) > f.limit || strings.ContainsAny(f.value, "\x00\r\n") {
			return fmt.Errorf("dataset %s requires a bounded nonempty reference", f.name)
		}
	}
	for _, f := range []struct {
		name, value string
		limit       int
	}{{"document_id", in.DocumentID, 256}, {"source_ref", in.SourceRef, 2048}, {"provider_version_id", in.ProviderVersionID, 512}} {
		if (in.Operation != "compile" && strings.TrimSpace(f.value) == "") || len(f.value) > f.limit || strings.ContainsAny(f.value, "\x00\r\n") {
			return fmt.Errorf("dataset %s requires a bounded source reference for processing", f.name)
		}
	}
	if in.ExpectedRevision != nil && *in.ExpectedRevision < 1 {
		return errors.New("expected_revision must identify an existing positive dataset revision")
	}
	if in.MaxSourceBytes < 0 || in.MaxSourceBytes > 32<<20 || in.MaxTextBytes < 0 || in.MaxTextBytes > 4<<20 || in.MaxChunks < 0 || in.MaxChunks > 4096 {
		return errors.New("dataset processing limits exceed supported ceilings")
	}
	return nil
}

// defaults fills omitted resource limits while retaining complete-source failure semantics.
// Inputs: validated limits. Outputs: resolved input. Effects: none.
// Choose before scheduling; Activities must fail explicitly rather than truncate a source.
func (in Input) defaults() Input {
	if in.Operation == "" {
		in.Operation = "process"
	}
	if in.MaxSourceBytes == 0 {
		in.MaxSourceBytes = 32 << 20
	}
	if in.MaxTextBytes == 0 {
		in.MaxTextBytes = 4 << 20
	}
	if in.MaxChunks == 0 {
		in.MaxChunks = 4096
	}
	return in
}

// ActivityRequest carries only immutable input coordinates and prior stage artifact references.
// Inputs: workflow input and actual Temporal IDs. Outputs: Python-compatible JSON.
// Effects: none; choose instead of passing parsed text, chunks or source bytes through history.
type ActivityRequest struct {
	Input
	WorkflowID         string `json:"workflow_id"`
	TemporalRunID      string `json:"temporal_run_id"`
	TemporalActivityID string `json:"temporal_activity_id"`
	ParsedRef          string `json:"parsed_ref,omitempty"`
	TaggedRef          string `json:"tagged_ref,omitempty"`
	SplitRef           string `json:"split_ref,omitempty"`
	ChunkedRef         string `json:"chunked_ref,omitempty"`
	EmbeddedRef        string `json:"embedded_ref,omitempty"`
	EnrichedRef        string `json:"enriched_ref,omitempty"`
	PublicationRef     string `json:"publication_ref,omitempty"`
	CompiledRef        string `json:"compiled_ref,omitempty"`
	Reason             string `json:"reason,omitempty"`
}

// Receipt records compact, versioned stage readback without storing content in Temporal.
// Inputs: Python Activity result. Outputs: checked artifact coordinates and counts.
// Effects: none; choose for progress, retries and final publication reconciliation.
type Receipt struct {
	ContractVersion string `json:"contract_version"`
	Stage           string `json:"stage"`
	Status          string `json:"status"`
	BundleRef       string `json:"bundle_ref"`
	DatasetID       string `json:"dataset_id"`
	DocumentID      string `json:"document_id"`
	RequestID       string `json:"request_id"`
	GenerationID    string `json:"generation_id,omitempty"`
	Documents       int    `json:"documents"`
	Chunks          int    `json:"chunks"`
	ObjectsWritten  int    `json:"objects_written"`
	ObjectsVerified int    `json:"objects_verified"`
}

// validate binds an Activity result to its exact operation and supported count ceilings.
// Inputs: expected stage and input scope. Outputs: error or nil. Effects: none.
// Choose after every Activity; a count or a reachable artifact alone is insufficient.
func (r Receipt) validate(stage string, in Input) error {
	maxDocuments, maxObjects := 1, in.MaxChunks
	if in.Operation == "compile" {
		maxDocuments = 1024
		maxObjects = 16
	}
	if r.ContractVersion != ContractVersion || r.Stage != stage || r.DatasetID != in.DatasetID || r.DocumentID != in.DocumentID || r.RequestID != in.RequestID || r.BundleRef == "" || len(r.BundleRef) > 4096 || strings.ContainsAny(r.BundleRef, "\x00\r\n") || len(r.GenerationID) > 512 || r.Documents < 0 || r.Documents > maxDocuments || r.Chunks < 0 || r.Chunks > in.MaxChunks || r.ObjectsWritten < 0 || r.ObjectsWritten > maxObjects || r.ObjectsVerified < 0 || r.ObjectsVerified > maxObjects {
		return fmt.Errorf("dataset %s returned an invalid scoped receipt", stage)
	}
	if r.Status != "complete" && !(stage == "enriched" && r.Status == "not_run") && !((stage == "tagged" || stage == "split") && r.Status == "skipped") {
		return fmt.Errorf("dataset %s did not complete: %s", stage, r.Status)
	}
	return nil
}

// Progress exposes owner scope and bounded artifact references for a single durable run.
// Inputs: workflow stage outcomes. Outputs: query and terminal result. Effects: none.
// Choose for polling and cancellation authorization, not document-content retrieval.
type Progress struct {
	ActorSubjectUID   string `json:"actor_subject_uid"`
	MatterID          string `json:"matter_id"`
	DatasetID         string `json:"dataset_id"`
	DocumentID        string `json:"document_id"`
	Operation         string `json:"operation"`
	Status            string `json:"status"`
	Stage             string `json:"stage,omitempty"`
	Reason            string `json:"reason,omitempty"`
	EnrichmentStatus  string `json:"enrichment_status,omitempty"`
	ParsedRef         string `json:"parsed_ref,omitempty"`
	TaggedRef         string `json:"tagged_ref,omitempty"`
	SplitRef          string `json:"split_ref,omitempty"`
	ChunkedRef        string `json:"chunked_ref,omitempty"`
	EmbeddedRef       string `json:"embedded_ref,omitempty"`
	EnrichedRef       string `json:"enriched_ref,omitempty"`
	PublicationRef    string `json:"publication_ref,omitempty"`
	CompiledRef       string `json:"compiled_ref,omitempty"`
	VerificationRef   string `json:"verification_ref,omitempty"`
	Chunks            int    `json:"chunks"`
	ObjectsWritten    int    `json:"objects_written"`
	ObjectsVerified   int    `json:"objects_verified"`
	StateUpdateStatus string `json:"state_update_status,omitempty"`
}

// Workflow processes one versioned document or compiles already published dataset chunks.
// Inputs: pinned source references, actor/matter scope and bounded limits. Outputs: compact readback.
// Effects: separate retryable Python Activities on the existing workspace worker; no paid model calls.
// Choose for dataset document processing on the existing Go worker rather than in-process API tasks.
func Workflow(ctx workflow.Context, in Input) (out Progress, err error) {
	out = Progress{ActorSubjectUID: in.ActorSubjectUID, MatterID: in.MatterID, DatasetID: in.DatasetID, DocumentID: in.DocumentID, Status: "pending"}
	if e := in.Validate(); e != nil {
		out.Status = "failed"
		out.Reason = "invalid_input"
		return out, temporal.NewNonRetryableApplicationError(e.Error(), "InvalidDatasetInput", e)
	}
	in = in.defaults()
	out.Operation = in.Operation
	if e := workflow.SetQueryHandler(ctx, StatusQueryName, func() (Progress, error) { return out, nil }); e != nil {
		return out, e
	}
	info := workflow.GetInfo(ctx)
	req := ActivityRequest{Input: in, WorkflowID: info.WorkflowExecution.ID, TemporalRunID: info.WorkflowExecution.RunID}
	defer func() {
		if err != nil {
			cleanup := FailActivity
			if temporal.IsCanceledError(err) || ctx.Err() != nil {
				out.Status = "cancelled"
				out.Reason = "cancelled"
				cleanup = CancelActivity
			} else {
				out.Status = "failed"
				if out.Reason == "" {
					out.Reason = out.Stage + "_failed"
				}
			}
			// The disconnected cleanup cannot be cancelled with the processing Activity.
			// Python updates canonical state only if this request still owns the active generation.
			cleanupCtx, _ := workflow.NewDisconnectedContext(ctx)
			req.ExpectedRevision = nil
			req.Reason = out.Reason
			req.TemporalActivityID = cleanup
			cleanupCtx = workflow.WithActivityOptions(cleanupCtx, workflow.ActivityOptions{TaskQueue: in.ActivityTaskQueue, ActivityID: cleanup, StartToCloseTimeout: 30 * time.Second, ScheduleToCloseTimeout: 2 * time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumAttempts: 3}})
			if cleanupErr := workflow.ExecuteActivity(cleanupCtx, cleanup, req).Get(cleanupCtx, nil); cleanupErr != nil {
				out.StateUpdateStatus = "failed"
			} else {
				out.StateUpdateStatus = "complete"
			}
		}
	}()
	step := func(name, stage string) (Receipt, error) {
		out.Status = "running"
		out.Stage = stage
		req.TemporalActivityID = name
		opts := workflow.ActivityOptions{TaskQueue: in.ActivityTaskQueue, ActivityID: name, ScheduleToStartTimeout: 30 * time.Minute, StartToCloseTimeout: 30 * time.Minute, ScheduleToCloseTimeout: 2 * time.Hour, HeartbeatTimeout: 5 * time.Minute, WaitForCancellation: true, RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, BackoffCoefficient: 2, MaximumInterval: time.Minute, MaximumAttempts: 3}}
		var r Receipt
		if e := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, opts), name, req).Get(ctx, &r); e != nil {
			return r, e
		}
		return r, r.validate(stage, in)
	}
	if in.Operation == "compile" {
		compiled, e := step(CompileActivity, "compiled")
		if e != nil {
			return out, e
		}
		req.CompiledRef = compiled.BundleRef
		out.CompiledRef = compiled.BundleRef
		out.Chunks = compiled.Chunks
		out.ObjectsWritten = compiled.ObjectsWritten
		verified, e := step(VerifyActivity, "verified")
		if e != nil {
			return out, e
		}
		out.VerificationRef = verified.BundleRef
		out.ObjectsVerified = verified.ObjectsVerified
		if compiled.ObjectsWritten < 1 || verified.ObjectsVerified != compiled.ObjectsWritten {
			out.Reason = "compilation_readback_count_mismatch"
			return out, temporal.NewNonRetryableApplicationError("dataset compilation artifact readback did not reconcile", "DatasetReadbackMismatch", nil)
		}
		out.Status = "complete"
		return out, nil
	}
	parsed, e := step(ParseActivity, "parsed")
	if e != nil {
		return out, e
	}
	req.ParsedRef = parsed.BundleRef
	out.ParsedRef = parsed.BundleRef
	// Only parsing compares the caller's initial dataset revision; later stages use the stored generation.
	req.ExpectedRevision = nil
	tagged, e := step(ScanTagActivity, "tagged")
	if e != nil {
		return out, e
	}
	req.TaggedRef = tagged.BundleRef
	out.TaggedRef = tagged.BundleRef
	split, e := step(SplitActivity, "split")
	if e != nil {
		return out, e
	}
	req.SplitRef = split.BundleRef
	out.SplitRef = split.BundleRef
	chunked, e := step(ChunkActivity, "chunked")
	if e != nil {
		return out, e
	}
	req.ChunkedRef = chunked.BundleRef
	out.ChunkedRef = chunked.BundleRef
	out.Chunks = chunked.Chunks
	embedded, e := step(EmbedActivity, "embedded")
	if e != nil {
		return out, e
	}
	req.EmbeddedRef = embedded.BundleRef
	out.EmbeddedRef = embedded.BundleRef
	enriched, e := step(EnrichActivity, "enriched")
	if e != nil {
		return out, e
	}
	req.EnrichedRef = enriched.BundleRef
	out.EnrichedRef = enriched.BundleRef
	out.EnrichmentStatus = enriched.Status
	published, e := step(PublishActivity, "published")
	if e != nil {
		return out, e
	}
	req.PublicationRef = published.BundleRef
	out.PublicationRef = published.BundleRef
	out.ObjectsWritten = published.ObjectsWritten
	verified, e := step(VerifyActivity, "verified")
	if e != nil {
		return out, e
	}
	out.VerificationRef = verified.BundleRef
	out.ObjectsVerified = verified.ObjectsVerified
	if published.ObjectsWritten != out.Chunks || verified.ObjectsVerified != out.Chunks {
		out.Reason = "publication_readback_count_mismatch"
		return out, temporal.NewNonRetryableApplicationError("dataset publication counts do not match chunk artifact", "DatasetReadbackMismatch", nil)
	}
	out.Status = "complete"
	out.Stage = "verified"
	return out, nil
}
