// Package chatshistory retrieves evidence from approved, revision-pinned chat passages.
package chatshistory

import (
	"errors"
	"time"
	"unicode/utf8"
)

// HistoricalScope is applied to each source span before ranking or use as
// evidence. A snapshot alone does not identify who knew something.
type HistoricalScope struct {
	PersonID   string     `json:"person_id,omitempty"`
	SnapshotID string     `json:"snapshot_id,omitempty"`
	AsOf       *time.Time `json:"as_of,omitempty"`
	EventStart *time.Time `json:"event_start,omitempty"`
	EventEnd   *time.Time `json:"event_end,omitempty"`
}

func (s HistoricalScope) Validate() error {
	if (s.PersonID == "") != (s.AsOf == nil) || (s.SnapshotID != "" && s.AsOf == nil) {
		return errors.New("a historical view requires a person and an as-of time")
	}
	if s.EventStart != nil && s.EventEnd != nil && s.EventEnd.Before(*s.EventStart) {
		return errors.New("event range ends before it starts")
	}
	return nil
}

// RevisionRef addresses a specific source-backed record independently of its label.
type RevisionRef struct {
	Namespace  string `json:"namespace" cbor:"namespace"`
	Database   string `json:"database" cbor:"database"`
	ItemID     string `json:"item_id" cbor:"item_id"`
	RevisionID string `json:"revision_id" cbor:"revision_id"`
}

func (r RevisionRef) valid() bool {
	return r.Namespace != "" && r.Database != "" && r.ItemID != "" && r.RevisionID != ""
}

// KnowledgeEvidence identifies the holder and basis of knowledge about this
// exact source piece. RecordedAt and export account ownership never supply it.
type KnowledgeEvidence struct {
	PersonID   string      `json:"person_id"`
	SnapshotID string      `json:"snapshot_id,omitempty"`
	KnownAt    time.Time   `json:"known_at"`
	Basis      RevisionRef `json:"basis"`
}

type PassageTime struct {
	SaidAt     *time.Time          `json:"said_at,omitempty"`
	EventStart *time.Time          `json:"event_start,omitempty"`
	EventEnd   *time.Time          `json:"event_end,omitempty"`
	RecordedAt *time.Time          `json:"recorded_at,omitempty"`
	Knowledge  []KnowledgeEvidence `json:"knowledge,omitempty"`
}

// SourcePiece maps a half-open code-point span from a native field into
// assembled chunk text. Synthetic separators lie between mapped pieces.
type SourcePiece struct {
	ConversationID string      `json:"conversation_id"`
	TurnID         string      `json:"turn_id"`
	FieldPointer   string      `json:"field_pointer"`
	Author         string      `json:"author,omitempty"`
	Role           string      `json:"role,omitempty"`
	Start          int         `json:"start"`
	End            int         `json:"end"`
	TurnStart      int         `json:"turn_start"`
	TurnEnd        int         `json:"turn_end"`
	ChunkStart     int         `json:"chunk_start"`
	ChunkEnd       int         `json:"chunk_end"`
	Time           PassageTime `json:"time"`
}

type EligibleSpan struct {
	Piece SourcePiece `json:"piece"`
	Text  string      `json:"text"`
}

// EligiblePiece uses the date on an actual statement as well as sourced
// discovery. A later speaker's hindsight account never becomes earlier text.
// Event bounds are inclusive. A missing bound cannot establish overlap on
// that side of a requested range; instant events have equal start and end.
func EligiblePiece(s HistoricalScope, piece SourcePiece) bool {
	t := piece.Time
	if s.Validate() != nil || (t.EventStart != nil && t.EventEnd != nil && t.EventEnd.Before(*t.EventStart)) {
		return false
	}
	if s.EventStart != nil && (t.EventEnd == nil || t.EventEnd.Before(*s.EventStart)) {
		return false
	}
	if s.EventEnd != nil && (t.EventStart == nil || t.EventStart.After(*s.EventEnd)) {
		return false
	}
	if s.AsOf == nil {
		return true
	}
	if t.SaidAt == nil || t.SaidAt.After(*s.AsOf) {
		return false
	}
	for _, k := range t.Knowledge {
		if k.PersonID == s.PersonID && (s.SnapshotID == "" || s.SnapshotID == k.SnapshotID) &&
			!k.KnownAt.IsZero() && !k.KnownAt.After(*s.AsOf) && k.Basis.valid() {
			return true
		}
	}
	return false
}

// FilterPassage returns only independently eligible text. Callers must rank
// these spans using their own words/vectors, never the mixed chunk's vector.
func FilterPassage(scope HistoricalScope, p IndexedPassage) ([]EligibleSpan, error) {
	if err := scope.Validate(); err != nil {
		return nil, err
	}
	if !utf8.ValidString(p.Text) {
		return nil, errors.New("passage is not valid UTF-8")
	}
	chars := []rune(p.Text)
	out := make([]EligibleSpan, 0, len(p.Pieces))
	last := 0
	for _, piece := range p.Pieces {
		if piece.ConversationID == "" || piece.TurnID == "" || piece.FieldPointer == "" ||
			piece.Start < 0 || piece.End <= piece.Start || piece.ChunkStart < last ||
			piece.ChunkEnd > len(chars) || piece.End-piece.Start != piece.ChunkEnd-piece.ChunkStart {
			return nil, errors.New("invalid source-piece coordinates")
		}
		last = piece.ChunkEnd
		if EligiblePiece(scope, piece) {
			out = append(out, EligibleSpan{Piece: piece, Text: string(chars[piece.ChunkStart:piece.ChunkEnd])})
		}
	}
	return out, nil
}
