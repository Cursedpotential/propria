package packageprocess

import (
	"strings"
	"testing"
)

// TestVerifiedGenerationsArePublishedToTheUnitCatalogOnBothRoutes checks that each verified member is enriched with
// its own generation ID, after verification, so the reader's generation check can match the catalog entry.
func TestVerifiedGenerationsArePublishedToTheUnitCatalogOnBothRoutes(t *testing.T) {
	p := mixedPipeline()
	out, err, _ := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	want := map[string]string{}
	for _, m := range out.Members {
		if m.Step == StepVerified {
			if m.GenerationID == "" {
				t.Fatalf("verified member without a generation: %+v", m)
			}
			want[m.OccurrenceID] = m.GenerationID
		}
	}
	if len(want) != 2 || want["occ-sms"] == "" || want["occ-chat"] == "" {
		t.Fatalf("expected one verified SBV and one verified DuckDB member: %+v", out.Members)
	}
	if len(p.enriched) != 2 {
		t.Fatalf("only verified members are enriched, once each: %+v", p.enriched)
	}
	for _, e := range p.enriched {
		if e.GenerationID != want[e.OccurrenceID] || e.Mode != "LIVE" || e.UnitID != "pkg" || e.Subject != "owner" || e.MatterID != "matter" || e.VersionID != "ver-"+strings.TrimPrefix(e.OccurrenceID, "occ-") {
			t.Fatalf("enrichment request does not carry the verified generation and exact selection: %+v (want generation %q)", e, want[e.OccurrenceID])
		}
	}
	// Deferred and needs_parser members have no generation and are never enriched.
	index := map[string]int{}
	for i, call := range p.calls {
		index[call] = i
		if call == "enrich:occ-photo" || call == "enrich:occ-report" {
			t.Fatalf("a member without a generation was enriched: %v", p.calls)
		}
	}
	// Enrichment follows verification for each member.
	if index["enrich:occ-sms"] < index["sbv_verify:occ-sms"] || index["enrich:occ-chat"] < index["duckdb_verify:occ-chat"] {
		t.Fatalf("enrichment ran before verification: %v", p.calls)
	}
}

// TestFailedCatalogEnrichmentFailsTheMemberOnEitherRoute checks a member is never reported verified when its
// generation could not be published to the unit catalog, and that the sibling member is unaffected.
func TestFailedCatalogEnrichmentFailsTheMemberOnEitherRoute(t *testing.T) {
	for _, failing := range []string{"occ-sms", "occ-chat"} {
		p := mixedPipeline()
		p.members = p.members[:2]
		p.failOn = map[string]string{failing: "enrich"}
		out, err, _ := run(t, p, request())
		if err != nil {
			t.Fatal(err)
		}
		for _, m := range out.Members {
			if m.OccurrenceID == failing {
				if m.Step != StepFailed || m.Error == "" || m.RecordCount != nil {
					t.Fatalf("%s: enrichment failure must fail the member: %+v", failing, m)
				}
			} else if m.Step != StepVerified || m.Error != "" {
				t.Fatalf("%s: a failure stopped its sibling: %+v", failing, m)
			}
		}
		if out.State != StateCompletedWithIssues {
			t.Fatalf("%s: state %s", failing, out.State)
		}
	}
}

// TestPartiallyDecodedSBVMemberIsStillPublished checks a partial decode stays readable: it is enriched and keeps its note.
func TestPartiallyDecodedSBVMemberIsStillPublished(t *testing.T) {
	p := mixedPipeline()
	p.members = p.members[:1]
	p.sbvStatus = "partial"
	out, err, _ := run(t, p, request())
	if err != nil || out.Members[0].Step != StepVerified || out.Members[0].Error == "" || len(p.enriched) != 1 {
		t.Fatalf("partial decode: %v %+v enriched %+v", err, out, p.enriched)
	}
}
