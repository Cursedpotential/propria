package postgres

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"reflect"

	"github.com/Cursedpotential/probata/engine/extraction/service"
	"github.com/Cursedpotential/probata/engine/sourcemeta"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
)

// packageCandidateReadTx binds existing source verification reads to the caller's transaction.
// Input: the locked package transaction. Output: DB-compatible read adapter.
// Effects: none; nested transaction creation is refused rather than borrowing another pool connection.
type packageCandidateReadTx struct{ pgx.Tx }

// BeginTx refuses transaction ownership at the package evidence read boundary.
// Inputs: unused context/options. Output: explicit error; effects: none.
func (packageCandidateReadTx) BeginTx(context.Context, pgx.TxOptions) (pgx.Tx, error) {
	return nil, errors.New("package candidate verification cannot begin a transaction")
}

// hydratePackageCandidateTx restores external support for the current owner-edited candidate in memory only.
// Inputs: caller transaction, allowlisted table, original item UUID and digest-checked saved candidate.
// Output: verified quote-bearing candidate for validation; effects: at most one source-scoped anchor read
// and the existing bounded external bundle/original reads. Never writes, begins or commits a transaction.
// Pick for package edits and decisions: their current assertion digest may differ from the extraction bundle.
func hydratePackageCandidateTx(ctx context.Context, tx pgx.Tx, table, rootID string, current service.AICandidate) (service.AICandidate, error) {
	if _, err := uuid.Parse(rootID); err != nil || table != "working.candidate_"+current.Kind || current.EvidenceQuote != "" {
		return current, sourcemeta.ErrStaleRevision
	}
	switch table {
	case "working.candidate_entity", "working.candidate_event", "working.candidate_fact":
	default:
		return current, sourcemeta.ErrStaleRevision
	}
	var raw, stored []byte
	if err := tx.QueryRow(ctx, `SELECT attrs->'candidate',content_sha256 FROM `+table+`
 WHERE id=$1::uuid AND source_raw_table='context.source_version' AND source_raw_id=$2 FOR SHARE`, rootID, current.SourceVersionID).Scan(&raw, &stored); err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return current, sourcemeta.ErrNotFound
		}
		return current, err
	}
	var anchor service.AICandidate
	if err := json.Unmarshal(raw, &anchor); err != nil {
		return current, service.ErrInvalid{Err: err}
	}
	if !reflect.DeepEqual(packageCandidateSupport(current), packageCandidateSupport(anchor)) {
		return current, sourcemeta.ErrStaleRevision
	}
	row, err := newNativeCandidateReadPage().hydrate(current.SourceVersionID, service.AIReviewRow{
		ID: rootID, Kind: anchor.Kind, ReportedKind: anchor.ReportedKind, ReviewDomain: anchor.ReviewDomain,
		ContentSHA256: hex.EncodeToString(stored), Candidate: raw,
	})
	if err != nil {
		return current, err
	}
	if err := json.Unmarshal(row.Candidate, &anchor); err != nil {
		return current, err
	}
	current.EvidenceQuote = anchor.EvidenceQuote
	// Reuse the editor's kind-aware validation without changing any assertion.
	return packageCandidateEdit(current, nil)
}

// packageCandidateSupport removes only the seven editable assertion fields for an immutable-support comparison.
// Input: saved candidate. Output: value copy retaining source, occurrence, bundle, clock and kind pins.
// Effects: none; use with a verified original anchor, never as a replacement content digest.
func packageCandidateSupport(candidate service.AICandidate) service.AICandidate {
	candidate.Name, candidate.EntityType, candidate.EventType = "", "", ""
	candidate.Predicate, candidate.Statement = "", ""
	candidate.Confidence, candidate.OccurredAt = 0, nil
	return candidate
}
