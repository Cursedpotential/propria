// Package runtimeapi enrolls actor-owned registered documents in the independent logical source-unit domain.
// Inputs: authenticated workflow handle, exact expected revision and idempotency key. Outputs: metadata-only unit revision.
// Effects: reads Temporal status and writes/reads source-unit metadata; never waits for processing completion.
package runtimeapi

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/collectionreview"
)

const contextDocumentUnitStatusTimeout = 5 * time.Second

// ContextDocumentUnitsHTTPHandler composes the established actor/case boundary with Temporal and the unit store.
// Inputs: existing collection scope handler, shared Temporal status seam and source-unit store. Outputs: guarded metadata routes.
// Effects: one bounded workflow status read plus metadata I/O; choose beside ContextCollectionsHTTPHandler routes.
type ContextDocumentUnitsHTTPHandler struct {
	collections *ContextCollectionsHTTPHandler
	workflows   ContextSourceWorkflows
	units       collectionreview.SourceUnitStore
}

// NewContextDocumentUnitsHTTPHandler requires the established scope/auth boundary and real source progress/store dependencies.
// Inputs: mounted collection handler, shared workflow starter and source-unit store. Outputs: ready endpoint handler/error.
// Effects: dependency validation only; no database or Temporal call.
func NewContextDocumentUnitsHTTPHandler(collections *ContextCollectionsHTTPHandler, workflows ContextSourceWorkflows, units collectionreview.SourceUnitStore) (*ContextDocumentUnitsHTTPHandler, error) {
	if collections == nil || workflows == nil || units == nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &ContextDocumentUnitsHTTPHandler{collections, workflows, units}, nil
}

// Routes mounts exact unit enrollment and explicit immutable revision reads under existing overlay auth.
// Inputs: trusted proxy requests. Outputs: reference-only responses. Effects: route registration only.
func (h *ContextDocumentUnitsHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /reference-import/context/document-units", overlayAuth(h.collections.token, "context document units", h.ensure))
	mux.HandleFunc("GET /reference-import/context/document-units/{unit_id}/revisions/{revision}", overlayAuth(h.collections.token, "context document units", h.read))
	return mux
}

// ensure binds the opaque workflow handle to actor-owned actual registration and appends verified producer pins.
// Inputs: workflow_id and expected_revision JSON plus Idempotency-Key. Outputs: minted unit and exact revision.
// Effects: Temporal status read and metadata transaction; body fields can never supply source, unit, generation or support IDs.
func (h *ContextDocumentUnitsHTTPHandler) ensure(w http.ResponseWriter, r *http.Request) {
	if _, _, e := authenticatedActor(r); e != nil {
		previewError(w, http.StatusUnauthorized, e)
		return
	}
	scope, e := h.collections.scope(r)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	var body struct {
		WorkflowID       string                    `json:"workflow_id"`
		ExpectedRevision collectionreview.Revision `json:"expected_revision"`
	}
	decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, 16<<10))
	decoder.DisallowUnknownFields()
	if e = decoder.Decode(&body); e != nil {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	var trailing any
	if decoder.Decode(&trailing) != io.EOF {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	if body.WorkflowID == "" || body.ExpectedRevision < 0 {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	key := r.Header.Get("Idempotency-Key")
	if !validSourceUnitKey(key) {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), contextDocumentUnitStatusTimeout)
	defer cancel()
	progress, e := h.workflows.Status(ctx, body.WorkflowID)
	if e != nil {
		collectionHTTPError(w, collectionreview.ErrNotFound)
		return
	}
	if progress.ActorSubjectUID != scope.ActorSubjectUID || progress.SourceRef == "" || progress.SourceVersionRef == "" || progress.ReceiptRef == "" {
		collectionHTTPError(w, collectionreview.ErrNotFound)
		return
	}
	original, e := collectionreview.NormalizeSourceWorkflow(body.WorkflowID, progress.SourceWorkflowID)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	registration := collectionreview.SourceRegistration{SourceWorkflowID: original, SourceRef: progress.SourceRef, SourceVersionRef: progress.SourceVersionRef, RegistrationReceiptRef: progress.ReceiptRef}
	pins := collectionreview.SourceUnitPins{Generation: progress.GenerationRef, SupportRef: progress.BodyRef}
	// Enrollment is independent of processing. A retry after producer progress still
	// reopens the same initial empty-pin revision; attaching output is an explicit CAS.
	if body.ExpectedRevision == 0 {
		pins = collectionreview.SourceUnitPins{}
	}
	out, e := h.units.EnsureSourceUnit(r.Context(), scope, registration, body.ExpectedRevision, key, pins)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	previewJSON(w, http.StatusOK, out)
}

// read reopens only one explicit source unit revision inside the current authenticated case scope.
// Inputs: minted unit UUID and canonical positive revision. Outputs: immutable metadata or hidden absence.
// Effects: bounded read-only source-unit lookup; no Temporal or source-content read.
func (h *ContextDocumentUnitsHTTPHandler) read(w http.ResponseWriter, r *http.Request) {
	if _, _, e := authenticatedActor(r); e != nil {
		previewError(w, http.StatusUnauthorized, e)
		return
	}
	scope, e := h.collections.scope(r)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	raw := r.PathValue("revision")
	n, e := strconv.ParseInt(raw, 10, 64)
	if e != nil || n < 1 || strconv.FormatInt(n, 10) != raw {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	out, e := h.units.ReadSourceUnit(r.Context(), scope, r.PathValue("unit_id"), collectionreview.Revision(n))
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	previewJSON(w, http.StatusOK, out)
}

// validSourceUnitKey bounds caller idempotency without treating it as an identity or source reference.
// Inputs: header value. Outputs: validity. Effects: none.
func validSourceUnitKey(v string) bool {
	return len(v) > 0 && len(v) <= 200 && strings.TrimSpace(v) == v && !strings.ContainsAny(v, "\x00\r\n")
}
