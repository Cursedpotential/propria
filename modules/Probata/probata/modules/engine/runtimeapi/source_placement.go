// Byline: Codex · GPT-6 · 2026-10-11. Shared ordinary-source placement transport.
package runtimeapi

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/url"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/sourceidentity"
)

// PlacementExecutor starts the existing worker's reference-only placement workflow.
// Inputs: durable operation ID; outputs: scheduling error. Effects: workflow start only; choose for Execute and same-operation Recover.
type PlacementExecutor func(context.Context, string) error

// SourcePlacementHTTPHandler exposes shared placement without a case-identity requirement.
// Inputs: admitted service, authenticated acquisition key and existing worker executor; outputs: JSON routes.
// Effects: catalog edits or explicitly requested placement only; construction never starts processing or copies sources.
type SourcePlacementHTTPHandler struct {
	service   *placement.Service
	tokenPath string
	key       []byte
	execute   PlacementExecutor
}

// NewSourcePlacementHTTPHandler configures the authenticated shared placement surface, including explicit unavailable responses.
// Inputs: optional configured service, token file, signing key and executor; outputs: handler/error. Effects: token read only.
// Choose for Sources, Intake and agents; nil service exposes a dependency blocker instead of an alternate placement engine.
func NewSourcePlacementHTTPHandler(s *placement.Service, tokenPath string, key []byte, execute PlacementExecutor) (*SourcePlacementHTTPHandler, error) {
	if _, err := loadServiceToken(tokenPath); err != nil {
		return nil, err
	}
	if len(key) < 32 {
		return nil, errors.New("placement requires authenticated acquisition receipt key")
	}
	return &SourcePlacementHTTPHandler{s, tokenPath, append([]byte(nil), key...), execute}, nil
}

// Routes mounts bounded shared-unit, plan, operation, recovery, receipt and admission endpoints.
// Inputs: none; outputs: authenticated HTTP handler. Effects: registry construction only; choose beside the existing preview routes.
func (h *SourcePlacementHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	for pattern, fn := range map[string]http.HandlerFunc{
		"GET /reference-import/placement/selection":                          h.selection,
		"POST /reference-import/placement/units":                             h.register,
		"GET /reference-import/placement/units/{unit_id}":                    h.unit,
		"PATCH /reference-import/placement/units/{unit_id}":                  h.edit,
		"POST /reference-import/placement/plans":                             h.plan,
		"GET /reference-import/placement/operations/{operation_id}":          h.status,
		"POST /reference-import/placement/operations/{operation_id}/execute": h.run,
		"POST /reference-import/placement/operations/{operation_id}/recover": h.run,
		"GET /reference-import/placement/receipts/{receipt_id}":              h.receipt,
		"POST /reference-import/placement/admission":                         h.admission,
	} {
		mux.HandleFunc(pattern, profferServiceAuth(h.tokenPath, "source placement service authorization required", func(w http.ResponseWriter, r *http.Request) {
			if h.service == nil {
				h.respond(w, nil, &placement.Blocker{Code: "placement_unavailable", Message: "Shared source placement is not configured", Action: "Configure the restricted catalog writer and versioned object provider"})
				return
			}
			fn(w, r)
		}))
	}
	return mux
}

// selection resolves an exact source version without mutating catalog or source state.
// Inputs: provider/bucket/key/version_id query. Outputs: bounded existing candidates.
// Effects: authenticated catalog read; choose when opening a source's optional workspace.
func (h *SourcePlacementHTTPHandler) selection(w http.ResponseWriter, r *http.Request) {
	q, err := url.ParseQuery(r.URL.RawQuery)
	if err != nil || len(q) != 4 {
		previewError(w, 400, errors.New("exact source selection required"))
		return
	}
	for _, key := range []string{"provider", "bucket", "key", "version_id"} {
		if len(q[key]) != 1 || q.Get(key) == "" {
			previewError(w, 400, errors.New("exact source selection required"))
			return
		}
	}
	out, err := h.service.ResolveSource(r.Context(), placement.Location{Provider: q.Get("provider"), Bucket: q.Get("bucket"), Key: q.Get("key"), VersionID: q.Get("version_id")})
	h.respond(w, out, err)
}

