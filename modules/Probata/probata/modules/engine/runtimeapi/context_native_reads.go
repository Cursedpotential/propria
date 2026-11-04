// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package runtimeapi

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
)

// NativeUnitReader reads issued revisions without enrolling or processing sources.
// Inputs: trusted scope and exact selector. Outputs: private stored metadata. Effects: scoped SQL reads.
type NativeUnitReader interface {
	Read(context.Context, collectionreview.Scope, string, collectionreview.Revision) (nativereview.Snapshot, error)
}

// NativeResultVersionReader resolves registered native versions without caller filesystem references.
// Inputs: trusted scope, collection/revision/version. Outputs: private validated binding. Effects: SQL reads.
type NativeResultVersionReader interface {
	ResolveNativeResultVersion(context.Context, collectionreview.Scope, string, collectionreview.Revision, string) (collectionreview.ResultBinding, error)
}

// NativeUnitRead is the compact issued-unit metadata returned by a historical GET.
// Inputs: validated snapshot. Outputs: identity/revision/time only. Effects: none; no observation or private paths.
type NativeUnitRead struct {
	Kind         collectionreview.MemberKind `json:"kind"`
	UnitID       string                      `json:"unit_id"`
	UnitRevision collectionreview.Revision   `json:"unit_revision"`
	CreatedAt    time.Time                   `json:"created_at"`
}

// NativeResultRead describes a registered historical result, not a fresh byte verification.
// Inputs: validated binding. Outputs: bounded identity/digest and selected unit revisions. Effects: none.
type NativeResultRead struct {
	CollectionID       string                       `json:"collection_id"`
	CollectionRevision collectionreview.Revision    `json:"collection_revision"`
	Profile            string                       `json:"profile"`
	ResultVersion      string                       `json:"result_version"`
	SHA256             string                       `json:"sha256"`
	Bytes              int64                        `json:"bytes"`
	Selections         []collectionreview.Selection `json:"selections"`
}

// ContextNativeReadsHTTPHandler exposes only exact metadata reads under existing service admission.
// Inputs: read-only stores, fresh scope reader and mounted token. Outputs: two GET routes.
// Effects: SQL reads only; no Temporal client, producer, filesystem opener or writer is held.
type ContextNativeReadsHTTPHandler struct {
	units   NativeUnitReader
	results NativeResultVersionReader
	scopes  caseidentity.ScopeReader
	token   string
}

// NewContextNativeReadsHTTPHandler validates required dependencies without registering or inspecting sources.
// Inputs: stores, canonical scope reader, service-token path. Outputs: handler/error.
// Effects: token validation; choose for optional native metadata reads beside document-unit routes.
func NewContextNativeReadsHTTPHandler(units NativeUnitReader, results NativeResultVersionReader, scopes caseidentity.ScopeReader, token string) (*ContextNativeReadsHTTPHandler, error) {
	if units == nil || results == nil || scopes == nil {
		return nil, collectionreview.ErrUnavailable
	}
	if _, err := loadServiceToken(token); err != nil {
		return nil, collectionreview.ErrUnavailable
	}
	return &ContextNativeReadsHTTPHandler{units: units, results: results, scopes: scopes, token: token}, nil
}

// Routes mounts exact native unit and registered-result version GETs only.
// Inputs: admitted trusted-proxy requests. Outputs: compact historical metadata.
// Effects: route setup; POST enrollment/extraction/verification and execution status are deliberately absent.
func (h *ContextNativeReadsHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /reference-import/context/native-units/{unit_id}/revisions/{revision}", overlayAuth(h.token, "native reads", h.readUnit))
	mux.HandleFunc("GET /reference-import/context/native-results/{collection_id}/revisions/{revision}/versions/{result_version}", overlayAuth(h.token, "native reads", h.readResult))
	return mux
}

// scope requires one explicit mode and rejects body/query authority before fresh scope resolution.
// Inputs: authenticated GET. Outputs: canonical owner scope. Effects: one bounded scope read.
// Unlike legacy routes, blank mode must never reach ParseMode's LIVE default.
func (h *ContextNativeReadsHTTPHandler) scope(r *http.Request) (collectionreview.Scope, error) {
	var zero collectionreview.Scope
	query, err := url.ParseQuery(r.URL.RawQuery)
	modes := query["mode"]
	if err != nil || len(query) != 1 || len(modes) != 1 || strings.TrimSpace(modes[0]) == "" || r.ContentLength != 0 || len(r.TransferEncoding) != 0 {
		return zero, collectionreview.ErrInvalid
	}
	if _, err = caseidentity.ParseMode(modes[0]); err != nil {
		return zero, collectionreview.ErrInvalid
	}
	scope := ContextCollectionsHTTPHandler{scopes: h.scopes}
	return scope.scope(r)
}

