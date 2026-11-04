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
	"strings"
	"testing"
)

// testCatalog is an in-memory catalog for service logic tests.
// Inputs: controlled enrollment/listing responses. Outputs: assertions. Effects: process memory only.
type testCatalog struct {
	enrollments map[string]EnrolledContainer // key: rebuildID|unitID
	listItems   []ListItem
	listErr     error
	enrollErr   error
	lastEnroll  EnrollmentInput
	lastList    ListFilters
}

func (c *testCatalog) EnrollUnitContainer(ctx context.Context, input EnrollmentInput) (EnrolledContainer, error) {
	c.lastEnroll = input
	if c.enrollErr != nil {
		return EnrolledContainer{}, c.enrollErr
	}
	key := RebuildID + "|" + input.UnitID
	if existing, ok := c.enrollments[key]; ok {
		// Idempotent replay check
		if existing.SemanticDomain == input.SemanticDomain &&
			existing.SourceType == input.SourceType &&
			existing.DeviceID == input.DeviceID &&
			existing.AccountID == input.AccountID &&
			existing.OwnerPerspective == input.OwnerPerspective &&
			existing.EnrolledRevision == input.ExpectedRevision &&
			existing.EnrolledMemberRevision == input.ExpectedMemberRevision {
			return existing, nil
		}
		return EnrolledContainer{}, ErrConflict
	}
	enrolled := EnrolledContainer{
		UnitID:                 input.UnitID,
		SemanticDomain:         input.SemanticDomain,
		SourceType:             input.SourceType,
		DeviceID:               input.DeviceID,
		AccountID:              input.AccountID,
		OwnerPerspective:       input.OwnerPerspective,
		EnrolledRevision:       input.ExpectedRevision,
		EnrolledMemberRevision: input.ExpectedMemberRevision,
		EnrolledAt:             "2026-10-29T00:00:00Z",
	}
	c.enrollments[key] = enrolled
	return enrolled, nil
}

func (c *testCatalog) ListUnitContainers(ctx context.Context, rebuildID string, filters ListFilters) (ListResult, error) {
	c.lastList = filters
	if c.listErr != nil {
		return ListResult{}, c.listErr
	}
	// Simple filter matching for test
	var filtered []ListItem
	for _, item := range c.listItems {
		if filters.SemanticDomain != "" && item.SemanticDomain != filters.SemanticDomain {
			continue
		}
		if filters.SourceType != "" && item.SourceType != filters.SourceType {
			continue
		}
		if filters.DeviceID != "" && item.DeviceID != filters.DeviceID {
			continue
		}
		if filters.AccountID != "" && item.AccountID != filters.AccountID {
			continue
		}
		if filters.OwnerPerspective != "" && item.OwnerPerspective != filters.OwnerPerspective {
			continue
		}
		if filters.AfterCursor != "" {
			afterID, _ := decodeCursor(filters.AfterCursor)
			if item.UnitID <= afterID {
				continue
			}
		}
		filtered = append(filtered, item)
	}
	// Pagination
	limit := filters.Limit
	if limit == 0 {
		limit = 50
	}
	nextCursor := ""
	if len(filtered) > limit {
		nextCursor = encodeCursor(filtered[limit-1].UnitID)
		filtered = filtered[:limit]
	}
	return ListResult{RebuildID: rebuildID, Items: filtered, NextCursor: nextCursor}, nil
}

