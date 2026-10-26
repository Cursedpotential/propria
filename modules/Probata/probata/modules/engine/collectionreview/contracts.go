// Package collectionreview binds optional context review to immutable collection membership.
// Inputs: authenticated scope and existing source/result references. Outputs: metadata snapshots.
// Effects: delegated registry I/O only; choose after context storage, never as an ingestion gate.
package collectionreview

import (
	"context"
	"encoding/json"
	"errors"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/google/uuid"
)

var (
	ErrInvalid     = errors.New("invalid collection request")
	ErrNotFound    = errors.New("collection revision or result not found")
	ErrConflict    = errors.New("collection revision or replay conflict")
	ErrUnavailable = errors.New("collection registry unavailable")
)

// Scope carries identity from the authenticated server boundary, never JSON actor fields.
// Inputs: trusted actor and fresh canonical case IDs. Outputs: owner scope. Effects: none.
type Scope struct {
	OperatingMode   caseidentity.Mode `json:"operating_mode"`
	ActorSubjectUID string            `json:"actor_subject_uid"`
	MatterID        string            `json:"matter_id"`
	CourtCaseID     string            `json:"court_case_id"`
}

// Member retains an existing unit and exact source generation independently of collection identity.
// Inputs: source-authority resolved references. Outputs: immutable metadata. Effects: none.
type Member struct {
	UnitID           string        `json:"unit_id"`
	UnitRevision     Revision      `json:"unit_revision"`
	SourceRef        string        `json:"source_ref"`
	SourceVersionRef string        `json:"source_version_ref"`
	SourceVersionID  string        `json:"source_version_id"`
	Generation       string        `json:"generation"`
	SupportRef       string        `json:"support_ref"`
	Kind             MemberKind    `json:"kind,omitempty"`
	Native           *NativeMember `json:"native,omitempty"`
}

// Selection identifies an actor-owned source handle and native unit for authoritative resolution.
// Inputs: existing opaque handle/unit. Outputs: selector only, not proof. Effects: none.
type Selection struct {
	SourceHandle string     `json:"source_handle"`
	UnitID       string     `json:"unit_id"`
	UnitRevision Revision   `json:"unit_revision"`
	Kind         MemberKind `json:"kind,omitempty"`
}

// MembershipResolver verifies selected source ownership and opens exact native unit metadata.
// Inputs: authenticated scope and bounded selections. Outputs: existing references. Effects: source reads.
// Choose before registry writes; syntactically valid caller references are not authority.
type MembershipResolver interface {
	ResolveMembers(context.Context, Scope, []Selection) ([]Member, error)
}

// Snapshot is one immutable collection membership revision with a stable collection identity.
// Inputs: persisted metadata. Outputs: bounded review context. Effects: none; use exact Revision on reopen.
type Snapshot struct {
	CollectionID string    `json:"collection_id"`
	Revision     Revision  `json:"revision"`
	Title        string    `json:"title"`
	Members      []Member  `json:"members"`
	CreatedAt    time.Time `json:"created_at"`
}

// Change declares an explicit new collection or compare-and-swap membership revision.
// Inputs: expected revision, key and resolved members. Outputs: registry command. Effects: none.
// Empty CollectionID with ExpectedRevision zero creates a new domain identity; no source IDs are minted.
type Change struct {
	CollectionID     string   `json:"collection_id"`
	ExpectedRevision Revision `json:"expected_revision"`
	IdempotencyKey   string   `json:"-"`
	Title            string   `json:"title"`
	Members          []Member `json:"members"`
}

