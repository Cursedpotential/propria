package chatshistory

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestNamedHumanEmbeddingProfileDoesNotChangeChatSpace(t *testing.T) {
	calls := 0
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var payload map[string]any
		if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
			t.Error(err)
		}
		calls++
		dim := 2048
		if calls <= 2 {
			if payload["model"] != "embedding/jina/jina-embeddings-v5-text-small" || payload["dimensions"] != float64(1024) || payload["input_type"] != nil {
				t.Errorf("wrong human embedding request: %+v", payload)
			}
			want := "retrieval.passage"
			if calls == 2 {
				want = "retrieval.query"
			}
			if payload["task"] != want {
				t.Errorf("task mismatch: %+v", payload)
			}
			dim = 1024
		} else if payload["model"] != "embedding/nvidia/nvidia/nemotron-3.5-embed-1b" || payload["input_type"] != "passage" || payload["task"] != nil || payload["dimensions"] != nil {
			t.Errorf("AI chat request changed: %+v", payload)
		}
		v := make([]float64, dim)
		v[0] = 1
		inputs := payload["input"].([]any)
		result := make([]any, len(inputs))
		for i := range inputs {
			result[i] = map[string]any{"index": i, "embedding": v}
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"data": result, "usage": map[string]int{"total_tokens": 12}})
	}))
	defer server.Close()
	registry := "../../../registry/embedding.yaml"
	messages, err := LoadMessageEmbedder(registry, server.URL, "fixture", server.Client())
	if err != nil {
		t.Fatal(err)
	}
	got, usage, err := messages.embedBatchWithUsage(context.Background(), "passage", []string{"one", "two"})
	if err != nil || len(got) != 2 || len(got[0]) != 1024 || usage != 12 || messages.settings.Space != "jina-embeddings-v5-text-small" {
		t.Fatalf("message profile: %d %d %v", len(got), usage, err)
	}
	q, err := messages.embed(context.Background(), "query", "keywords")
	if err != nil || len(q) != 1024 {
		t.Fatal("query mode", err)
	}
	chat, err := LoadEmbedder(registry, server.URL, "fixture", server.Client())
	if err != nil {
		t.Fatal(err)
	}
	cv, err := chat.embed(context.Background(), "passage", "test")
	if err != nil || len(cv) != 2048 || chat.settings.Space != "nvidia/nemotron-3-embed-1b" {
		t.Fatal("AI chat profile changed", err)
	}
	if calls != 3 {
		t.Fatal("unexpected request count")
	}
}