func TestServiceEnrollUnitContainer(t *testing.T) {
	ctx := context.Background()
	cat := &testCatalog{enrollments: make(map[string]EnrolledContainer)}
	svc, err := NewService(cat)
	if err != nil {
		t.Fatal(err)
	}

	// Valid enrollment
	input := EnrollmentInput{
		UnitID:                 "unit-1",
		SemanticDomain:         "communication",
		SourceType:             "sms",
		DeviceID:               "device-a",
		AccountID:              "account-1",
		OwnerPerspective:       "first-party",
		ExpectedRevision:       1,
		ExpectedMemberRevision: 1,
	}
	enrolled, err := svc.EnrollUnitContainer(ctx, input)
	if err != nil {
		t.Fatalf("enroll failed: %v", err)
	}
	if enrolled.UnitID != "unit-1" || enrolled.EnrolledRevision != 1 {
		t.Fatalf("unexpected enrolled: %+v", enrolled)
	}

	// Idempotent replay returns same row
	enrolled2, err := svc.EnrollUnitContainer(ctx, input)
	if err != nil {
		t.Fatalf("idempotent replay failed: %v", err)
	}
	if enrolled2.EnrolledRevision != enrolled.EnrolledRevision {
		t.Fatalf("idempotent replay changed revision")
	}

	// Changed classification conflicts
	input2 := input
	input2.SemanticDomain = "different"
	_, err = svc.EnrollUnitContainer(ctx, input2)
	if !errors.Is(err, ErrConflict) {
		t.Fatalf("expected conflict on changed classification: %v", err)
	}

	// Stale revision conflicts
	input3 := input
	input3.ExpectedRevision = 999
	_, err = svc.EnrollUnitContainer(ctx, input3)
	if !errors.Is(err, ErrConflict) {
		t.Fatalf("expected conflict on stale revision: %v", err)
	}

	// Missing unit_id fails
	_, err = svc.EnrollUnitContainer(ctx, EnrollmentInput{ExpectedRevision: 1, ExpectedMemberRevision: 1})
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected invalid for missing unit_id: %v", err)
	}

	// Zero revision fails
	_, err = svc.EnrollUnitContainer(ctx, EnrollmentInput{UnitID: "u", ExpectedRevision: 0, ExpectedMemberRevision: 1})
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected invalid for zero revision: %v", err)
	}
}

func TestServiceListUnitContainers(t *testing.T) {
	ctx := context.Background()
	cat := &testCatalog{
		listItems: []ListItem{
			{UnitID: "unit-a", Revision: "1", MemberRevision: "1", ContentVersion: "cv1", UnitSlug: "slug-a",
				SemanticDomain: "communication", SourceType: "sms", DeviceID: "dev1", AccountID: "acc1", OwnerPerspective: "first-party",
				PlacementState: "recognized", ProcessingState: "unprocessed"},
			{UnitID: "unit-b", Revision: "2", MemberRevision: "1", ContentVersion: "cv2", UnitSlug: "slug-b",
				SemanticDomain: "communication", SourceType: "email", DeviceID: "dev1", AccountID: "acc1", OwnerPerspective: "first-party",
				PlacementState: "placed", ProcessingState: "unprocessed"},
			{UnitID: "unit-c", Revision: "1", MemberRevision: "2", ContentVersion: "cv3", UnitSlug: "slug-c",
				SemanticDomain: "geospatial", SourceType: "gps", DeviceID: "dev2", AccountID: "acc2", OwnerPerspective: "second-party",
				PlacementState: "recognized", ProcessingState: "unprocessed"},
		},
	}
	svc, err := NewService(cat)
	if err != nil {
		t.Fatal(err)
	}

	// Basic list
	result, err := svc.ListUnitContainers(ctx, RebuildID, ListFilters{Limit: 10})
	if err != nil {
		t.Fatal(err)
	}
	if len(result.Items) != 3 || result.RebuildID != RebuildID {
		t.Fatalf("unexpected result: %+v", result)
	}

	// Filter by semantic_domain
	result, err = svc.ListUnitContainers(ctx, RebuildID, ListFilters{SemanticDomain: "geospatial", Limit: 10})
	if err != nil {
		t.Fatal(err)
	}
	if len(result.Items) != 1 || result.Items[0].UnitID != "unit-c" {
		t.Fatalf("filter failed: %+v", result)
	}

	// Filter by source_type
	result, err = svc.ListUnitContainers(ctx, RebuildID, ListFilters{SourceType: "sms", Limit: 10})
	if err != nil {
		t.Fatal(err)
	}
	if len(result.Items) != 1 || result.Items[0].UnitID != "unit-a" {
		t.Fatalf("source_type filter failed: %+v", result)
	}

	// Pagination with cursor
	result, err = svc.ListUnitContainers(ctx, RebuildID, ListFilters{Limit: 1})
	if err != nil {
		t.Fatal(err)
	}
	if len(result.Items) != 1 || result.Items[0].UnitID != "unit-a" || result.NextCursor == "" {
		t.Fatalf("first page failed: %+v", result)
	}
	result2, err := svc.ListUnitContainers(ctx, RebuildID, ListFilters{Limit: 1, AfterCursor: result.NextCursor})
	if err != nil {
		t.Fatal(err)
	}
	if len(result2.Items) != 1 || result2.Items[0].UnitID != "unit-b" {
		t.Fatalf("second page failed: %+v", result2)
	}

	// Invalid rebuild_id fails
	_, err = svc.ListUnitContainers(ctx, "wrong-rebuild", ListFilters{Limit: 10})
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected invalid for wrong rebuild_id: %v", err)
	}

	// Invalid limit fails
	_, err = svc.ListUnitContainers(ctx, RebuildID, ListFilters{Limit: 0})
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected invalid for limit 0: %v", err)
	}
	_, err = svc.ListUnitContainers(ctx, RebuildID, ListFilters{Limit: 201})
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected invalid for limit >200: %v", err)
	}

	// Invalid cursor fails
	_, err = svc.ListUnitContainers(ctx, RebuildID, ListFilters{Limit: 10, AfterCursor: "not-base64!"})
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected invalid for bad cursor: %v", err)
	}

	// Nil catalog fails
	_, err = ListUnitContainers(ctx, nil, RebuildID, ListFilters{Limit: 10})
	if !errors.Is(err, ErrUnavailable) {
		t.Fatalf("expected unavailable for nil catalog: %v", err)
	}
	_, err = EnrollUnitContainer(ctx, nil, EnrollmentInput{UnitID: "u", ExpectedRevision: 1, ExpectedMemberRevision: 1})
	if !errors.Is(err, ErrUnavailable) {
		t.Fatalf("expected unavailable for nil catalog: %v", err)
	}
}

