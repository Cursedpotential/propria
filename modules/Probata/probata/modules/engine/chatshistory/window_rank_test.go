package chatshistory

import (
	"context"
	"strings"
	"testing"
	"time"
)

func testWindowPassage(parts ...string) IndexedPassage {
	p := IndexedPassage{Text: strings.Join(parts, "\n")}
	cursor := 0
	for _, part := range parts {
		n := len([]rune(part))
		p.Pieces = append(p.Pieces, SourcePiece{ConversationID: "c", TurnID: "turn", FieldPointer: "/text",
			End: n, ChunkStart: cursor, ChunkEnd: cursor + n})
		cursor += n + 1
	}
	return p
}

func TestNativeWindowsKeepFieldAndUnicodeBoundaries(t *testing.T) {
	long := strings.TrimSpace(strings.Repeat("character🌈  ", 256))
	windows, err := sourceWindows(testWindowPassage(long, "neighbor 🌈"))
	if err != nil || len(windows) != 3 {
		t.Fatalf("native windows %d: %v", len(windows), err)
	}
	if len(strings.Fields(windows[0])) != 192 || len(strings.Fields(windows[1])) != 128 || windows[2] != "neighbor 🌈" {
		t.Fatal("window crossed a field or lost its 64-word overlap")
	}
	spaced := testWindowPassage("A\u00a0\t B")
	w, err := sourceWindows(spaced)
	if err != nil || w[0] != "A\u00a0\t B" {
		t.Fatal("native whitespace changed")
	}
	token := strings.Repeat("🌈", 4000)
	w, err = sourceWindows(testWindowPassage(token))
	if err != nil || len(w) != 2 || len([]rune(w[0])) != 3000 || len([]rune(w[1])) != 1500 {
		t.Fatal("overlong token was cut outside Unicode boundaries")
	}
}

func TestWindowConsensusUsesIndependentConceptsAndRealLexicalRanks(t *testing.T) {
	clauses := queryConcepts("How can a party show timely delivery before a filing deadline passes?")
	if len(clauses) != 2 || strings.Contains(clauses[0], "before") || !strings.Contains(clauses[1], "deadline") {
		t.Fatalf("concepts: %v", clauses)
	}
	if len(queryConcepts("simple query")) != 0 {
		t.Fatal("short query manufactured concepts")
	}
	hits := []Hit{{Passage: IndexedPassage{ChunkID: "a"}, KeywordRank: 1, SemanticRank: 1}, {Passage: IndexedPassage{ChunkID: "b"}, SemanticRank: 2}, {Passage: IndexedPassage{ChunkID: "c"}, SemanticRank: 3}}
	matched := fuseWindowScores(hits, [][]float64{{.7, .1, .1}, {.9, .9, .9}, {.8, .2, .2}})
	if matched[0].Passage.ChunkID != "a" || matched[0].WindowRank != 3 || matched[0].KeywordRank != 1 {
		t.Fatal("positive lexical contribution or window rank was lost")
	}
	if matched[1].Passage.ChunkID != "b" || matched[1].WindowRank != 1 || matched[1].ConceptRanks[0] != 1 || matched[1].KeywordRank != 0 {
		t.Fatal("semantic-only result was assigned a lexical match")
	}
	for i := range hits {
		hits[i].KeywordRank = 0
	}
	matched = fuseWindowScores(hits, [][]float64{{.7, .1, .1}, {.9, .9, .9}, {.8, .2, .2}})
	if matched[0].WindowRank != 1 || matched[0].Score != 3*(1.0/61.0) {
		t.Fatal("unmatched lexical leg changed reciprocal rank")
	}
}

func TestWindowVectorEncodingAndMaximumCosine(t *testing.T) {
	var data []byte
	var err error
	for _, v := range [][]float64{{3, 4}, {-1, 0}} {
		data, err = appendWindowVector(data, v)
		if err != nil {
			t.Fatal(err)
		}
	}
	row := windowRow{Count: 2, Vectors: data}
	scores, best, err := maxWindowScores(row, [][]float64{{1, 0}, {-1, 0}}, 2)
	if err != nil || best[0] != 0 || best[1] != 1 || len(data) != 16 || scores[0] < .59999 || scores[0] > .60001 || scores[1] != 1 {
		t.Fatalf("wrong F32 max cosine %v, %v", scores, err)
	}
	row.Count = 3
	if _, _, err = maxWindowScores(row, [][]float64{{1, 0}}, 2); err == nil {
		t.Fatal("accepted incomplete visible record")
	}
}

func TestHistoricalViewCannotRankFullSourceWindows(t *testing.T) {
	instant := time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)
	for _, scope := range []HistoricalScope{{PersonID: "person:a", AsOf: &instant}, {EventStart: &instant}} {
		var store *Store
		if _, err := store.RankPassageWindows(context.Background(), PlanPin{}, scope, "q", nil, nil); err == nil {
			t.Fatal("whole-source window read ran for a scoped query")
		}
	}
}
