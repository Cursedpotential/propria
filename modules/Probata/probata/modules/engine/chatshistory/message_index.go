package chatshistory

// Human message semantic passages reuse the configured chat embedder, but never
// share the AI conversation table. Raw native corpora retain their own scope.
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
	messageRecipe            = "thread-24-rune-2400-overlap-240-v2"
	messagePageSize          = 24
	messageRuneLimit         = 2400
	messageOverlap           = 240
	messageBatchSize         = 8
)

// An explicit thread is required. Continue the same thread by exact timestamp
// and record ID, not an offset that moves when earlier records are inserted.
type MessageIndexRequest struct {
	SourceTable         string `json:"source_table,omitempty"`
	PartitionStart      string `json:"partition_start,omitempty"`
	Finalize            bool   `json:"finalize,omitempty"`
	Thread              string `json:"thread"`
	AfterID             string `json:"after_id,omitempty"`
	AfterDate           string `json:"after_date,omitempty"`
	BeforeDate          string `json:"before_date"`
	LimitPages          int    `json:"limit_pages"`
	PlanOnly            bool   `json:"plan_only,omitempty"`
	MaxTokens           int    `json:"max_tokens,omitempty"`
	RetryReservedCharge string `json:"retry_reserved_charge,omitempty"`
}

type MessageIndexReceipt struct {
	NextID              string `json:"next_id,omitempty"`
	NextDate            string `json:"next_date,omitempty"`
	Read                int    `json:"read"`
	EligibleMessages    int    `json:"eligible_messages"`
	EmbeddedMessages    int    `json:"embedded_messages"`
	Empty               int    `json:"empty"`
	MissingAnchor       int    `json:"missing_anchor"`
	Created             int    `json:"created"`
	Existing            int    `json:"existing"`
	Done                bool   `json:"done"`
	Model               string `json:"embedding_model"`
	Space               string `json:"embedding_space"`
	Dimension           int    `json:"embedding_dim"`
	Recipe              string `json:"recipe"`
	PageHash            string `json:"page_hash"`
	Passages            int    `json:"passages"`
	PlannedTokenUpper   int    `json:"planned_token_upper"`
	SubmittedTokenUpper int    `json:"submitted_token_upper"`
	ActualTokens        int    `json:"actual_tokens"`
	ModelRequests       int    `json:"model_requests"`
}

type messageRow struct {
	ID            string `cbor:"mid"`
	Raw           string `cbor:"raw_id"`
	Date          string `cbor:"date_text"`
	Direction     string `cbor:"direction"`
	Body          string `cbor:"text"`
	Pin           string `cbor:"pin"`
	SourceVersion string `cbor:"source_version"`
	RawOnly       bool   `cbor:"-"`
	TimeStatus    string `cbor:"time_status"`
}

type messagePiece struct {
	Message          string `json:"message,omitempty"`
	Raw              string `json:"raw"`
	Pin              string `json:"pin"`
	SourceVersion    string `json:"source_version"`
	Start            int    `json:"start"`
	End              int    `json:"end"`
	Date             string `json:"date,omitempty"`
	TimeStatus       string `json:"time_status,omitempty"`
	Excerpt          string `json:"excerpt,omitempty"`
	ExcerptTruncated bool   `json:"excerpt_truncated,omitempty"`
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
		if r.RawOnly {
			r.ID = ""
		}
		current.Pieces = append(current.Pieces, messagePiece{Message: r.ID, Raw: r.Raw, Pin: r.Pin, SourceVersion: r.SourceVersion, Start: start, End: end, Date: r.Date, TimeStatus: r.TimeStatus})
	}
	for _, r := range rows {
		if r.Raw == "" || r.Pin == "" || r.SourceVersion == "" {
			receipt.MissingAnchor++
			continue
		}
		if strings.TrimSpace(r.Body) == "" {
			receipt.Empty++
			continue
		}
		receipt.EligibleMessages++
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
	receipt.Passages = len(out)
	for _, passage := range out {
		receipt.PlannedTokenUpper += tokenUpper(passage.Text)
	}
	return out, receipt
}