// nativeReadRevision parses canonical positive int64 revisions without floating-point conversion.
// Inputs: route decimal. Outputs: exact revision/error. Effects: none; choose for both native GETs.
func nativeReadRevision(raw string) (collectionreview.Revision, error) {
	n, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || n < 1 || strconv.FormatInt(n, 10) != raw {
		return 0, collectionreview.ErrInvalid
	}
	return collectionreview.Revision(n), nil
}

// readUnit returns one issued historical selector, never its raw observation.
// Inputs: exact UUID/revision and explicit mode. Outputs: compact DTO. Effects: bounded metadata read only.
func (h *ContextNativeReadsHTTPHandler) readUnit(w http.ResponseWriter, r *http.Request) {
	if _, _, err := authenticatedActor(r); err != nil {
		previewError(w, 401, errors.New("native read authentication required"))
		return
	}
	scope, err := h.scope(r)
	if err != nil {
		nativeReadError(w, err)
		return
	}
	revision, err := nativeReadRevision(r.PathValue("revision"))
	id := r.PathValue("unit_id")
	if err != nil || !nativereview.ValidUUID(id) {
		nativeReadError(w, collectionreview.ErrInvalid)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()
	snapshot, err := h.units.Read(ctx, scope, id, revision)
	if err != nil {
		nativeReadError(w, err)
		return
	}
	if snapshot.UnitID != id || snapshot.Revision != revision || snapshot.CreatedAt.IsZero() || nativereview.ValidateObservation(snapshot.Observation) != nil {
		nativeReadError(w, collectionreview.ErrUnavailable)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(NativeUnitRead{collectionreview.MemberNativeAI, id, revision, snapshot.CreatedAt})
}

// readResult returns a registered native version without selecting a path or verifying bytes.
// Inputs: exact collection/revision/version and explicit mode. Outputs: compact historical DTO.
// Effects: bounded scoped SQL; it cannot call extraction, association, verification or Temporal.
func (h *ContextNativeReadsHTTPHandler) readResult(w http.ResponseWriter, r *http.Request) {
	if _, _, err := authenticatedActor(r); err != nil {
		previewError(w, 401, errors.New("native read authentication required"))
		return
	}
	scope, err := h.scope(r)
	if err != nil {
		nativeReadError(w, err)
		return
	}
	revision, err := nativeReadRevision(r.PathValue("revision"))
	id, version := r.PathValue("collection_id"), r.PathValue("result_version")
	if err != nil || !nativereview.ValidUUID(id) || len(version) != 64 || strings.Trim(version, "0123456789abcdef") != "" {
		nativeReadError(w, collectionreview.ErrInvalid)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()
	binding, err := h.results.ResolveNativeResultVersion(ctx, scope, id, revision, version)
	if err != nil {
		nativeReadError(w, err)
		return
	}
	if binding.Native == nil || collectionreview.ValidateRegisteredResult(binding) != nil || binding.CollectionID != id || binding.CollectionRevision != revision || binding.ResultVersion != version {
		nativeReadError(w, collectionreview.ErrUnavailable)
		return
	}
	selections := make([]collectionreview.Selection, 0, len(binding.Members))
	for _, member := range binding.Members {
		selections = append(selections, collectionreview.Selection{Kind: collectionreview.MemberNativeAI, UnitID: member.UnitID, UnitRevision: member.UnitRevision})
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(NativeResultRead{id, revision, binding.Profile, version, binding.SHA256, binding.Bytes, selections})
}

// nativeReadError maps store failures to safe status without private SQL, filesystem or dependency prose.
// Inputs: internal error. Outputs: fixed public response. Effects: HTTP write only.
func nativeReadError(w http.ResponseWriter, err error) {
	status, code := http.StatusServiceUnavailable, "native_metadata_unavailable"
	switch {
	case errors.Is(err, collectionreview.ErrNotFound):
		status, code = 404, "native_metadata_not_found"
	case errors.Is(err, collectionreview.ErrConflict):
		status, code = 409, "native_metadata_conflict"
	case errors.Is(err, collectionreview.ErrInvalid), errors.Is(err, nativereview.ErrInvalid):
		status, code = 422, "native_request_invalid"
	}
	previewError(w, status, errors.New(code))
}
