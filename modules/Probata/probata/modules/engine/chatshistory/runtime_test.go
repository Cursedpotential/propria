package chatshistory

import "testing"

func TestReopenRequiresEligibleNativeSubspan(t *testing.T) {
	eligible := []SourcePiece{{ConversationID: "c", TurnID: "a", FieldPointer: "/parts/1", Start: 2, End: 7,
		ChunkStart: 20, ChunkEnd: 25, TurnStart: 12, TurnEnd: 17}}
	ref := SourceSelector{ConversationID: "c", TurnID: "a", FieldPointer: "/parts/1", Start: 3, End: 5}
	got, err := selectPieces(eligible, []SourceSelector{ref})
	if err != nil || len(got) != 1 || got[0].ChunkStart != 21 || got[0].ChunkEnd != 23 || got[0].TurnStart != 13 || got[0].TurnEnd != 15 {
		t.Fatalf("incorrect native subspan: %#v, %v", got, err)
	}
	ref.End = 8
	if _, err := selectPieces(eligible, []SourceSelector{ref}); err == nil {
		t.Fatal("citation crossed the reviewed cutoff")
	}
}
