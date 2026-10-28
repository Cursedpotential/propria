package placement

import (
	"context"
	"errors"
	"testing"
)

type selectionCatalog struct {
	Catalog
	called bool
	pin    Location
}

// ResolveSource observes exact request forwarding; no external state is read or written.
func (c *selectionCatalog) ResolveSource(_ context.Context, pin Location) (SourceSelections, error) {
	c.called = true
	c.pin = pin
	return SourceSelections{Candidates: []SourceSelection{{UnitID: "one", Revision: "9007199254740993", ReceiptID: "receipt", MemberID: "member"}, {UnitID: "two", Revision: "1", ReceiptID: "receipt2", MemberID: "member2"}}}, nil
}

// TestResolveSourcePreservesOccurrences retains exact version and revision precision without hash lookup.
func TestResolveSourcePreservesOccurrences(t *testing.T) {
	c := &selectionCatalog{}
	s := &Service{catalog: c, config: Config{Bucket: "originals"}}
	pin := Location{Provider: "b2", Bucket: "originals", Key: "package/source", VersionID: "version-one"}
	out, err := s.ResolveSource(context.Background(), pin)
	if err != nil || c.pin != pin || len(out.Candidates) != 2 || out.Candidates[0].Revision != "9007199254740993" {
		t.Fatalf("lost exact selection: %+v %v", out, err)
	}
	for _, bad := range []Location{{Provider: "b2", Bucket: "originals", Key: pin.Key}, {Provider: "b2", Bucket: "other", Key: pin.Key, VersionID: pin.VersionID}} {
		c.called = false
		if _, err = s.ResolveSource(context.Background(), bad); !errors.Is(err, ErrConflict) || c.called {
			t.Fatal("inexact selection reached catalog")
		}
	}
}
