package chatshistory

import (
	"context"
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"
	"unicode"

	"github.com/surrealdb/surrealdb.go/v2/contrib/surrealql"
)

type Hit struct {
	MatchedWindows []string       `json:"matched_windows,omitempty"`
	Passage        IndexedPassage `json:"passage"`
	KeywordRank    int            `json:"keyword_rank,omitempty"`
	SemanticRank   int            `json:"semantic_rank,omitempty"`
	Score          float64        `json:"score"`
	WindowRank     int            `json:"window_rank,omitempty"`
	ConceptRanks   []int          `json:"concept_ranks,omitempty"`
}

// Search applies exact Package/source/plan/model constraints in both query
// legs before top-k. The operation receives an owner-resolved pin.
func (s *Store) Search(ctx context.Context, pin PlanPin, query string, scope HistoricalScope, limit int) ([]Hit, error) {
	if err := pin.Validate(); err != nil {
		return nil, err
	}
	if err := scope.Validate(); err != nil {
		return nil, err
	}
	if strings.TrimSpace(query) == "" || limit < 1 || limit > 100 {
		return nil, errors.New("Chats search requires a query and a limit between 1 and 100")
	}
	if scope.AsOf != nil || scope.EventStart != nil || scope.EventEnd != nil {
		return s.searchEvidence(ctx, pin, query, scope, limit)
	}
	vector, err := s.embeddings.embed(ctx, "query", query)
	if err != nil {
		return nil, err
	}
	pool := max(48, limit)
	k := max(pool, limit*3)
	// The KNN operator requires integer literals. Only the bounded integer
	// above is formatted. The source scope, words and vector stay bound.
	legs := []*surrealql.SelectQuery{
		s.compatibleQuery(pin).Fields("chunk_id", "content", "pieces_json", "search::score(0) AS rank_score").
			Where("content @0@ ?", query).OrderByDesc("rank_score").OrderBy("chunk_id").Limit(k),
		s.compatibleQuery(pin).Fields("chunk_id", "content", "pieces_json", "vector::distance::knn() AS distance").
			Where(fmt.Sprintf("embedding <|%d,%d|> ?", k, max(k, 100)), vector).OrderBy("distance").OrderBy("chunk_id").Limit(k),
	}
	items := make(map[string]Hit)
	for leg, q := range legs {
		rows, err := execute[[]storedPassage](ctx, s.db, q)
		if err != nil {
			return nil, err
		}
		for i, row := range rows {
			key := row.ChunkID
			hit, exists := items[key]
			if !exists {
				hit.Passage, err = row.passage(pin)
				if err != nil {
					return nil, err
				}
			}
			if leg == 0 {
				hit.KeywordRank = i + 1
			} else {
				hit.SemanticRank = i + 1
			}
			items[key] = hit
		}
	}
	hits := make([]Hit, 0, len(items))
	for _, hit := range items {
		hits = append(hits, hit)
	}
	candidates := fuse(hits, pool)
	if len(candidates) == 0 {
		return candidates, nil
	}
	ranked, err := s.RankPassageWindows(ctx, pin, scope, query, vector, candidates)
	if err != nil {
		return nil, err
	}
	// Preserve literal source matches when cross-window ranking promotes a paraphrase.
	needle := strings.ToLower(strings.Join(strings.Fields(query), " "))
	if len(strings.Fields(needle)) > 1 {
		literal := func(text string) bool {
			return strings.Contains(strings.ToLower(strings.Join(strings.Fields(text), " ")), needle)
		}
		sort.SliceStable(ranked, func(i, j int) bool { return literal(ranked[i].Passage.Text) && !literal(ranked[j].Passage.Text) })
	}
	return ranked[:min(limit, len(ranked))], nil
}

func fuse(hits []Hit, limit int) []Hit {
	for i := range hits {
		for _, rank := range []int{hits[i].KeywordRank, hits[i].SemanticRank} {
			if rank > 0 {
				hits[i].Score += 1 / float64(60+rank)
			}
		}
	}
	sort.SliceStable(hits, func(i, j int) bool {
		if hits[i].Score != hits[j].Score {
			return hits[i].Score > hits[j].Score
		}
		return hits[i].Passage.ChunkID < hits[j].Passage.ChunkID
	})
	return hits[:min(limit, len(hits))]
}

