// Package nativereview enrolls optional native AI review metadata without changing source or catalog contracts.
// Inputs: authenticated scope and exact portable/contributor pins. Outputs: independent review-unit revisions.
// Effects: delegated read/metadata operations only; never stores source bodies or promotes evidence.
package nativereview

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/google/uuid"
	"regexp"
	"strings"
	"time"
)

// Dependency identifies an unavailable binding without including source contents.
// Inputs: fixed code. Outputs: domain error. Effects: none; enrollment must write nothing on this error.
type Dependency string

// Error returns the fixed dependency code; input receiver, output safe text, no effects.
func (d Dependency) Error() string { return string(d) }

var ErrInvalid = errors.New("invalid native review request")
var sha = regexp.MustCompile(`^[0-9a-f]{64}$`)

// Pin selects one exact portable native unit, preserving its original non-UUID domains.
// Inputs/outputs: closure and manifest/unit coordinates. Effects: none.
type Pin struct {
	Closure        string `json:"closure"`
	MasterID       string `json:"master_id"`
	Generation     int64  `json:"generation"`
	ManifestSHA256 string `json:"manifest_sha256"`
	ManifestBytes  int64  `json:"manifest_bytes"`
	NativeUnitID   string `json:"native_unit_id"`
}

// SourceSelection maps an opaque portable label to an existing original workflow for independent verification.
// Inputs/outputs: selectors only, never asserted source UUIDs. Effects: none.
type SourceSelection struct {
	SourceLabel string `json:"source_label"`
	WorkflowID  string `json:"workflow_id"`
}

// Original records actual registration/catalog coordinates recovered through authenticated authority.
// Inputs/outputs: verified original metadata; effects: none, no source body.
type Original struct {
	SourceLabel            string `json:"source_label"`
	WorkflowID             string `json:"workflow_id"`
	SourceVersionID        string `json:"source_version_id"`
	RegistrationReceiptRef string `json:"registration_receipt_ref"`
	SourceRef              string `json:"source_ref"`
	ProviderVersionID      string `json:"provider_version_id"`
	PackageRef             string `json:"package_ref"`
	SourceFormat           string `json:"source_format"`
	CatalogOperation       string `json:"catalog_operation"`
	CatalogSHA256          string `json:"catalog_sha256"`
	OriginalRef            string `json:"original_ref"`
	OriginalObjectRef      string `json:"original_object_ref"`
	OriginalObjectVersion  string `json:"original_object_version"`
	OriginalSHA256         string `json:"original_sha256"`
	OriginalBytes          int64  `json:"original_bytes"`
}

// Contribution preserves a native mapping and its exact source-specific component digest.
// Inputs/outputs: metadata from real reopen/original comparison. Effects: none; not artifact authority.
type Contribution struct {
	Mapping            json.RawMessage `json:"mapping"`
	SourceLabel        string          `json:"source_label"`
	NativeLocator      string          `json:"native_locator"`
	MappingContract    string          `json:"mapping_contract"`
	NativeValuePointer string          `json:"native_value_pointer"`
	NativeResolver     string          `json:"native_resolver"`
	ComponentSHA256    string          `json:"component_sha256"`
}

// Observation is metadata-only output of the real native inspection operation.
// Inputs/outputs: immutable source pin and all contributors. Effects: none.
type Observation struct {
	Pin           Pin            `json:"pin"`
	Originals     []Original     `json:"originals"`
	Contributions []Contribution `json:"contributions"`
}

// Snapshot names an independent native review unit and one exact immutable revision.
// Inputs/outputs: persisted metadata. Effects: none; document singular-version semantics do not apply.
type Snapshot struct {
	UnitID      string                    `json:"unit_id"`
	Revision    collectionreview.Revision `json:"unit_revision"`
	Observation Observation               `json:"observation"`
	CreatedAt   time.Time                 `json:"created_at"`
}

// Request carries authenticated scope plus selectors to the worker-only enrollment operation.
// Inputs/outputs: refs/key/expected revision only. Effects: none; no public raw registration route.
type Request struct {
	Scope            collectionreview.Scope    `json:"scope"`
	Pin              Pin                       `json:"pin"`
	Sources          []SourceSelection         `json:"sources"`
	ExpectedRevision collectionreview.Revision `json:"expected_revision"`
	IdempotencyKey   string                    `json:"idempotency_key"`
}

// StatusReader reuses the existing memo-verified context starter.
// Inputs: original workflow ID. Outputs: actual actor-owned progress. Effects: bounded Temporal reads.
type StatusReader interface {
	Status(context.Context, string) (proffer.ContextProgress, error)
}

// Store resolves actual source registration/catalog and persists verified native observations.
// Inputs: trusted scope and independently observed metadata. Outputs: exact revisions. Effects: database metadata I/O.
type Store interface {
	ResolveOriginal(context.Context, collectionreview.Scope, string, string, proffer.ContextProgress) (Original, error)
	Enroll(context.Context, collectionreview.Scope, Observation, collectionreview.Revision, string) (Snapshot, error)
	Read(context.Context, collectionreview.Scope, string, collectionreview.Revision) (Snapshot, error)
}

// Inspector opens actual portable and original files inside the worker, returning no content.
// Inputs: exact refs and verified original pins. Outputs: contribution metadata. Effects: bounded local reads.
type Inspector interface {
	Inspect(context.Context, Pin, []Original) (Observation, error)
}

