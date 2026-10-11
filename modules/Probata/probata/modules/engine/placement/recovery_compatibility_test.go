package placement

import (
	"context"
	"fmt"
	"reflect"
	"testing"
)

// TestHealthyPartialCatalogCannotBorrowPublishedPlacement refuses snapshot proof when a healthy reader lacks the unit.
// Inputs: a completed synthetic placement and an empty current catalog; outputs: actionable missing-record blockers.
// Effects: fake memory reads only after setup; choose for live-empty/published-populated recovery compatibility, without loading snapshots.
func TestHealthyPartialCatalogCannotBorrowPublishedPlacement(t *testing.T) {
	s, c, p, u := fixture(t, "documents", "received.pdf")
	op := planFixture(t, s, u, "published-only-operation")
	completed, err := s.Recover(context.Background(), op.Plan.OperationID)
	if err != nil {
		t.Fatal(err)
	}
	published := clone(c.units[u.UnitID])
	c.units = map[string]Unit{}
	writes := p.writes
	_, err = s.ReadUnit(context.Background(), u.UnitID)
	assertBlock(t, err, "missing_member")
	_, err = s.Admit(context.Background(), AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ReceiptID: completed.ReceiptID, MemberIDs: []string{u.Members[0].MemberID}})
	assertBlock(t, err, "missing_member")
	if p.writes != writes || len(c.units) != 0 || published.UnitID != u.UnitID {
		t.Fatal("reader gap triggered copying, invented identity or snapshot mutation")
	}
}

// TestRetiredAliasesAndEqualCandidatesRemainUnresolved preserves legacy identity without promoting hash/size candidates.
// Inputs: one absent retired exact source and two equal synthetic alternatives; outputs: unresolved placement and unchanged member provenance.
// Effects: synthetic reads only; choose for retired intake aliases, never as an automatic reconciliation policy.
func TestRetiredAliasesAndEqualCandidatesRemainUnresolved(t *testing.T) {
	s, c, p, u := fixture(t, "sms", "sms.xml")
	original := p.objects[u.Members[0].Source]
	u.IdentityRef = "legacy-occurrence:synthetic-41"
	u.IdentityProvenance = IdentityProvenance{Kind: "legacy-occurrence", ValidationRef: "reviewed-snapshot:synthetic", Source: "b2", Scope: "synthetic-bucket", Path: "retired/intake/sms.xml", SourceID: "stable-source-41", Generation: "published-generation", OriginalUnitID: u.UnitID}
	u.Members[0].Source = Location{Provider: "b2", Bucket: "synthetic-bucket", Key: "retired/intake/sms.xml", VersionID: "old-exact-version"}
	for i := 1; i <= 2; i++ {
		candidate := Location{Provider: "b2", Bucket: "synthetic-bucket", Key: fmt.Sprintf("alternative-%d/sms.xml", i), VersionID: fmt.Sprintf("candidate-%d", i)}
		p.objects[candidate] = clone(original)
		p.latest[keyOf(candidate)] = candidate
	}
	c.units[u.UnitID] = clone(u)
	_, err := s.Plan(context.Background(), PlanRequest{OperationID: "retired-alias-review", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ExpectedRevision: u.Revision})
	assertBlock(t, err, "missing_member")
	current, err := s.ReadUnit(context.Background(), u.UnitID)
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(current, u) || p.writes != 0 || len(c.ops) != 0 {
		t.Fatal("equal candidate silently replaced an exact legacy member or certified placement")
	}
}

// TestOneRetainedPartCannotCertifySixteenPartNativePackage rejects an incomplete home and a self-consistent partial ledger claim.
// Inputs: sixteen required native parts with only part001 at the final home; outputs: missing-member and incomplete-receipt blockers.
// Effects: synthetic catalog/provider reads only; choose for partial-package compatibility, with no archive extraction or repair.
func TestOneRetainedPartCannotCertifySixteenPartNativePackage(t *testing.T) {
	paths := make([]string, 16)
	for i := range paths {
		paths[i] = fmt.Sprintf("native-export/part%03d.zip", i+1)
	}
	s, c, p, u := fixture(t, "exports", paths...)
	home := Location{Provider: "b2", Bucket: s.config.Bucket, Key: s.config.Prefix + "/exports/" + u.UnitSlug}
	pin := home
	pin.Key += "/" + u.Members[0].NativePath
	pin.VersionID = "retained-part001"
	p.objects[pin] = p.objects[u.Members[0].Source]
	p.latest[keyOf(pin)] = pin
	first := MemberResult{MemberID: u.Members[0].MemberID, Location: pin, SHA256: u.Members[0].SHA256, Bytes: u.Members[0].Bytes, Verified: true}
	u.FinalHome, u.FinalMembers = &home, []MemberResult{first}
	c.units[u.UnitID] = clone(u)
	_, err := s.Plan(context.Background(), PlanRequest{OperationID: "partial-home-review", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ExpectedRevision: u.Revision})
	assertBlock(t, err, "missing_member")
	plan := Plan{OperationID: "partial-ledger-claim", Unit: clone(u), Home: home, Fingerprint: "synthetic-fingerprint"}
	for _, m := range u.Members {
		dst := home
		dst.Key += "/" + m.NativePath
		plan.Members = append(plan.Members, PlannedMember{Member: m, Destination: dst, Retain: true})
	}
	r := Receipt{ReceiptID: "receipt:partial-ledger-claim", OperationID: plan.OperationID, Fingerprint: plan.Fingerprint, UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, Home: home, Members: []MemberResult{first}}
	c.receipts[r.ReceiptID] = r
	c.ops[plan.OperationID] = Operation{Plan: plan, State: "completed", ReceiptID: r.ReceiptID, Members: []MemberResult{first}}
	_, err = s.Admit(context.Background(), AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ReceiptID: r.ReceiptID, MemberIDs: []string{first.MemberID}})
	assertBlock(t, err, "incomplete_operation")
	if p.writes != 0 || len(c.units[u.UnitID].Members) != 16 {
		t.Fatal("required native parts were waived or recopied")
	}
}

// TestCompletedReceiptRechecksCurrentIdentityAndBoundary rejects later incompatible catalog facts without moving final sources.
// Inputs: completed receipt plus unverified identity/boundary/format/member mutations; outputs: invalid-receipt blockers.
// Effects: synthetic reads only; choose to prevent a healthy catalog or stale completed flag from bypassing current proof.
func TestCompletedReceiptRechecksCurrentIdentityAndBoundary(t *testing.T) {
	for _, change := range []string{"identity-verification", "identity", "boundary", "format", "members"} {
		t.Run(change, func(t *testing.T) {
			s, c, p, u := fixture(t, "documents", "received.pdf")
			op := planFixture(t, s, u, "completed-catalog-change")
			done, err := s.Recover(context.Background(), op.Plan.OperationID)
			if err != nil {
				t.Fatal(err)
			}
			current := c.units[u.UnitID]
			switch change {
			case "identity-verification":
				current.IdentityVerified = false
			case "identity":
				current.IdentityRef = "different-acquisition"
			case "boundary":
				current.Boundary = "atomic-package"
			case "format":
				current.PackageFormat = "changed-package-format"
			case "members":
				current.Members[0].SHA256 = digestOf([]byte("different source bytes"))
			}
			c.units[u.UnitID] = current
			writes := p.writes
			_, err = s.Admit(context.Background(), AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ReceiptID: done.ReceiptID, MemberIDs: []string{u.Members[0].MemberID}})
			assertBlock(t, err, "invalid_receipt")
			if p.writes != writes {
				t.Fatal("admission moved a retained source")
			}
		})
	}
}
