package chatshistory

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"github.com/surrealdb/surrealdb.go/v2/contrib/surrealql"
	"github.com/surrealdb/surrealdb.go/v2/pkg/models"
)

const passageTable = "chat_passage"

// PlanPin comes from the published generation and the owner's applied P2 decision.
type PlanPin struct {
	PackageID     string `json:"package_id"`
	OccurrenceID  string `json:"occurrence_id"`
	VersionID     string `json:"version_id"`
	ArchiveMember string `json:"archive_member"`
	GenerationID  string `json:"generation_id"`
	PlanRef       string `json:"plan_ref"`
	PlanRevision  int    `json:"plan_revision"`
	PlanDigest    string `json:"plan_digest"`
}

func (p PlanPin) Validate() error {
	if p.PackageID == "" || p.OccurrenceID == "" || p.VersionID == "" || p.GenerationID == "" ||
		p.PlanRef == "" || p.PlanRevision < 1 || p.PlanDigest == "" {
		return errors.New("incomplete published P2 plan pin")
	}
	return nil
}

type IndexedPassage struct {
	PlanPin PlanPin       `json:"plan_pin"`
	ChunkID string        `json:"chunk_id"`
	Text    string        `json:"text"`
	Pieces  []SourcePiece `json:"pieces"`
}

type Store struct {
	db         *surrealdb.DB
	embeddings *Embedder
}

func NewStore(db *surrealdb.DB, embeddings *Embedder) (*Store, error) {
	if db == nil || embeddings == nil {
		return nil, errors.New("Chats requires the Analysis SDK handle and configured embedder")
	}
	return &Store{db: db, embeddings: embeddings}, nil
}

func planQuery(p PlanPin) *surrealql.SelectQuery {
	return surrealql.Select(passageTable).WhereEq("package_id", p.PackageID).
		WhereEq("occurrence_id", p.OccurrenceID).WhereEq("version_id", p.VersionID).
		WhereEq("archive_member", p.ArchiveMember).WhereEq("generation_id", p.GenerationID).
		WhereEq("plan_ref", p.PlanRef).WhereEq("plan_revision", p.PlanRevision).WhereEq("plan_digest", p.PlanDigest)
}

func (s *Store) compatibleQuery(p PlanPin) *surrealql.SelectQuery {
	cfg := s.embeddings.settings
	models := append([]string{cfg.Model}, cfg.Compatible...)
	return planQuery(p).WhereEq("embedding_space", cfg.Space).WhereEq("embedding_dim", cfg.Dimensions).
		WhereIn("embedding_model", models)
}

func execute[T any](ctx context.Context, db *surrealdb.DB, q interface {
	Build() (string, map[string]any)
}) (T, error) {
	var zero T
	sql, vars := q.Build()
	result, err := surrealdb.Query[T](ctx, db, sql, vars)
	if err != nil {
		return zero, err
	}
	if result == nil || len(*result) != 1 || (*result)[0].Status != "OK" {
		return zero, errors.New("unexpected Chats query result")
	}
	return (*result)[0].Result, nil
}

func (s *Store) Index(ctx context.Context, passage IndexedPassage) error {
	p := passage.PlanPin
	if err := p.Validate(); err != nil {
		return err
	}
	if passage.ChunkID == "" || passage.Text == "" || len(passage.Pieces) == 0 {
		return errors.New("approved passage has no identity, text or source map")
	}
	if _, err := FilterPassage(HistoricalScope{}, passage); err != nil {
		return err
	}
	// Only separators may be unanchored. Never index hidden prefix/suffix text
	// that the source reader could not reproduce.
	chars := []rune(passage.Text)
	last := 0
	for _, piece := range passage.Pieces {
		if strings.TrimSpace(string(chars[last:piece.ChunkStart])) != "" {
			return errors.New("unmapped passage text")
		}
		last = piece.ChunkEnd
	}
	if strings.TrimSpace(string(chars[last:])) != "" {
		return errors.New("unmapped trailing passage text")
	}
	pieces, err := json.Marshal(passage.Pieces)
	if err != nil {
		return err
	}
	cfg := s.embeddings.settings
	id := models.NewRecordID(passageTable, []any{p.PackageID, p.OccurrenceID, p.VersionID, p.ArchiveMember,
		p.GenerationID, p.PlanRef, p.PlanRevision, p.PlanDigest, passage.ChunkID, cfg.Space, cfg.Dimensions})
	prior, err := execute[[]storedPassage](ctx, s.db, s.compatibleQuery(p).
		Fields("chunk_id", "content", "pieces_json").WhereEq("chunk_id", passage.ChunkID).Limit(1))
	if err != nil {
		return err
	}
	if len(prior) > 0 {
		if prior[0].Content != passage.Text || prior[0].Pieces != string(pieces) {
			return errors.New("stored passage differs from its pinned source or approved source map")
		}
		return s.EnsurePassageWindows(ctx, passage)
	}
	vector, err := s.embeddings.embed(ctx, "passage", passage.Text)
	if err != nil {
		return err
	}
	row := map[string]any{
		"package_id": p.PackageID, "occurrence_id": p.OccurrenceID, "version_id": p.VersionID,
		"archive_member": p.ArchiveMember, "generation_id": p.GenerationID, "plan_ref": p.PlanRef,
		"plan_revision": p.PlanRevision, "plan_digest": p.PlanDigest, "chunk_id": passage.ChunkID,
		"content": passage.Text, "pieces_json": string(pieces), "embedding": vector,
		"embedding_model": cfg.Model, "embedding_space": cfg.Space, "embedding_dim": cfg.Dimensions,
	}
	// CREATE preserves an immutable approved source on a racing retry.
	_, err = execute[any](ctx, s.db, surrealql.Create(id).Content(row).ReturnNone())
	if err != nil {
		prior, readErr := execute[[]storedPassage](ctx, s.db, s.compatibleQuery(p).
			Fields("chunk_id", "content", "pieces_json").WhereEq("chunk_id", passage.ChunkID).Limit(1))
		if readErr == nil && len(prior) == 1 && prior[0].Content == passage.Text && prior[0].Pieces == string(pieces) {
			return s.EnsurePassageWindows(ctx, passage)
		}
	}
	if err != nil {
		return err
	}
	return s.EnsurePassageWindows(ctx, passage)
}

