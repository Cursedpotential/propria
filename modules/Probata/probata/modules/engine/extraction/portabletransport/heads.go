package portabletransport

import (
	"context"
	"errors"
	"reflect"

	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
)

// StateDigest preserves U03's exact prepared composition digest, separate from transport hashes.
// Inputs/outputs: algorithm, value, byte length; effects: none. Choose for recompose.head_pin values.
type StateDigest struct {
	Algorithm  string `json:"algorithm"`
	Value      string `json:"value"`
	ByteLength int64  `json:"byte_length"`
}

// HeadPin is the exact U03 ai-master-recomposition/v1 before/after shape.
// Inputs/outputs: master, generation and composition state; effects: none. Never substitute manifest hash.
type HeadPin struct {
	MasterID    string      `json:"master_id"`
	Generation  int         `json:"generation"`
	StateDigest StateDigest `json:"state_digest"`
}

// RetainedHead binds prepared composition identity to independently retained manifest/closure versions.
// Inputs/outputs: prepared pin and durable generation refs; effects: none. Choose after staging all outputs.
type RetainedHead struct {
	Pin      HeadPin    `json:"pin"`
	Retained Generation `json:"retained"`
}

// HeadsPublication requests one atomic split/undo/initial head-set transition.
// Inputs/outputs: operation, exact before/after, retained U03 receipt and independent staging verification.
// Effects: none as data. Removed active heads retain their historical generations; no delete is requested.
type HeadsPublication struct {
	Operation           string                        `json:"operation"`
	Before              []RetainedHead                `json:"before"`
	After               []RetainedHead                `json:"after"`
	PreparedChange      libraryvalidation.ArtifactRef `json:"prepared_change"`
	StagingVerification libraryvalidation.ArtifactRef `json:"staging_verification"`
}

// HeadsCAS is the missing G12 atomic multi-head publication adapter, not a storage implementation.
// Inputs: fully staged and independently verified closure/transition refs and exact predecessor set.
// Outputs: atomic commit outcome and immutable operation readback. Effects: adapter-owned transaction.
// Commit MUST authenticate the prepared U03 receipt (including transitions/invalidations), match all
// state pins/schema/member relationships to StagingVerification, compare every predecessor and absent
// sibling, switch the whole set, and write the immutable operation receipt in the SAME transaction.
// Reuse with different bytes MUST conflict. Retiring a head MUST preserve its old generations.
// ReadPublication returns the committed original receipt even if later operations advanced heads.
type HeadsCAS interface {
	CommitHeads(context.Context, HeadsPublication) error
	ReadPublication(context.Context, string) (*HeadsPublication, error)
}

// validate checks bounded exact head identities before reaching a publication authority.
// Inputs: request; outputs: error; effects: none. Adapter separately verifies retained source contents.
func (p HeadsPublication) validate() error {
	if !safeID.MatchString(p.Operation) || len(p.Before) > 20 || len(p.After) < 1 || len(p.After) > 20 || !validArtifact(p.PreparedChange) || !validArtifact(p.StagingVerification) {
		return errors.New("invalid atomic publication request")
	}
	for index, heads := range [][]RetainedHead{p.Before, p.After} {
		seen := map[string]bool{}
		for _, h := range heads {
			g := h.Retained
			if seen[h.Pin.MasterID] || h.Pin.MasterID != g.MasterID || h.Pin.Generation != g.Number || g.Number < 1 || !safeID.MatchString(g.MasterID) || !safeID.MatchString(g.Operation) || h.Pin.StateDigest.Algorithm != "sha256" || !digestID.MatchString(h.Pin.StateDigest.Value) || h.Pin.StateDigest.ByteLength < 1 || !validArtifact(g.Manifest) || !validArtifact(g.Closure) {
				return errors.New("invalid or duplicate retained head")
			}
			if index == 1 && g.Operation != p.Operation {
				return errors.New("output head operation differs")
			}
			seen[g.MasterID] = true
		}
	}
	old := map[string]int{}
	for _, h := range p.Before {
		old[h.Pin.MasterID] = h.Pin.Generation
	}
	for _, h := range p.After {
		n, ok := old[h.Pin.MasterID]
		if (ok && h.Pin.Generation <= n) || (!ok && h.Pin.Generation != 1) {
			return errors.New("output head is not a forward or new generation")
		}
	}
	return nil
}

// PublishHeads atomically requests a verified head-set change and reconciles lost replies by operation.
// Inputs: explicit G12 authority and staged change. Outputs: exact immutable committed receipt.
// Effects: adapter read/commit/read only. Choose for U03 split/undo rather than sequential single-head CAS.
func PublishHeads(ctx context.Context, a HeadsCAS, p HeadsPublication) (HeadsPublication, error) {
	if a == nil {
		return HeadsPublication{}, errors.New("portable multi-head CAS authority is unbound")
	}
	if e := p.validate(); e != nil {
		return HeadsPublication{}, e
	}
	prior, e := a.ReadPublication(ctx, p.Operation)
	if e != nil {
		return HeadsPublication{}, errors.New("publication operation preflight unavailable")
	}
	if prior != nil {
		if !reflect.DeepEqual(*prior, p) {
			return HeadsPublication{}, errors.New("publication operation reused with different inputs")
		}
		return *prior, nil
	}
	writeErr := a.CommitHeads(ctx, p)
	read, e := a.ReadPublication(ctx, p.Operation)
	if e != nil {
		return HeadsPublication{}, errors.New("atomic publication readback unavailable")
	}
	if read == nil || !reflect.DeepEqual(*read, p) {
		if writeErr != nil {
			return HeadsPublication{}, errors.New("atomic publication conflicted or remains uncertain")
		}
		return HeadsPublication{}, errors.New("atomic publication readback differs")
	}
	return *read, nil
}