// Bounded validates scalar metadata; input string/limit, output bool, no effects.
func Bounded(v string, n int) bool {
	return v != "" && len(v) <= n && strings.TrimSpace(v) == v && !strings.ContainsAny(v, "\x00\r\n")
}

// ValidUUID checks actual UUID wire form without converting opaque portable labels.
// Inputs: string. Outputs: validity. Effects: none.
func ValidUUID(v string) bool {
	u, e := uuid.Parse(v)
	return e == nil && u != uuid.Nil && u.String() == v
}

// ValidatePin bounds exact portable coordinates independently of registered source identity.
// Inputs: pin. Outputs: error. Effects: none.
func ValidatePin(p Pin) error {
	if !Bounded(p.Closure, 1024) || !Bounded(p.MasterID, 300) || !Bounded(p.NativeUnitID, 300) || p.Generation < 1 || !sha.MatchString(p.ManifestSHA256) || p.ManifestBytes < 1 || p.ManifestBytes > 16<<20 {
		return ErrInvalid
	}
	return nil
}

// ValidateObservation requires an exact, bounded contributor set with no singular-source shortcut.
// Inputs: metadata observation. Outputs: error. Effects: none; database and file checks remain authoritative.
func ValidateObservation(o Observation) error {
	if ValidatePin(o.Pin) != nil || len(o.Originals) < 1 || len(o.Originals) > 64 || len(o.Contributions) < 1 || len(o.Contributions) > 64 {
		return ErrInvalid
	}
	labels := map[string]bool{}
	used := map[string]bool{}
	seen := map[string]bool{}
	for _, s := range o.Originals {
		if labels[s.SourceLabel] || !ValidUUID(s.SourceVersionID) || !ValidUUID(s.RegistrationReceiptRef) || !sha.MatchString(s.CatalogSHA256) || !sha.MatchString(s.OriginalSHA256) || s.OriginalBytes < 1 || s.OriginalBytes > 16<<20 {
			return ErrInvalid
		}
		for _, v := range []string{s.SourceLabel, s.WorkflowID, s.SourceRef, s.CatalogOperation, s.OriginalRef, s.OriginalObjectRef, s.OriginalObjectVersion, s.SourceFormat} {
			if !Bounded(v, 2048) {
				return ErrInvalid
			}
		}
		if len(s.ProviderVersionID) > 2048 || len(s.PackageRef) > 2048 {
			return ErrInvalid
		}
		labels[s.SourceLabel] = true
	}
	for _, c := range o.Contributions {
		key := c.SourceLabel + "\x00" + c.NativeLocator
		if !labels[c.SourceLabel] || seen[key] || !Bounded(c.NativeLocator, 2048) || !sha.MatchString(c.ComponentSHA256) {
			return ErrInvalid
		}
		if c.MappingContract == "ai-master-locator/v1" {
			if c.NativeValuePointer != "/extensions/propria.native" || c.NativeResolver != "" {
				return ErrInvalid
			}
		} else if c.MappingContract == "ai-master-locator/v2" {
			if c.NativeValuePointer != "/extensions/propria.contributions" || c.NativeResolver != "source-native-value/v1" {
				return ErrInvalid
			}
		} else {
			return ErrInvalid
		}
		if validateMapping(o.Pin, c) != nil {
			return ErrInvalid
		}
		seen[key] = true
		used[c.SourceLabel] = true
	}
	if len(used) != len(labels) {
		return ErrInvalid
	}
	return nil
}

// validateMapping preserves the full existing locator JSON while refusing unrelated body-bearing fields.
// Inputs: exact pin/contribution. Outputs: validity. Effects: none; opaque IDs remain opaque.
func validateMapping(p Pin, c Contribution) error {
	var m struct {
		Contract           string  `json:"contract"`
		SourceVersionID    string  `json:"source_version_id"`
		NativeLocator      string  `json:"native_locator"`
		MasterID           string  `json:"master_id"`
		Generation         int64   `json:"generation"`
		UnitID             string  `json:"unit_id"`
		BranchID           *string `json:"branch_id"`
		NativeNodeID       *string `json:"native_node_id"`
		ConversationID     *string `json:"conversation_id"`
		NativeValuePointer string  `json:"native_value_pointer"`
		Precision          string  `json:"precision"`
		NativeResolver     string  `json:"native_resolver"`
	}
	if len(c.Mapping) > 16384 {
		return ErrInvalid
	}
	decoder := json.NewDecoder(bytes.NewReader(c.Mapping))
	decoder.DisallowUnknownFields()
	if decoder.Decode(&m) != nil {
		return ErrInvalid
	}
	if m.Contract != c.MappingContract || m.SourceVersionID != c.SourceLabel || m.NativeLocator != c.NativeLocator || m.MasterID != p.MasterID || m.Generation != p.Generation || m.UnitID != p.NativeUnitID || m.NativeValuePointer != c.NativeValuePointer || m.NativeResolver != c.NativeResolver || m.Precision != "native_component" {
		return ErrInvalid
	}
	for _, id := range []*string{m.BranchID, m.NativeNodeID, m.ConversationID} {
		if id != nil && !Bounded(*id, 300) {
			return ErrInvalid
		}
	}
	return nil
}
