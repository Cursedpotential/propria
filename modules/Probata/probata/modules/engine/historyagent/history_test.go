package historyagent

import (
	"context"
	"encoding/json"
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
