package placement

import (
	"context"
	"strings"
)

// SourceSelection identifies one existing package occurrence of an exact provider version.
// Inputs: finalized catalog facts. Outputs: lossless revision and receipt/member pins.
// Effects: none; choose explicit candidates instead of merging equal-byte sources.
type SourceSelection struct {
	UnitID    string `json:"unit_id"`
	Revision  string `json:"revision"`
	ReceiptID string `json:"receipt_id"`
	MemberID  string `json:"member_id"`
}

// SourceSelections preserves absent and ambiguous mappings without inventing identity.
// Inputs: catalog matches. Outputs: bounded candidates plus overflow flag. Effects: none.
type SourceSelections struct {
	Candidates []SourceSelection `json:"candidates"`
	Truncated  bool              `json:"truncated"`
}

// SourceResolver reads existing exact-location mappings without registering or moving sources.
// Inputs: retained provider version. Outputs: candidate references. Effects: catalog read only.
type SourceResolver interface {
	ResolveSource(context.Context, Location) (SourceSelections, error)
}

// ResolveSource finds existing finalized packages for a selected source version.
// Inputs: exact B2 locator. Outputs: all bounded candidates or dependency/conflict error.
// Effects: read-only catalog lookup; choose for optional workspace opening, never ingestion admission.
func (s *Service) ResolveSource(ctx context.Context, pin Location) (SourceSelections, error) {
	if pin.Provider != "b2" || pin.Bucket != s.config.Bucket || pin.Key == "" || pin.VersionID == "" || pin.VersionID == "null" || len(pin.Key) > 8192 || len(pin.VersionID) > 2048 || strings.ContainsAny(pin.Key+pin.VersionID, "\x00\r\n") {
		return SourceSelections{}, ErrConflict
	}
	resolver, ok := s.catalog.(SourceResolver)
	if !ok {
		return SourceSelections{}, ErrUnavailable
	}
	out, err := resolver.ResolveSource(ctx, pin)
	if err != nil {
		return SourceSelections{}, problem(err, "", "", "")
	}
	if out.Candidates == nil {
		out.Candidates = []SourceSelection{}
	}
	return out, nil
}
