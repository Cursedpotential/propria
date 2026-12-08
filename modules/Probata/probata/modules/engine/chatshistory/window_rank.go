package chatshistory

import (
	"context"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"math"
	"regexp"
	"sort"
	"strings"
	"unicode"

	"github.com/surrealdb/surrealdb.go/v2/contrib/surrealql"
	"github.com/surrealdb/surrealdb.go/v2/pkg/models"
)

const windowTable = "chat_passage_window"
const windowRecipe = "native-field-w192-stride128-r3000-v1"
const maxWindowCandidates = 100

type windowRow struct {
	ChunkID    string `cbor:"chunk_id"`
	SourceHash string `cbor:"source_hash"`
	Count      int    `cbor:"window_count"`
	Vectors    []byte `cbor:"window_vectors"`
}

func hashJSON(value any) (string, error) {
	encoded, err := json.Marshal(value)
	if err != nil {
		return "", err
	}
	hash := sha256.Sum256(encoded)
	return hex.EncodeToString(hash[:]), nil
}

// The cutoffs reproduce the measured query experiment. Split within a
// single mapped native field and keep its original whitespace and Unicode.
func sourceWindows(passage IndexedPassage) ([]string, error) {
	spans, err := FilterPassage(HistoricalScope{}, passage)
	if err != nil {
		return nil, err
	}
	var windows []string
	for _, span := range spans {
		var starts, ends []int
		inside := false
		for i, r := range span.Text {
			if unicode.IsSpace(r) {
				if inside {
					ends = append(ends, i)
				}
				inside = false
			} else if !inside {
				starts = append(starts, i)
				inside = true
			}
		}
		if inside {
			ends = append(ends, len(span.Text))
		}
		for start := 0; start < len(starts); start += 128 {
			end := min(start+192, len(starts))
			text := span.Text[starts[start]:ends[end-1]]
			runes := []rune(text)
			if len(runes) > 3500 {
				// A long unbroken token can otherwise defeat the word bound.
				for i := 0; i < len(runes); i += 2500 {
					windows = append(windows, string(runes[i:min(i+3000, len(runes))]))
				}
			} else {
				windows = append(windows, text)
			}
			if end == len(starts) {
				break
			}
		}
	}
	if len(windows) == 0 {
		return nil, errors.New("approved passage has no native text windows")
	}
	return windows, nil
}

func windowQuery(pinHash string, cfg embeddingConfig) *surrealql.SelectQuery {
	models := append([]string{cfg.Model}, cfg.Compatible...)
	return surrealql.Select(windowTable).WhereEq("pin_hash", pinHash).
		WhereEq("recipe", windowRecipe).WhereEq("embedding_space", cfg.Space).
		WhereEq("embedding_dim", cfg.Dimensions).WhereIn("embedding_model", models).
		Where("window_count > 0")
}

func normalizedVector(vector []float64) ([]float64, error) {
	var norm float64
	for _, x := range vector {
		norm += x * x
	}
	if norm <= 0 || math.IsNaN(norm) || math.IsInf(norm, 0) {
		return nil, errors.New("window ranking requires finite nonzero vectors")
	}
	scale := 1 / math.Sqrt(norm)
	out := make([]float64, len(vector))
	for i, x := range vector {
		out[i] = x * scale
	}
	return out, nil
}

func appendWindowVector(dst []byte, vector []float64) ([]byte, error) {
	unit, err := normalizedVector(vector)
	if err != nil {
		return nil, err
	}
	for _, value := range unit {
		dst = binary.LittleEndian.AppendUint32(dst, math.Float32bits(float32(value)))
	}
	return dst, nil
}

