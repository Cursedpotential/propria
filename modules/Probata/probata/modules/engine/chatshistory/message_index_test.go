package chatshistory

import (
	"strings"
	"testing"
)

func TestMessagePassagesContextAndCoverage(t *testing.T) {
	rows := []messageRow{
		{ID: "message:a", Raw: "sms_raw:a", Pin: "a", SourceVersion: "v1", Direction: "sent", Body: "Where did we leave the keys?"},
		{ID: "message:b", Raw: "sms_raw:b", Pin: "b", SourceVersion: "v1", Direction: "received", Body: "On the counter."},
		{ID: "message:c", Raw: "sms_raw:c", Pin: "c", SourceVersion: "v1", Body: "  "},
		{ID: "message:d", Body: "Unanchored"},
	}
	p, r := messagePassages(rows)
	if len(p) != 1 || len(p[0].Pieces) != 2 || r.Read != 4 || r.EligibleMessages != 2 || r.Empty != 1 || r.MissingAnchor != 1 {
		t.Fatalf("bad coverage: %+v", r)
	}
	if !strings.Contains(p[0].Text, "Where did") || !strings.Contains(p[0].Text, "On the counter") {
		t.Fatal("conversation context lost")
	}
	if p[0].Pieces[1].Raw != "sms_raw:b" || p[0].Pieces[1].End != len([]rune(rows[1].Body)) {
		t.Fatal("source anchor wrong")
	}
	again, _ := messagePassages(rows)
	if messageDigest(p) != messageDigest(again) {
		t.Fatal("unstable passage")
	}
}
func TestMessagePassagesLongUnicode(t *testing.T) {
	body := strings.Repeat("界😀", 3000)
	row := messageRow{ID: "message:a", Raw: "sms_raw:a", Pin: "a", SourceVersion: "v1", Direction: "sent", Body: body}
	p, r := messagePassages([]messageRow{row})
	if len(p) < 2 || r.EligibleMessages != 1 {
		t.Fatal("long record not covered")
	}
	last := 0
	for _, passage := range p {
		if len([]rune(passage.Text)) > messageRuneLimit || len(passage.Pieces) != 1 {
			t.Fatal("unbounded passage")
		}
		piece := passage.Pieces[0]
		if piece.Start > last || piece.End <= last {
			t.Fatal("source gap")
		}
		last = piece.End
	}
	if last != len([]rune(body)) {
		t.Fatal("lost suffix")
	}
}
func TestMessageIndexRequestBounded(t *testing.T) {
	r := MessageIndexRequest{Thread: "thread:a", BeforeDate: "2026-12-24T00:00:00Z", PartitionStart: "2026-12-23T00:00:00Z", LimitPages: 2, MaxTokens: 1000}
	if r.validate() != nil {
		t.Fatal("valid request rejected")
	}
	r.AfterID = "message:a"
	if r.validate() == nil {
		t.Fatal("partial cursor accepted")
	}
	r.AfterDate = "2026-12-23T00:00:00Z"
	if r.validate() != nil {
		t.Fatal("valid cursor rejected")
	}
	r.LimitPages = 101
	if r.validate() == nil {
		t.Fatal("unbounded run accepted")
	}
}

func TestBoundedCurrentSourceExcerpt(t *testing.T) {
	body := strings.Repeat("世界", 300)
	piece := messagePiece{Start: 7, End: 575}
	if !hydrateMessageExcerpt(&piece, body) || len([]rune(piece.Excerpt)) != 500 || !piece.ExcerptTruncated {
		t.Fatal("wrong bounded rune slice")
	}
	if piece.Excerpt != string([]rune(body)[7:507]) {
		t.Fatal("excerpt changed original source characters")
	}
	bad := messagePiece{Start: 5, End: 9999}
	if hydrateMessageExcerpt(&bad, body) {
		t.Fatal("invalid source span accepted")
	}
}

func TestManualRetryRequiresExplicitExactPage(t *testing.T) {
	base := MessageIndexRequest{Thread: "thread:a", PartitionStart: "2026-12-01T00:00:00Z", BeforeDate: "2026-12-02T00:00:00Z", LimitPages: 1, MaxTokens: 100}
	base.RetryReservedCharge = strings.Repeat("a", 64)
	if err := base.validate(); err != nil {
		t.Fatal(err)
	}
	malformed := base
	malformed.RetryReservedCharge = "retry_" + base.RetryReservedCharge
	if malformed.validate() == nil {
		t.Fatal("derived retry ID accepted as original")
	}
	plan := base
	plan.PlanOnly = true
	if plan.validate() == nil {
		t.Fatal("retry allowed in planner")
	}
	finalize := base
	finalize.Finalize = true
	if finalize.validate() == nil {
		t.Fatal("retry allowed during finalization")
	}
	multi := base
	multi.LimitPages = 2
	if multi.validate() == nil {
		t.Fatal("multi-page retry allowed")
	}
}
