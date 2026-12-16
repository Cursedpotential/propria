// Native full-text ingestion and retrieval over Propria's existing message index.
// A single request owns the pipes. Source text never enters workflow history.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"ragflow/internal/ingestion/component"
	"ragflow/internal/service/nlp"
	"ragflow/internal/tokenizer"
	"strings"
)

type request struct {
	Tenant, Dataset, Question string
	Limit                     int
}
type document struct{ ID, Text string }
type hit struct {
	ID    string
	Score float64
}

func run(ctx context.Context, in *json.Decoder, out *json.Encoder) error {
	var req request
	if err := in.Decode(&req); err != nil {
		return err
	}
	if req.Limit < 1 || req.Question == "" {
		return fmt.Errorf("invalid retrieval request")
	}
	tokenizer.SetEngineType("surreal")
	if err := nlp.InitQueryBuilderFromTokenizer("internal/rag/res"); err != nil {
		return err
	}
	ingest, err := component.NewTokenizerComponent(map[string]any{"search_method": []string{"full_text"}, "fields": []string{"text"}})
	if err != nil {
		return fmt.Errorf("initialize ingestion: %w", err)
	}
	var ingested int
	source := nlp.LiveTextSource{Tenant: req.Tenant, Dataset: req.Dataset}
	source.Open = func(ctx context.Context, terms []string, limit int) ([]map[string]any, error) {
		if err := out.Encode(map[string]any{"terms": terms, "limit": limit}); err != nil {
			return nil, err
		}
		var docs []document
		if err := in.Decode(&docs); err != nil {
			return nil, err
		}
		if len(docs) > limit {
			return nil, fmt.Errorf("too many documents")
		}
		if len(docs) == 0 {
			return nil, nil
		}
		chunks := make([]map[string]any, 0, len(docs))
		for _, d := range docs {
			if d.ID == "" || strings.TrimSpace(d.Text) == "" {
				return nil, fmt.Errorf("missing message or text")
			}
			chunks = append(chunks, map[string]any{"text": d.Text, "id": d.ID})
		}
		output, err := ingest.Invoke(ctx, nil, map[string]any{"name": req.Dataset, "tenant_id": req.Tenant, "kb_id": req.Dataset, "lang": "English", "chunks": chunks})
		if err != nil {
			return nil, fmt.Errorf("ingest: %w", err)
		}
		opened, ok := output["chunks"].([]map[string]any)
		if !ok || len(opened) != len(docs) {
			return nil, fmt.Errorf("native chunk count changed")
		}
		for i, c := range opened {
			if c["id"] != docs[i].ID || c["text"] != docs[i].Text {
				return nil, fmt.Errorf("source mismatch after ingestion")
			}
			c["content_with_weight"] = docs[i].Text
			c["kb_id"] = req.Dataset
			c["doc_id"] = docs[i].ID
			c["docnm_kwd"] = req.Dataset
		}
		ingested = len(opened)
		return opened, nil
	}
	svc, err := nlp.NewLiveTextRetrieval(source)
	if err != nil {
		return err
	}
	zero := 0.0
	// A lexical hit is a possible source, never a support verdict.
	minimum := 0.000001
	res, err := svc.Retrieval(ctx, &nlp.RetrievalRequest{Question: req.Question, TenantIDs: []string{req.Tenant}, KbIDs: []string{req.Dataset}, DocumentPermissionsChecked: true, Page: 1, PageSize: req.Limit, VectorSimilarityWeight: &zero, SimilarityThreshold: &minimum, Language: "English"})
	if err != nil {
		return fmt.Errorf("retrieve: %w", err)
	}
	hits := make([]hit, 0, len(res.Chunks))
	for _, c := range res.Chunks {
		id, _ := c["chunk_id"].(string)
		score, _ := c["similarity"].(float64)
		if id == "" || score <= 0 {
			return fmt.Errorf("invalid ranked source")
		}
		hits = append(hits, hit{id, score})
	}
	return out.Encode(map[string]any{"hits": hits, "ingested": ingested})
}

func main() {
	// Stdout and stderr may contain upstream diagnostics. Only fd 3 is protocol.
	response := os.NewFile(3, "retrieval")
	if response == nil {
		os.Exit(2)
	}
	defer response.Close()
	enc := json.NewEncoder(response)
	if err := run(context.Background(), json.NewDecoder(os.Stdin), enc); err != nil {
		_ = enc.Encode(map[string]any{"error": "RAGFlow could not complete the current stage"})
		os.Exit(1)
	}
}