// EnsurePassageWindows publishes all of one approved parent's vectors with a
// single CREATE. Failed batches leave no visible partial record. A concurrent
// retry can only adopt the identical input/recipe. A new recipe has a new ID.
func (s *Store) EnsurePassageWindows(ctx context.Context, passage IndexedPassage) error {
	if err := passage.PlanPin.Validate(); err != nil {
		return err
	}
	if passage.ChunkID == "" {
		return errors.New("window index requires an approved chunk ID")
	}
	windows, err := sourceWindows(passage)
	if err != nil {
		return err
	}
	cfg := s.embeddings.settings
	pinHash, err := hashJSON(passage.PlanPin)
	if err != nil {
		return err
	}
	sourceHash, err := hashJSON(passage)
	if err != nil {
		return err
	}

	readExisting := func() (bool, error) {
		query := windowQuery(pinHash, cfg).Fields("source_hash", "window_count").WhereEq("chunk_id", passage.ChunkID).Limit(2)
		rows, err := execute[[]windowRow](ctx, s.db, query)
		if err != nil {
			return false, err
		}
		if len(rows) == 0 {
			return false, nil
		}
		if len(rows) != 1 || rows[0].SourceHash != sourceHash || rows[0].Count != len(windows) {
			return false, errors.New("existing passage windows differ from the approved source")
		}
		return true, nil
	}
	if ok, err := readExisting(); ok || err != nil {
		return err
	}

	encoded := make([]byte, 0, len(windows)*cfg.Dimensions*4)
	for i := 0; i < len(windows); i += 16 {
		batch, err := s.embeddings.embedBatch(ctx, "passage", windows[i:min(i+16, len(windows))])
		if err != nil {
			return err
		}
		for _, v := range batch {
			encoded, err = appendWindowVector(encoded, v)
			if err != nil {
				return err
			}
		}
	}

	id := models.NewRecordID(windowTable, []any{pinHash, passage.ChunkID, windowRecipe, cfg.Space, cfg.Dimensions})
	row := map[string]any{"pin_hash": pinHash, "chunk_id": passage.ChunkID, "source_hash": sourceHash,
		"recipe": windowRecipe, "embedding_model": cfg.Model, "embedding_space": cfg.Space, "embedding_dim": cfg.Dimensions,
		"window_count": len(windows), "window_vectors": encoded}
	_, err = execute[any](ctx, s.db, surrealql.Create(id).Content(row).ReturnNone())
	if err != nil {
		if ok, readErr := readExisting(); ok && readErr == nil {
			return nil
		}
	}
	return err
}

// WindowChunkIDs reads only atomically published windows belonging to the
// compatible recipe and embedding space for this immutable approved plan.
func (s *Store) WindowChunkIDs(ctx context.Context, pin PlanPin) ([]string, error) {
	if err := pin.Validate(); err != nil {
		return nil, err
	}
	hash, err := hashJSON(pin)
	if err != nil {
		return nil, err
	}
	return execute[[]string](ctx, s.db, windowQuery(hash, s.embeddings.settings).Value("chunk_id"))
}

var queryConnectors = regexp.MustCompile(`(?i)\b(?:before|after|during|against|between|under|without|when|which|where|while|through|since|and|or|about|over|if|regarding|because|from|to protect|instead of)\b`)
var queryWords = regexp.MustCompile(`[\pL\pN]+`)

// Decompose a multi-part request without adding synonyms or domain labels.
func queryConcepts(query string) []string {
	var concepts []string
	for _, part := range queryConnectors.Split(query, -1) {
		if len(queryWords.FindAllString(part, 3)) == 3 {
			concepts = append(concepts, strings.Trim(part, " ,?.!"))
			if len(concepts) == 4 {
				break
			}
		}
	}
	if len(concepts) < 2 {
		words := queryWords.FindAllString(query, -1)
		if len(words) < 6 {
			return nil
		}
		mid := (len(words) + 1) / 2
		concepts = []string{strings.Join(words[:mid], " "), strings.Join(words[mid:], " ")}
	}
	return concepts
}

// Query vectors are unit-length. Read each stored F32 once for all query legs.
func maxWindowScores(row windowRow, queries [][]float64, dimensions int) ([]float64, []int, error) {
	if dimensions < 1 || row.Count < 1 || len(row.Vectors)%4 != 0 || len(row.Vectors)/4/dimensions != row.Count ||
		len(row.Vectors)/4%dimensions != 0 {
		return nil, nil, errors.New("stored passage window dimensions are inconsistent")
	}
	scores := make([]float64, len(queries))
	for i, q := range queries {
		if len(q) != dimensions {
			return nil, nil, errors.New("window query dimension differs from its embedding space")
		}
		scores[i] = math.Inf(-1)
	}
	best := make([]int, len(queries))
	dots := make([]float64, len(queries))
	for win := 0; win < row.Count; win++ {
		clear(dots)
		for d := 0; d < dimensions; d++ {
			offset := 4 * (win*dimensions + d)
			v := float64(math.Float32frombits(binary.LittleEndian.Uint32(row.Vectors[offset:])))
			if math.IsInf(v, 0) || math.IsNaN(v) {
				return nil, nil, errors.New("stored passage window has a nonfinite component")
			}
			for k, q := range queries {
				dots[k] += v * q[d]
			}
		}
		for k, dot := range dots {
			if dot > scores[k] {
				scores[k], best[k] = dot, win
			}
		}
	}
	return scores, best, nil
}

