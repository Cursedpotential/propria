package chatshistory

import (
	"context"
	"errors"
	"slices"
	"time"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

// The selected columns contain only the reviewed account and its original
// text coordinates. The stored author_ref can identify a publication actor;
// the reviewed said_by decision identifies the actual speaker.
const accountsSQL = `
SELECT <string>id AS item_id, rev, source_span_refs AS support,
    knowledge_snapshot_ref AS snapshot, context_anchors AS anchors,
    IF said_at != NONE { <string>said_at } ELSE { '' } AS said_at,
    <string>recorded_at AS recorded_at,
    IF occurred.start != NONE { <string>occurred.start } ELSE { '' } AS event_start,
    IF occurred.end != NONE { <string>occurred.end } ELSE { '' } AS event_end,
    (SELECT VALUE <string>out FROM said_by WHERE in = $parent.id
       AND status = 'reviewed' AND decision = $parent.kept
       AND <string>out = $person) AS speakers
FROM claim, recollection WHERE package_id = $package
AND review_state = 'reviewed' AND kept != NONE
AND context_anchors.*.turn CONTAINSANY $turns
ORDER BY item_id;`

const correctionsSQL = `
SELECT <string>id AS id, <string>in AS subject, <string>out AS object,
    subject_rev, object_rev, <string>decision AS decision,
    knowledge_snapshot_ref ?? {} AS snapshot, source_span_refs AS support,
    basis.map(|$b| <string>$b) AS basis,
    <string>created_at AS recorded_at,
    IF applies.start != NONE { <string>applies.start } ELSE { '' } AS applies_start,
    IF applies.end != NONE { <string>applies.end } ELSE { '' } AS applies_end
FROM corrects WHERE status = 'reviewed' AND decision != NONE
AND decision.verdict IN ['keep', 'approve', 'correct', 'apply']
AND in.package_id = $package AND out.package_id = $package
AND (<string>in IN $seeds OR <string>out IN $seeds)
ORDER BY id;`

type nativeAnchor struct {
	Occurrence   string `cbor:"occurrence_id"`
	Version      string `cbor:"version_id"`
	Generation   string `cbor:"generation"`
	Conversation string `cbor:"conversation"`
	Turn         string `cbor:"turn"`
	Start        *int   `cbor:"cp_start"`
	End          *int   `cbor:"cp_end"`
	ExactText    string `cbor:"exact_text"`
}

type reviewedAccount struct {
	ItemID     string         `cbor:"item_id"`
	Rev        int            `cbor:"rev"`
	Support    []RevisionRef  `cbor:"support"`
	Snapshot   RevisionRef    `cbor:"snapshot"`
	Anchors    []nativeAnchor `cbor:"anchors"`
	SaidAt     string         `cbor:"said_at"`
	RecordedAt string         `cbor:"recorded_at"`
	EventStart string         `cbor:"event_start"`
	EventEnd   string         `cbor:"event_end"`
	Speakers   []string       `cbor:"speakers"`
}

type reviewedCorrection struct {
	ID          string        `cbor:"id"`
	Subject     string        `cbor:"subject"`
	Object      string        `cbor:"object"`
	SubjectRev  int           `cbor:"subject_rev"`
	ObjectRev   int           `cbor:"object_rev"`
	Decision    string        `cbor:"decision"`
	Snapshot    RevisionRef   `cbor:"snapshot"`
	Support     []RevisionRef `cbor:"support"`
	Basis       []string      `cbor:"basis"`
	RecordedAt  string        `cbor:"recorded_at"`
	AppliesFrom string        `cbor:"applies_start"`
	AppliesTo   string        `cbor:"applies_end"`
}

type PassageEvidence struct {
	Plan    PlanPin      `json:"plan"`
	ChunkID string       `json:"chunk_id"`
	Span    EligibleSpan `json:"span"`
}

type CorrectionHit struct {
	RelationID      string            `json:"relation_id"`
	Decision        string            `json:"decision"`
	RecordedAt      string            `json:"recorded_at"`
	Subject         string            `json:"subject"`
	SubjectRevision int               `json:"subject_revision"`
	Object          string            `json:"object"`
	ObjectRevision  int               `json:"object_revision"`
	Basis           []string          `json:"basis"`
	Support         []RevisionRef     `json:"support"`
	Snapshot        RevisionRef       `json:"snapshot"`
	SubjectSource   []PassageEvidence `json:"subject_source"`
	ObjectSource    []PassageEvidence `json:"object_source"`
}

func readRows[T any](ctx context.Context, db *surrealdb.DB, sql string, vars map[string]any) ([]T, error) {
	if db == nil {
		return nil, errors.New("reviewed Analysis reader is unavailable")
	}
	result, err := surrealdb.Query[[]T](ctx, db, sql, vars)
	if err != nil {
		return nil, err
	}
	if result == nil || len(*result) != 1 || (*result)[0].Status != "OK" {
		return nil, errors.New("reviewed Analysis query did not return one successful result")
	}
	return (*result)[0].Result, nil
}

func parseInstant(value string) *time.Time {
	t, err := time.Parse(time.RFC3339Nano, value)
	if err != nil {
		return nil
	}
	return &t
}

// locateAnchor checks offsets *and* quote equality against the approved
// source map. Old Analysis anchors lack a native field path, so two matching
// fields on the same turn are ambiguous. Repeated chunks of one field are OK.
func locateAnchor(a nativeAnchor, passages []IndexedPassage) (PassageEvidence, bool) {
	if a.Start == nil || a.End == nil || *a.Start < 0 || *a.Start >= *a.End || a.ExactText == "" ||
		a.Occurrence == "" || a.Version == "" || a.Generation == "" {
		return PassageEvidence{}, false
	}
	var match PassageEvidence
	for _, p := range passages {
		if p.PlanPin.OccurrenceID != a.Occurrence || p.PlanPin.VersionID != a.Version || p.PlanPin.GenerationID != a.Generation {
			continue
		}
		for _, piece := range p.Pieces {
			turnStart, turnEnd := piece.TurnStart, piece.TurnEnd
			if turnEnd == 0 {
				turnStart, turnEnd = piece.Start, piece.End
			}
			if piece.ConversationID != a.Conversation || piece.TurnID != a.Turn ||
				turnStart > *a.Start || turnEnd < *a.End || piece.FieldPointer == "" {
				continue
			}
			start := piece.ChunkStart + (*a.Start - turnStart)
			end := piece.ChunkStart + (*a.End - turnStart)
			chars := []rune(p.Text)
			if start < 0 || end < start || end > len(chars) || end > piece.ChunkEnd || string(chars[start:end]) != a.ExactText {
				continue
			}
			if match.ChunkID != "" {
				if match.Span.Piece.FieldPointer != piece.FieldPointer {
					return PassageEvidence{}, false
				}
				continue
			}
			piece.ChunkStart, piece.ChunkEnd = start, end
			piece.Start, piece.End = piece.Start+*a.Start-turnStart, piece.Start+*a.End-turnStart
			piece.TurnStart, piece.TurnEnd = *a.Start, *a.End
			match = PassageEvidence{Plan: p.PlanPin, ChunkID: p.ChunkID, Span: EligibleSpan{Piece: piece, Text: a.ExactText}}
		}
	}
	return match, match.ChunkID != ""
}

type accountEvidence struct {
	row     reviewedAccount
	sources []PassageEvidence
}

func evidenceForAccount(scope HistoricalScope, account reviewedAccount, passages []IndexedPassage) []PassageEvidence {
	if account.Rev <= 0 || len(account.Anchors) == 0 || len(account.Support) == 0 ||
		slices.ContainsFunc(account.Support, func(r RevisionRef) bool { return !r.valid() }) {
		return nil
	}
	t := PassageTime{SaidAt: parseInstant(account.SaidAt), RecordedAt: parseInstant(account.RecordedAt), EventStart: parseInstant(account.EventStart), EventEnd: parseInstant(account.EventEnd)}
	// A reviewed speaker's own source words establish that they knew what
	// they said by the statement time. They do not establish when anybody
	// first learned the underlying event. Never use the P2 snapshot clock.
	if scope.AsOf != nil && t.SaidAt != nil && slices.Contains(account.Speakers, scope.PersonID) {
		snapshot := ""
		if account.Snapshot.valid() {
			snapshot = account.Snapshot.ItemID
		}
		t.Knowledge = []KnowledgeEvidence{{PersonID: scope.PersonID, SnapshotID: snapshot, KnownAt: *t.SaidAt, Basis: account.Support[0]}}
	}
	out := make([]PassageEvidence, 0, len(account.Anchors))
	for _, a := range account.Anchors {
		e, ok := locateAnchor(a, passages)
		if !ok {
			return nil
		}
		// A generated answer or later re-quotation cannot establish what a person knew earlier.
		piece := e.Span.Piece
		if scope.AsOf != nil && ((piece.Role != "user" && piece.Role != "human") ||
			piece.Time.SaidAt == nil || piece.Time.SaidAt.After(*scope.AsOf)) {
			return nil
		}
		e.Span.Piece.Time = t
		if !EligiblePiece(scope, e.Span.Piece) {
			return nil
		}
		out = append(out, e)
	}
	return out
}

func readAccounts(ctx context.Context, db *surrealdb.DB, scope HistoricalScope, passages []IndexedPassage) ([]accountEvidence, error) {
	if err := scope.Validate(); err != nil {
		return nil, err
	}
	if len(passages) == 0 {
		return nil, nil
	}
	plan := passages[0].PlanPin
	if err := plan.Validate(); err != nil {
		return nil, err
	}
	turns := make([]string, 0)
	seen := make(map[string]bool)
	for _, p := range passages {
		if p.PlanPin != plan {
			return nil, errors.New("Analysis evidence requires one pinned package plan")
		}
		for _, piece := range p.Pieces {
			if !seen[piece.TurnID] {
				turns = append(turns, piece.TurnID)
				seen[piece.TurnID] = true
			}
		}
	}
	rows, err := readRows[reviewedAccount](ctx, db, accountsSQL, map[string]any{
		"package": plan.PackageID, "turns": turns, "person": scope.PersonID,
	})
	if err != nil {
		return nil, err
	}
	out := make([]accountEvidence, 0, len(rows))
	for _, r := range rows {
		if e := evidenceForAccount(scope, r, passages); len(e) != 0 {
			out = append(out, accountEvidence{row: r, sources: e})
		}
	}
	return out, nil
}

// ReadEligibleEvidence reopens reviewed exact spans inside the pinned index.
// Rank these individually for scoped searches, including historical searches
// whose approved chunk contains a later statement. Missing support yields no hit.
func ReadEligibleEvidence(ctx context.Context, db *surrealdb.DB, scope HistoricalScope, passages []IndexedPassage) ([]PassageEvidence, error) {
	accounts, err := readAccounts(ctx, db, scope, passages)
	if err != nil {
		return nil, err
	}
	var out []PassageEvidence
	for _, a := range accounts {
		out = append(out, a.sources...)
	}
	return out, nil
}

func containsSeed(s PassageEvidence, seed PassageEvidence) bool {
	p, q := s.Span.Piece, seed.Span.Piece
	return s.Plan == seed.Plan && s.ChunkID == seed.ChunkID &&
		p.ConversationID == q.ConversationID && p.TurnID == q.TurnID && p.FieldPointer == q.FieldPointer &&
		p.Start < q.End && q.Start < p.End
}

func supportedCorrection(scope HistoricalScope, edge reviewedCorrection, subject, object accountEvidence) bool {
	if edge.Subject == edge.Object || edge.ID == "" || edge.Decision == "" || edge.RecordedAt == "" ||
		subject.row.Rev != edge.SubjectRev || object.row.Rev != edge.ObjectRev || len(edge.Support) == 0 {
		return false
	}
	if scope.SnapshotID != "" && (!edge.Snapshot.valid() || edge.Snapshot.ItemID != scope.SnapshotID) {
		return false
	}
	if scope.EventStart != nil && edge.AppliesTo != "" {
		end := parseInstant(edge.AppliesTo)
		if end == nil || end.Before(*scope.EventStart) {
			return false
		}
	}
	if scope.EventEnd != nil && edge.AppliesFrom != "" {
		start := parseInstant(edge.AppliesFrom)
		if start == nil || start.After(*scope.EventEnd) {
			return false
		}
	}
	for _, r := range edge.Support {
		if !r.valid() || (!slices.Contains(subject.row.Support, r) && !slices.Contains(object.row.Support, r)) {
			return false
		}
	}
	// This traversal verifies the support carried by its two endpoints. An
	// additional basis needs its own eligible source read before expansion.
	for _, b := range edge.Basis {
		if b != edge.Subject && b != edge.Object {
			return false
		}
	}
	if scope.AsOf == nil {
		return true
	}
	// Later editorial linking of two older statements is hindsight. This
	// edge contract carries no separately dated act of correction, so it
	// cannot establish the relationship before the edge was recorded.
	recorded := parseInstant(edge.RecordedAt)
	if recorded == nil || recorded.After(*scope.AsOf) || !slices.Contains(edge.Basis, edge.Subject) {
		return false
	}
	// A source span for the correcting act must actually have survived
	// the speaker, snapshot, temporal and native source checks above.
	for _, source := range subject.sources {
		piece := source.Span.Piece
		if !EligiblePiece(scope, piece) {
			continue
		}
		for _, known := range piece.Time.Knowledge {
			if known.PersonID == scope.PersonID && known.Basis.valid() &&
				slices.Contains(edge.Support, known.Basis) && slices.Contains(subject.row.Support, known.Basis) {
				return true
			}
		}
	}
	return false
}

// ReadReviewedCorrections follows only reviewed corrects edges touching the
// selected hit. Scope and check support at both ends before applying limit.
// The selected source span must come from the same pinned approved plan.
func ReadReviewedCorrections(ctx context.Context, db *surrealdb.DB, scope HistoricalScope, seed PassageEvidence, passages []IndexedPassage, limit int) ([]CorrectionHit, error) {
	if err := scope.Validate(); err != nil {
		return nil, err
	}
	if len(passages) == 0 || limit <= 0 {
		return nil, nil
	}
	if err := seed.Plan.Validate(); err != nil {
		return nil, err
	}
	if seed.Plan != passages[0].PlanPin || seed.ChunkID == "" || seed.Span.Piece.End <= seed.Span.Piece.Start {
		return nil, errors.New("graph seed is outside the selected passage plan")
	}
	accounts, err := readAccounts(ctx, db, scope, passages)
	if err != nil {
		return nil, err
	}
	available := make(map[string]accountEvidence, len(accounts))
	var seeds []string
	for _, a := range accounts {
		available[a.row.ItemID] = a
		if slices.ContainsFunc(a.sources, func(s PassageEvidence) bool { return containsSeed(s, seed) }) {
			seeds = append(seeds, a.row.ItemID)
		}
	}
	if len(seeds) == 0 {
		return nil, nil
	}
	edges, err := readRows[reviewedCorrection](ctx, db, correctionsSQL, map[string]any{
		"package": seed.Plan.PackageID, "seeds": seeds,
	})
	if err != nil {
		return nil, err
	}
	var hits []CorrectionHit
	for _, e := range edges {
		s, subjectFound := available[e.Subject]
		o, objectFound := available[e.Object]
		if !subjectFound || !objectFound || !supportedCorrection(scope, e, s, o) {
			continue
		}
		hits = append(hits, CorrectionHit{
			RelationID: e.ID, Decision: e.Decision, RecordedAt: e.RecordedAt,
			Subject: e.Subject, SubjectRevision: e.SubjectRev, SubjectSource: s.sources,
			Object: e.Object, ObjectRevision: e.ObjectRev, ObjectSource: o.sources,
			Basis: e.Basis, Support: e.Support, Snapshot: e.Snapshot,
		})
		if len(hits) == limit {
			break
		}
	}
	return hits, nil
}
