package chatshistory

// Human message semantic passages reuse the configured chat embedder, but never
// share the AI conversation table or index raw copies.
import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"github.com/surrealdb/surrealdb.go/v2/pkg/models"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	MessageIndexWorkflowName = "IndexNormalizedMessagePassages"
	MessageIndexActivityName = "IndexNormalizedMessagePage"
	messagePassageTable      = "message_passage"
	messageRecipe            = "thread-24-rune-2400-overlap-240-v1"
	messagePageSize          = 24
	messageRuneLimit         = 2400
	messageOverlap           = 240
)

// An explicit thread is required. Continue the same thread by exact timestamp
// and record ID, not an offset that moves when earlier records are inserted.
type MessageIndexRequest struct {
	Thread     string `json:"thread"`
	AfterID    string `json:"after_id,omitempty"`
	AfterDate  string `json:"after_date,omitempty"`
	BeforeDate string `json:"before_date"`
	LimitPages int    `json:"limit_pages"`
}

type MessageIndexReceipt struct {
	NextID           string `json:"next_id,omitempty"`
	NextDate         string `json:"next_date,omitempty"`
	Read             int    `json:"read"`
	EmbeddedMessages int    `json:"embedded_messages"`
	Empty            int    `json:"empty"`
	MissingAnchor    int    `json:"missing_anchor"`
	Created          int    `json:"created"`
	Existing         int    `json:"existing"`
	Done             bool   `json:"done"`
	Model            string `json:"embedding_model"`
	Space            string `json:"embedding_space"`
	Dimension        int    `json:"embedding_dim"`
	Recipe           string `json:"recipe"`
	PageHash         string `json:"page_hash"`
}

type messageRow struct {
	ID        string `cbor:"mid"`
	Raw       string `cbor:"raw_id"`
	Date      string `cbor:"date_text"`
	Direction string `cbor:"direction"`
	Body      string `cbor:"text"`
	Pin       string `cbor:"pin"`
}

type messagePiece struct {
	Message string `json:"message"`
	Raw     string `json:"raw"`
	Pin     string `json:"pin"`
	Start   int    `json:"start"`
	End     int    `json:"end"`
}

type messagePassage struct {
	Text   string
	Pieces []messagePiece
}

func messageDigest(v any) string {
	b, _ := json.Marshal(v)
	h := sha256.Sum256(b)
	return hex.EncodeToString(h[:])
}

// Keep each passage within a rune budget, with whole-message anchors. A long
// individual message is windows of original runes with an overlap, not clipped.
func messagePassages(rows []messageRow) ([]messagePassage, MessageIndexReceipt) {
	var out []messagePassage
	receipt := MessageIndexReceipt{Read: len(rows)}
	var current messagePassage
	flush := func() {
		if len(current.Pieces) > 0 {
			out = append(out, current)
			current = messagePassage{}
		}
	}
	appendPiece := func(r messageRow, body []rune, start, end int) {
		prefix := r.Direction + ": "
		text := prefix + string(body[start:end])
		if len([]rune(current.Text))+1+len([]rune(text)) > messageRuneLimit {
			flush()
		}
		if current.Text != "" {
			current.Text += "\n"
		}
		current.Text += text
		current.Pieces = append(current.Pieces, messagePiece{r.ID, r.Raw, r.Pin, start, end})
	}
	for _, r := range rows {
		if r.Raw == "" || r.Pin == "" {
			receipt.MissingAnchor++
			continue
		}
		if strings.TrimSpace(r.Body) == "" {
			receipt.Empty++
			continue
		}
		receipt.EmbeddedMessages++
		body := []rune(r.Body)
		room := messageRuneLimit - len([]rune(r.Direction+": "))
		if len(body) <= room {
			appendPiece(r, body, 0, len(body))
			continue
		}
		flush()
		for start := 0; start < len(body); {
			end := min(start+room, len(body))
			appendPiece(r, body, start, end)
			flush()
			if end == len(body) {
				break
			}
			start = end - messageOverlap
		}
	}
	flush()
	return out, receipt
}

func (r MessageIndexRequest) validate() error {
	if !strings.HasPrefix(r.Thread, "thread:") || r.LimitPages < 1 || r.LimitPages > 100 {
		return errors.New("explicit thread and 1-100 page bound required")
	}
	end, err := time.Parse(time.RFC3339Nano, r.BeforeDate)
	if err != nil || end.IsZero() {
		return errors.New("explicit upper time bound required")
	}
	if (r.AfterID == "") != (r.AfterDate == "") {
		return errors.New("incomplete cursor")
	}
	if r.AfterID != "" {
		date, err := time.Parse(time.RFC3339Nano, r.AfterDate)
		if err != nil || date.After(end) || !strings.HasPrefix(r.AfterID, "message:") {
			return errors.New("invalid message cursor")
		}
	}
	return nil
}