func fuseWindowScores(hits []Hit, scores [][]float64) []Hit {
	if len(hits) == 0 {
		return hits
	}
	legs := len(scores[0])
	order := make([]int, len(hits))
	for i := range hits {
		hits[i].Score = 0
		hits[i].ConceptRanks = make([]int, legs-1)
	}
	for leg := 0; leg <= legs; leg++ {
		for i := range order {
			order[i] = i
		}
		sort.SliceStable(order, func(i, j int) bool {
			a, b := order[i], order[j]
			if leg < legs {
				return scores[a][leg] > scores[b][leg]
			}
			ra, rb := hits[a].KeywordRank, hits[b].KeywordRank
			return ra > 0 && (rb <= 0 || ra < rb)
		})
		for idx, row := range order {
			if leg == legs && hits[row].KeywordRank <= 0 {
				break
			}
			rank := idx + 1
			hits[row].Score += 1 / (60 + float64(rank))
			if leg == 0 {
				hits[row].WindowRank = rank
			} else if leg < legs {
				hits[row].ConceptRanks[leg-1] = rank
			}
		}
	}
	sort.SliceStable(hits, func(i, j int) bool { return hits[i].Score > hits[j].Score })
	return hits
}

// RankPassageWindows reranks bounded, already-eligible current-view candidates.
// Historical or event-scoped retrieval uses separately filtered native evidence;
// a vector precomputed over a complete field must never enter that path.
func (s *Store) RankPassageWindows(ctx context.Context, pin PlanPin, scope HistoricalScope, query string, queryVector []float64, candidates []Hit) ([]Hit, error) {
	if err := scope.Validate(); err != nil {
		return nil, err
	}
	if scope.AsOf != nil || scope.EventStart != nil || scope.EventEnd != nil {
		return nil, errors.New("whole-source windows cannot rank a restricted knowledge or event view")
	}
	if err := pin.Validate(); err != nil {
		return nil, err
	}
	if len(candidates) > maxWindowCandidates {
		return nil, errors.New("too many passage window candidates")
	}
	if len(candidates) == 0 {
		return []Hit{}, nil
	}
	cfg := s.embeddings.settings
	pinHash, err := hashJSON(pin)
	if err != nil {
		return nil, err
	}
	ids := make([]string, len(candidates))
	for i, h := range candidates {
		if h.Passage.PlanPin != pin || h.Passage.ChunkID == "" {
			return nil, errors.New("window candidates must belong to one approved plan")
		}
		ids[i] = h.Passage.ChunkID
	}
	// Bound each DB response independently of how many candidates the caller
	// requests; a set of 100 long parents can contain many megabytes of vectors.
	rows := make(map[string]windowRow, len(ids))
	for i := 0; i < len(ids); i += 8 {
		q := windowQuery(pinHash, cfg).Fields("chunk_id", "source_hash", "window_count", "window_vectors").WhereIn("chunk_id", ids[i:min(i+8, len(ids))])
		batch, err := execute[[]windowRow](ctx, s.db, q)
		if err != nil {
			return nil, err
		}
		for _, r := range batch {
			if _, dup := rows[r.ChunkID]; dup {
				return nil, errors.New("duplicate compatible window records")
			}
			rows[r.ChunkID] = r
		}
	}
	if len(rows) == 0 {
		return []Hit{}, nil
	}
	full, err := normalizedVector(queryVector)
	if err != nil {
		return nil, err
	}
	queries := [][]float64{full}
	if concepts := queryConcepts(query); len(concepts) > 0 {
		extra, err := s.embeddings.embedBatch(ctx, "query", concepts)
		if err != nil {
			return nil, err
		}
		for _, v := range extra {
			unit, err := normalizedVector(v)
			if err != nil {
				return nil, err
			}
			queries = append(queries, unit)
		}
	}
	var hits []Hit
	var scores [][]float64
	for _, candidate := range candidates {
		row, found := rows[candidate.Passage.ChunkID]
		if !found {
			continue
		}
		sourceHash, err := hashJSON(candidate.Passage)
		if err != nil {
			return nil, err
		}
		if sourceHash != row.SourceHash {
			return nil, errors.New("ranked passage differs from its window source hash")
		}
		values, best, err := maxWindowScores(row, queries, cfg.Dimensions)
		if err != nil {
			return nil, err
		}
		windows, err := sourceWindows(candidate.Passage)
		if err != nil {
			return nil, err
		}
		if len(windows) != row.Count {
			return nil, errors.New("window count differs from the approved native fields")
		}
		seen := make(map[int]bool, len(best))
		for _, i := range best {
			if !seen[i] {
				candidate.MatchedWindows = append(candidate.MatchedWindows, windows[i])
				seen[i] = true
			}
		}
		hits = append(hits, candidate)
		scores = append(scores, values)
	}
	return fuseWindowScores(hits, scores), nil
}
