package historyagent

import (
	"context"
	"encoding/json"
	"github.com/tmc/langchaingo/llms/openai"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/chatshistory"
)

func TestAgentUsesBoundScopeWhenReopeningRetrievedEvidence(t *testing.T) {
	day := time.Date(2024, 1, 2, 0, 0, 0, 0, time.UTC)
	scope := chatshistory.HistoricalScope{PersonID: "person:holder", AsOf: &day}
	pin := chatshistory.PlanPin{PackageID: "p", OccurrenceID: "o", VersionID: "v", GenerationID: "g", PlanRef: "r", PlanDigest: "d", PlanRevision: 1}
	paths := []string{}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Scope    chatshistory.HistoricalScope
			Citation json.RawMessage
			Query    string
		}
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			t.Error(err)
		}
		if body.Scope.PersonID != scope.PersonID || body.Scope.AsOf == nil || !body.Scope.AsOf.Equal(day) {
			t.Error("lost historical perspective")
		}
		paths = append(paths, r.URL.Path)
		switch r.URL.Path {
		case "/p/passages/search":
			_ = json.NewEncoder(w).Encode(map[string]any{"coverage": map[string]any{"source": pin}, "hits": []any{map[string]any{"excerpt": "eligible", "source_pieces": []any{}, "citation": map[string]string{"chunk_id": "eligible"}}}})
		case "/p/passages/open":
			if string(body.Citation) != `{"chunk_id":"eligible"}` {
				t.Error("agent selected an unissued citation")
			}
			_, _ = w.Write([]byte(`{"pieces":[{"text":"eligible"}],"neighbors":[]}`))
		default:
			t.Errorf("unexpected route %s", r.URL.Path)
		}
	}))
	defer server.Close()
	r := &reads{base: server.URL + "/p", scope: scope, client: server.Client(), pin: &pin}
	if _, err := r.search(context.Background(), "earlier account"); err != nil {
		t.Fatal(err)
	}
	if _, err := r.open(context.Background(), "1"); err != nil {
		t.Fatal(err)
	}
	if _, err := r.open(context.Background(), "2"); err != nil {
		t.Fatal(err)
	}
	if len(paths) != 2 || len(r.answer.Citations) != 1 {
		t.Fatalf("unexpected reads: %v", paths)
	}
}

func TestModernGatewayRetainsToolCallIDsAndOpensIssuedSource(t *testing.T) {
	var turn int
	mux := http.NewServeMux()
	mux.HandleFunc("/v1/chat/completions", func(w http.ResponseWriter, req *http.Request) {
		var message struct {
			Tools    []json.RawMessage `json:"tools"`
			Choice   string            `json:"tool_choice"`
			Messages []struct {
				Role   string
				ToolID string `json:"tool_call_id"`
			}
		}
		if err := json.NewDecoder(req.Body).Decode(&message); err != nil {
			t.Fatal(err)
		}
		if len(message.Tools) == 0 {
			t.Error("missing tools envelope")
		}
		turn++
		reply := map[string]any{"role": "assistant"}
		if turn <= 2 {
			if message.Choice != "required" {
				t.Errorf("turn %d has optional evidence", turn)
			}
			name, args, id := "search_passages", `{"query":"where was it mentioned"}`, "issued-search"
			if turn == 2 {
				if message.Messages[len(message.Messages)-1].ToolID != "issued-search" {
					t.Error("search result lost its tool call ID")
				}
				name, args, id = "open_passage", `{"reference":1}`, "issued-open"
			}
			reply["tool_calls"] = []any{map[string]any{"type": "function", "id": id, "function": map[string]any{"name": name, "arguments": args}}}
		} else {
			if message.Messages[len(message.Messages)-1].ToolID != "issued-open" {
				t.Error("open result lost its tool call ID")
			}
			reply["content"] = "The attributed passage is in [1]."
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": reply}}})
	})
	mux.HandleFunc("/p/passages/search", func(w http.ResponseWriter, req *http.Request) {
		_, _ = w.Write([]byte(`{"coverage":{},"hits":[{"excerpt":"from source","citation":{"chunk_id":"c"}}]}`))
	})
	mux.HandleFunc("/p/passages/open", func(w http.ResponseWriter, req *http.Request) {
		_, _ = w.Write([]byte(`{"pieces":[{"text":"from source","role":"user"}]}`))
	})
	srv := httptest.NewServer(mux)
	defer srv.Close()
	client, err := openai.New(openai.WithBaseURL(srv.URL+"/v1"), openai.WithModel("test"), openai.WithToken("fixture"))
	if err != nil {
		t.Fatal(err)
	}
	r := reads{base: srv.URL + "/p", client: srv.Client()}
	answer, err := r.answerQuestion(context.Background(), "Please locate the passage", client, 300)
	if err != nil {
		t.Fatal(err)
	}
	if turn != 3 || len(answer.Tools) != 2 || len(answer.Citations) != 1 {
		t.Fatalf("turns=%d tools=%v citations=%d", turn, answer.Tools, len(answer.Citations))
	}
}