func MessageIndexWorkflow(ctx workflow.Context, request MessageIndexRequest) (MessageIndexReceipt, error) {
	if err := request.validate(); err != nil {
		return MessageIndexReceipt{}, err
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 15 * time.Minute, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 10 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3},
	})
	var total MessageIndexReceipt
	for i := 0; i < request.LimitPages; i++ {
		var page MessageIndexReceipt
		if err := workflow.ExecuteActivity(ctx, MessageIndexActivityName, request).Get(ctx, &page); err != nil {
			return total, err
		}
		total.Read += page.Read
		total.EmbeddedMessages += page.EmbeddedMessages
		total.Empty += page.Empty
		total.MissingAnchor += page.MissingAnchor
		total.Created += page.Created
		total.Existing += page.Existing
		total.NextID = page.NextID
		total.NextDate = page.NextDate
		total.Done = page.Done
		total.Model = page.Model
		total.Space = page.Space
		total.Dimension = page.Dimension
		total.Recipe = page.Recipe
		total.PageHash = page.PageHash
		if page.Done {
			return total, nil
		}
		request.AfterID = page.NextID
		request.AfterDate = page.NextDate
	}
	return total, nil
}

func MessageIndexActivity(ctx context.Context, request MessageIndexRequest) (MessageIndexReceipt, error) {
	if err := request.validate(); err != nil {
		return MessageIndexReceipt{}, err
	}
	store, closeDB, err := OpenRuntime(ctx, true)
	if err != nil {
		return MessageIndexReceipt{}, err
	}
	defer closeDB()
	return store.indexMessagePage(ctx, request)
}

// The existing claim-retrieval source fingerprint includes original linkage and
// material message fields; use the same expression for this derived projection.
const messageSourcePin = "crypto::sha256(encoding::json::encode([id, raw, thread, date, body, direction, sender, recipients, attachments]))"

func (s *Store) indexMessagePage(ctx context.Context, req MessageIndexRequest) (MessageIndexReceipt, error) {
	vars := map[string]any{"thread": req.Thread, "before": req.BeforeDate, "limit": messagePageSize}
	query := "SELECT <string>id AS mid, IF raw.id != NONE THEN <string>raw ELSE '' END AS raw_id, <string>date AS date_text, direction, body ?? '' AS text, " + messageSourcePin + " AS pin FROM message WHERE thread=type::record($thread) AND date<=<datetime>$before"
	if req.AfterID != "" {
		query += " AND (date><datetime>$after_date OR (date=<datetime>$after_date AND id>type::record($after_id)))"
		vars["after_date"] = req.AfterDate
		vars["after_id"] = req.AfterID
	}
	query += " ORDER BY date ASC, id ASC LIMIT $limit"
	res, err := surrealdb.Query[[]messageRow](ctx, s.db, query, vars)
	if err != nil || res == nil || len(*res) != 1 || (*res)[0].Status != "OK" {
		return MessageIndexReceipt{}, errors.New("message page read failed")
	}
	rows := (*res)[0].Result
	passages, receipt := messagePassages(rows)
	receipt.Done = len(rows) < messagePageSize
	receipt.NextID = req.AfterID
	receipt.NextDate = req.AfterDate
	if len(rows) > 0 {
		last := rows[len(rows)-1]
		receipt.NextID = last.ID
		receipt.NextDate = last.Date
	}
	cfg := s.embeddings.settings
	receipt.Model = cfg.Model
	receipt.Space = cfg.Space
	receipt.Dimension = cfg.Dimensions
	receipt.Recipe = messageRecipe
	receipt.PageHash = messageDigest(rows)
	if cfg.Dimensions != 2048 {
		return receipt, errors.New("configured embedding dimension differs from message index")
	}
	for _, p := range passages {
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, receipt.Created, receipt.Existing)
		}
		key := messageDigest([]any{req.Thread, messageRecipe, cfg.Space, cfg.Dimensions, p.Text, p.Pieces})
		rid := models.NewRecordID(messagePassageTable, key)
		prior, err := s.messagePassageHash(ctx, rid)
		if err != nil {
			return receipt, err
		}
		if prior != "" {
			if prior != key {
				return receipt, errors.New("stored passage hash mismatch")
			}
			receipt.Existing++
			continue
		}
		vector, err := s.embeddings.embed(ctx, "passage", p.Text)
		if err != nil {
			return receipt, fmt.Errorf("message embedding: %w", err)
		}
		pieces, err := json.Marshal(p.Pieces)
		if err != nil {
			return receipt, err
		}
		ids := make([]string, 0, len(p.Pieces))
		for _, piece := range p.Pieces {
			ids = append(ids, piece.Message)
		}
		row := map[string]any{"rid": rid, "thread": req.Thread, "ids": ids, "source_hash": key, "recipe": messageRecipe, "pieces_json": string(pieces),
			"embedding_model": cfg.Model, "embedding_space": cfg.Space, "embedding_dim": cfg.Dimensions, "embedding": vector}
		result, err := surrealdb.Query[any](ctx, s.db, "CREATE $rid SET thread_ref=type::record($thread), message_refs=array::map($ids,|$i| type::record($i)), source_hash=$source_hash, recipe=$recipe, pieces_json=$pieces_json, embedding_model=$embedding_model, embedding_space=$embedding_space, embedding_dim=$embedding_dim, embedding=$embedding RETURN NONE", row)
		if err != nil || result == nil || len(*result) != 1 || (*result)[0].Status != "OK" {
			if err == nil {
				err = errors.New("message passage insert failed")
			}
			again, e := s.messagePassageHash(ctx, rid)
			if e != nil || again != key {
				return receipt, err
			}
			receipt.Existing++
			continue
		}
		receipt.Created++
	}
	return receipt, nil
}