// ResultBinding registers an actual retained producer receipt against exact collection membership.
// Inputs: trusted producer references, original support and profile. Outputs: immutable metadata.
// Effects: none; never use caller-provided file paths as authorized result registration.
type ResultBinding struct {
	CollectionID       string                `json:"collection_id"`
	CollectionRevision Revision              `json:"collection_revision"`
	ResultRef          string                `json:"result_ref"`
	ResultVersion      string                `json:"result_version"`
	Profile            string                `json:"profile"`
	SHA256             string                `json:"sha256"`
	Bytes              int64                 `json:"bytes"`
	Generation         string                `json:"generation"`
	SupportRef         string                `json:"support_ref"`
	Extractor          string                `json:"extractor"`
	ExtractorVersion   string                `json:"extractor_version"`
	ToolRevision       string                `json:"tool_revision"`
	RequestID          string                `json:"request_id"`
	Members            []Member              `json:"members"`
	Native             *NativeResultMetadata `json:"native,omitempty"`
}

// ResultSelection selects a previously registered immutable result, not an arbitrary URI to open.
// Inputs: collection revision and result identity. Outputs: bounded lookup. Effects: none.
type ResultSelection struct {
	CollectionID       string   `json:"collection_id"`
	CollectionRevision Revision `json:"collection_revision"`
	ResultRef          string   `json:"result_ref"`
	ResultVersion      string   `json:"result_version"`
}

// Registry persists metadata only and restricts all lookups to the authenticated owner and case.
// Inputs: trusted scope and explicit revisions. Outputs: cold-readable records. Effects: database I/O.
type Registry interface {
	Append(context.Context, Scope, Change) (Snapshot, error)
	Read(context.Context, Scope, string, Revision) (Snapshot, error)
	RegisterResult(context.Context, Scope, ResultBinding) error
	ResolveResult(context.Context, Scope, ResultSelection) (ResultBinding, error)
}

// ValidateScope rejects substitute cases and missing actor bindings without resolving source ownership.
// Inputs: trusted scope. Output: error. Effects: none; use at every registry/worker boundary.
func ValidateScope(s Scope) error {
	if (s.OperatingMode != caseidentity.ModeLive && s.OperatingMode != caseidentity.ModeDev) || !bounded(s.ActorSubjectUID, 512) || s.MatterID != caseidentity.AuthoritativeMatterID || s.CourtCaseID != caseidentity.AuthoritativeCourtCaseID {
		return ErrInvalid
	}
	return nil
}

// ValidateChange bounds one metadata revision and disallows duplicate member identities.
// Inputs: change. Output: error. Effects: none; source authority must already resolve members.
func ValidateChange(c Change) error {
	if c.ExpectedRevision < 0 || !bounded(c.IdempotencyKey, 200) || !bounded(c.Title, 300) || len(c.Members) > 200 {
		return ErrInvalid
	}
	if c.CollectionID == "" {
		if c.ExpectedRevision != 0 {
			return ErrInvalid
		}
	} else if !validID(c.CollectionID) || c.ExpectedRevision < 1 {
		return ErrInvalid
	}
	for _, m := range c.Members {
		if m.Kind == MemberNativeAI {
			raw, e := json.Marshal(c.Members)
			if e != nil || len(raw) > 1<<20 {
				return ErrInvalid
			}
			break
		}
	}
	return ValidateMembers(c.Members)
}

// ValidateMembers checks bounded exact references without imposing custody hashes on context sources.
// Inputs: resolved members. Output: error. Effects: none; empty collection membership is legitimate.
func ValidateMembers(members []Member) error {
	seen := map[string]bool{}
	if len(members) > 200 {
		return ErrInvalid
	}
	for _, m := range members {
		if m.Kind == MemberNativeAI {
			if validateNativeMember(m) != nil {
				return ErrInvalid
			}
			key := "native_ai\x00" + m.UnitID
			if seen[key] {
				return ErrInvalid
			}
			seen[key] = true
			continue
		}
		if (m.Kind != "" && m.Kind != MemberDocument) || m.Native != nil {
			return ErrInvalid
		}
		if !bounded(m.UnitID, 300) || m.UnitRevision < 1 || !bounded(m.SourceRef, 2048) || !bounded(m.SourceVersionRef, 2048) || !validID(m.SourceVersionID) || (m.Generation != "" && !bounded(m.Generation, 4096)) || (m.SupportRef != "" && !bounded(m.SupportRef, 4096)) {
			return ErrInvalid
		}
		key := m.SourceVersionRef + "\x00" + m.UnitID
		if seen[key] {
			return ErrInvalid
		}
		seen[key] = true
	}
	return nil
}