// register authenticates every upload member before durable identity registration.
// Inputs: shared Unit JSON; outputs: durable unit or blocker. Effects: catalog registration only; choose after upload, before planning.
func (h *SourcePlacementHTTPHandler) register(w http.ResponseWriter, r *http.Request) {
	var in placement.Unit
	if !h.decode(w, r, &in) {
		return
	}
	if err := h.verifyMembers(in.Members, nil); err != nil {
		h.respond(w, nil, err)
		return
	}
	if in.IdentityProvenance.Kind == "new-upload" {
		p := in.IdentityProvenance
		if in.IdentityRef != "acquisition:"+p.AcquisitionID || !rootAcquisitionMember(p, in.Members) {
			h.respond(w, nil, &placement.Blocker{Code: "identity_unverified", Message: "Unit identity must match an authenticated root acquisition member", Action: "Register the unit from its upload receipt"})
			return
		}
	}
	out, err := h.service.RegisterUnit(r.Context(), in)
	h.respond(w, out, err)
}

// unit reads current catalog facts without case scope; inputs: unit ID; outputs: unit; effects: read only.
func (h *SourcePlacementHTTPHandler) unit(w http.ResponseWriter, r *http.Request) {
	out, err := h.service.ReadUnit(r.Context(), r.PathValue("unit_id"))
	h.respond(w, out, err)
}

// edit uses optimistic unit/member revisions and authenticates new membership associations.
// Inputs: unit edit JSON and path ID; outputs: revised unit or conflict. Effects: append-only catalog facts only.
func (h *SourcePlacementHTTPHandler) edit(w http.ResponseWriter, r *http.Request) {
	var in placement.UnitEdit
	if !h.decode(w, r, &in) {
		return
	}
	if in.UnitID != "" && in.UnitID != r.PathValue("unit_id") {
		h.respond(w, nil, placement.ErrConflict)
		return
	}
	in.UnitID = r.PathValue("unit_id")
	if in.Members != nil {
		old, err := h.service.ReadUnit(r.Context(), in.UnitID)
		if err != nil {
			h.respond(w, nil, err)
			return
		}
		if err = h.verifyMembers(*in.Members, old.Members); err != nil {
			h.respond(w, nil, err)
			return
		}
	}
	out, err := h.service.EditUnit(r.Context(), in)
	h.respond(w, out, err)
}

// plan snapshots exact unit membership and destination reservations; inputs: plan request; outputs: operation; effects: metadata only.
func (h *SourcePlacementHTTPHandler) plan(w http.ResponseWriter, r *http.Request) {
	var in placement.PlanRequest
	if !h.decode(w, r, &in) {
		return
	}
	out, err := h.service.Plan(r.Context(), in)
	h.respond(w, out, err)
}

// status reads durable per-member progress; inputs: operation ID; outputs: operation; effects: read only.
func (h *SourcePlacementHTTPHandler) status(w http.ResponseWriter, r *http.Request) {
	out, err := h.service.Status(r.Context(), r.PathValue("operation_id"))
	h.respond(w, out, err)
}

// run schedules the immutable operation on the existing worker and reads its durable current status.
// Inputs: operation path ID and an empty JSON body; outputs: operation or scheduling blocker. Effects: explicit Temporal start only.
func (h *SourcePlacementHTTPHandler) run(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("operation_id")
	if _, err := h.service.Status(r.Context(), id); err != nil {
		h.respond(w, nil, err)
		return
	}
	if h.execute == nil {
		h.respond(w, nil, &placement.Blocker{Code: "worker_unavailable", Message: "Placement execution is not configured", Action: "Configure the existing worker placement Activities"})
		return
	}
	if err := h.execute(r.Context(), id); err != nil {
		h.respond(w, nil, err)
		return
	}
	out, err := h.service.Status(r.Context(), id)
	h.respond(w, out, err)
}

// receipt reads finalized proof independently of browser state; inputs: receipt ID; outputs: receipt; effects: read only.
func (h *SourcePlacementHTTPHandler) receipt(w http.ResponseWriter, r *http.Request) {
	out, err := h.service.Receipt(r.Context(), r.PathValue("receipt_id"))
	h.respond(w, out, err)
}

