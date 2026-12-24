package chatshistory

import (
	"context"
	"errors"
	"net/http"
	"os"
	"strings"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

func readSettingFile(name string) (string, error) {
	b, err := os.ReadFile(os.Getenv(name))
	if err != nil || strings.TrimSpace(string(b)) == "" {
		return "", errors.New("missing credential file for " + name)
	}
	return strings.TrimSpace(string(b)), nil
}

// OpenRuntime uses the Platform reader or the existing P2 worker writer. Each
// caller authenticates as its own database user against Analysis.
func OpenRuntime(ctx context.Context, writer bool) (*Store, func(), error) {
	return openEmbeddingRuntime(ctx, writer, LoadEmbedder)
}

// OpenMessageRuntime uses the same credential, endpoint and Analysis runtime,
// but the named human-message embedding profile rather than the AI-chat space.
func OpenMessageRuntime(ctx context.Context, writer bool) (*Store, func(), error) {
	return openEmbeddingRuntime(ctx, writer, LoadMessageEmbedder)
}

func openEmbeddingRuntime(ctx context.Context, writer bool, load func(string, string, string, *http.Client) (*Embedder, error)) (*Store, func(), error) {
	key, err := readSettingFile("LITELLM_API_KEY_FILE")
	if err != nil {
		return nil, nil, err
	}
	registry := os.Getenv("EMBEDDING_REGISTRY_FILE")
	if registry == "" {
		registry = "/app/registry/embedding.yaml"
	}
	embedder, err := load(registry, os.Getenv("LITELLM_BASE_URL"), key, nil)
	if err != nil {
		return nil, nil, err
	}
	db, closeDB, err := OpenAnalysis(ctx, writer)
	if err != nil {
		return nil, nil, err
	}
	s, err := NewStore(db, embedder)
	if err != nil {
		closeDB()
		return nil, nil, err
	}
	return s, closeDB, nil
}

// OpenAnalysis shares the database login. Text-only reads need no model client.
func OpenAnalysis(ctx context.Context, writer bool) (*surrealdb.DB, func(), error) {
	prefix := "ANALYSIS_SURREAL_"
	if writer {
		prefix = "PACKAGE_ANALYSIS_SURREAL_"
	}
	user := os.Getenv(prefix + "USER")
	if writer || user == "" {
		var err error
		user, err = readSettingFile(prefix + "USER_FILE")
		if err != nil {
			return nil, nil, err
		}
	}
	password, err := readSettingFile(prefix + "PASSWORD_FILE")
	if err != nil {
		return nil, nil, err
	}
	db, err := surrealdb.FromEndpointURLString(ctx, os.Getenv(prefix+"URL"))
	if err != nil {
		return nil, nil, err
	}
	closeDB := func() { _ = db.Close(context.Background()) }
	_, err = db.SignIn(ctx, &surrealdb.Auth{Namespace: "analysis", Database: "main", Username: user, Password: password})
	if err == nil {
		err = db.Use(ctx, "analysis", "main")
	}
	if err != nil {
		closeDB()
		return nil, nil, errors.New("Analysis database login failed")
	}
	return db, closeDB, nil
}

type SourceSelector struct {
	ConversationID string `json:"conversation_id"`
	TurnID         string `json:"turn_id"`
	FieldPointer   string `json:"field_pointer"`
	Start          int    `json:"start"`
	End            int    `json:"end"`
}

// ResolveCitation returns only previously indexed spans that still satisfy the
// caller's view. The Platform then verifies them again against original bytes.
func (s *Store) ResolveCitation(ctx context.Context, pin PlanPin, chunk string, scope HistoricalScope, selectors []SourceSelector) ([]SourcePiece, error) {
	if err := scope.Validate(); err != nil {
		return nil, err
	}
	p, err := s.Get(ctx, pin, chunk)
	if err != nil {
		return nil, err
	}
	var candidates []SourcePiece
	if scope.AsOf != nil || scope.EventStart != nil || scope.EventEnd != nil {
		evidence, err := ReadEligibleEvidence(ctx, s.db, scope, []IndexedPassage{p})
		if err != nil {
			return nil, err
		}
		for _, e := range evidence {
			candidates = append(candidates, e.Span.Piece)
		}
	} else {
		candidates = p.Pieces
	}
	return selectPieces(candidates, selectors)
}

// A reviewed claim can cite part of an eligible native field. Accept a strict
// subspan only within a single already authorized piece and preserve its map.
func selectPieces(candidates []SourcePiece, selectors []SourceSelector) ([]SourcePiece, error) {
	if len(selectors) == 0 {
		return nil, ErrPassageNotFound
	}
	out := make([]SourcePiece, 0, len(selectors))
	for _, key := range selectors {
		if key.Start < 0 || key.End <= key.Start {
			return nil, ErrPassageNotFound
		}
		found := false
		for _, p := range candidates {
			if key.ConversationID != p.ConversationID || key.TurnID != p.TurnID || key.FieldPointer != p.FieldPointer ||
				key.Start < p.Start || key.End > p.End {
				continue
			}
			if found {
				continue
			}
			p.ChunkEnd = p.ChunkStart + key.End - p.Start
			p.ChunkStart += key.Start - p.Start
			if p.TurnEnd != 0 {
				p.TurnEnd = p.TurnStart + key.End - p.Start
				p.TurnStart += key.Start - p.Start
			}
			p.Start, p.End = key.Start, key.End
			if len(out) > 0 && p.ChunkStart < out[len(out)-1].ChunkEnd {
				return nil, ErrPassageNotFound
			}
			out = append(out, p)
			found = true
		}
		if !found {
			return nil, ErrPassageNotFound
		}
	}
	return out, nil
}

// Corrections includes reviewed edges only within the same approved generation.
func (s *Store) Corrections(ctx context.Context, pin PlanPin, scope HistoricalScope, chunk string, piece SourceSelector, limit int) ([]CorrectionHit, error) {
	resolved, err := s.ResolveCitation(ctx, pin, chunk, scope, []SourceSelector{piece})
	if err != nil {
		return nil, err
	}
	rows, err := execute[[]storedPassage](ctx, s.db, s.compatibleQuery(pin).Fields("chunk_id", "content", "pieces_json").OrderBy("chunk_id"))
	if err != nil {
		return nil, err
	}
	passages := make([]IndexedPassage, 0, len(rows))
	for _, row := range rows {
		p, err := row.passage(pin)
		if err != nil {
			return nil, err
		}
		passages = append(passages, p)
	}
	return ReadReviewedCorrections(ctx, s.db, scope, PassageEvidence{Plan: pin, ChunkID: chunk, Span: EligibleSpan{Piece: resolved[0]}}, passages, limit)
}