// ValidateResult checks an exact external result receipt and bounded member subset.
// Inputs: receipt. Output: error. Effects: none; integrity applies to optional analysis, not intake.
func ValidateResult(r ResultBinding) error {
	for _, m := range r.Members {
		if m.Kind == MemberNativeAI || m.Native != nil {
			return ErrNativeResultUnavailable
		}
	}
	if !validID(r.CollectionID) || r.CollectionRevision < 1 || r.Bytes < 1 || r.Bytes > 32<<20 || len(r.SHA256) != 64 || len(r.Members) == 0 {
		return ErrInvalid
	}
	for _, v := range r.SHA256 {
		if !(v >= '0' && v <= '9' || v >= 'a' && v <= 'f') {
			return ErrInvalid
		}
	}
	for _, v := range []string{r.ResultRef, r.ResultVersion, r.Profile, r.Generation, r.SupportRef, r.Extractor, r.ExtractorVersion, r.ToolRevision, r.RequestID} {
		if !bounded(v, 2048) {
			return ErrInvalid
		}
	}
	return ValidateMembers(r.Members)
}

// ValidSelection rejects unbounded or implicit-current result lookups.
// Inputs: explicit selection. Output: validity. Effects: none; use before registry I/O.
func ValidSelection(s ResultSelection) bool {
	return validID(s.CollectionID) && s.CollectionRevision > 0 && bounded(s.ResultRef, 2048) && bounded(s.ResultVersion, 2048)
}

// validID recognizes explicit nonzero UUID collection-domain identities only.
// Inputs: ID. Output: bool. Effects: none; does not mint case/source/result identities.
func validID(s string) bool {
	id, e := uuid.Parse(s)
	return e == nil && id != uuid.Nil && id.String() == s
}

// bounded checks metadata scalars without interpreting paths or identities.
// Inputs: string/byte ceiling. Output: bool. Effects: none; choose at serialized boundaries.
func bounded(s string, n int) bool {
	return len(s) > 0 && len(s) <= n && strings.TrimSpace(s) == s && !strings.ContainsAny(s, "\x00\r\n")
}

// Revision keeps exact int64 revisions as canonical decimal strings across JSON runtimes.
// Inputs: database revision. Outputs: lossless string wire representation. Effects: none.
// Zero is permitted only for a creation expectation; snapshot/selection validators require positive values.
type Revision int64

// MarshalJSON encodes revisions without browser floating-point conversion.
// Inputs: nonnegative revision. Outputs: quoted canonical decimal/error. Effects: none.
func (r Revision) MarshalJSON() ([]byte, error) {
	if r < 0 {
		return nil, ErrInvalid
	}
	return []byte(strconv.Quote(strconv.FormatInt(int64(r), 10))), nil
}

// UnmarshalJSON rejects numeric tokens, leading zeros, signs, escapes and overflow.
// Inputs: canonical quoted decimal. Outputs: exact revision/error. Effects: receiver assignment only.
func (r *Revision) UnmarshalJSON(raw []byte) error {
	if len(raw) < 3 || raw[0] != '"' || raw[len(raw)-1] != '"' {
		return ErrInvalid
	}
	s := string(raw[1 : len(raw)-1])
	if len(s) > 1 && s[0] == '0' {
		return ErrInvalid
	}
	for _, c := range s {
		if c < '0' || c > '9' {
			return ErrInvalid
		}
	}
	v, e := strconv.ParseInt(s, 10, 64)
	if e != nil {
		return ErrInvalid
	}
	*r = Revision(v)
	return nil
}
