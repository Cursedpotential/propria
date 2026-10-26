package collectionreview

import (
	"errors"
	"reflect"
	"regexp"
)

// MemberKind explicitly selects the independently issued document or native review identity domain.
// Inputs/outputs: wire discriminator. Effects: none; empty means legacy document only, never inferred from IDs.
type MemberKind string

const (
	MemberDocument MemberKind = "document"
	MemberNativeAI MemberKind = "native_ai"
)

// ErrNativeResultUnavailable keeps membership from authorizing an unwired native result/graph producer.
// Inputs: attempted native result binding. Outputs: fixed error. Effects: none.
var ErrNativeResultUnavailable = errors.New("native collection result association unavailable")
var memberSHA = regexp.MustCompile(`^[0-9a-f]{64}$`)

// NativeContributor preserves every source-specific association resolved from an issued native revision.
// Inputs/outputs: registered UUID/receipt plus opaque native locator and component digest. Effects: none; no body.
type NativeContributor struct {
	SourceVersionID        string `json:"source_version_id"`
	RegistrationReceiptRef string `json:"registration_receipt_ref"`
	SourceLabel            string `json:"source_label"`
	NativeLocator          string `json:"native_locator"`
	ComponentSHA256        string `json:"component_sha256"`
}

// NativeMember binds an exact issued review observation and all contributors without a singular source anchor.
// Inputs/outputs: server-resolved metadata. Effects: none; observation digest pins full existing native mappings.
type NativeMember struct {
	ObservationSHA256 string              `json:"observation_sha256"`
	Contributors      []NativeContributor `json:"contributors"`
}

// validateNativeMember rejects mixed identity domains and malformed contributor metadata.
// Inputs: resolved member. Outputs: error. Effects: none; actual SQL/source authority is checked by the store.
func validateNativeMember(m Member) error {
	if !validID(m.UnitID) || m.UnitRevision < 1 || m.Native == nil || !memberSHA.MatchString(m.Native.ObservationSHA256) || len(m.Native.Contributors) < 1 || len(m.Native.Contributors) > 64 {
		return ErrInvalid
	}
	if m.SourceRef != "" || m.SourceVersionRef != "" || m.SourceVersionID != "" || m.Generation != "" || m.SupportRef != "" {
		return ErrInvalid
	}
	seen := map[string]bool{}
	for _, c := range m.Native.Contributors {
		key := c.SourceLabel + "\x00" + c.NativeLocator
		if seen[key] || !validID(c.SourceVersionID) || !validID(c.RegistrationReceiptRef) || !bounded(c.SourceLabel, 300) || !bounded(c.NativeLocator, 2048) || !memberSHA.MatchString(c.ComponentSHA256) {
			return ErrInvalid
		}
		seen[key] = true
	}
	return nil
}

// ValidateMembershipSelection requires an explicit supported kind and exact issued revision.
// Inputs: selector only. Outputs: error. Effects: none; native selectors cannot carry a document workflow handle.
func ValidateMembershipSelection(s Selection) error {
	if !validID(s.UnitID) || s.UnitRevision < 1 {
		return ErrInvalid
	}
	switch s.Kind {
	case "", MemberDocument:
		if !bounded(s.SourceHandle, 512) {
			return ErrInvalid
		}
	case MemberNativeAI:
		if s.SourceHandle != "" {
			return ErrInvalid
		}
	default:
		return ErrInvalid
	}
	return nil
}

// EqualMember compares exact resolved metadata including native contributors while retaining legacy document equality.
// Inputs: two members. Outputs: equality. Effects: none; it does not normalize kinds, IDs or revisions.
func EqualMember(a, b Member) bool { return reflect.DeepEqual(a, b) }
