// Package holdingsops records owner-authorized external-file effects without adopting sources.
// Inputs: server-bound authority and immutable intents; outputs: durable operation/event references.
// Effects belong to injected storage and C's provider boundary, never to this model.
package holdingsops

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"regexp"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
)

const ContractVersion = "holdings-operation-v1"
const MaxPayload = 4 << 20
const MaxEvents = 256

var (
	ErrInvalid             = errors.New("invalid holdings operation")
	ErrScope               = errors.New("holdings operation scope denied")
	ErrNotFound            = errors.New("holdings operation not found")
	ErrConflict            = errors.New("holdings operation revision or replay conflict")
	ErrUnavailable         = errors.New("holdings operation dependency unavailable")
	ErrUnsupportedCoverage = errors.New("unsupported holdings operation capability")
)

var hashPattern = regexp.MustCompile(`^[0-9a-f]{64}$`)
var codePattern = regexp.MustCompile(`^[a-z][a-z0-9_]{0,79}$`)

type Root struct {
	Provider string `json:"provider"`
	Account  string `json:"account"`
	Root     string `json:"root"`
}

// Scope is passed by trusted composition, never decoded from an operation request.
type Scope struct {
	Owner    string `json:"owner"`
	Producer string `json:"producer"`
}

// Authority cannot be populated by JSON or assembled with public fields.
type Authority struct {
	scope Scope
	roots map[Root]struct{}
}

// NewAuthority binds the authenticated service/owner mapping and authorized registry tuples.
// Inputs: trusted configuration; outputs: immutable authority. Effects: none.
func NewAuthority(owner, producer string, roots []Root) (Authority, error) {
	a := Authority{scope: Scope{owner, producer}, roots: map[Root]struct{}{}}
	if !validText(owner, 1024) || !validText(producer, 128) || len(roots) == 0 || len(roots) > 256 {
		return Authority{}, ErrScope
	}
	for _, r := range roots {
		if !r.valid() {
			return Authority{}, ErrScope
		}
		a.roots[r] = struct{}{}
	}
	return a, nil
}

func (a Authority) Scope() Scope       { return a.scope }
func (a Authority) allows(r Root) bool { _, ok := a.roots[r]; return ok }
func (r Root) valid() bool {
	return (r.Provider == "b2" || r.Provider == "gdrive") && validText(r.Account, 1024) && validText(r.Root, 1024)
}
func validText(s string, max int) bool {
	return len(s) > 0 && len(s) <= max && utf8.ValidString(s) && !strings.ContainsAny(s, "\x00\r\n")
}
func validUUID(s string) bool {
	u, e := uuid.Parse(s)
	return e == nil && u != uuid.Nil && u.String() == s
}
func validLocator(s string) bool {
	if !validText(s, 8192) || strings.Contains(s, "\\") {
		return false
	}
	for _, p := range strings.Split(s, "/") {
		if p == "" || p == "." || p == ".." {
			return false
		}
	}
	return true
}
func under(path, parent string) bool {
	return path == parent || strings.HasPrefix(path, strings.TrimSuffix(parent, "/")+"/")
}

type RecordedRef struct {
	OccurrenceID  string `json:"occurrence_id"`
	ObservationID string `json:"observation_id"`
}
type Digest struct {
	Algorithm string `json:"algorithm"`
	Value     string `json:"value"`
	Scope     string `json:"scope"`
	Source    string `json:"source"`
	Verified  bool   `json:"verified"`
}
type ProviderObject struct {
	Root
	NativeID      string       `json:"native_id"`
	Version       string       `json:"version"`
	VersionSource string       `json:"version_source"`
	Locator       string       `json:"locator"`
	Kind          string       `json:"kind"`
	CanDownload   *bool        `json:"can_download,omitempty"`
	Size          *uint64      `json:"size,omitempty"`
	Digests       []Digest     `json:"digests,omitempty"`
	RecordedRef   *RecordedRef `json:"recorded_ref,omitempty"`
}

