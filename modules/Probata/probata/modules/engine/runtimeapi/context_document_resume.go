package runtimeapi

import (
	"context"
	"errors"
	"net/http"

	"github.com/Cursedpotential/probata/engine/proffer"
)

// contextDocumentResumer exposes the server-owned document continuation seam.
// Inputs: authenticated actor and exact settled execution/source pins. Outputs: actual continuation IDs.
// Effects: delegated Temporal reads/start; choose only for document terminal partials.
type contextDocumentResumer interface {
	ResumeDocument(context.Context, string, string, string, string) (proffer.ContextStarted, error)
}

// resumeDocument resumes an owned exact document run using authoritative Temporal history.
// Inputs: actor header, parent path, original run ID and source version. Outputs: 202 IDs or explicit conflict.
// Effects: one idempotent continuation start; no source coordinates, receipts or generation overrides accepted.
func (h *ContextSourceHTTPHandler) resumeDocument(w http.ResponseWriter, r *http.Request) {
	var body struct {
		RunID            string `json:"run_id"`
		SourceVersionRef string `json:"source_version_ref"`
	}
	if err := decodePreviewJSON(w, r, &body); err != nil {
		previewError(w, 400, err)
		return
	}
	actor, _, err := actorAndKey(r)
	if err != nil {
		previewError(w, 401, err)
		return
	}
	parent := r.PathValue("workflow_id")
	progress, err := h.workflows.Status(r.Context(), parent)
	if err != nil || progress.ActorSubjectUID != actor.SubjectUID {
		previewError(w, 404, errors.New("unknown context workflow"))
		return
	}
	if progress.SourceVersionRef != body.SourceVersionRef || progress.Status != "partial" || body.RunID == "" || len(body.RunID) > 128 {
		previewError(w, 409, errors.New("document resume requires the original partial run and source version"))
		return
	}
	starter, ok := h.workflows.(contextDocumentResumer)
	if !ok {
		previewError(w, 503, errors.New("configured starter lacks document continuation"))
		return
	}
	started, err := starter.ResumeDocument(r.Context(), actor.SubjectUID, parent, body.RunID, body.SourceVersionRef)
	if err != nil {
		previewError(w, 409, err)
		return
	}
	previewJSON(w, http.StatusAccepted, started)
}