// A conservative preflight estimate: UTF-8 bytes plus a reserved task prefix.
// Actual billed tokens are read from the provider receipt; this is not an
// account quota API. The caller must reserve headroom from verified free usage.
func tokenUpper(text string) int { return len(text) + 32 }

func (r MessageIndexRequest) validate() error {
	if r.RetryReservedCharge != "" {
		if r.PlanOnly || r.Finalize || r.LimitPages != 1 || !validRetryCharge(r.RetryReservedCharge) {
			return errors.New("manual reserved-charge retry requires one exact indexing page")
		}
	}
	if !r.PlanOnly && !r.Finalize && r.MaxTokens < 1 {
		return errors.New("explicit free-token budget required for indexing")
	}
	if r.LimitPages < 1 || r.LimitPages > 100 || (r.SourceTable == "" && !strings.HasPrefix(r.Thread, "thread:")) || (r.SourceTable != "" && (!isRawMessageTable(r.SourceTable) || strings.TrimSpace(r.Thread) == "")) {
		return errors.New("explicit thread and 1-100 page bound required")
	}
	end, err := time.Parse(time.RFC3339Nano, r.BeforeDate)
	if err != nil || end.IsZero() {
		return errors.New("explicit upper time bound required")
	}
	if r.PartitionStart != "" {
		start, err := time.Parse(time.RFC3339Nano, r.PartitionStart)
		if err != nil || !start.Equal(start.UTC().Truncate(24*time.Hour)) || !end.Equal(start.Add(24*time.Hour)) {
			return errors.New("partition must be one UTC day with exclusive end")
		}
	} else if !r.PlanOnly {
		return errors.New("exact daily partition is required for indexing")
	}
	if (r.AfterID == "") != (r.AfterDate == "") {
		return errors.New("incomplete cursor")
	}
	if r.AfterID != "" {
		date, err := time.Parse(time.RFC3339Nano, r.AfterDate)
		if err != nil || date.After(end) || !strings.HasPrefix(r.AfterID, r.anchorTable()+":") {
			return errors.New("invalid message cursor")
		}
	}
	return nil
}

func MessageIndexWorkflow(ctx workflow.Context, request MessageIndexRequest) (MessageIndexReceipt, error) {
	if request.RetryReservedCharge != "" {
		return MessageIndexReceipt{}, errors.New("reserved-charge recovery is operator CLI only")
	}
	if err := request.validate(); err != nil {
		return MessageIndexReceipt{}, err
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 15 * time.Minute, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 10 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 1},
	})
	var total MessageIndexReceipt
	for i := 0; i < request.LimitPages; i++ {
		var page MessageIndexReceipt
		if err := workflow.ExecuteActivity(ctx, MessageIndexActivityName, request).Get(ctx, &page); err != nil {
			return total, err
		}
		total.Read += page.Read
		total.EligibleMessages += page.EligibleMessages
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

		total.Passages += page.Passages
		total.PlannedTokenUpper += page.PlannedTokenUpper
		total.SubmittedTokenUpper += page.SubmittedTokenUpper
		total.ActualTokens += page.ActualTokens
		total.ModelRequests += page.ModelRequests
		// Each page pre-reserves its conservative UTF-8 upper bound. On a
		// successful receipt only provider-reported tokens consume the run budget.
		// A failed request stops the workflow (no automatic inference retry).
		if !request.PlanOnly {
			request.MaxTokens -= page.ActualTokens
		}
		if page.Done || (!request.PlanOnly && request.MaxTokens <= 0) {
			if page.Done && !request.PlanOnly {
				if err := workflow.ExecuteActivity(ctx, MessageFinalizeActivityName, request).Get(ctx, nil); err != nil {
					return total, err
				}
			}
			return total, nil
		}
		request.AfterID = page.NextID
		request.AfterDate = page.NextDate
	}
	return total, nil
}

