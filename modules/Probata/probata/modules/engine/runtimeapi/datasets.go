// STUB: uncommitted dataset-processing work recovered 2026-11-04; does not compile against main
// (loadServiceToken missing, profferServiceAuth signature changed). Excluded from builds until
// finished; tracked in modules/Consignatio/docs/URGENT-TODO.md.
//go:build propria_wip_datasets

package runtimeapi

import (
	"context"
	"errors"
	"net/http"
	"strings"

	"github.com/Cursedpotential/probata/engine/datasets"
	"github.com/Cursedpotential/probata/engine/extraction/flow"
)

// DatasetWorkflows is the shared Temporal start, status and cancellation seam.
// Inputs: actor-owned input or workflow ID. Outputs: actual run IDs and scoped progress.
// Effects: delegated Temporal RPCs; choose for native dataset processing on the existing starter.
type DatasetWorkflows interface {
	Start(context.Context, datasets.Input) (datasets.Started, error)
	Status(context.Context, string) (datasets.Progress, error)
	Cancel(context.Context, string) error
}

// DatasetsHTTPHandler protects native dataset workflow operations with existing service authentication.
// Inputs: shared workflow client and mounted token. Outputs: guarded reference-only routes.
// Effects: none at construction; actor and matter checks protect status and cancellation.
type DatasetsHTTPHandler struct {
	workflows DatasetWorkflows
	token     string
}

// NewDatasetsHTTPHandler validates the existing workflow and service-token dependencies.
// Inputs: shared runtime seam and mounted token path. Outputs: handler or error.
// Effects: validates token file; choose in existing starter composition without another service.
func NewDatasetsHTTPHandler(workflows DatasetWorkflows, token string) (*DatasetsHTTPHandler, error) {
	if workflows == nil {
		return nil, errors.New("dataset handler requires an existing workflow client")
	}
	if _, e := loadServiceToken(token); e != nil {
		return nil, e
	}
	return &DatasetsHTTPHandler{workflows, token}, nil
}

// Routes mounts service-authenticated native dataset processing endpoints.
// Inputs: existing proxy requests with Authentik actor headers. Outputs: processing references/status.
// Effects: starts or cancels workflows; choose beside existing context-source routes.
func (h *DatasetsHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /reference-import/datasets/workflows", profferServiceAuth(h.token, "dataset service authorization required", h.startDataset))
	mux.HandleFunc("GET /reference-import/datasets/workflows/{workflow_id}", profferServiceAuth(h.token, "dataset service authorization required", h.datasetStatus))
	mux.HandleFunc("POST /reference-import/datasets/workflows/{workflow_id}/cancel", profferServiceAuth(h.token, "dataset service authorization required", h.cancelDataset))
	return mux
}

type datasetStartBody struct {
	ContractVersion   string `json:"contract_version"`
	Operation         string `json:"operation,omitempty"`
	DatasetID         string `json:"dataset_id"`
	DocumentID        string `json:"document_id"`
	SourceRef         string `json:"source_ref"`
	ProviderVersionID string `json:"provider_version_id"`
	MatterID          string `json:"matter_id"`
	ExpectedRevision  *int64 `json:"expected_revision,omitempty"`
	MaxSourceBytes    int    `json:"max_source_bytes,omitempty"`
	MaxTextBytes      int    `json:"max_text_bytes,omitempty"`
	MaxChunks         int    `json:"max_chunks,omitempty"`
}

// startDataset binds idempotency to exact document/source/version, actor and matter coordinates.
// Inputs: bounded datasets-v1 JSON, Authentik headers and Idempotency-Key. Outputs: 202 actual run IDs.
// Effects: schedules Go Workflow only; Python independently verifies stored document source pins.
func (h *DatasetsHTTPHandler) startDataset(w http.ResponseWriter, r *http.Request) {
	actor, key, e := actorAndKey(r)
	if e != nil {
		previewError(w, http.StatusUnauthorized, e)
		return
	}
	var b datasetStartBody
	if e = decodePreviewJSON(w, r, &b); e != nil {
		previewError(w, http.StatusBadRequest, e)
		return
	}
	if b.Operation == "" {
		b.Operation = "process"
	}
	in := datasets.Input{ContractVersion: b.ContractVersion, Operation: b.Operation, DatasetID: b.DatasetID, DocumentID: b.DocumentID, SourceRef: b.SourceRef, ProviderVersionID: b.ProviderVersionID, MatterID: b.MatterID, ActorSubjectUID: actor.SubjectUID, ExpectedRevision: b.ExpectedRevision, MaxSourceBytes: b.MaxSourceBytes, MaxTextBytes: b.MaxTextBytes, MaxChunks: b.MaxChunks}
	// Canonical JSON includes optional revision and limits, preventing key reuse across different requests.
	in.RequestID = datasets.WorkflowIDPrefix + flow.DeterministicID("dataset_document", requestDigest(key, actor, b))
	// The runtime client overwrites this marker with its explicitly configured existing Python queue.
	in.ActivityTaskQueue = "superindex"
	if e = in.Validate(); e != nil {
		previewError(w, http.StatusUnprocessableEntity, e)
		return
	}
	started, e := h.workflows.Start(r.Context(), in)
	if e != nil {
		previewError(w, http.StatusServiceUnavailable, e)
		return
	}
	previewJSON(w, http.StatusAccepted, started)
}

