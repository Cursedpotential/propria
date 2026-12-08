//go:build integration

package chatshistory

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
	"unicode/utf8"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

// Exercise the actual server and Go SDK together, including the bound scope in
// both ranking legs. Every run owns a new in-memory database on loopback.
func TestSurrealPassageRoundTrip(t *testing.T) {
	bin, err := exec.LookPath("surreal")
	if err != nil {
		t.Skip("SurrealDB binary is required for the integration test")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()
	addr, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	host := addr.Addr().String()
	_ = addr.Close()
	var key [24]byte
	if _, err = rand.Read(key[:]); err != nil {
		t.Fatal(err)
	}
	password := hex.EncodeToString(key[:])
	cmd := exec.CommandContext(ctx, bin, "start", "--log", "error", "--bind", host, "--user", "fixture", "--pass", password, "memory")
	if err = cmd.Start(); err != nil {
		t.Fatal(err)
	}
	defer func() { cancel(); _ = cmd.Wait() }()
	endpoint := "http://" + host
	for {
		r, err := http.Get(endpoint + "/health")
		if err == nil {
			_ = r.Body.Close()
			if r.StatusCode == 200 {
				break
			}
		}
		if ctx.Err() != nil {
			t.Fatal("in-memory database did not start")
		}
		time.Sleep(50 * time.Millisecond)
	}
	db, err := surrealdb.FromEndpointURLString(ctx, "ws://"+host+"/rpc")
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close(ctx)
	if _, err = db.SignIn(ctx, &surrealdb.Auth{Username: "fixture", Password: password}); err != nil {
		t.Fatal(err)
	}
	if err = db.Use(ctx, "analysis", "main"); err != nil {
		t.Fatal(err)
	}
	dir := "../../../sql/surreal/analysis-main/database/schema"
	for _, file := range []string{"01_analyzers.surql", "tables/chat_passage.surql", "tables/chat_passage_window.surql"} {
		raw, err := os.ReadFile(filepath.Join(dir, file))
		if err != nil {
			t.Fatal(err)
		}
		if _, err = surrealdb.Query[any](ctx, db, string(raw), nil); err != nil {
			t.Fatal(err)
		}
	}
	provider := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Input []string `json:"input"`
		}
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			t.Error(err)
		}
		vec := make([]float64, 2048)
		vec[0] = 1
		_ = json.NewEncoder(w).Encode(map[string]any{"data": []any{map[string]any{"index": 0, "embedding": vec}}})
	}))
	defer provider.Close()
	e := &Embedder{settings: embeddingConfig{Model: "fixture", Space: "fixture", Dimensions: 2048, InputTypes: map[string]string{"query": "query", "passage": "passage"}}, endpoint: provider.URL, client: provider.Client()}
	store, err := NewStore(db, e)
	if err != nil {
		t.Fatal(err)
	}
	pin := PlanPin{PackageID: "package", OccurrenceID: "occurrence", VersionID: "version", GenerationID: "generation", ArchiveMember: "conversations.json", PlanRef: "plan", PlanRevision: 1, PlanDigest: "digest"}
	p := IndexedPassage{PlanPin: pin, ChunkID: "c", Text: "A searchable fixture 🌊."}
	n := utf8.RuneCountInString(p.Text)
	p.Pieces = []SourcePiece{{ConversationID: "conv", TurnID: "turn", FieldPointer: "/body", End: n, TurnEnd: n, ChunkEnd: n, Role: "user"}}
	if err = store.Index(ctx, p); err != nil {
		t.Fatal("index:", err)
	}
	if err = store.Index(ctx, p); err != nil {
		t.Fatal("retry:", err)
	}
	ready, err := store.WindowChunkIDs(ctx, pin)
	if err != nil || len(ready) != 1 || ready[0] != "c" {
		t.Fatalf("window readiness after replay: %v %v", ready, err)
	}
	foreign := p
	foreign.PlanPin.PackageID = "other"
	if err = store.Index(ctx, foreign); err != nil {
		t.Fatal("other package:", err)
	}
	c, err := store.Coverage(ctx, pin, []string{"c"}, nil, nil)
	if err != nil || c.Completed != 1 || c.State != "complete" {
		t.Fatalf("coverage %v %v", c, err)
	}
	hits, err := store.Search(ctx, pin, "searchable", HistoricalScope{}, 1)
	if err != nil || len(hits) != 1 {
		t.Fatalf("ranked results %v %v", hits, err)
	}
	if hits[0].WindowRank != 1 || hits[0].KeywordRank != 1 || hits[0].SemanticRank != 1 || hits[0].Passage.PlanPin != pin {
		t.Fatalf("wrong source or ranks: %#v", hits[0])
	}
	got, err := store.Get(ctx, pin, "c")
	if err != nil || !strings.Contains(got.Text, "🌊") {
		t.Fatal("reopen:", err)
	}
}
