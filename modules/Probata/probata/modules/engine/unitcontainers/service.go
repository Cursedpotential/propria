// Package unitcontainers implements fresh-build enrollment and classification overlay for intake-probata-rebuild.
// Inputs: existing raw_duck.source_placement_units permanent IDs and explicit caller/config rebuild identifier.
// Outputs: enrolled unit containers with independent semantic classification; listing with exact filters and pagination.
// Effects: enrollment writes to overlay table only; listing reads enrolled + current_unit; never auto-imports legacy rows.
// Contract authority: Case Vault v1.1.1 ZIP SHA-256 0600edd27011cdf8b878b198ddba2fa376c9e88754f430f315a7905684c8f518; G01-G07 frozen 2026-10-11.
package unitcontainers

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"strconv"
)

// Service exposes enrollment and listing operations backed by a Catalog implementation.
// Inputs: injected Catalog; outputs: validated operations. Effects: catalog I/O only; choose for Activities and API handlers.
type Service struct {
	catalog Catalog
}

// NewService validates the catalog dependency without connecting to external services.
// Inputs: injected catalog; outputs: service or configuration error. Effects: none; choose before registering Activities or routes.
func NewService(c Catalog) (*Service, error) {
	if c == nil {
		return nil, errors.New("unitcontainers service requires a non-nil catalog")
	}
	return &Service{catalog: c}, nil
}

// EnrollUnitContainer enrolls one source placement unit into the fresh rebuild with explicit classification.
// Inputs: stable unit_id, classification fields, expected revisions for CAS.
// Outputs: enrolled container or conflict if classification changed or revision stale.
// Effects: insert on first enrollment; exact replay returns same row; changed classification or stale revision conflicts.
// Choose before any listing; parent wires rebuild_id from caller/config (constant RebuildID).
func (s *Service) EnrollUnitContainer(ctx context.Context, input EnrollmentInput) (EnrolledContainer, error) {
	if input.UnitID == "" {
		return EnrolledContainer{}, ErrInvalid
	}
	if input.ExpectedRevision == 0 || input.ExpectedMemberRevision == 0 {
		return EnrolledContainer{}, ErrInvalid
	}
	// Limit classification field lengths
	if len(input.SemanticDomain) > 256 || len(input.SourceType) > 256 ||
		len(input.DeviceID) > 256 || len(input.AccountID) > 256 || len(input.OwnerPerspective) > 256 {
		return EnrolledContainer{}, ErrInvalid
	}
	return s.catalog.EnrollUnitContainer(ctx, input)
}

// ListUnitContainers returns a bounded deterministic keyset page of enrolled units for the rebuild.
// Inputs: rebuild_id constant, exact-match filters, after cursor, limit 1..200.
// Outputs: page with items and next_cursor; placement_state derived from current_unit final_home; processing_state always "unprocessed".
// Effects: read-only; unknown query parameters must fail validation; nil catalog returns ErrUnavailable.
func (s *Service) ListUnitContainers(ctx context.Context, rebuildID string, filters ListFilters) (ListResult, error) {
	if rebuildID != RebuildID {
		return ListResult{}, ErrInvalid
	}
	if filters.Limit < 1 || filters.Limit > 200 {
		return ListResult{}, ErrInvalid
	}
	// Validate after cursor if provided (must be valid base64)
	if filters.AfterCursor != "" {
		if _, err := base64.StdEncoding.DecodeString(filters.AfterCursor); err != nil {
			return ListResult{}, ErrInvalid
		}
	}
	// Validate classification field lengths
	if len(filters.SemanticDomain) > 256 || len(filters.SourceType) > 256 ||
		len(filters.DeviceID) > 256 || len(filters.AccountID) > 256 || len(filters.OwnerPerspective) > 256 {
		return ListResult{}, ErrInvalid
	}
	return s.catalog.ListUnitContainers(ctx, rebuildID, filters)
}

// decodeCursor decodes a base64(std) cursor to unit_id; returns empty string if cursor is empty.
// Inputs: base64 cursor; outputs: unit_id or error. Effects: none; choose for internal cursor handling.
func decodeCursor(cursor string) (string, error) {
	if cursor == "" {
		return "", nil
	}
	b, err := base64.StdEncoding.DecodeString(cursor)
	if err != nil {
		return "", fmt.Errorf("%w: invalid cursor encoding", ErrInvalid)
	}
	return string(b), nil
}

// encodeCursor encodes a unit_id to base64(std) cursor.
// Inputs: unit_id; outputs: base64 cursor. Effects: none; choose for next_cursor generation.
func encodeCursor(unitID string) string {
	return base64.StdEncoding.EncodeToString([]byte(unitID))
}

// revisionToString converts uint64 to decimal string for browser-safe JSON serialization.
// Inputs: uint64 revision; outputs: decimal string. Effects: none; choose for all revision outputs.
func revisionToString(v uint64) string {
	return strconv.FormatUint(v, 10)
}
