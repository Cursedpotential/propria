package collectionreview

import (
	"context"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"time"
)

// MembershipRequest selects the complete desired member snapshot under an authenticated server scope.
// Inputs: exact collection expectation and typed issued-unit selectors. Outputs: worker request, no source bodies.
// Effects: none; omission excludes only in the new revision and leaves every historical snapshot intact.
type MembershipRequest struct {
	Scope            Scope       `json:"scope"`
	CollectionID     string      `json:"collection_id"`
	ExpectedRevision Revision    `json:"expected_revision"`
	IdempotencyKey   string      `json:"idempotency_key"`
	Title            string      `json:"title"`
	Selections       []Selection `json:"selections"`
}

// MembershipActivity resolves every selected domain before invoking the existing collection revision store.
// Inputs: configured registry and mixed resolver. Outputs: optional review metadata. Effects: bounded metadata I/O.
// This worker-only adapter adds no shared Activity registration, HTTP route or result/graph authority.
type MembershipActivity struct {
	Registry Registry
	Resolver MembershipResolver
}

// Apply persists one complete mixed membership revision, preserving the existing CAS/replay and omission semantics.
// Inputs: server-authenticated scope, explicit selectors and key. Outputs: immutable snapshot. Effects: metadata only.
func (a *MembershipActivity) Apply(ctx context.Context, in MembershipRequest) (Snapshot, error) {
	var zero Snapshot
	if a.Registry == nil || a.Resolver == nil {
		return zero, ErrUnavailable
	}
	c := Change{CollectionID: in.CollectionID, ExpectedRevision: in.ExpectedRevision, IdempotencyKey: in.IdempotencyKey, Title: in.Title}
	if ValidateScope(in.Scope) != nil || ValidateChange(c) != nil || len(in.Selections) > 200 {
		return zero, ErrInvalid
	}
	if e := caseidentity.RequireCanonicalWrite(in.Scope.OperatingMode); e != nil {
		return zero, e
	}
	for _, s := range in.Selections {
		if e := ValidateMembershipSelection(s); e != nil {
			return zero, e
		}
	}
	ctx, cancel := context.WithTimeout(ctx, 2*time.Minute)
	defer cancel()
	members, e := a.Resolver.ResolveMembers(ctx, in.Scope, in.Selections)
	if e != nil {
		return zero, e
	}
	if len(members) != len(in.Selections) || ValidateMembers(members) != nil {
		return zero, ErrConflict
	}
	for i, m := range members {
		s := in.Selections[i]
		if m.UnitID != s.UnitID || m.UnitRevision != s.UnitRevision || m.Kind != s.Kind {
			return zero, ErrConflict
		}
	}
	c.Members = members
	return a.Registry.Append(ctx, in.Scope, c)
}
