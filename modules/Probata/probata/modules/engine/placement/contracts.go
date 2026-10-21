// Package placement implements ordinary-source placement without changing native ai-context-catalog/v1.
// Inputs: verified catalog identities, exact member pins and explicit requests; outputs: recoverable receipts and admission pins.
// Effects: catalog journaling and provider I/O through injected interfaces; choose for ordinary documents, SMS/calls and explicit mixed units.
// Contract authority: Case Vault v1.1.1 ZIP SHA-256 0600edd27011cdf8b878b198ddba2fa376c9e88754f430f315a7905684c8f518; G01-G07 frozen 2026-10-11.
package placement

import (
	"context"
	"errors"
	"io"
)

// Catalog errors distinguish absent records, concurrent edits and dependency failure.
// Inputs: adapter failures; outputs: errors.Is sentinels. Effects: none; choose over treating all failures as absence.
var (
	ErrNotFound    = errors.New("placement record not found")
	ErrConflict    = errors.New("placement revision or replay conflict")
	ErrUnavailable = errors.New("placement dependency unavailable")
)

// Location identifies an exact retained provider version, independently of logical source identity.
// Inputs: provider coordinates; outputs: immutable locator. Effects: none; choose VersionID-empty only for an unwritten destination.
type Location struct {
	Provider  string `json:"provider"`
	Bucket    string `json:"bucket"`
	Key       string `json:"key"`
	VersionID string `json:"version_id"`
}

// Member pins one received native member and its required status.
// Inputs: stable member ID, native path, content digest/size and original exact location; outputs: immutable member input. Effects: none; choose over path-derived identity.
type Member struct {
	AcquisitionProvenance *IdentityProvenance `json:"acquisition_provenance,omitempty"`
	MemberID              string              `json:"member_id"`
	NativePath            string              `json:"native_path"`
	Required              bool                `json:"required"`
	SHA256                string              `json:"sha256"`
	Bytes                 int64               `json:"bytes"`
	Source                Location            `json:"source"`
}

// IdentityProvenance carries catalog-verifiable acquisition or legacy occurrence evidence.
// Inputs: upload acquisition pins or original occurrence tuple/generation plus validation reference; outputs: identity proof request.
// Effects: none; choose adapter verification over trusting caller IdentityVerified or equal source hashes.
type IdentityProvenance struct {
	Kind           string `json:"kind"`
	AcquisitionID  string `json:"acquisition_id,omitempty"`
	AcquisitionRef string `json:"acquisition_ref,omitempty"`
	ValidationRef  string `json:"validation_ref"`
	Source         string `json:"source,omitempty"`
	Scope          string `json:"scope,omitempty"`
	Path           string `json:"path,omitempty"`
	SourceID       string `json:"source_id,omitempty"`
	Generation     string `json:"generation,omitempty"`
	OriginalUnitID string `json:"original_unit_id,omitempty"`
}

// Unit keeps verified catalog identity, boundary, category, membership and physical home separate.
// Inputs: existing catalog/acquisition identity and explicit member set; outputs: revisioned unit. Effects: none; choose IdentityVerified only after catalog provenance validation, never byte equality.
type Unit struct {
	UnitID             string             `json:"unit_id"`
	UnitSlug           string             `json:"unit_slug"`
	IdentityRef        string             `json:"identity_ref"`
	IdentityVerified   bool               `json:"identity_verified"`
	IdentityProvenance IdentityProvenance `json:"identity_provenance"`
	ContentVersion     string             `json:"content_version"`
	MemberRevision     uint64             `json:"member_revision"`
	Revision           uint64             `json:"revision"`
	Boundary           string             `json:"boundary"`
	PackageFormat      string             `json:"package_format,omitempty"`
	Category           string             `json:"category"`
	DecisionRef        string             `json:"decision_ref"`
	Members            []Member           `json:"members"`
	FinalHome          *Location          `json:"final_home,omitempty"`
	FinalMembers       []MemberResult     `json:"final_members,omitempty"`
}

// UnitEdit carries a compare-and-swap update of independently optional boundary/category facts.
// Inputs: stable unit/revision and selected edits; outputs: updated Unit. Effects: catalog write only; choose nil fields to preserve the other declaration.
type UnitEdit struct {
	UnitID                 string    `json:"unit_id"`
	ExpectedRevision       uint64    `json:"expected_revision"`
	Boundary               *string   `json:"boundary,omitempty"`
	Category               *string   `json:"category,omitempty"`
	PackageFormat          *string   `json:"package_format,omitempty"`
	DecisionRef            string    `json:"decision_ref"`
	Members                *[]Member `json:"members,omitempty"`
	ContentVersion         *string   `json:"content_version,omitempty"`
	ExpectedMemberRevision *uint64   `json:"expected_member_revision,omitempty"`
}

// PlanRequest selects exact source-content/membership revisions and a caller-owned replay key.
// Inputs: stable identity and explicit revision pins; outputs: immutable plan. Effects: none as data; choose the same OperationID to recover across clients.
type PlanRequest struct {
	OperationID      string `json:"operation_id"`
	UnitID           string `json:"unit_id"`
	ContentVersion   string `json:"content_version"`
	MemberRevision   uint64 `json:"member_revision"`
	ExpectedRevision uint64 `json:"expected_revision"`
}

// PlannedMember binds one exact source pin to a deterministic destination.
// Inputs: catalog member and destination; outputs: placement mapping. Effects: none; choose Retain for existing final homes.
type PlannedMember struct {
	Member      Member   `json:"member"`
	Destination Location `json:"destination"`
	Retain      bool     `json:"retain"`
}

