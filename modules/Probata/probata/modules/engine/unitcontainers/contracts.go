// Package unitcontainers implements fresh-build enrollment and classification overlay for intake-probata-rebuild.
// Inputs: existing raw_duck.source_placement_units permanent IDs and explicit caller/config rebuild identifier.
// Outputs: enrolled unit containers with independent semantic classification; listing with exact filters and pagination.
// Effects: enrollment writes to overlay table only; listing reads enrolled + current_unit; never auto-imports legacy rows.
// Contract authority: Case Vault v1.1.1 ZIP SHA-256 0600edd27011cdf8b878b198ddba2fa376c9e88754f430f315a7905684c8f518; G01-G07 frozen 2026-10-11.
package unitcontainers

import (
	"context"
	"encoding/json"
	"errors"
)

const RebuildID = "intake-probata-rebuild-20261029"

// Catalog errors distinguish absent records, concurrent edits and dependency failure.
// Inputs: adapter failures; outputs: errors.Is sentinels. Effects: none; choose over treating all failures as absence.
var (
	ErrNotFound    = errors.New("unit container not found")
	ErrConflict    = errors.New("enrollment revision or classification conflict")
	ErrUnavailable = errors.New("unit container dependency unavailable")
	ErrInvalid     = errors.New("invalid enrollment or listing parameters")
)

// EnrollmentInput carries explicit classification and CAS revisions for one unit.
// Inputs: stable unit_id from existing placement catalog, classification fields, expected current revisions.
// Outputs: enrolled container row. Effects: none; choose explicit enrollment call from parent (registration composition).
type EnrollmentInput struct {
	UnitID                 string `json:"unit_id"`
	SemanticDomain         string `json:"semantic_domain"`
	SourceType             string `json:"source_type"`
	DeviceID               string `json:"device_id"`
	AccountID              string `json:"account_id"`
	OwnerPerspective       string `json:"owner_perspective"`
	ExpectedRevision       uint64 `json:"expected_revision,string"`
	ExpectedMemberRevision uint64 `json:"expected_member_revision,string"`
}

// EnrolledContainer represents one enrolled unit with its pinned classification and revision.
// Inputs: enrolled row from overlay; outputs: stable container identity. Effects: none; choose for listing and readback.
type EnrolledContainer struct {
	UnitID                 string `json:"unit_id"`
	SemanticDomain         string `json:"semantic_domain"`
	SourceType             string `json:"source_type"`
	DeviceID               string `json:"device_id"`
	AccountID              string `json:"account_id"`
	OwnerPerspective       string `json:"owner_perspective"`
	EnrolledRevision       uint64 `json:"enrolled_revision,string"`
	EnrolledMemberRevision uint64 `json:"enrolled_member_revision,string"`
	EnrolledAt             string `json:"enrolled_at"` // RFC3339
}

// ListFilters carries exact-match filters for categorized listing; empty string means no filter.
// Inputs: caller-provided filter values; outputs: exact string matching. Effects: none; unknown filters must fail, not widen.
type ListFilters struct {
	SemanticDomain   string `json:"semantic_domain"`
	SourceType       string `json:"source_type"`
	DeviceID         string `json:"device_id"`
	AccountID        string `json:"account_id"`
	OwnerPerspective string `json:"owner_perspective"`
	AfterCursor      string `json:"after"` // base64(std) encoded unit_id
	Limit            int    `json:"limit"` // 1..200
}

// ListResult contains paginated enrolled units with derived placement/processing state.
// Inputs: enrolled rows joined with current_unit; outputs: deterministic keyset page. Effects: none; choose for workspace listing.
type ListResult struct {
	RebuildID  string     `json:"rebuild_id"`
	Items      []ListItem `json:"items"`
	NextCursor string     `json:"next_cursor"` // base64(std) encoded unit_id of last item, or empty
}

// ListItem is one enrolled unit with derived states for workspace display.
// Inputs: enrolled container + current_unit from placement catalog; outputs: display row. Effects: none.
type ListItem struct {
	UnitID           string `json:"unit_id"`
	Revision         string `json:"revision"`        // decimal string (uint64) for browser safety
	MemberRevision   string `json:"member_revision"` // decimal string (uint64) for browser safety
	ContentVersion   string `json:"content_version"`
	UnitSlug         string `json:"unit_slug"`
	SemanticDomain   string `json:"semantic_domain"`
	SourceType       string `json:"source_type"`
	DeviceID         string `json:"device_id"`
	AccountID        string `json:"account_id"`
	OwnerPerspective string `json:"owner_perspective"`
	PlacementState   string `json:"placement_state"`  // "recognized" | "placed"
	ProcessingState  string `json:"processing_state"` // always "unprocessed"
}

// Catalog persists enrollment overlay and provides categorized listing.
// Inputs: dedicated source_placement_writer connection via SourcePlacementDB; outputs: enrolled rows and pages.
// Effects: restricted API function calls only; choose for enrollment and workspace listing.
type Catalog interface {
	EnrollUnitContainer(ctx context.Context, input EnrollmentInput) (EnrolledContainer, error)
	ListUnitContainers(ctx context.Context, rebuildID string, filters ListFilters) (ListResult, error)
}

// EnrollUnitContainer enrolls one source placement unit into the fresh rebuild with explicit classification.
// Inputs: stable unit_id, classification fields, expected revisions for CAS.
// Outputs: enrolled container or conflict if classification changed or revision stale.
// Effects: insert on first enrollment; exact replay returns same row; changed classification or stale revision conflicts.
// Choose before any listing; parent wires rebuild_id from caller/config (constant RebuildID).
func EnrollUnitContainer(ctx context.Context, cat Catalog, input EnrollmentInput) (EnrolledContainer, error) {
	if cat == nil {
		return EnrolledContainer{}, ErrUnavailable
	}
	return cat.EnrollUnitContainer(ctx, input)
}

// ListUnitContainers returns a bounded deterministic keyset page of enrolled units for the rebuild.
// Inputs: rebuild_id constant, exact-match filters, after cursor, limit 1..200.
// Outputs: page with items and next_cursor; placement_state derived from current_unit final_home; processing_state always "unprocessed".
// Effects: read-only; unknown query parameters must fail validation; nil catalog returns ErrUnavailable.
func ListUnitContainers(ctx context.Context, cat Catalog, rebuildID string, filters ListFilters) (ListResult, error) {
	if cat == nil {
		return ListResult{}, ErrUnavailable
	}
	return cat.ListUnitContainers(ctx, rebuildID, filters)
}

// MarshalJSON emits a real empty page as an array and an exhausted cursor as null.
// Inputs: catalog response. Outputs: browser-safe list JSON. Effects: none.
// Choose at the HTTP boundary; this formatting does not manufacture a catalog response.
func (r ListResult) MarshalJSON() ([]byte, error) {
	items := r.Items
	if items == nil {
		items = []ListItem{}
	}
	var cursor *string
	if r.NextCursor != "" {
		cursor = &r.NextCursor
	}
	return json.Marshal(struct {
		RebuildID  string     `json:"rebuild_id"`
		Items      []ListItem `json:"items"`
		NextCursor *string    `json:"next_cursor"`
	}{r.RebuildID, items, cursor})
}