// ownedDatasetProgress checks actor and matter before exposing references or requesting cancellation.
// Inputs: authenticated request, explicit matter and workflow ID. Outputs: progress or HTTP error.
// Effects: one scoped Temporal read; choose for both status and cancel to prevent cross-owner disclosure.
func (h *DatasetsHTTPHandler) ownedDatasetProgress(w http.ResponseWriter, r *http.Request, matter string) (datasets.Progress, bool) {
	id := r.PathValue("workflow_id")
	if !strings.HasPrefix(id, datasets.WorkflowIDPrefix) || len(id) > 160 {
		previewError(w, http.StatusNotFound, errors.New("unknown dataset workflow"))
		return datasets.Progress{}, false
	}
	actor, _, e := authenticatedActor(r)
	if e != nil {
		previewError(w, http.StatusUnauthorized, e)
		return datasets.Progress{}, false
	}
	if strings.TrimSpace(matter) == "" || len(matter) > 512 || strings.ContainsAny(matter, "\x00\r\n") {
		previewError(w, http.StatusUnprocessableEntity, errors.New("a bounded matter_id is required"))
		return datasets.Progress{}, false
	}
	progress, e := h.workflows.Status(r.Context(), id)
	if e != nil {
		previewError(w, http.StatusServiceUnavailable, e)
		return datasets.Progress{}, false
	}
	if progress.ActorSubjectUID == "" || progress.ActorSubjectUID != actor || progress.MatterID != matter {
		previewError(w, http.StatusNotFound, errors.New("unknown dataset workflow"))
		return datasets.Progress{}, false
	}
	return progress, true
}

// datasetStatus returns reference-only progress after matching the workflow actor and matter.
// Inputs: workflow ID, matter_id query and actor headers. Outputs: status plus actual artifact references.
// Effects: Temporal read; choose for backend polling instead of a local background-task registry.
func (h *DatasetsHTTPHandler) datasetStatus(w http.ResponseWriter, r *http.Request) {
	progress, ok := h.ownedDatasetProgress(w, r, r.URL.Query().Get("matter_id"))
	if !ok {
		return
	}
	previewJSON(w, http.StatusOK, struct {
		WorkflowID string `json:"workflow_id"`
		datasets.Progress
	}{r.PathValue("workflow_id"), progress})
}

// cancelDataset requests cancellation only after checking the existing run's actor and matter.
// Inputs: workflow ID, JSON matter_id and actor headers. Outputs: accepted cancellation request.
// Effects: native Temporal cancellation; completed runs retain their authoritative terminal state.
func (h *DatasetsHTTPHandler) cancelDataset(w http.ResponseWriter, r *http.Request) {
	var body struct {
		MatterID string `json:"matter_id"`
	}
	if e := decodePreviewJSON(w, r, &body); e != nil {
		previewError(w, http.StatusBadRequest, e)
		return
	}
	progress, ok := h.ownedDatasetProgress(w, r, body.MatterID)
	if !ok {
		return
	}
	if progress.Status == "complete" || progress.Status == "failed" || progress.Status == "cancelled" {
		previewJSON(w, http.StatusOK, progress)
		return
	}
	id := r.PathValue("workflow_id")
	if e := h.workflows.Cancel(r.Context(), id); e != nil {
		previewError(w, http.StatusServiceUnavailable, e)
		return
	}
	previewJSON(w, http.StatusAccepted, struct {
		WorkflowID string `json:"workflow_id"`
		Status     string `json:"status"`
	}{id, "cancellation_requested"})
}