// Plan freezes the selected catalog snapshot, input pins and destination under an operation fingerprint.
// Inputs: PlanRequest and configured root; outputs: immutable journal value. Effects: none; choose persisted plans over recomputing during recovery.
type Plan struct {
	OperationID string          `json:"operation_id"`
	Fingerprint string          `json:"fingerprint"`
	Request     PlanRequest     `json:"request"`
	Unit        Unit            `json:"unit"`
	Home        Location        `json:"home"`
	Members     []PlannedMember `json:"members"`
}

// MemberResult journals the exact retained version and independent readback status.
// Inputs: provider result and verification; outputs: recoverable per-member state. Effects: none; choose verified pins rather than copy counts.
type MemberResult struct {
	MemberID string   `json:"member_id"`
	Location Location `json:"location"`
	SHA256   string   `json:"sha256"`
	Bytes    int64    `json:"bytes"`
	Verified bool     `json:"verified"`
}

// Operation is a durable catalog journal shared by Sources, Intake and agents.
// Inputs: immutable plan, optimistic journal revision and attempts; outputs: resumable state. Effects: none; choose Complete only after receipt readback.
type Operation struct {
	Plan      Plan           `json:"plan"`
	Revision  uint64         `json:"revision"`
	State     string         `json:"state"`
	Attempts  uint64         `json:"attempts"`
	Members   []MemberResult `json:"members"`
	Blocker   *Blocker       `json:"blocker,omitempty"`
	ReceiptID string         `json:"receipt_id,omitempty"`
}

// Receipt records exact completed placement and catalog source revisions without granting evidence status.
// Inputs: verified operation; outputs: stable completion proof. Effects: none; choose only after independent catalog readback and exact provider verification.
type Receipt struct {
	ReceiptID      string         `json:"receipt_id"`
	OperationID    string         `json:"operation_id"`
	Fingerprint    string         `json:"fingerprint"`
	UnitID         string         `json:"unit_id"`
	ContentVersion string         `json:"content_version"`
	MemberRevision uint64         `json:"member_revision"`
	Home           Location       `json:"home"`
	Members        []MemberResult `json:"members"`
}

// Catalog persists placement in the existing Case Bible catalog, never a parallel authoritative store.
// Inputs: stable IDs/CAS revisions; outputs: independently read records. Effects: durable catalog operations.
// CreateOperation atomically reserves every destination for this unit/content/member revision and rejects different ownership even with equal bytes.
// Identical fingerprint replay returns the existing journal; changed fingerprint returns ErrConflict. UpdateOperation uses Revision CAS.
// Finalize atomically validates the unchanged content/member snapshot, all required verified members, journals receipt and home/location lineage;
// it preserves category corrections, prior source pins, marks, runs, reviews and derived links. Finalize replay returns the identical receipt.
// Choose a transactional raw_duck adapter; an unavailable dependency must return ErrUnavailable, never ErrNotFound.
type Catalog interface {
	ReadUnit(context.Context, string) (Unit, error)
	RegisterUnit(context.Context, Unit) (Unit, error)
	EditUnit(context.Context, UnitEdit) (Unit, error)
	CreateOperation(context.Context, Plan) (Operation, error)
	ReadOperation(context.Context, string) (Operation, error)
	UpdateOperation(context.Context, Operation, uint64) (Operation, error)
	Finalize(context.Context, string, uint64) (Receipt, error)
	ReadReceipt(context.Context, string) (Receipt, error)
}

// Provider performs bounded retained-version I/O without owning source identity or orchestration.
// Inputs: exact source/destination and operation/member reservation token; outputs: version pins/streams. Effects: add-only storage I/O.
// Copy must conditionally create or return the same operation-owned exact retained version after a lost response, never overwrite foreign bytes.
// Head returns ErrNotFound only on confirmed absence. Open must reject a mismatched provider VersionID. Choose independent Open after every copy/recovery.
type Provider interface {
	Head(context.Context, Location) (Location, error)
	Open(context.Context, Location) (io.ReadCloser, error)
	Copy(context.Context, Location, Location, string, string, int64) (Location, error)
}

// Blocker carries a specific Sources resolution while preserving selection and operation context.
// Inputs: failed invariant; outputs: typed error/action/context. Effects: none; choose these errors for operator-facing recovery.
type Blocker struct {
	Code        string `json:"code"`
	Message     string `json:"message"`
	Action      string `json:"action"`
	UnitID      string `json:"unit_id,omitempty"`
	OperationID string `json:"operation_id,omitempty"`
	MemberID    string `json:"member_id,omitempty"`
	Cause       error  `json:"-"`
}

// Error exposes the actionable explanation; inputs: blocker; outputs: message. Effects: none; choose for ordinary Go error handling.
func (b *Blocker) Error() string { return b.Message }

// Unwrap preserves dependency/conflict causes; inputs: blocker; outputs: underlying error. Effects: none; choose errors.Is for classification.
func (b *Blocker) Unwrap() error { return b.Cause }

// AdmissionRequest pins an explicit processing selection to one completed receipt.
// Inputs: exact source/version/member revision/receipt and selected member IDs; outputs: admissible pinned members. Effects: none; choose only for application processing, not discovery.
type AdmissionRequest struct {
	UnitID         string   `json:"unit_id"`
	ContentVersion string   `json:"content_version"`
	MemberRevision uint64   `json:"member_revision"`
	ReceiptID      string   `json:"receipt_id"`
	MemberIDs      []string `json:"member_ids"`
}

// Admission returns exact source locators for the selected supported processing request.
// Inputs: completed proof and explicit member selection; outputs: pinned worker inputs. Effects: none; choose a new downstream generation without moving the source.
type Admission struct {
	Receipt Receipt        `json:"receipt"`
	Members []MemberResult `json:"members"`
}
