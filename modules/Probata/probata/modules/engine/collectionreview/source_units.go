// Package collectionreview also defines the separately registered source-unit identity domain.
// Inputs: authenticated scope and actual registration references. Outputs: immutable unit revisions.
// Effects: delegated metadata I/O only; source-unit registration does not wait for extraction completion.
package collectionreview

import (
	"context"
	"errors"
	"strings"
	"time"
)

// SourceRegistration carries references read from actor-owned workflow progress and checked against registration receipts.
// Inputs: original workflow, registered source/version, and successful registration receipt. Outputs: source binding.
// Effects: none; the persistence adapter must verify every coordinate against context source tables.
type SourceRegistration struct {
	SourceWorkflowID       string
	SourceRef              string
	SourceVersionRef       string
	RegistrationReceiptRef string
}

// SourceUnitPins carries producer references recovered from trusted workflow progress, when available.
// Inputs: actual generation and retained decoded BodyRef support, or empty values before producers complete.
// Outputs: revision pins. Effects: none; caller JSON must never populate these fields.
type SourceUnitPins struct {
	Generation string
	SupportRef string
}

// SourceUnit is one explicitly minted logical unit identity linked to an actual source registration.
// Inputs: persisted metadata. Outputs: stable unit and exact immutable revision. Effects: none.
type SourceUnit struct {
	UnitID                 string    `json:"unit_id"`
	Revision               Revision  `json:"unit_revision"`
	SourceWorkflowID       string    `json:"source_workflow_id"`
	SourceRef              string    `json:"source_ref"`
	SourceVersionRef       string    `json:"source_version_ref"`
	SourceVersionID        string    `json:"source_version_id"`
	RegistrationReceiptRef string    `json:"registration_receipt_ref"`
	DeclaredFormat         string    `json:"declared_format"`
	Generation             string    `json:"generation,omitempty"`
	SupportRef             string    `json:"support_ref,omitempty"`
	CreatedAt              time.Time `json:"created_at"`
}

// SourceUnitStore creates/revises and reads source-unit identities independently of collection membership.
// Inputs: trusted scope, verified registration, expected revision, key and workflow-derived pins. Outputs: exact unit revision.
// Effects: append-only metadata writes/reads; never changes historical source or producer rows.
type SourceUnitStore interface {
	EnsureSourceUnit(context.Context, Scope, SourceRegistration, Revision, string, SourceUnitPins) (SourceUnit, error)
	ReadSourceUnit(context.Context, Scope, string, Revision) (SourceUnit, error)
}

// ValidateSourceRegistration bounds exact registration references before persistence or selection.
// Inputs: workflow and registration references. Outputs: error or nil. Effects: none; database checks remain authoritative.
func ValidateSourceRegistration(r SourceRegistration) error {
	if !validID(r.SourceVersionRef) || !validID(r.RegistrationReceiptRef) {
		return ErrUnsupportedSourceUnit
	}
	for _, v := range []string{r.SourceWorkflowID, r.SourceRef, r.SourceVersionRef, r.RegistrationReceiptRef} {
		if !bounded(v, 2048) {
			return ErrInvalid
		}
	}
	return nil
}

// ValidateSourceUnitRequest checks append-only revision coordinates and producer pins.
// Inputs: expected revision, request key and verified pins. Outputs: error or nil. Effects: none.
func ValidateSourceUnitRequest(expected Revision, key string, pins SourceUnitPins) error {
	if expected < 0 || !bounded(key, 200) || (pins.Generation != "" && !bounded(pins.Generation, 4096)) || (pins.SupportRef != "" && !bounded(pins.SupportRef, 4096)) {
		return ErrInvalid
	}
	return nil
}

// ValidateSourceUnit validates a cold-readable persisted revision without requiring completed extraction.
// Inputs: unit. Outputs: error or nil. Effects: none; empty generation/support mean explicitly pending producers.
func ValidateSourceUnit(u SourceUnit) error {
	if !validID(u.UnitID) || u.Revision < 1 || u.SourceVersionID != u.SourceVersionRef || ValidateSourceRegistration(SourceRegistration{u.SourceWorkflowID, u.SourceRef, u.SourceVersionRef, u.RegistrationReceiptRef}) != nil || (u.DeclaredFormat != "plain_text" && u.DeclaredFormat != "markdown") || (u.Generation != "" && !bounded(u.Generation, 4096)) || (u.SupportRef != "" && !bounded(u.SupportRef, 4096)) || u.CreatedAt.IsZero() {
		return ErrInvalid
	}
	return nil
}

// Member returns a verified unit revision's exact collection membership without minting a source version.
// Inputs: database-verified unit. Outputs: member with explicit registered UUID anchor. Effects: none.
func (u SourceUnit) Member() Member {
	return Member{UnitID: u.UnitID, UnitRevision: u.Revision, SourceRef: u.SourceRef, SourceVersionRef: u.SourceVersionRef, SourceVersionID: u.SourceVersionID, Generation: u.Generation, SupportRef: u.SupportRef}
}

// SameSourceUnitPins compares producer coordinates without treating absence as completion.
// Inputs: two immutable pin sets. Outputs: equality. Effects: none; callers may replay an exact ensure safely.
func SameSourceUnitPins(a, b SourceUnitPins) bool {
	return a.Generation == b.Generation && a.SupportRef == b.SupportRef
}

// ErrUnsupportedSourceUnit marks a source that is not an explicitly registered plain-text document.
// Inputs: source classification failure. Outputs: stable non-disclosing error. Effects: none.
var ErrUnsupportedSourceUnit = errors.New("source is not a supported registered document")

// NormalizeSourceWorkflow chooses the original registered workflow from trusted progress, retaining the handle only as lookup input.
// Inputs: opaque workflow handle and workflow-reported original ID. Outputs: bounded original ID/error. Effects: none.
func NormalizeSourceWorkflow(handle, original string) (string, error) {
	if strings.TrimSpace(handle) == "" || len(handle) > 512 {
		return "", ErrInvalid
	}
	if original == "" {
		original = handle
	}
	if !bounded(original, 512) {
		return "", ErrInvalid
	}
	return original, nil
}
