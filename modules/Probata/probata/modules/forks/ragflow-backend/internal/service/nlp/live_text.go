// A live dataset has one permission-checked tenant and a native text index.
// A provider must reopen the source rows on each search and return ingested
// chunks. The standard RetrievalService still owns query, rerank and paging.
package nlp

import (
	"context"
	"fmt"
)

type LiveTextSource struct {
	Tenant, Dataset string
	Open            func(context.Context, []string, int) ([]map[string]any, error)
}

func NewLiveTextRetrieval(src LiveTextSource) (*RetrievalService, error) {
	if src.Tenant == "" || src.Dataset == "" || src.Open == nil || GetQueryBuilder() == nil {
		return nil, fmt.Errorf("live source or query builder missing")
	}
	return &RetrievalService{live: &src}, nil
}

func (s *LiveTextSource) search(ctx context.Context, terms []string, limit int) (*RetrievalSearchResult, error) {
	chunks, err := s.Open(ctx, terms, limit)
	if err != nil {
		return nil, err
	}
	if len(chunks) > limit {
		return nil, fmt.Errorf("candidate budget exceeded")
	}
	result := &RetrievalSearchResult{Chunks: chunks, Field: map[string]map[string]any{}, Keywords: terms}
	for _, ch := range chunks {
		id, _ := ch["id"].(string)
		if id == "" || ch["kb_id"] != s.Dataset || result.Field[id] != nil || ch["content_ltks"] == nil {
			return nil, fmt.Errorf("invalid or repeated native chunk")
		}
		result.IDs = append(result.IDs, id)
		result.Field[id] = ch
		result.Total++
	}
	return result, nil
}
