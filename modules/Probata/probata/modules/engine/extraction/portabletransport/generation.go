package portabletransport

import (
	"context"
	"errors"
	"net/url"
	"reflect"
	"strings"

	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
)

// Generation identifies an independently verified portable closure publication.
// Inputs/outputs: operation, master/generation and exact retained manifest/closure refs.
// Effects: none; the closure descriptor preserves all member and relationship references.
type Generation struct {
	Operation string                        `json:"operation"`
	MasterID  string                        `json:"master_id"`
	Number    int                           `json:"generation"`
	Manifest  libraryvalidation.ArtifactRef `json:"manifest"`
	Closure   libraryvalidation.ArtifactRef `json:"closure"`
}

// GenerationCAS is the unbound G12 portable-generation authority port.
// Inputs: expected complete predecessor (nil for creation), verified next generation.
// Outputs: atomic compare-and-swap outcome and independent current readback.
// Effects: adapter-owned relationship publication. Implementations MUST atomically fence
// competing operations, verify closure/member/relationship completeness, and reject stale
// predecessors. VersionStore PUT and local manifest publication do not implement this contract.
type GenerationCAS interface {
	CompareAndSwap(context.Context, *Generation, Generation) error
	ReadGeneration(context.Context, string) (*Generation, error)
}

// validArtifact checks exact retained version coordinates and derived integrity metadata.
// Inputs: object reference; output: validity; effects: none. Authority still enforces destination scope.
func validArtifact(r libraryvalidation.ArtifactRef) bool {
	u, e := url.Parse(r.URI)
	return e == nil && len(r.URI) <= 8192 && u.Scheme == "b2" && u.Host != "" && u.User == nil && u.Fragment == "" && len(u.Path) > 1 && r.VersionID != "" && r.VersionID != "null" && len(r.VersionID) <= 2048 && len(u.Query()) == 1 && len(u.Query()["versionId"]) == 1 && u.Query().Get("versionId") == r.VersionID && strings.HasPrefix(r.SHA256, "sha256:") && digestID.MatchString(strings.TrimPrefix(r.SHA256, "sha256:")) && r.Bytes > 0 && r.Bytes <= 64<<20
}

// PublishGeneration reconciles an uncertain CAS response through exact independent readback.
// Inputs: bound authority, expected predecessor and next generation. Outputs: confirmed generation.
// Effects: adapter CAS/read only; choose after separately verified transport and relationships.
// No default adapter or production schema is supplied until the G12 binding is authorized.
func PublishGeneration(ctx context.Context, authority GenerationCAS, expected *Generation, next Generation) (Generation, error) {
	if authority == nil {
		return Generation{}, errors.New("portable generation CAS authority is unbound")
	}
	if !safeID.MatchString(next.Operation) || !safeID.MatchString(next.MasterID) || next.Number < 1 || !validArtifact(next.Manifest) || !validArtifact(next.Closure) {
		return Generation{}, errors.New("invalid portable publication identity")
	}
	if expected == nil {
		if next.Number != 1 {
			return Generation{}, errors.New("initial generation must be one")
		}
	} else if expected.MasterID != next.MasterID || expected.Number < 1 || expected.Number != next.Number-1 || expected.Operation == next.Operation {
		return Generation{}, errors.New("generation predecessor differs")
	}
	writeErr := authority.CompareAndSwap(ctx, expected, next)
	observed, readErr := authority.ReadGeneration(ctx, next.MasterID)
	if readErr != nil {
		return Generation{}, errors.New("generation publication readback unavailable")
	}
	if observed == nil || !reflect.DeepEqual(*observed, next) {
		if writeErr != nil {
			return Generation{}, errors.New("generation CAS conflict or uncertain publication")
		}
		return Generation{}, errors.New("generation publication readback differs")
	}
	return next, nil
}
