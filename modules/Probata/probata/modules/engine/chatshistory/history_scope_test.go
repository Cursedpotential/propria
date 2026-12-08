package chatshistory

import (
	"testing"
	"time"
)

func TestHistoricalEvidenceUsesExactSourcedSpan(t *testing.T) {
	early := time.Date(2025, 2, 1, 8, 0, 0, 0, time.UTC)
	late := early.AddDate(0, 1, 0)
	imported := early.AddDate(1, 0, 0)
	pin := PlanPin{PackageID: "p", OccurrenceID: "o", VersionID: "v", GenerationID: "g",
		PlanRef: "plan", PlanRevision: 1, PlanDigest: "digest"}
	field := SourcePiece{ConversationID: "c", TurnID: "t1", FieldPointer: "/content/0/text",
		Start: 1, End: 5, ChunkStart: 0, ChunkEnd: 4, Time: PassageTime{SaidAt: &early}, Role: "user"}
	next := field
	next.TurnID, next.Start, next.End, next.ChunkStart, next.ChunkEnd = "t2", 0, 4, 5, 9
	next.Time.SaidAt = &late
	p := IndexedPassage{PlanPin: pin, ChunkID: "k", Text: "a🌈bc\nlate", Pieces: []SourcePiece{field, next}}
	lo, hi := 2, 4
	a := nativeAnchor{Occurrence: "o", Version: "v", Generation: "g", Conversation: "c",
		Turn: "t1", Start: &lo, End: &hi, ExactText: "🌈b"}
	basis := RevisionRef{Namespace: "analysis", Database: "main", ItemID: "span", RevisionID: "1"}
	claim := reviewedAccount{ItemID: "claim:original", Rev: 1, Support: []RevisionRef{basis}, Anchors: []nativeAnchor{a},
		SaidAt: early.Format(time.RFC3339), RecordedAt: imported.Format(time.RFC3339), Speakers: []string{"person:p"},
		Snapshot: RevisionRef{"analysis", "main", "knowledge_snapshot:initial", "frozen"}}
	scope := HistoricalScope{PersonID: "person:p", AsOf: &early, SnapshotID: "knowledge_snapshot:initial"}
	read := func(r reviewedAccount, p IndexedPassage) []PassageEvidence {
		return evidenceForAccount(scope, r, []IndexedPassage{p})
	}
	matched := read(claim, p)
	if len(matched) != 1 || matched[0].Span.Text != "🌈b" || matched[0].Span.Piece.ChunkStart != 1 ||
		matched[0].Span.Piece.ChunkEnd != 3 || matched[0].Span.Piece.Start != 2 || matched[0].Span.Piece.End != 4 {
		t.Fatalf("incorrect historical source map: %+v", matched)
	}
	// Transaction time after the cutoff does not exclude an old account.
	if matched[0].Span.Piece.Time.RecordedAt == nil || !matched[0].Span.Piece.Time.RecordedAt.Equal(imported) {
		t.Fatal("expected the distinct transaction time")
	}
	wrongPerson := claim
	wrongPerson.Speakers = []string{"person:q"}
	if len(read(wrongPerson, p)) != 0 {
		t.Fatal("another person's account entered the historical context")
	}
	lateClaim := claim
	lateClaim.SaidAt = late.Format(time.RFC3339)
	if len(read(lateClaim, p)) != 0 {
		t.Fatal("later words entered the earlier context")
	}
	// A later message may repeat earlier words, even at the same coordinates.
	reposted := field
	reposted.Time.SaidAt = &late
	repost := p
	repost.Pieces = []SourcePiece{reposted}
	if len(read(claim, repost)) != 0 {
		t.Fatal("later native turn admitted using a backdated asserted clock")
	}
	assistant := field
	assistant.Role = "assistant"
	generated := p
	generated.Pieces = []SourcePiece{assistant}
	if len(read(claim, generated)) != 0 {
		t.Fatal("an attribution conflict let an assistant turn become a person's knowledge")
	}
	mismatch := claim
	mismatch.Snapshot.RevisionID = ""
	if len(read(mismatch, p)) != 0 {
		t.Fatal("missing snapshot revision was accepted")
	}
	ambiguous := p
	duplicateField := field
	duplicateField.FieldPointer = "/content/1/text"
	ambiguous.Pieces = append([]SourcePiece{duplicateField}, p.Pieces...)
	if len(read(claim, ambiguous)) != 0 {
		t.Fatal("ambiguous legacy field anchor was reopened")
	}
	otherVersion := p
	otherVersion.PlanPin.VersionID = "different"
	if len(read(claim, otherVersion)) != 0 {
		t.Fatal("source anchor crossed package versions")
	}
}