func MessageIndexActivity(ctx context.Context, request MessageIndexRequest) (MessageIndexReceipt, error) {
	if request.RetryReservedCharge != "" && activity.IsActivity(ctx) {
		return MessageIndexReceipt{}, errors.New("reserved-charge recovery is operator CLI only")
	}
	if err := request.validate(); err != nil {
		return MessageIndexReceipt{}, err
	}
	if request.PlanOnly {
		db, closeDB, err := OpenAnalysis(ctx, false)
		if err != nil {
			return MessageIndexReceipt{}, err
		}
		defer closeDB()
		return (&Store{db: db}).indexMessagePage(ctx, request)
	}
	store, closeDB, err := OpenMessageRuntime(ctx, true)
	if err != nil {
		return MessageIndexReceipt{}, err
	}
	defer closeDB()
	return store.indexMessagePage(ctx, request)
}

// The existing claim-retrieval source fingerprint includes original linkage and
// material message fields; use the same expression for this derived projection.
const messageSourceVersion = "raw.source_b2_version_id ?? type::record('run', raw.run).source_b2_version_id ?? ''"
const messageSourcePin = "crypto::sha256(encoding::json::encode([id, raw, thread, date, body, direction, sender, recipients, attachments, (" + messageSourceVersion + "), raw.source_b2_address, raw.source_ref, raw.source_sha256, raw.record_hash, raw.record_sha256, raw.source_position, raw.source_pos, raw.archive_member]))"