func TestRevisionToString(t *testing.T) {
	if revisionToString(0) != "0" {
		t.Fatal("zero revision")
	}
	if revisionToString(1) != "1" {
		t.Fatal("one revision")
	}
	if revisionToString(18446744073709551615) != "18446744073709551615" {
		t.Fatal("max uint64 revision")
	}
}

func TestEncodeDecodeCursor(t *testing.T) {
	unitID := "unit-test-123"
	cursor := encodeCursor(unitID)
	decoded, err := decodeCursor(cursor)
	if err != nil {
		t.Fatal(err)
	}
	if decoded != unitID {
		t.Fatalf("cursor roundtrip failed: %s != %s", decoded, unitID)
	}
	if _, err := decodeCursor(""); err != nil {
		t.Fatal("empty cursor should not error")
	}
	if _, err := decodeCursor("not-base64!"); err == nil {
		t.Fatal("invalid base64 should error")
	}
}

// TestListResultWireFormat checks actual JSON names, exhausted cursors and large revisions.
// Inputs: one catalog-shaped response. Outputs: independent wire assertions. Effects: memory only.
func TestListResultWireFormat(t *testing.T) {
	b, err := json.Marshal(ListResult{RebuildID: RebuildID, Items: []ListItem{{UnitID: "unit-a", Revision: "9007199254740993", MemberRevision: "1"}}})
	if err != nil {
		t.Fatal(err)
	}
	var wire map[string]json.RawMessage
	if err = json.Unmarshal(b, &wire); err != nil {
		t.Fatal(err)
	}
	if string(wire["next_cursor"]) != "null" || !strings.Contains(string(wire["items"]), `"revision":"9007199254740993"`) || !strings.Contains(string(wire["items"]), `"unit_id":"unit-a"`) {
		t.Fatalf("bad wire format: %s", b)
	}
	empty, err := json.Marshal(ListResult{RebuildID: RebuildID})
	if err != nil || !strings.Contains(string(empty), `"items":[]`) {
		t.Fatalf("bad empty page: %s %v", empty, err)
	}
}