// searchEvidence ranks independent, currently reviewed source spans. A vector
// made from an entire mixed chunk would leak later words into this ranking.
func (s *Store) searchEvidence(ctx context.Context, pin PlanPin, query string, scope HistoricalScope, limit int) ([]Hit, error) {
	rows, err := execute[[]storedPassage](ctx, s.db, s.compatibleQuery(pin).
		Fields("chunk_id", "content", "pieces_json").OrderBy("chunk_id"))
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
	if len(passages) == 0 {
		return []Hit{}, nil
	}
	evidence, err := ReadEligibleEvidence(ctx, s.db, scope, passages)
	if err != nil || len(evidence) == 0 {
		return []Hit{}, err
	}
	qvec, err := s.embeddings.embed(ctx, "query", query)
	if err != nil {
		return nil, err
	}
	hits := make([]Hit, 0, len(evidence))
	terms := make([][]string, 0, len(evidence))
	inputs := make([]string, 0, len(evidence))
	// One reviewed statement may refer to the same exact source piece as
	// another. Give that piece one vote in each ranking.
	type key struct {
		chunk, field, turn string
		start, end         int
	}
	seen := make(map[key]bool)
	for _, e := range evidence {
		p := e.Span.Piece
		k := key{e.ChunkID, p.FieldPointer, p.TurnID, p.Start, p.End}
		if seen[k] {
			continue
		}
		seen[k] = true
		// The original assembled chunk offsets stay on the citation. Text
		// contains just the eligible excerpt, with no neighboring context.
		hits = append(hits, Hit{Passage: IndexedPassage{PlanPin: pin, ChunkID: e.ChunkID, Text: e.Span.Text, Pieces: []SourcePiece{p}}})
		inputs = append(inputs, e.Span.Text)
		terms = append(terms, words(e.Span.Text))
	}
	// Bound requests to the provider. Inputs contain only independently
	// eligible slices, including when their original chunks were mixed.
	distances := make([]float64, 0, len(inputs))
	for start := 0; start < len(inputs); start += 16 {
		vectors, err := s.embeddings.embedBatch(ctx, "passage", inputs[start:min(start+16, len(inputs))])
		if err != nil {
			return nil, err
		}
		for _, vector := range vectors {
			distances = append(distances, cosine(qvec, vector))
		}
	}
	lex := bm25(words(query), terms)
	for leg, scores := range [][]float64{lex, distances} {
		order := make([]int, len(scores))
		for i := range order {
			order[i] = i
		}
		sort.SliceStable(order, func(i, j int) bool { return scores[order[i]] > scores[order[j]] })
		for i, pos := range order {
			if leg == 0 && scores[pos] > 0 {
				hits[pos].KeywordRank = i + 1
			} else if leg == 1 {
				hits[pos].SemanticRank = i + 1
			}
		}
	}
	return fuse(hits, limit), nil
}

func words(s string) []string {
	return strings.FieldsFunc(strings.ToLower(s), func(r rune) bool {
		return !unicode.IsLetter(r) && !unicode.IsNumber(r)
	})
}

// Match the source index's BM25 k1 and b on the eligible subcorpus.
func bm25(query []string, documents [][]string) []float64 {
	scores := make([]float64, len(documents))
	if len(documents) == 0 {
		return scores
	}
	total := 0
	for _, words := range documents {
		total += len(words)
	}
	if total == 0 {
		return scores
	}
	average := float64(total) / float64(len(documents))
	for _, term := range query {
		frequency := make([]int, len(documents))
		count := 0
		for i, doc := range documents {
			for _, word := range doc {
				if word == term {
					frequency[i]++
				}
			}
			if frequency[i] != 0 {
				count++
			}
		}
		idf := math.Log1p((float64(len(documents)-count) + 0.5) / (float64(count) + 0.5))
		for i, tf := range frequency {
			if tf > 0 {
				norm := 1.2 * (0.25 + 0.75*float64(len(documents[i]))/average)
				scores[i] += idf * 2.2 * float64(tf) / (float64(tf) + norm)
			}
		}
	}
	return scores
}

func cosine(a, b []float64) float64 {
	var dot, na, nb float64
	for i, v := range a {
		dot += v * b[i]
		na += v * v
		nb += b[i] * b[i]
	}
	return dot / math.Sqrt(na*nb)
}