func (s *Store) readMessagePage(ctx context.Context, req MessageIndexRequest) ([]messagePassage, MessageIndexReceipt, error) {
	if req.SourceTable != "" {
		return s.readRawMessagePage(ctx, req)
	}
	vars := map[string]any{"thread": req.Thread, "before": req.BeforeDate, "limit": messagePageSize}
	query := "SELECT <string>id AS mid, IF raw.id != NONE THEN <string>raw ELSE '' END AS raw_id, <string>date AS date_text, direction, body ?? '' AS text, <string>(" + messageSourceVersion + ") AS source_version, " + messageSourcePin + " AS pin FROM message WHERE thread=type::record($thread) AND date<=<datetime>$before"
	if req.AfterID != "" {
		query += " AND (date><datetime>$after_date OR (date=<datetime>$after_date AND id>type::record($after_id)))"
		vars["after_date"] = req.AfterDate
		vars["after_id"] = req.AfterID
	}
	if req.PartitionStart != "" {
		query += " AND date>=<datetime>$partition AND date< <datetime>$before"
		vars["partition"] = req.PartitionStart
	}
	query += " ORDER BY date ASC, id ASC LIMIT $limit"
	res, err := surrealdb.Query[[]messageRow](ctx, s.db, query, vars)
	if err != nil || res == nil || len(*res) != 1 || (*res)[0].Status != "OK" {
		return nil, MessageIndexReceipt{}, errors.New("message page read failed")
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
	receipt.PageHash = messageDigest(rows)
	return passages, receipt, nil
}

// Structural check before any inference, including model-profile changes.
func (s *Store) checkMessageIndexShape(ctx context.Context, corpus ...string) error {
	cfg := s.embeddings.settings
	table := messagePassageTable
	if len(corpus) > 0 && corpus[0] != "" {
		table = rawMessagePassageTable
	}
	shape := fmt.Sprintf("HNSW DIMENSION %d DIST COSINE TYPE F32", cfg.Dimensions)
	r, err := surrealdb.Query[bool](ctx, s.db, "RETURN string::contains((INFO FOR TABLE "+table+").indexes."+table+"_vector,$shape)", map[string]any{"shape": shape})
	if err != nil || r == nil || len(*r) != 1 || (*r)[0].Status != "OK" || !(*r)[0].Result {
		return errors.New("message index dimension does not match configured embedding profile")
	}
	other, err := surrealdb.Query[[]struct {
		Space string `cbor:"embedding_space"`
	}](ctx, s.db, "SELECT embedding_space FROM "+table+" WHERE embedding_space!=$space OR embedding_dim!=$dim LIMIT 1", map[string]any{"space": cfg.Space, "dim": cfg.Dimensions})
	if err != nil || other == nil || len(*other) != 1 || (*other)[0].Status != "OK" || len((*other)[0].Result) != 0 {
		return errors.New("message index contains another embedding space; explicit migration required")
	}
	return nil
}

func (s *Store) indexMessagePage(ctx context.Context, req MessageIndexRequest) (MessageIndexReceipt, error) {
	passages, receipt, err := s.readMessagePage(ctx, req)
	if err != nil {
		return receipt, err
	}
	if req.PlanOnly {
		return receipt, nil
	}
	cfg := s.embeddings.settings
	receipt.Model = cfg.Model
	receipt.Space = cfg.Space
	receipt.Dimension = cfg.Dimensions
	receipt.Recipe = req.recipe()
	if err := s.checkMessageIndexShape(ctx, req.SourceTable); err != nil {
		return receipt, err
	}
	type pendingPassage struct {
		p   messagePassage
		key string
		rid models.RecordID
	}
	var pending []pendingPassage
	required := 0
	for _, p := range passages {
		key := messageDigest([]any{req.SourceTable, req.Thread, req.PartitionStart, req.recipe(), cfg.Space, cfg.Dimensions, p.Text, p.Pieces})

		rid := models.NewRecordID(req.passageTable(), key)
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
		required += tokenUpper(p.Text)
		pending = append(pending, pendingPassage{p, key, rid})
	}
	if req.RetryReservedCharge != "" && (receipt.Existing != 0 || len(pending) == 0 || len(pending) > messageBatchSize) {
		return receipt, errors.New("manual retry requires exactly one still-missing original batch")
	}
	if required > req.MaxTokens {
		return receipt, errors.New("message page exceeds explicit free-token budget; run read-only plan or increase verified budget")
	}
	for start := 0; start < len(pending); start += messageBatchSize {
		end := min(start+messageBatchSize, len(pending))
		inputs := make([]string, 0, end-start)
		batchBound := 0
		batchKeys := make([]string, 0, end-start)
		for _, candidate := range pending[start:end] {
			inputs = append(inputs, candidate.p.Text)
			batchBound += tokenUpper(candidate.p.Text)
			batchKeys = append(batchKeys, candidate.key)
		}
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, receipt.Created, receipt.Existing)
		}
		charge := messageDigest(batchKeys)
		if req.RetryReservedCharge != "" {
			if charge != req.RetryReservedCharge {
				return receipt, errors.New("manual retry original charge hash does not match current source page")
			}
			charge, err = s.reserveMessageRetryTokens(ctx, charge, batchBound)
			if err != nil {
				return receipt, err
			}
		} else if err := s.reserveMessageTokens(ctx, charge, batchBound); err != nil {
			return receipt, err
		}
		vectors, used, err := s.embeddings.embedBatchWithUsage(ctx, "passage", inputs)
		receipt.SubmittedTokenUpper += batchBound
		receipt.ModelRequests++
		if err != nil {
			return receipt, fmt.Errorf("message embedding: %w", err)
		}
		receipt.ActualTokens += used
		if used <= 0 || used > batchBound {
			return receipt, errors.New("message embedding usage receipt absent or exceeds conservative input bound")
		}
		if err := s.settleMessageTokens(ctx, charge, used, batchBound); err != nil {
			return receipt, err
		}
		for i, candidate := range pending[start:end] {
			p, key, rid, vector := candidate.p, candidate.key, candidate.rid, vectors[i]
			pieces, err := json.Marshal(p.Pieces)
			if err != nil {
				return receipt, err
			}
			ids := make([]string, 0, len(p.Pieces))
			for _, piece := range p.Pieces {
				if req.SourceTable != "" {
					ids = append(ids, piece.Raw)
				} else {
					ids = append(ids, piece.Message)
				}
			}
			row := map[string]any{"rid": rid, "thread": req.Thread, "ids": ids, "source_hash": key, "recipe": req.recipe(), "partition_start": req.PartitionStart, "pieces_json": string(pieces),
				"embedding_model": cfg.Model, "embedding_space": cfg.Space, "embedding_dim": cfg.Dimensions, "embedding": vector}
			projection := "thread_ref=type::record($thread), message_refs=array::map($ids,|$i| type::record($i))"
			if req.SourceTable != "" {
				row["source_table"] = req.SourceTable
				projection = "source_table=$source_table, thread_key=$thread, raw_refs=array::map($ids,|$i| type::record($i))"
			}
			result, err := surrealdb.Query[any](ctx, s.db, "CREATE $rid SET "+projection+", partition_start=<datetime>$partition_start, active=false, source_hash=$source_hash, recipe=$recipe, pieces_json=$pieces_json, embedding_model=$embedding_model, embedding_space=$embedding_space, embedding_dim=$embedding_dim, embedding=$embedding RETURN NONE", row)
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
	}
	receipt.EmbeddedMessages = receipt.EligibleMessages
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
	SourceTable string  `cbor:"source_table" json:"source_table,omitempty"`
	Thread      string  `cbor:"thread_ref" json:"thread"`
	Pieces      string  `cbor:"pieces_json" json:"pieces_json"`
	Distance    float64 `cbor:"distance" json:"distance"`
}

