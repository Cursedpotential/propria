package chatshistory

import (
	"context"
	"errors"
	"strings"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

// A coverage count is an observation, never a completeness guarantee:
// registered records include non-text sources, and an anchor may occur in
// multiple overlapping long-message windows. No all-corpus search is implied.
type MessageSemanticCoverage struct {
	Status            string `json:"status"`
	Scope             string `json:"scope"`
	SourceTable       string `json:"source_table,omitempty"`
	Thread            string `json:"thread,omitempty"`
	RegisteredRecords *int   `json:"registered_records,omitempty"`
	IndexedPassages   *int   `json:"indexed_passages,omitempty"`
	AnchorMentions    *int   `json:"anchor_mentions,omitempty"`
	ExactCount        bool   `json:"exact_count"`
}

type MessageSemanticReport struct {
	Hits     []MessageSemanticHit    `json:"hits"`
	Coverage MessageSemanticCoverage `json:"coverage"`
}

func (s *Store) MessageScopeCoverage(ctx context.Context, sourceTable, thread string) (MessageSemanticCoverage, error) {
	c := MessageSemanticCoverage{Status: "unknown", Scope: "normalized", SourceTable: sourceTable, Thread: thread}
	if sourceTable != "" && !isRawMessageTable(sourceTable) {
		return c, errors.New("unknown raw message source")
	}
	if sourceTable == "" && thread != "" && !strings.HasPrefix(thread, "thread:") {
		return c, errors.New("invalid normalized thread")
	}
	if err := s.checkMessageIndexShape(ctx, sourceTable); err != nil {
		return c, err
	}
	cfg := s.embeddings.settings
	vars := map[string]any{"space": cfg.Space, "dim": cfg.Dimensions}
	table, refs, source := messagePassageTable, "message_refs", "message"
	filter := " AND active=true"
	sourceFilter := " WHERE thread!=NONE AND date!=NONE"
	if sourceTable != "" {
		p, err := rawProjection(sourceTable)
		if err != nil {
			return c, err
		}
		c.Scope = "raw"
		table, refs, source = rawMessagePassageTable, "raw_refs", sourceTable
		filter += " AND source_table=$source_table"
		vars["source_table"] = sourceTable
		sourceFilter = " WHERE thread_key!=NONE AND thread_key!='' AND (" + p.eligible + ")"
		if thread != "" {
			filter += " AND thread_key=$thread"
			sourceFilter += " AND thread_key=$thread"
			vars["thread"] = thread
		}
	} else if thread != "" {
		filter += " AND thread_ref=type::record($thread)"
		sourceFilter += " AND thread=type::record($thread)"
		vars["thread"] = thread
	}
	x, err := surrealdb.Query[[]struct {
		Passages int `cbor:"passages"`
		Anchors  int `cbor:"anchors"`
	}](ctx, s.db, "SELECT count() AS passages, math::sum(array::len("+refs+")) AS anchors FROM "+table+" WHERE embedding_space=$space AND embedding_dim=$dim"+filter+" GROUP ALL TIMEOUT 5s", vars)
	if err == nil && x != nil && len(*x) == 1 && (*x)[0].Status == "OK" && len((*x)[0].Result) == 1 {
		n := (*x)[0].Result[0]
		c.IndexedPassages, c.AnchorMentions = &n.Passages, &n.Anchors
		if n.Passages == 0 {
			c.Status = "empty"
		}
	}
	y, err := surrealdb.Query[[]struct {
		N int `cbor:"n"`
	}](ctx, s.db, "SELECT count() AS n FROM "+source+sourceFilter+" GROUP ALL TIMEOUT 5s", vars)
	if err == nil && y != nil && len(*y) == 1 && (*y)[0].Status == "OK" && len((*y)[0].Result) == 1 {
		n := (*y)[0].Result[0].N
		c.RegisteredRecords = &n
	}
	if c.Status != "empty" && c.AnchorMentions != nil && c.RegisteredRecords != nil && *c.AnchorMentions < *c.RegisteredRecords {
		c.Status = "partial"
	}
	return c, nil
}

func (s *Store) SearchMessageReport(ctx context.Context, req MessageSearchRequest) (MessageSemanticReport, error) {
	report := MessageSemanticReport{Hits: []MessageSemanticHit{}}
	if strings.TrimSpace(req.Query) == "" || len([]rune(req.Query)) > messageRuneLimit {
		return report, errors.New("semantic query must be nonempty and bounded")
	}
	c, err := s.MessageScopeCoverage(ctx, req.SourceTable, req.Thread)
	if err != nil {
		return report, err
	}
	report.Coverage = c
	if c.Status == "empty" {
		return report, nil
	}
	report.Hits, err = s.SearchScopedMessagePassages(ctx, req.Query, req.SourceTable, req.Thread)
	return report, err
}

// Offsets are Unicode rune offsets into the exact text covered by the pin.
// The authenticated result contains only a bounded source excerpt, never the
// full raw JSON or a model-generated paraphrase.
func hydrateMessageExcerpt(piece *messagePiece, text string) bool {
	r := []rune(text)
	if piece.Start < 0 || piece.End <= piece.Start || piece.End > len(r) {
		return false
	}
	end := min(piece.End, piece.Start+500)
	piece.Excerpt = string(r[piece.Start:end])
	piece.ExcerptTruncated = end < piece.End
	return true
}