// admission independently revalidates required membership, retained pins and catalog receipt before processing.
// Inputs: admission request; outputs: admitted exact members or blocker. Effects: provider/catalog reads only; never starts Proffer.
func (h *SourcePlacementHTTPHandler) admission(w http.ResponseWriter, r *http.Request) {
	var in placement.AdmissionRequest
	if !h.decode(w, r, &in) {
		return
	}
	out, err := h.service.Admit(r.Context(), in)
	h.respond(w, out, err)
}

// verifyMembers authenticates added upload pins while preserving unchanged catalog-verified members.
// Inputs: proposed/current members; outputs: blocker. Effects: none; choose before registration or member edits.
func (h *SourcePlacementHTTPHandler) verifyMembers(members, old []placement.Member) error {
	for _, m := range members {
		if m.Source == (placement.Location{}) && m.SHA256 == "" {
			continue
		}
		unchanged := false
		for _, o := range old {
			if o.MemberID == m.MemberID && o.Source == m.Source && o.SHA256 == m.SHA256 && o.Bytes == m.Bytes {
				unchanged = true
				break
			}
		}
		if unchanged {
			continue
		}
		if m.Source.Provider != "upload" {
			return &placement.Blocker{Code: "acquisition_proof_required", Message: "New member association requires an authenticated acquisition receipt", Action: "Upload the source or use the governed legacy catalog mapping"}
		}
		p := m.AcquisitionProvenance
		if p == nil || p.Kind != "new-upload" || m.Source.Bucket != "" || m.Source.Key != m.SHA256 || m.Source.VersionID != m.SHA256 {
			return &placement.Blocker{Code: "acquisition_proof_required", Message: "The member lacks exact authenticated upload provenance", Action: "Associate the member using its upload receipt"}
		}
		if err := sourceidentity.Verify(h.key, p.ValidationRef, sourceidentity.Receipt{AcquisitionID: p.AcquisitionID, AcquisitionRef: p.AcquisitionRef, SHA256: m.SHA256, ByteLength: m.Bytes}); err != nil {
			return &placement.Blocker{Code: "acquisition_proof_invalid", Message: err.Error(), Action: "Read the original upload receipt and retry the exact association"}
		}
	}
	return nil
}

// rootAcquisitionMember binds unit identity to one authenticated member receipt; inputs: provenance/members; outputs: match; effects: none.
func rootAcquisitionMember(p placement.IdentityProvenance, members []placement.Member) bool {
	for _, m := range members {
		if m.Source.Provider == "upload" && m.Source.Key == m.SHA256 && m.Source.VersionID == m.SHA256 && m.SHA256 != "" && m.AcquisitionProvenance != nil && *m.AcquisitionProvenance == p {
			return true
		}
	}
	return false
}

// decode rejects oversized, unknown-field and trailing JSON bodies; inputs: request/target; outputs: admission; effects: error response only.
func (h *SourcePlacementHTTPHandler) decode(w http.ResponseWriter, r *http.Request, out any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
	d := json.NewDecoder(r.Body)
	d.DisallowUnknownFields()
	if err := d.Decode(out); err != nil {
		previewError(w, 400, errors.New("invalid bounded placement request"))
		return false
	}
	if err := d.Decode(&struct{}{}); err != io.EOF {
		previewError(w, 400, errors.New("placement request must contain one JSON value"))
		return false
	}
	return true
}

// respond preserves actionable domain blockers and distinguishes conflicts, absence and dependency failure.
// Inputs: value/error; outputs: JSON response. Effects: HTTP output only; choose for every shared placement endpoint.
func (h *SourcePlacementHTTPHandler) respond(w http.ResponseWriter, value any, err error) {
	if err == nil {
		previewJSON(w, 200, value)
		return
	}
	var b *placement.Blocker
	if errors.As(err, &b) {
		status := http.StatusConflict
		if b.Code == "placement_unavailable" || b.Code == "worker_unavailable" || errors.Is(err, placement.ErrUnavailable) {
			status = 503
		}
		previewJSON(w, status, map[string]any{"detail": b.Message, "blocker": b})
		return
	}
	status := 503
	if errors.Is(err, placement.ErrConflict) {
		status = 409
	}
	if errors.Is(err, placement.ErrNotFound) {
		status = 404
	}
	previewJSON(w, status, map[string]any{"detail": "Shared placement could not complete this request", "blocker": map[string]string{"code": "placement_dependency", "message": "Shared placement could not complete this request", "action": "Read durable operation status and retry after resolving the dependency"}})
}