func TestReviewedCorrectionRequiresPinnedSupport(t *testing.T) {
	r := RevisionRef{"analysis", "main", "a", "1"}
	s := RevisionRef{"analysis", "main", "b", "1"}
	snapshot := RevisionRef{"analysis", "main", "snapshot", "3"}
	left := accountEvidence{row: reviewedAccount{ItemID: "claim:new", Rev: 2, Support: []RevisionRef{r}, Speakers: []string{"person:p"}}}
	right := accountEvidence{row: reviewedAccount{ItemID: "claim:old", Rev: 1, Support: []RevisionRef{s}}}
	edge := reviewedCorrection{ID: "corrects:1", Decision: "review_decision:1", RecordedAt: "2026-02-01T00:00:00Z",
		Subject: left.row.ItemID, Object: right.row.ItemID, SubjectRev: 2, ObjectRev: 1,
		Support: []RevisionRef{r}, Basis: []string{left.row.ItemID}, Snapshot: snapshot}
	asOf := time.Date(2025, 11, 2, 0, 0, 0, 0, time.UTC)
	scope := HistoricalScope{PersonID: "person:p", AsOf: &asOf, SnapshotID: "snapshot"}
	left.sources = []PassageEvidence{{Span: EligibleSpan{Piece: SourcePiece{Time: PassageTime{
		SaidAt: &asOf, Knowledge: []KnowledgeEvidence{{PersonID: scope.PersonID, SnapshotID: scope.SnapshotID, KnownAt: asOf, Basis: r}},
	}}}}}
	if supportedCorrection(scope, edge, left, right) {
		t.Fatal("later review joined two earlier accounts in historical context")
	}
	if !supportedCorrection(HistoricalScope{}, edge, left, right) {
		t.Fatal("hindsight omitted the later reviewed correction")
	}
	edge.RecordedAt = asOf.Format(time.RFC3339)
	if !supportedCorrection(scope, edge, left, right) {
		t.Fatal("expected a reviewed source-backed edge between eligible accounts")
	}
	noBasis := edge
	noBasis.Support = nil
	if supportedCorrection(scope, noBasis, left, right) {
		t.Fatal("edge with no source revision accepted")
	}
	other := edge
	other.Basis = []string{"claim:unverified"}
	if supportedCorrection(scope, other, left, right) {
		t.Fatal("unverified intermediate basis entered the earlier context")
	}
	stale := edge
	stale.SubjectRev = 1
	if supportedCorrection(scope, stale, left, right) {
		t.Fatal("edge silently followed a different revision")
	}
	noCorrectionGround := edge
	noCorrectionGround.Support = []RevisionRef{s}
	if supportedCorrection(scope, noCorrectionGround, left, right) {
		t.Fatal("earlier account by itself inferred knowledge of a correction")
	}
}

func TestFilterPassageExcludesNeighborAndUnknownSources(t *testing.T) {
	day := time.Date(2025, 3, 1, 0, 0, 0, 0, time.UTC)
	later := day.Add(time.Hour)
	wasKnown := KnowledgeEvidence{PersonID: "person:p", KnownAt: day, Basis: RevisionRef{"analysis", "main", "item", "1"}}
	original := SourcePiece{ConversationID: "c", TurnID: "before", FieldPointer: "/text", Start: 0, End: 1, ChunkStart: 0, ChunkEnd: 1,
		Time: PassageTime{SaidAt: &day, Knowledge: []KnowledgeEvidence{wasKnown}}}
	correction := original
	correction.TurnID = "after"
	correction.ChunkStart, correction.ChunkEnd = 2, 3
	correction.Time.SaidAt = &later
	p := IndexedPassage{Text: "A\nB", Pieces: []SourcePiece{original, correction}}
	scope := HistoricalScope{PersonID: "person:p", AsOf: &day}
	out, err := FilterPassage(scope, p)
	if err != nil || len(out) != 1 || out[0].Text != "A" {
		t.Fatalf("earlier evidence: got %+v, %v", out, err)
	}
	out, err = FilterPassage(HistoricalScope{}, p)
	if err != nil || len(out) != 2 || out[1].Text != "B" {
		t.Fatalf("hindsight evidence: got %+v, %v", out, err)
	}
	if out, err = FilterPassage(HistoricalScope{AsOf: &day}, p); err == nil {
		t.Fatal("unbound historical cutoff accepted")
	}
	original.Time.Knowledge = nil
	if EligiblePiece(scope, original) {
		t.Fatal("unknown person-specific knowledge entered the earlier view")
	}
	original.Time.RecordedAt = &day
	if EligiblePiece(HistoricalScope{EventStart: &day, EventEnd: &later}, original) {
		t.Fatal("recorded or statement time was substituted for unknown event time")
	}
}