func (o ProviderObject) valid() bool {
	if !o.Root.valid() || !validText(o.NativeID, 1024) || !validText(o.Version, 1024) || !validLocator(o.Locator) {
		return false
	}
	if o.Kind != "file" && o.Kind != "directory" && o.Kind != "google_document" {
		return false
	}
	if o.Provider == "b2" {
		if o.VersionSource != "b2_file_id" || o.NativeID != o.Version {
			return false
		}
	} else if o.VersionSource != "drive_head_revision" && o.VersionSource != "drive_file_version" {
		return false
	}
	if o.RecordedRef != nil && (!validText(o.RecordedRef.OccurrenceID, 1024) || !hashPattern.MatchString(o.RecordedRef.ObservationID)) {
		return false
	}
	if len(o.Digests) > 16 {
		return false
	}
	digests := map[string]string{}
	for _, d := range o.Digests {
		size := 64
		if d.Algorithm == "sha512" {
			size = 128
		} else if d.Algorithm != "sha256" && d.Algorithm != "blake3" {
			return false
		}
		if len(d.Value) != size || d.Scope != "full" || !d.Verified || !validText(d.Source, 256) {
			return false
		}
		if _, e := hex.DecodeString(d.Value); e != nil || strings.ToLower(d.Value) != d.Value {
			return false
		}
		if prior, exists := digests[d.Algorithm]; exists && prior != d.Value {
			return false
		}
		digests[d.Algorithm] = d.Value
	}
	return true
}
func samePin(a, b ProviderObject) bool {
	return a.Root == b.Root && a.NativeID == b.NativeID && a.Version == b.Version && a.VersionSource == b.VersionSource && a.Locator == b.Locator && a.Kind == b.Kind
}
func sameRef(a, b *RecordedRef) bool {
	return (a == nil && b == nil) || (a != nil && b != nil && *a == *b)
}

// compatibleByteMetadata rejects contradictions without requiring another read or hash.
// Missing evidence is not filled in; validators for a particular effect require its own proof.
func compatibleByteMetadata(a, b ProviderObject) bool {
	if a.Size != nil && b.Size != nil && *a.Size != *b.Size {
		return false
	}
	known := map[string]string{}
	for _, d := range a.Digests {
		known[d.Algorithm] = d.Value
	}
	for _, d := range b.Digests {
		if prior, exists := known[d.Algorithm]; exists && prior != d.Value {
			return false
		}
	}
	return true
}

type Expected struct {
	State  string          `json:"state"`
	Object *ProviderObject `json:"object,omitempty"`
}
type Destination struct {
	Root
	Locator  string   `json:"locator"`
	Expected Expected `json:"expected"`
}
type Payload struct {
	SHA256 string `json:"sha256"`
	Size   uint64 `json:"size"`
}

// EffectStep names the real provider action; no implicit delete or atomic B2 rename.
type EffectStep struct {
	StepID                      string `json:"step_id"`
	EffectMode                  string `json:"effect_mode"`
	Target                      string `json:"target"`
	RequiredConditionalStrength string `json:"required_conditional_strength"`
	RequiredSourceInputBasis    string `json:"required_source_input_basis,omitempty"`
	CoverageScope               string `json:"coverage_scope"`
	ExpectedMembers             int64  `json:"expected_members"`
	ManifestDigest              string `json:"manifest_digest,omitempty"`
}
type Intent struct {
	ContractVersion   string          `json:"contract_version"`
	ClientOperationID string          `json:"client_operation_id"`
	Action            string          `json:"action"`
	Source            *ProviderObject `json:"source,omitempty"`
	Destination       *Destination    `json:"destination,omitempty"`
	Payload           *Payload        `json:"payload,omitempty"`
	Recursive         bool            `json:"recursive"`
	Steps             []EffectStep    `json:"steps"`
}

var effectProviders = map[string]string{
	"b2_put_new_version": "b2", "b2_copy_new_version": "b2",
	"b2_create_directory_marker": "b2", "b2_hide": "b2", "b2_delete_exact_version": "b2",
	"gdrive_create_file": "gdrive", "gdrive_update_file": "gdrive", "gdrive_create_directory": "gdrive",
	"gdrive_copy": "gdrive", "gdrive_relocate": "gdrive", "gdrive_trash": "gdrive", "gdrive_delete": "gdrive",
}