type storedPassage struct {
	ChunkID string `cbor:"chunk_id" json:"chunk_id"`
	Content string `cbor:"content" json:"content"`
	Pieces  string `cbor:"pieces_json" json:"pieces_json"`
}

var ErrPassageNotFound = errors.New("pinned passage not found")

// Get reopens an indexed passage after the active plan or vector space changes.
func (s *Store) Get(ctx context.Context, pin PlanPin, chunkID string) (IndexedPassage, error) {
	if err := pin.Validate(); err != nil {
		return IndexedPassage{}, err
	}
	rows, err := execute[[]storedPassage](ctx, s.db, planQuery(pin).Fields("chunk_id", "content", "pieces_json").
		WhereEq("chunk_id", chunkID).Limit(1))
	if err != nil {
		return IndexedPassage{}, err
	}
	if len(rows) == 0 {
		return IndexedPassage{}, ErrPassageNotFound
	}
	return rows[0].passage(pin)
}

func (r storedPassage) passage(pin PlanPin) (IndexedPassage, error) {
	p := IndexedPassage{PlanPin: pin, ChunkID: r.ChunkID, Text: r.Content}
	if err := json.Unmarshal([]byte(r.Pieces), &p.Pieces); err != nil {
		return IndexedPassage{}, fmt.Errorf("invalid stored source pieces: %w", err)
	}
	return p, nil
}

type Coverage struct {
	State       string            `json:"state"`
	Expected    int               `json:"expected"`
	Completed   int               `json:"completed"`
	Failed      int               `json:"failed"`
	Excluded    int               `json:"excluded"`
	Outstanding int               `json:"outstanding"`
	Failures    map[string]string `json:"failures,omitempty"`
	Exclusions  map[string]string `json:"exclusions,omitempty"`
}

// Coverage joins the actual compatible index IDs to the complete manifest of
// approved chunk IDs and the workflow's recorded failures and deliberate exclusions.
func (s *Store) Coverage(ctx context.Context, pin PlanPin, expected []string, failed, excluded map[string]string) (Coverage, error) {
	var c Coverage
	if err := pin.Validate(); err != nil {
		return c, err
	}
	ids, err := execute[[]string](ctx, s.db, s.compatibleQuery(pin).Value("chunk_id"))
	if err != nil {
		return c, err
	}
	if _, err = reconcile(expected, ids, nil, nil); err != nil {
		return c, err
	}
	windowIDs, err := s.WindowChunkIDs(ctx, pin)
	if err != nil {
		return c, err
	}
	if len(windowIDs) > 0 {
		if _, err = reconcile(ids, windowIDs, nil, nil); err != nil {
			return c, err
		}
	}
	ready := make(map[string]bool, len(windowIDs))
	for _, id := range windowIDs {
		ready[id] = true
	}
	complete := make([]string, 0, len(ids))
	for _, id := range ids {
		if ready[id] {
			complete = append(complete, id)
		}
	}
	return reconcile(expected, complete, failed, excluded)
}

func reconcile(expected, ids []string, failed, excluded map[string]string) (Coverage, error) {
	var c Coverage
	if expected == nil {
		return c, errors.New("missing approved chunk ID set")
	}
	wanted := make(map[string]bool, len(expected))
	for _, id := range expected {
		if id == "" || wanted[id] {
			return c, errors.New("empty or duplicate approved chunk ID")
		}
		wanted[id] = true
	}
	done := make(map[string]bool, len(ids))
	for _, id := range ids {
		if !wanted[id] || done[id] {
			return c, errors.New("index contains an unexpected or duplicate approved chunk ID")
		}
		done[id] = true
	}
	c = Coverage{Expected: len(expected), Completed: len(done), Failures: map[string]string{}, Exclusions: map[string]string{}}
	for id, reason := range excluded {
		if !wanted[id] || done[id] || strings.TrimSpace(reason) == "" {
			return Coverage{}, errors.New("invalid exclusion for the approved set")
		}
		c.Exclusions[id] = reason
	}
	for id, reason := range failed {
		if !wanted[id] || excluded[id] != "" || strings.TrimSpace(reason) == "" {
			return Coverage{}, errors.New("invalid failure for the approved set")
		}
		if !done[id] {
			c.Failures[id] = reason
		}
	}
	c.Failed, c.Excluded = len(c.Failures), len(c.Exclusions)
	c.Outstanding = c.Expected - c.Completed - c.Excluded - c.Failed
	c.State = "partial"
	if c.Failed == 0 && c.Outstanding == 0 {
		c.State = "complete"
	}
	return c, nil
}
