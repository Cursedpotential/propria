package runtimeapi

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strconv"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
)

// ContextCollectionsHTTPHandler exposes optional actor-owned collection metadata.
// Inputs: registry, fresh case reader and authoritative member resolver. Outputs: guarded routes.
// Effects: metadata writes/source reads only; this handler never gates context ingestion/search.
type ContextCollectionsHTTPHandler struct {
	registry collectionreview.Registry
	scopes   caseidentity.ScopeReader
	members  collectionreview.MembershipResolver
	token    string
}

// NewContextCollectionsHTTPHandler requires real authority dependencies before exposing membership writes.
// Inputs: registry, canonical scope reader, member resolver, mounted token path. Outputs: handler/error.
// Effects: token validation only; choose on the existing starter, never a separate authentication service.
func NewContextCollectionsHTTPHandler(registry collectionreview.Registry, scopes caseidentity.ScopeReader, members collectionreview.MembershipResolver, token string) (*ContextCollectionsHTTPHandler, error) {
	if registry == nil || scopes == nil || members == nil {
		return nil, collectionreview.ErrUnavailable
	}
	if _, e := loadServiceToken(token); e != nil {
		return nil, e
	}
	return &ContextCollectionsHTTPHandler{registry, scopes, members, token}, nil
}

// Routes mounts collection creation, revision appends and explicit historical reads.
// Inputs: trusted proxy requests. Outputs: metadata responses. Effects: route setup only.
// Actor headers are trusted only behind the existing direct-peer and mounted-token boundary.
func (h *ContextCollectionsHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /reference-import/context/collections", overlayAuth(h.token, "context collections", h.change))
	mux.HandleFunc("POST /reference-import/context/collections/{collection_id}/revisions", overlayAuth(h.token, "context collections", h.change))
	mux.HandleFunc("GET /reference-import/context/collections/{collection_id}/revisions/{revision}", overlayAuth(h.token, "context collections", h.read))
	return mux
}

// scope resolves actor and current case registry identity rather than trusting body case fields.
// Inputs: authenticated request. Outputs: bounded owner scope/error. Effects: fresh registry read.
func (h *ContextCollectionsHTTPHandler) scope(r *http.Request) (collectionreview.Scope, error) {
	var out collectionreview.Scope
	actor, _, e := authenticatedActor(r)
	if e != nil {
		return out, e
	}
	mode, e := caseidentity.ParseMode(r.URL.Query().Get("mode"))
	if e != nil {
		return out, e
	}
	ctx, cancel := context.WithTimeout(r.Context(), caseidentity.ScopeReadTimeout)
	defer cancel()
	view, e := h.scopes.ReadScope(ctx, mode)
	if e != nil {
		return out, collectionreview.ErrUnavailable
	}
	if ctx.Err() != nil || view.Mode != mode || view.CourtCase.MatterID != view.Matter.ID {
		return out, collectionreview.ErrUnavailable
	}
	out = collectionreview.Scope{ActorSubjectUID: actor, MatterID: view.Matter.ID, CourtCaseID: view.CourtCase.ID, OperatingMode: mode}
	return out, collectionreview.ValidateScope(out)
}

// change resolves selected existing units before appending one exact membership revision.
// Inputs: title, expected revision, opaque selections and Idempotency-Key header. Outputs: snapshot.
// Effects: authorized source reads then metadata CAS; never accepts actor/case/source pins in JSON.
func (h *ContextCollectionsHTTPHandler) change(w http.ResponseWriter, r *http.Request) {
	if _, _, e := authenticatedActor(r); e != nil {
		previewError(w, http.StatusUnauthorized, e)
		return
	}
	scope, e := h.scope(r)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	var body struct {
		Title            string                       `json:"title"`
		ExpectedRevision collectionreview.Revision    `json:"expected_revision"`
		Selections       []collectionreview.Selection `json:"selections"`
	}
	decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, 128<<10))
	decoder.DisallowUnknownFields()
	if e = decoder.Decode(&body); e != nil {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	var trailing any
	if decoder.Decode(&trailing) != io.EOF || len(body.Selections) > 200 {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	change := collectionreview.Change{CollectionID: r.PathValue("collection_id"), ExpectedRevision: body.ExpectedRevision, IdempotencyKey: r.Header.Get("Idempotency-Key"), Title: body.Title}
	if e = collectionreview.ValidateChange(change); e != nil {
		collectionHTTPError(w, e)
		return
	}
	resolved := []collectionreview.Member{}
	if len(body.Selections) > 0 {
		resolved, e = h.members.ResolveMembers(r.Context(), scope, body.Selections)
		if e != nil {
			collectionHTTPError(w, e)
			return
		}
		if len(resolved) != len(body.Selections) {
			collectionHTTPError(w, collectionreview.ErrConflict)
			return
		}
	}
	change.Members = resolved
	out, e := h.registry.Append(r.Context(), scope, change)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	previewJSON(w, http.StatusOK, out)
}

// read reopens a saved immutable revision only within the authenticated actor's current case scope.
// Inputs: collection UUID/revision route values. Outputs: snapshot or hidden absence. Effects: metadata read.
func (h *ContextCollectionsHTTPHandler) read(w http.ResponseWriter, r *http.Request) {
	if _, _, e := authenticatedActor(r); e != nil {
		previewError(w, http.StatusUnauthorized, e)
		return
	}
	scope, e := h.scope(r)
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	revision, e := strconv.ParseInt(r.PathValue("revision"), 10, 64)
	if e != nil || revision < 1 {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	if strconv.FormatInt(revision, 10) != r.PathValue("revision") {
		collectionHTTPError(w, collectionreview.ErrInvalid)
		return
	}
	out, e := h.registry.Read(r.Context(), scope, r.PathValue("collection_id"), collectionreview.Revision(revision))
	if e != nil {
		collectionHTTPError(w, e)
		return
	}
	previewJSON(w, http.StatusOK, out)
}

// collectionHTTPError maps registry conditions without revealing private source or database text.
// Inputs: classified error. Outputs: HTTP error response. Effects: response write only.
func collectionHTTPError(w http.ResponseWriter, e error) {
	status := http.StatusServiceUnavailable
	safe := collectionreview.ErrUnavailable
	switch {
	case errors.Is(e, collectionreview.ErrNotFound):
		status = http.StatusNotFound
		safe = collectionreview.ErrNotFound
	case errors.Is(e, collectionreview.ErrConflict):
		status = http.StatusConflict
		safe = collectionreview.ErrConflict
	case errors.Is(e, collectionreview.ErrInvalid):
		status = http.StatusUnprocessableEntity
		safe = collectionreview.ErrInvalid
	case errors.Is(e, collectionreview.ErrUnsupportedSourceUnit):
		status = http.StatusUnprocessableEntity
		safe = collectionreview.ErrUnsupportedSourceUnit
	}
	previewError(w, status, safe)
}