// Read the immutable passage identity without retrieving any embedding bytes.
func (s *Store) messagePassageHash(ctx context.Context, rid models.RecordID) (string, error) {
	r, err := surrealdb.Query[[]struct {
		Hash string `cbor:"source_hash"`
	}](ctx, s.db, "SELECT source_hash FROM $rid", map[string]any{"rid": rid})
	if err != nil || r == nil || len(*r) != 1 || (*r)[0].Status != "OK" {
		return "", errors.New("passage lookup failed")
	}
	if len((*r)[0].Result) == 0 {
		return "", nil
	}
	if len((*r)[0].Result) != 1 {
		return "", errors.New("ambiguous passage identity")
	}
	return (*r)[0].Result[0].Hash, nil
}

// Limit is fixed so the planner can select HNSW; return exact pointers only
// after verifying all source fingerprints against current normalized records.
type MessageSemanticHit struct {
	Thread   string  `cbor:"thread_ref" json:"thread"`
	Pieces   string  `cbor:"pieces_json" json:"pieces_json"`
	Distance float64 `cbor:"distance" json:"distance"`
}

func (s *Store) SearchMessagePassages(ctx context.Context, q string) ([]MessageSemanticHit, error) {
	if strings.TrimSpace(q) == "" {
		return nil, errors.New("empty semantic query")
	}
	v, err := s.embeddings.embed(ctx, "query", q)
	if err != nil {
		return nil, err
	}
	r, err := surrealdb.Query[[]MessageSemanticHit](ctx, s.db, "SELECT <string>thread_ref AS thread_ref, pieces_json, vector::distance::knn() AS distance FROM message_passage WHERE embedding <|20,40|> $vector AND embedding_space=$space AND embedding_dim=$dim ORDER BY distance ASC", map[string]any{"vector": v, "space": s.embeddings.settings.Space, "dim": s.embeddings.settings.Dimensions})
	if err != nil || r == nil || len(*r) != 1 || (*r)[0].Status != "OK" {
		return nil, errors.New("message semantic search failed")
	}
	var hits []MessageSemanticHit
	for _, hit := range (*r)[0].Result {
		var pieces []messagePiece
		if err := json.Unmarshal([]byte(hit.Pieces), &pieces); err != nil || len(pieces) == 0 {
			continue
		}
		ids := make([]string, 0, len(pieces))
		for _, piece := range pieces {
			ids = append(ids, piece.Message)
		}
		type sourcePin struct {
			ID  string `cbor:"mid"`
			Pin string `cbor:"pin"`
		}
		rows, err := surrealdb.Query[[]sourcePin](ctx, s.db, "SELECT <string>id AS mid, "+messageSourcePin+" AS pin FROM array::map($ids, |$i| type::record($i)) WHERE raw.id != NONE", map[string]any{"ids": ids})
		if err != nil || rows == nil || len(*rows) != 1 || (*rows)[0].Status != "OK" {
			return nil, errors.New("message semantic source validation failed")
		}
		current := map[string]string{}
		for _, row := range (*rows)[0].Result {
			current[row.ID] = row.Pin
		}
		valid := true
		for _, piece := range pieces {
			if current[piece.Message] != piece.Pin {
				valid = false
				break
			}
		}
		if valid {
			hits = append(hits, hit)
		}
	}
	return hits, nil
}
