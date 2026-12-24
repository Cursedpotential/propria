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
	"sync/atomic"
	"testing"
	"time"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

func TestSurrealMessagePassageReplayAndLookup(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()
	host := os.Getenv("MESSAGE_INDEX_FIXTURE_HOST")
	password := os.Getenv("MESSAGE_INDEX_FIXTURE_PASSWORD")
	if host != "" {
		h, _, err := net.SplitHostPort(host)
		if err != nil || h != "127.0.0.1" || password == "" {
			t.Fatal("fixture endpoint must be loopback with explicit fixture credential")
		}
	} else {
		bin, err := exec.LookPath("surreal")
		if err != nil {
			t.Skip("SurrealDB binary is required for isolated integration")
		}
		addr, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		host = addr.Addr().String()
		_ = addr.Close()
		var key [24]byte
		if _, err = rand.Read(key[:]); err != nil {
			t.Fatal(err)
		}
		password = hex.EncodeToString(key[:])
		cmd := exec.CommandContext(ctx, bin, "start", "--log", "error", "--bind", host, "--user", "fixture", "--pass", password, "memory")
		if err = cmd.Start(); err != nil {
			t.Fatal(err)
		}
		defer func() { cancel(); _ = cmd.Wait() }()
	}
	for {
		resp, e := http.Get("http://" + host + "/health")
		if e == nil {
			_ = resp.Body.Close()
			if resp.StatusCode == 200 {
				break
			}
		}
		if ctx.Err() != nil {
			t.Fatal("fixture DB did not start")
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
	if err = db.Use(ctx, "fixture", "messages"); err != nil {
		t.Fatal(err)
	}
	ddl, err := os.ReadFile("../../../sql/surreal/analysis-main/database/schema/tables/message_passage.surql")
	if err != nil {
		t.Fatal(err)
	}
	query := func(sql string) {
		res, e := surrealdb.Query[any](ctx, db, sql, nil)
		if e != nil {
			t.Fatal(e)
		}
		if res == nil {
			t.Fatal("no result")
		}
		for _, r := range *res {
			if r.Status != "OK" {
				t.Fatalf("fixture query failed: %+v", r)
			}
		}
	}
	query(string(ddl))
	query(`DEFINE TABLE message SCHEMALESS; DEFINE INDEX message_thread_time ON message FIELDS thread,date; DEFINE TABLE sms_raw SCHEMALESS; CREATE sms_raw:a SET source_b2_version_id="fictional-v1"; CREATE sms_raw:b SET source_b2_version_id="fictional-v2"; CREATE sms_raw:c SET source_b2_version_id="fictional-v3"; CREATE sms_raw:d SET source_b2_version_id="fictional-v4";
        CREATE message:a SET thread=thread:test, raw=sms_raw:a, date=d'2026-12-01T00:00:00Z', direction='sent', body='Where did we leave the keys?';
        CREATE message:b SET thread=thread:test, raw=sms_raw:b, date=d'2026-12-01T00:00:00Z', direction='received', body='On the counter.';
        CREATE message:c SET thread=thread:test, raw=sms_raw:c, date=d'2026-12-01T00:00:00Z', direction='received', body='';
        CREATE message:d SET thread=thread:other, raw=sms_raw:d, date=d'2026-12-01T00:00:00Z', direction='received', body='Other thread';`)
	var passageCalls atomic.Int32
	var queryCalls atomic.Int32
	provider := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Input []string `json:"input"`
			Mode  string   `json:"input_type"`
		}
		if e := json.NewDecoder(r.Body).Decode(&req); e != nil {
			t.Error(e)
		}
		if req.Mode == "passage" {
			passageCalls.Add(1)
		} else if req.Mode == "query" {
			queryCalls.Add(1)
		}
		vec := make([]float64, 2048)
		vec[0] = 1
		_ = json.NewEncoder(w).Encode(map[string]any{"data": []any{map[string]any{"index": 0, "embedding": vec}}, "usage": map[string]any{"total_tokens": 8}})
	}))
	defer provider.Close()
	e := &Embedder{settings: embeddingConfig{Model: "fixture", Space: "fixture", Dimensions: 2048, InputTypes: map[string]string{"query": "query", "passage": "passage"}}, endpoint: provider.URL, client: provider.Client()}
	store, err := NewStore(db, e)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := store.SearchMessagePassages(ctx, "keys"); err == nil || queryCalls.Load() != 0 {
		t.Fatal("empty semantic index invoked provider or returned success")
	}
	req := MessageIndexRequest{Thread: "thread:test", BeforeDate: "2026-12-24T00:00:00Z", LimitPages: 1, MaxTokens: 1000}
	planReq := req
	planReq.PlanOnly = true
	planReq.MaxTokens = 0
	plan, err := store.indexMessagePage(ctx, planReq)
	if err != nil || plan.Passages != 1 || plan.EligibleMessages != 2 || plan.EmbeddedMessages != 0 || plan.PlannedTokenUpper == 0 || passageCalls.Load() != 0 {
		t.Fatalf("read-only plan: %+v %v", plan, err)
	}
	tooSmall := req
	tooSmall.MaxTokens = 1
	if _, err = store.indexMessagePage(ctx, tooSmall); err == nil || passageCalls.Load() != 0 {
		t.Fatal("insufficient budget invoked provider")
	}
	one, err := store.indexMessagePage(ctx, req)
	if err != nil || one.Read != 3 || one.EmbeddedMessages != 2 || one.Empty != 1 || one.Created != 1 || one.ActualTokens != 8 || one.ModelRequests != 1 || !one.Done {
		t.Fatalf("first receipt: %+v %v", one, err)
	}
	two, err := store.indexMessagePage(ctx, req)
	if err != nil || two.Existing != 1 || two.Created != 0 || two.ActualTokens != 0 || two.ModelRequests != 0 || passageCalls.Load() != 1 {
		t.Fatalf("replay receipt: %+v %v calls=%d", two, err, passageCalls.Load())
	}
	hits, err := store.SearchMessagePassages(ctx, "keys")
	if err != nil || len(hits) != 1 {
		t.Fatalf("search: %d %v", len(hits), err)
	}
	var pieces []messagePiece
	if err = json.Unmarshal([]byte(hits[0].Pieces), &pieces); err != nil || len(pieces) != 2 || pieces[0].Raw != "sms_raw:a" || pieces[1].Message != "message:b" {
		t.Fatalf("wrong anchor map: %+v", pieces)
	}
	req.AfterID = one.NextID
	req.AfterDate = one.NextDate
	tail, err := store.indexMessagePage(ctx, req)
	if err != nil || !tail.Done || tail.Read != 0 {
		t.Fatalf("equal timestamp cursor: %+v %v", tail, err)
	}
	query("UPDATE sms_raw:a SET source_b2_version_id='fictional-v5';")
	hits, err = store.SearchMessagePassages(ctx, "keys")
	if err != nil || len(hits) != 0 {
		t.Fatalf("stale source accepted: %d %v", len(hits), err)
	}
}
