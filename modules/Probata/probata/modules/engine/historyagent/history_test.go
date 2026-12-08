package historyagent

import (
	"context"
	"encoding/json"
	"fmt"
	"github.com/tmc/langchaingo/llms/openai"
	"net/http"
	"net/http/httptest"
	"strings"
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
		if turn < 3 && len(message.Tools) == 0 {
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
			if turn == 3 && message.Messages[len(message.Messages)-1].ToolID != "issued-open" {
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
	if turn != 4 || len(answer.Tools) != 2 || len(answer.Citations) != 1 {
		t.Fatalf("turns=%d tools=%v citations=%d", turn, answer.Tools, len(answer.Citations))
	}
}

func TestRepeatedCallsAndLargeParallelFanoutFinishWithBoundedReads(t *testing.T) {
	var modelTurns, searches, opens, relations int
	mux := http.NewServeMux()
	mux.HandleFunc("/p/passages/search", func(w http.ResponseWriter, req *http.Request) {
		searches++
		chunks := []map[string]any{
			{"excerpt": "matched", "citation": json.RawMessage(`{"spans":[],"chunk_id":"same"}`)},
			{"excerpt": "other", "citation": json.RawMessage(`{"chunk_id":"second"}`)},
		}
		if searches > 1 {
			chunks[0]["citation"] = json.RawMessage(`{"chunk_id":"same","spans":[]}`)
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"coverage": map[string]any{}, "hits": chunks})
	})
	mux.HandleFunc("/p/passages/open", func(w http.ResponseWriter, req *http.Request) {
		opens++
		_, _ = w.Write([]byte(`{"pieces":[{"text":"opened original","role":"user"}]}`))
	})
	mux.HandleFunc("/p/passages/relations", func(w http.ResponseWriter, req *http.Request) {
		relations++
		_, _ = w.Write([]byte(`[{"relation_id":"reviewed","subject_source":[{"text":"grounding","citation":{"chunk_id":"same","spans":[]}}],"object_source":[]}]`))
	})
	mux.HandleFunc("/v1/chat/completions", func(w http.ResponseWriter, req *http.Request) {
		var body struct {
			Tools    []json.RawMessage `json:"tools"`
			Messages []struct {
				Role    string
				Content string
				ToolID  string `json:"tool_call_id"`
			}
		}
		if err := json.NewDecoder(req.Body).Decode(&body); err != nil {
			t.Error(err)
			return
		}
		modelTurns++
		reply := map[string]any{"role": "assistant"}
		var calls []map[string]any
		add := func(name, args string) {
			calls = append(calls, map[string]any{"id": fmt.Sprintf("t%d_%d", modelTurns, len(calls)), "type": "function", "function": map[string]any{"name": name, "arguments": args}})
		}
		switch modelTurns {
		case 1:
			for i := 0; i < 64; i++ {
				add("search_passages", fmt.Sprintf(`{"query":"where is sentence %d"}`, i))
			}
		case 2:
			for i := 0; i < 8; i++ {
				add("open_passage", `{"reference":1}`)
			}
		case 3:
			add("reviewed_relations", `{"reference":1}`)
		case 4:
			add("open_passage", `{"reference":1}`)
			add("reviewed_relations", `{"reference":1}`)
		case 5:
			if len(body.Messages) != 3 || strings.Contains(body.Messages[2].Content, "other") || !strings.Contains(body.Messages[2].Content, "opened original") {
				t.Error("final synthesis received an unopened search hit or lost its opened evidence")
			}
			if len(body.Tools) != 0 {
				t.Error("final turn must be tool-free")
			}
			reply["content"] = "The opened original says this [1]."
		default:
			t.Error("unbounded model turns")
		}
		if len(calls) > 0 {
			reply["tool_calls"] = calls
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": reply}}})
	})
	srv := httptest.NewServer(mux)
	defer srv.Close()
	model, err := openai.New(openai.WithBaseURL(srv.URL+"/v1"), openai.WithModel("test"), openai.WithToken("fixture"))
	if err != nil {
		t.Fatal(err)
	}
	r := reads{base: srv.URL + "/p", client: srv.Client()}
	out, err := r.answerQuestion(context.Background(), "find the original", model, 300)
	if err != nil {
		t.Fatal(err)
	}
	if modelTurns != 5 || searches != 2 || opens != 1 || relations != 1 || len(out.Citations) != 1 || !strings.Contains(out.Output, "[1]") {
		t.Fatalf("turns %d reads %d/%d/%d refs %d", modelTurns, searches, opens, relations, len(out.Citations))
	}
}

func TestVerbatimPreviewsPreserveSourceAuthorAndCoordinate(t *testing.T) {
	prefix := strings.Repeat("unrelated words ", 100)
	fields := []excerptField{{Role: "assistant", Text: prefix}, {Role: "user", Text: prefix + "🌈 The brass bell arrived late."}}
	v := selectExcerpts(fields, "brass bell", nil, 90, 1)
	if len(v) != 1 || v[0].Role != "user" || !strings.Contains(v[0].Text, "brass bell") || !strings.Contains(fields[1].Text, v[0].Text) {
		t.Fatal("exact matches after prefix must retain their field")
	}
	v = selectExcerpts(fields, "unmatched semantic paraphrase", []string{"The brass bell arrived late."}, 60, 1)
	if len(v) != 1 || v[0].Role != "user" || !strings.Contains(v[0].Text, "brass bell") {
		t.Fatal("semantic window lost correspondence to source field")
	}
}

func TestHistoricalPreviewRetainsAttributionWhenParentCoordinatesExceedExcerpt(t *testing.T) {
	now := time.Now().UTC()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(`{"coverage":{},"hits":[{"excerpt":"eligible only","citation":{"chunk_id":"x"},"source_pieces":[{"turn_id":"human-turn","role":"user","author":"speaker","time":{"said_at":"2020-01-01T00:00:00Z"},"chunk_start":800,"chunk_end":813}]}]}`))
	}))
	defer srv.Close()
	agent := reads{base: srv.URL, client: srv.Client(), scope: chatshistory.HistoricalScope{PersonID: "p", AsOf: &now}}
	raw, err := agent.search(context.Background(), "eligible")
	if err != nil {
		t.Fatal(err)
	}
	var out struct {
		Hits []struct{ Excerpts []map[string]any }
	}
	if err := json.Unmarshal([]byte(raw), &out); err != nil {
		t.Fatal(err)
	}
	v := out.Hits[0].Excerpts[0]
	if v["text"] != "eligible only" || v["author"] != "speaker" || v["turn_id"] != "human-turn" || v["role"] != "user" || v["time"] == nil || v["chunk_start"] != nil || v["chunk_end"] != nil {
		t.Fatal("restricted preview lost attribution or exposed incorrect offsets")
	}
}

func TestFinalReferenceNumbersMustIdentifyInspectedEvidence(t *testing.T) {
	s, err := checkedNumberedAnswer("sources [2, 1]", 2)
	if err != nil || s != "sources [2] [1]" {
		t.Fatal("numbered link normalization failed")
	}
	if _, err := checkedNumberedAnswer("unopened [1, 3]", 2); err == nil {
		t.Fatal("unopened citation accepted")
	}
}