func destructive(mode string) bool {
	return mode == "b2_hide" || mode == "b2_delete_exact_version" || mode == "gdrive_trash" || mode == "gdrive_delete"
}
func copyMode(mode string) bool { return mode == "b2_copy_new_version" || mode == "gdrive_copy" }

// The initial reviewed condition is exact B2 version targeting only. It makes no
// assertion about the current name/head or whether deleting that version exposes an older one.
func supportsProviderCondition(mode string) bool { return mode == "b2_delete_exact_version" }

func exactReadableBytes(object ProviderObject) bool {
	return object.Kind == "file" && (object.CanDownload == nil || *object.CanDownload) &&
		(object.Provider == "b2" || object.VersionSource == "drive_head_revision")
}
func (in Intent) validate(a Authority) error {
	if in.ContractVersion != ContractVersion || !validUUID(in.ClientOperationID) || len(in.Steps) == 0 || len(in.Steps) > 32 {
		return ErrInvalid
	}
	if in.Source != nil {
		if !in.Source.Root.valid() || !a.allows(in.Source.Root) {
			return ErrScope
		}
		if in.Source.Kind == "directory" {
			return ErrUnsupportedCoverage
		}
		if !in.Source.valid() {
			return ErrInvalid
		}
	}
	if d := in.Destination; d != nil {
		if !d.Root.valid() || !a.allows(d.Root) {
			return ErrScope
		}
		if !validLocator(d.Locator) {
			return ErrInvalid
		}
		if d.Expected.State == "absent" {
			if d.Expected.Object != nil {
				return ErrInvalid
			}
		} else if d.Expected.State == "exact" {
			o := d.Expected.Object
			if o != nil && o.Kind == "directory" {
				return ErrUnsupportedCoverage
			}
			if o == nil || !o.valid() || o.Root != d.Root || o.Locator != d.Locator {
				return ErrInvalid
			}
		} else {
			return ErrInvalid
		}
	}
	switch in.Action {
	case "put":
		if in.Source != nil || in.Destination == nil || in.Payload == nil || !hashPattern.MatchString(in.Payload.SHA256) || in.Recursive {
			return ErrInvalid
		}
	case "mkdir":
		if in.Source != nil || in.Destination == nil || in.Payload != nil || in.Destination.Expected.State != "absent" {
			return ErrInvalid
		}
	case "copy", "move":
		if in.Source == nil || in.Destination == nil || in.Payload != nil {
			return ErrInvalid
		}
		if in.Source.Root == in.Destination.Root && in.Source.Locator == in.Destination.Locator {
			return ErrInvalid
		}
	case "delete":
		if in.Source == nil || in.Destination != nil || in.Payload != nil {
			return ErrInvalid
		}
	default:
		return ErrInvalid
	}
	// This first producer journals exact objects, not inferred B2 prefixes or directory trees.
	// A future recursive adapter must supply actual admitted member identities before these can execute.
	if in.Recursive || (in.Source != nil && in.Source.Kind == "directory") {
		return ErrUnsupportedCoverage
	}
	if in.Destination != nil && in.Destination.Expected.Object != nil && in.Destination.Expected.Object.Kind == "directory" {
		return ErrUnsupportedCoverage
	}
	seen := map[string]bool{}
	for i, s := range in.Steps {
		if !codePattern.MatchString(s.StepID) || seen[s.StepID] {
			return ErrInvalid
		}
		seen[s.StepID] = true
		var root Root
		if s.Target == "source" && in.Source != nil {
			root = in.Source.Root
		} else if s.Target == "destination" && in.Destination != nil {
			root = in.Destination.Root
		} else {
			return ErrInvalid
		}
		if effectProviders[s.EffectMode] != root.Provider {
			return ErrInvalid
		}
		if !modeAllowed(in, s) {
			return ErrInvalid
		}
		switch s.RequiredConditionalStrength {
		case "provider_conditional", "checked_before_effect":
		default:
			return ErrInvalid
		}
		if s.RequiredConditionalStrength == "provider_conditional" && !supportsProviderCondition(s.EffectMode) {
			return ErrUnsupportedCoverage
		}
		if copyMode(s.EffectMode) {
			switch s.RequiredSourceInputBasis {
			case "exact_version_input", "content_equivalence":
			default:
				return ErrInvalid
			}
			if !exactReadableBytes(*in.Source) {
				return ErrUnsupportedCoverage
			}
			// These two modes name native provider APIs, not an unimplemented cross-provider upload.
			if in.Source.Provider != root.Provider {
				return ErrUnsupportedCoverage
			}
			if s.EffectMode == "gdrive_copy" && s.RequiredSourceInputBasis == "exact_version_input" {
				return ErrUnsupportedCoverage
			}
		} else if s.RequiredSourceInputBasis != "" {
			return ErrInvalid
		}
		if s.CoverageScope == "directory_members" || s.EffectMode == "b2_create_directory_marker" {
			return ErrUnsupportedCoverage
		}
		if s.CoverageScope != "single_object" && s.CoverageScope != "directory_members" {
			return ErrInvalid
		}
		if s.ExpectedMembers < 1 || (s.CoverageScope == "single_object" && s.ExpectedMembers != 1) {
			return ErrInvalid
		}
		if s.CoverageScope == "directory_members" {
			if !in.Recursive || !hashPattern.MatchString(s.ManifestDigest) {
				return ErrInvalid
			}
		} else if s.ManifestDigest != "" {
			return ErrInvalid
		}
		if destructive(s.EffectMode) {
			if s.Target == "destination" && in.Destination.Expected.State != "exact" {
				return ErrInvalid
			}
			if s.Target == "source" && in.Action != "delete" && in.Action != "move" {
				return ErrInvalid
			}
			if in.Action == "move" && s.Target == "source" && i == 0 {
				return ErrInvalid
			}
		}
	}
	if !completePlan(in) {
		return ErrInvalid
	}
	raw, e := json.Marshal(in)
	if e != nil || len(raw) > MaxPayload {
		return ErrInvalid
	}
	return nil
}

