package packageprocess

import "testing"

func TestContextProductFailurePreservesVerifiedContextAndReportsAnIssue(t *testing.T) {
	n := 225
	member := MemberProgress{Step: StepVerified, RecordCount: &n, VerifyResult: VerifyVerified, ContextProductsError: "publication unavailable"}
	if packageState([]MemberProgress{member}) != StateCompletedWithIssues {
		t.Fatal("a later publication failure must be visible without failing or hiding canonical extraction")
	}
	if member.Step != StepVerified || *member.RecordCount != n {
		t.Fatal("canonical context changed after a later operation failed")
	}
}

func TestContextProductProgressSnapshotOwnsItsNestedReceipts(t *testing.T) {
	p := Progress{Members: []MemberProgress{{ContextProducts: &ContextProductsReceipt{
		PublicationIDs: []string{"publication-one"}, Counts: map[string]int{"source_account": 3},
	}}}}
	snapshot := p.snapshot()
	p.Members[0].ContextProducts.PublicationIDs[0] = "later-publication"
	p.Members[0].ContextProducts.Counts["source_account"] = 9
	if snapshot.Members[0].ContextProducts.PublicationIDs[0] != "publication-one" || snapshot.Members[0].ContextProducts.Counts["source_account"] != 3 {
		t.Fatal("a served progress snapshot aliases mutable workflow receipt data")
	}
}