func (s *Store) SearchMessagePassages(ctx context.Context, q string) ([]MessageSemanticHit, error) {
	return s.SearchScopedMessagePassages(ctx, q, "", "")
}
func (s *Store) SearchScopedMessagePassages(ctx context.Context, q, sourceTable, thread string) ([]MessageSemanticHit, error) {
	if strings.TrimSpace(q) == "" || len([]rune(q)) > messageRuneLimit {
		return nil, errors.New("semantic query must be nonempty and bounded")
	}
	// Never ask a model to embed a query when there is no compatible corpus.
	cfg := s.embeddings.settings
	if sourceTable != "" && !isRawMessageTable(sourceTable) {
		return nil, errors.New("unknown raw message source")
	}
	if sourceTable == "" && thread != "" && !strings.HasPrefix(thread, "thread:") {
		return nil, errors.New("invalid normalized thread")
	}
	table := messagePassageTable
	projection := "<string>thread_ref AS thread_ref"
	filter := " AND active=true"
	pin, version := messageSourcePin, messageSourceVersion
	sourceText := "body ?? ''"
	validity := " WHERE raw.id!=NONE"
	vars := map[string]any{"space": cfg.Space, "dim": cfg.Dimensions}
	if sourceTable != "" {
		p, err := rawProjection(sourceTable)
		if err != nil {
			return nil, err
		}
		table = rawMessagePassageTable
		projection = "thread_key AS thread_ref, source_table"
		filter += " AND source_table=$source_table"
		vars["source_table"] = sourceTable
		pin, version = p.pin, p.version
		sourceText = p.body
		validity = " WHERE id!=NONE"
		if thread != "" {
			filter += " AND thread_key=$thread"
			vars["thread"] = thread
		}
	} else if thread != "" {
		filter += " AND thread_ref=type::record($thread)"
		vars["thread"] = thread
	}
	if err := s.checkMessageIndexShape(ctx, sourceTable); err != nil {
		return nil, err
	}
	ready, err := surrealdb.Query[[]struct {
		Hash string `cbor:"source_hash"`
	}](ctx, s.db, "SELECT source_hash FROM "+table+" WHERE embedding_space=$space AND embedding_dim=$dim"+filter+" LIMIT 1", vars)
	if err != nil || ready == nil || len(*ready) != 1 || (*ready)[0].Status != "OK" || len((*ready)[0].Result) == 0 {
		return nil, errors.New("message semantic index has no compatible passages")
	}
	charge, err := newQueryCharge()
	if err != nil {
		return nil, err
	}
	upper := tokenUpper(q)
	if err = s.reserveMessageTokens(ctx, charge, upper); err != nil {
		return nil, err
	}
	vectors, used, err := s.embeddings.embedBatchWithUsage(ctx, "query", []string{q})
	if err != nil {
		return nil, err
	}
	if used <= 0 || used > upper {
		return nil, errors.New("semantic query usage receipt absent or exceeds bound")
	}
	if err = s.settleMessageTokens(ctx, charge, used, upper); err != nil {
		return nil, err
	}
	vars["vector"] = vectors[0]
	r, err := surrealdb.Query[[]MessageSemanticHit](ctx, s.db, "SELECT "+projection+", pieces_json, vector::distance::knn() AS distance FROM "+table+" WHERE embedding <|20,40|> $vector AND embedding_space=$space AND embedding_dim=$dim"+filter+" ORDER BY distance ASC", vars)
	if err != nil || r == nil || len(*r) != 1 || (*r)[0].Status != "OK" {
		return nil, errors.New("message semantic search failed")
	}
	hits := make([]MessageSemanticHit, 0)
	for _, hit := range (*r)[0].Result {
		var pieces []messagePiece
		if err := json.Unmarshal([]byte(hit.Pieces), &pieces); err != nil || len(pieces) == 0 {
			continue
		}
		ids := make([]string, 0, len(pieces))
		for _, piece := range pieces {
			if sourceTable != "" {
				ids = append(ids, piece.Raw)
			} else {
				ids = append(ids, piece.Message)
			}
		}
		type sourcePin struct {
			ID            string `cbor:"mid"`
			Pin           string `cbor:"pin"`
			SourceVersion string `cbor:"source_version"`
			Text          string `cbor:"source_text"`
		}
		rows, err := surrealdb.Query[[]sourcePin](ctx, s.db, "SELECT <string>id AS mid, "+pin+" AS pin, <string>("+version+") AS source_version, ("+sourceText+") AS source_text FROM array::map($ids, |$i| type::record($i))"+validity, map[string]any{"ids": ids})
		if err != nil || rows == nil || len(*rows) != 1 || (*rows)[0].Status != "OK" {
			return nil, errors.New("message semantic source validation failed")
		}
		current := map[string]sourcePin{}
		for _, row := range (*rows)[0].Result {
			current[row.ID] = row
		}
		valid := true
		for i := range pieces {
			piece := &pieces[i]
			id := piece.Message
			if sourceTable != "" {
				id = piece.Raw
			}
			if current[id].Pin != piece.Pin || current[id].SourceVersion != piece.SourceVersion || !hydrateMessageExcerpt(piece, current[id].Text) {
				valid = false
				break
			}
		}
		if valid {
			encoded, err := json.Marshal(pieces)
			if err != nil {
				return nil, err
			}
			hit.Pieces = string(encoded)
			hits = append(hits, hit)
		}
	}
	return hits, nil
}

// The API has no package-writer credential. A registered worker activity
// performs only this fixed semantic query and budget accounting using the
// existing scoped analysis writer; no arbitrary database operation is exposed.
const MessageSearchWorkflowName = "SearchHumanMessagePassages"
const MessageSearchActivityName = "SearchHumanMessagePassageCorpus"

type MessageSearchRequest struct {
	Query       string `json:"query"`
	SourceTable string `json:"source_table,omitempty"`

	Thread string `json:"thread,omitempty"`
}

func MessageSearchWorkflow(ctx workflow.Context, req MessageSearchRequest) (MessageSemanticReport, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: time.Minute, RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1}})
	var hits MessageSemanticReport
	err := workflow.ExecuteActivity(ctx, MessageSearchActivityName, req).Get(ctx, &hits)
	return hits, err
}
func MessageSearchActivity(ctx context.Context, req MessageSearchRequest) (MessageSemanticReport, error) {
	store, closeDB, err := OpenMessageRuntime(ctx, true)
	if err != nil {
		return MessageSemanticReport{}, err
	}
	defer closeDB()
	return store.SearchMessageReport(ctx, req)
}