func modeAllowed(in Intent, step EffectStep) bool {
	switch step.EffectMode {
	case "b2_put_new_version":
		return in.Action == "put" && step.Target == "destination"
	case "gdrive_create_file":
		return in.Action == "put" && step.Target == "destination" && in.Destination.Expected.State == "absent"
	case "gdrive_update_file":
		return in.Action == "put" && step.Target == "destination" && in.Destination.Expected.State == "exact"
	case "b2_create_directory_marker", "gdrive_create_directory":
		return in.Action == "mkdir" && step.Target == "destination"
	case "b2_copy_new_version", "gdrive_copy":
		return (in.Action == "copy" || in.Action == "move") && step.Target == "destination"
	case "gdrive_relocate":
		return in.Action == "move" && step.Target == "destination" && in.Source.Provider == "gdrive"
	case "b2_hide", "b2_delete_exact_version", "gdrive_trash", "gdrive_delete":
		return (step.Target == "source" && (in.Action == "delete" || in.Action == "move")) ||
			(step.Target == "destination" && (in.Action == "copy" || in.Action == "move") && in.Destination.Expected.State == "exact")
	}
	return false
}

// completePlan prevents a declared COPY/MOVE from terminating after only a destructive prefix.
func completePlan(in Intent) bool {
	if in.Action == "put" || in.Action == "mkdir" || in.Action == "delete" {
		return len(in.Steps) == 1
	}
	copyAt, relocateAt, sourceRemovalAt, destinationRemovalAt := -1, -1, -1, -1
	for i, step := range in.Steps {
		switch {
		case step.EffectMode == "b2_copy_new_version" || step.EffectMode == "gdrive_copy":
			if copyAt >= 0 {
				return false
			}
			copyAt = i
		case step.EffectMode == "gdrive_relocate":
			if relocateAt >= 0 {
				return false
			}
			relocateAt = i
		case destructive(step.EffectMode) && step.Target == "source":
			if sourceRemovalAt >= 0 {
				return false
			}
			sourceRemovalAt = i
		case destructive(step.EffectMode) && step.Target == "destination":
			if destinationRemovalAt >= 0 {
				return false
			}
			destinationRemovalAt = i
		default:
			return false
		}
	}
	resultAt := copyAt
	if relocateAt >= 0 {
		resultAt = relocateAt
	}
	if resultAt < 0 || (destinationRemovalAt >= 0 && destinationRemovalAt >= resultAt) {
		return false
	}
	if in.Destination.Provider == "gdrive" && in.Destination.Expected.State == "exact" && destinationRemovalAt < 0 {
		return false
	}
	if in.Action == "copy" {
		return copyAt == len(in.Steps)-1 && relocateAt < 0 && sourceRemovalAt < 0
	}
	if relocateAt >= 0 {
		return copyAt < 0 && sourceRemovalAt < 0 && relocateAt == len(in.Steps)-1
	}
	return copyAt >= 0 && sourceRemovalAt == len(in.Steps)-1 && sourceRemovalAt > copyAt
}

// RequiredEventKind binds a complete effect stage to real persisted member results.
func RequiredEventKind(step EffectStep) string {
	if destructive(step.EffectMode) {
		return "removed"
	}
	return "present"
}

type ProviderReceipt struct {
	StatusCode int `json:"status_code"`
	// provider_conditional is admitted only for b2_delete_exact_version and means
	// exact-version target, never expected-current-head CAS or whole-path absence.
	ConditionalStrength string `json:"conditional_strength"`
	EvidenceRef         string `json:"evidence_ref"`
}
type Verification struct {
	ProviderVerified bool   `json:"provider_verified"`
	Removal          string `json:"removal,omitempty"`
	MemberRef        string `json:"member_ref,omitempty"`
	ManifestDigest   string `json:"manifest_digest,omitempty"`
}

// TransferPin binds proof to exact native versions, never merely equal locators.
type TransferPin struct {
	Root
	NativeID      string `json:"native_id"`
	Version       string `json:"version"`
	VersionSource string `json:"version_source"`
	Locator       string `json:"locator"`
}

// TransferProof is produced by C's actual provider-aware effect adapter.
// Only verified full-byte evidence is admitted; a native receipt alone is insufficient.
// Equal full bytes alone do not prove which revision a provider used as input.
// C derives the request/read references and mechanism from its actual authenticated actions.
type TransferProof struct {
	Basis              string      `json:"basis"`
	SourceInputBasis   string      `json:"source_input_basis"`
	Source             TransferPin `json:"source"`
	Destination        TransferPin `json:"destination"`
	RequestRef         string      `json:"request_ref"`
	ReceiptRef         string      `json:"receipt_ref"`
	SourceReadRef      string      `json:"source_read_ref"`
	DestinationReadRef string      `json:"destination_read_ref"`
	WholeObject        bool        `json:"whole_object"`
	Mechanism          string      `json:"mechanism"`
	SHA256             string      `json:"sha256"`
	Size               *uint64     `json:"size"`
}
type Event struct {
	Sequence        int64           `json:"sequence"`
	StepID          string          `json:"step_id"`
	EffectMode      string          `json:"effect_mode"`
	Kind            string          `json:"kind"`
	ObservedAt      time.Time       `json:"observed_at"`
	Before          *ProviderObject `json:"before,omitempty"`
	After           *ProviderObject `json:"after,omitempty"`
	Relation        string          `json:"relation,omitempty"`
	ProviderReceipt ProviderReceipt `json:"provider_receipt"`
	Verification    Verification    `json:"verification"`
	TransferProof   *TransferProof  `json:"transfer_proof,omitempty"`
}
type Coverage struct {
	Scope           string `json:"scope"`
	ExpectedMembers int64  `json:"expected_members"`
	VerifiedMembers int64  `json:"verified_members"`
	ManifestDigest  string `json:"manifest_digest,omitempty"`
	Complete        bool   `json:"complete"`
}
type StepProgress struct {
	StepID               string   `json:"step_id"`
	Claimed              bool     `json:"claimed"`
	Complete             bool     `json:"complete"`
	Coverage             Coverage `json:"coverage"`
	VerifiedResultCount  int64    `json:"verified_result_count"`
	LastCheckpointDigest string   `json:"last_checkpoint_digest,omitempty"`
}
type Operation struct {
	OperationID        string         `json:"operation_id"`
	Scope              Scope          `json:"scope"`
	Fingerprint        string         `json:"fingerprint"`
	Intent             Intent         `json:"intent"`
	Revision           int64          `json:"revision"`
	EffectState        string         `json:"effect_state"`
	AttemptID          string         `json:"attempt_id,omitempty"`
	ActiveStep         int            `json:"active_step"`
	Steps              []StepProgress `json:"steps"`
	LastEventSequence  int64          `json:"last_event_sequence"`
	CompletionDigest   string         `json:"completion_digest,omitempty"`
	OutcomeEvidenceRef string         `json:"outcome_evidence_ref,omitempty"`
	ErrorCode          string         `json:"error_code,omitempty"`
	CreatedAt          time.Time      `json:"created_at"`
	UpdatedAt          time.Time      `json:"updated_at"`
	DispatchPending    bool           `json:"-"`
	DispatchVersion    int64          `json:"-"`
}
type Normalization struct {
	ObservationsJSON string `json:"observations_json"`
	Digest           string `json:"digest"`
}
type ImportReceipt struct {
	Inserted       int64    `json:"inserted"`
	Replayed       int64    `json:"replayed"`
	ObservationIDs []string `json:"observation_ids"`
}
type ProjectionReceipt struct {
	State                   string        `json:"state"`
	Changed                 int64         `json:"changed"`
	PublishedObservationIDs []string      `json:"published_observation_ids"`
	SupersededBy            []RecordedRef `json:"superseded_by,omitempty"`
	Generation              string        `json:"generation,omitempty"`
}
type Publication struct {
	Revision      int64              `json:"revision"`
	Normalization *Normalization     `json:"normalization,omitempty"`
	Import        *ImportReceipt     `json:"import,omitempty"`
	Projection    *ProjectionReceipt `json:"projection,omitempty"`
	UpdatedAt     time.Time          `json:"updated_at"`
}
type RecordedEvent struct {
	OperationID string      `json:"operation_id"`
	Fingerprint string      `json:"fingerprint"`
	EventDigest string      `json:"event_digest"`
	Event       Event       `json:"event"`
	Publication Publication `json:"publication"`
}
type DispatchRef struct {
	OperationID     string
	Scope           Scope
	DispatchVersion int64
}

// Mutation callbacks are local transitions, run once under the row lock, with no provider/workflow I/O.
type Mutation func(Operation) (Operation, []RecordedEvent, error)
type PublicationMutation func(RecordedEvent) (Publication, error)
type Store interface {
	Reserve(context.Context, Operation) (Operation, error)
	Read(context.Context, Scope, string) (Operation, error)
	ReadByClient(context.Context, Scope, string) (Operation, error)
	Mutate(context.Context, Scope, string, Mutation) (Operation, error)
	Events(context.Context, Scope, string, int64, int) ([]RecordedEvent, error)
	MutatePublication(context.Context, Scope, string, int64, PublicationMutation) (RecordedEvent, error)
	PendingDispatch(context.Context, int) ([]DispatchRef, error)
	MarkDispatched(context.Context, DispatchRef, string) error
}

// HashJSON is the service's versioned Go canonical encoding, not the Python catalog encoding.
func HashJSON(v any) (string, error) {
	raw, e := json.Marshal(v)
	if e != nil || len(raw) > MaxPayload {
		return "", ErrInvalid
	}
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:]), nil
}
func exactJSON(a, b any) bool {
	x, e := json.Marshal(a)
	if e != nil {
		return false
	}
	y, e := json.Marshal(b)
	return e == nil && string(x) == string(y)
}
func copyValue[T any](v T) (T, error) {
	var result T
	raw, e := json.Marshal(v)
	if e != nil || len(raw) > MaxPayload {
		return result, ErrInvalid
	}
	if json.Unmarshal(raw, &result) != nil {
		return result, ErrInvalid
	}
	return result, nil
}
