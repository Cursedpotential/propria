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
	"strings"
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
	for _, name := range []string{"message_embedding_budget", "message_embedding_charge"} {
		ddl, err := os.ReadFile("../../../sql/surreal/analysis-main/database/schema/tables/" + name + ".surql")
		if err != nil {
			t.Fatal(err)
		}
		query(string(ddl))
	}
	query("CREATE message_embedding_budget:human SET embedding_space='fixture',limit=10000,used=0,reserved=0;")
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
		vec := make([]float64, 1024)
		vec[0] = 1
		_ = json.NewEncoder(w).Encode(map[string]any{"data": []any{map[string]any{"index": 0, "embedding": vec}}, "usage": map[string]any{"total_tokens": 8}})
	}))
	defer provider.Close()
	e := &Embedder{settings: embeddingConfig{Model: "fixture", Space: "fixture", Dimensions: 1024, InputTypes: map[string]string{"query": "query", "passage": "passage"}}, endpoint: provider.URL, client: provider.Client()}
	store, err := NewStore(db, e)
	if err != nil {
		t.Fatal(err)
	}
	report, err := store.SearchMessageReport(ctx, MessageSearchRequest{Query: "keys", Thread: "thread:test"})
	if err != nil || report.Coverage.Status != "empty" || len(report.Hits) != 0 || queryCalls.Load() != 0 {
		t.Fatalf("empty coverage: %+v %v", report.Coverage, err)
	}
	if _, err := store.SearchMessagePassages(ctx, "keys"); err == nil || queryCalls.Load() != 0 {
		t.Fatal("empty semantic index invoked provider or returned success")
	}
	req := MessageIndexRequest{Thread: "thread:test", BeforeDate: "2026-12-02T00:00:00Z", PartitionStart: "2026-12-01T00:00:00Z", LimitPages: 1, MaxTokens: 1000}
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
	if err := store.finalizeMessagePartition(ctx, req); err != nil {
		t.Fatal(err)
	}
	hits, err := store.SearchMessagePassages(ctx, "keys")
	if err != nil || len(hits) != 1 {
		t.Fatalf("search: %d %v", len(hits), err)
	}
	var pieces []messagePiece
	if err = json.Unmarshal([]byte(hits[0].Pieces), &pieces); err != nil || len(pieces) != 2 || pieces[0].Raw != "sms_raw:a" || pieces[1].Message != "message:b" || pieces[0].Excerpt != "Where did we leave the keys?" || pieces[1].Excerpt != "On the counter." {
		t.Fatalf("wrong anchor map: %+v", pieces)
	}
	coverage, err := store.MessageScopeCoverage(ctx, "", "thread:test")
	if err != nil || coverage.Status != "partial" || *coverage.RegisteredRecords != 3 || *coverage.IndexedPassages != 1 || *coverage.AnchorMentions != 2 {
		t.Fatalf("coverage: %+v %v", coverage, err)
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
	req.AfterDate, req.AfterID = "", ""
	if _, err := store.indexMessagePage(ctx, req); err != nil {
		t.Fatal(err)
	}
	if err := store.finalizeMessagePartition(ctx, req); err != nil {
		t.Fatal(err)
	}
	hits, err = store.SearchMessagePassages(ctx, "keys")
	if err != nil || len(hits) != 1 {
		t.Fatalf("replacement active windows: %d %v", len(hits), err)
	}
	query("CREATE sms_raw:late SET source_b2_version_id='late-v1'; CREATE message:late SET thread=thread:test,raw=sms_raw:late,date=d'2026-12-01T00:00:00Z',direction='received',body='Late imported record';")
	if err := store.finalizeMessagePartition(ctx, req); err == nil {
		t.Fatal("incomplete replacement retired old generation")
	}
	if _, err := store.indexMessagePage(ctx, req); err != nil {
		t.Fatal(err)
	}
	if err := store.finalizeMessagePartition(ctx, req); err != nil {
		t.Fatal(err)
	}
	hits, err = store.SearchMessagePassages(ctx, "keys")
	if err != nil || len(hits) != 1 {
		t.Fatalf("late insertion current windows: %d %v", len(hits), err)
	}
	var latePieces []messagePiece
	if err = json.Unmarshal([]byte(hits[0].Pieces), &latePieces); err != nil || len(latePieces) != 3 {
		t.Fatalf("late insertion anchor coverage: %v", err)
	}
	// Raw source context stays distinct, with native record links and exact version.
	rawDDL, err := os.ReadFile("../../../sql/surreal/analysis-main/database/schema/tables/raw_message_passage.surql")
	if err != nil {
		t.Fatal(err)
	}
	// Synthetic provider shares the actual 1024-dimensional schema for both scopes.
	query(string(rawDDL))
	query(`CREATE sms_raw:raw1 SET source_b2_version_id='raw-v1', thread_key='raw-thread', element='sms',date='1796083200000',type='2',body='Where are keys?';
    CREATE sms_raw:raw2 SET source_b2_version_id='raw-v2',thread_key='raw-thread',element='mms',date='1796083200000',msg_box='1',parts=[{seq:'2',ct:'text/plain',text:'counter'},{seq:'1',ct:'text/plain',text:'On the'},{seq:'0',ct:'image/jpeg',text:'NOT MEDIA'}];`)
	rawReq := MessageIndexRequest{SourceTable: "sms_raw", Thread: "raw-thread", BeforeDate: "2026-12-02T00:00:00Z", PartitionStart: "2026-12-01T00:00:00Z", LimitPages: 1, MaxTokens: 1000}
	rawPlan, rawReceipt, err := store.readRawMessagePage(ctx, rawReq)
	if err != nil || rawReceipt.Read != 2 || len(rawPlan) != 1 || len(rawPlan[0].Pieces) != 2 || rawPlan[0].Pieces[0].Message != "" || !strings.Contains(rawPlan[0].Text, "On the counter") || strings.Contains(rawPlan[0].Text, "NOT MEDIA") {
		t.Fatalf("raw plan: %+v %v", rawReceipt, err)
	}
	rawOne, err := store.indexMessagePage(ctx, rawReq)
	if err != nil || rawOne.Created != 1 {
		t.Fatalf("raw derived insert: %+v %v", rawOne, err)
	}
	rawReplay, err := store.indexMessagePage(ctx, rawReq)
	if err != nil || rawReplay.Existing != 1 || rawReplay.ActualTokens != 0 {
		t.Fatalf("raw replay: %+v %v", rawReplay, err)
	}
	if err := store.finalizeMessagePartition(ctx, rawReq); err != nil {
		t.Fatal(err)
	}
	rawHits, err := store.SearchScopedMessagePassages(ctx, "keys", "sms_raw", "raw-thread")
	if err != nil || len(rawHits) != 1 || rawHits[0].SourceTable != "sms_raw" {
		t.Fatalf("raw scoped search: %d %v", len(rawHits), err)
	}
	var rawPieces []messagePiece
	if err = json.Unmarshal([]byte(rawHits[0].Pieces), &rawPieces); err != nil || rawPieces[0].Message != "" || rawPieces[0].SourceVersion != "raw-v1" {
		t.Fatalf("raw scoped source validation")
	}
	if _, err := store.SearchScopedMessagePassages(ctx, "keys", "sms_raw", "absent"); err == nil {
		t.Fatal("unindexed raw thread queried")
	}
	query("UPDATE sms_raw:raw1 SET source_b2_version_id='raw-v3';")
	rawHits, err = store.SearchScopedMessagePassages(ctx, "keys", "sms_raw", "raw-thread")
	if err != nil || len(rawHits) != 0 {
		t.Fatalf("raw stale-source search: %d %v", len(rawHits), err)
	}
	rawReq.AfterID, rawReq.AfterDate = rawOne.NextID, rawOne.NextDate
	rawTail, err := store.indexMessagePage(ctx, rawReq)
	if err != nil || rawTail.Read != 0 {
		t.Fatalf("raw cursor: %+v %v", rawTail, err)
	}
	nativeTables := []string{"katrina_sms_raw", "imessage_raw", "google_voice_raw", "textnow_raw", "facebook_raw"}
	for _, table := range nativeTables {
		query("DEFINE TABLE " + table + " SCHEMALESS; CREATE " + table + ":r SET source_b2_version_id='fictional-v', thread_key='native',body='A separate platform',direction='inbound', time_status='wall_unconfirmed',date='1796083200000',date_sort=1796083200000,date_ms=1796083200000,element='sms',type='1',record_status='parsed',record_kind='message';")
		request := MessageIndexRequest{SourceTable: table, Thread: "native", BeforeDate: "2026-12-02T00:00:00Z", PartitionStart: "2026-12-01T00:00:00Z", LimitPages: 1, MaxTokens: 1000}
		projected, receipt, err := store.readRawMessagePage(ctx, request)
		if err != nil || receipt.EligibleMessages != 1 || len(projected) != 1 || projected[0].Pieces[0].Raw != table+":r" {
			t.Fatalf("native fixture %s %v %+v", table, err, receipt)
		}
	}
	// Explicit recovery of one uncertain original reservation keeps that hold
	// and gives the exact still-missing batch a single distinct retry identity.
	query("CREATE sms_raw:retry SET source_b2_version_id='retry-v1'; CREATE message:retry SET thread=thread:retry, raw=sms_raw:retry,date=d'2026-12-01T00:00:00Z',direction='received',body='Fictional retry message';")
	retryReq := MessageIndexRequest{Thread: "thread:retry", PartitionStart: "2026-12-01T00:00:00Z", BeforeDate: "2026-12-02T00:00:00Z", LimitPages: 1, MaxTokens: 1000}
	rp, rr, err := store.readMessagePage(ctx, retryReq)
	if err != nil || len(rp) != 1 {
		t.Fatalf("retry fixture dry plan: %v", err)
	}
	rkey := messageDigest([]any{retryReq.SourceTable, retryReq.Thread, retryReq.PartitionStart, retryReq.recipe(), store.embeddings.settings.Space, store.embeddings.settings.Dimensions, rp[0].Text, rp[0].Pieces})
	original := messageDigest([]string{rkey})
	if err = store.reserveMessageTokens(ctx, original, rr.PlannedTokenUpper); err != nil {
		t.Fatal(err)
	}
	beforeCalls := passageCalls.Load()
	if _, err = store.indexMessagePage(ctx, retryReq); err == nil || passageCalls.Load() != beforeCalls {
		t.Fatal("default uncertain charge must fail closed")
	}
	retryReq.RetryReservedCharge = strings.Repeat("a", 64)
	if _, err = store.indexMessagePage(ctx, retryReq); err == nil || passageCalls.Load() != beforeCalls {
		t.Fatal("mismatched manual charge accepted")
	}
	retryReq.RetryReservedCharge = original
	recovered, err := store.indexMessagePage(ctx, retryReq)
	if err != nil || recovered.Created != 1 || recovered.ActualTokens != 8 || recovered.ModelRequests != 1 || passageCalls.Load() != beforeCalls+1 {
		t.Fatalf("exact manual recovery failed: %+v %v", recovered, err)
	}
	if _, err = store.indexMessagePage(ctx, retryReq); err == nil || passageCalls.Load() != beforeCalls+1 {
		t.Fatal("manual recovery was not one-shot")
	}
	holds, err := surrealdb.Query[[]struct {
		State string `cbor:"state"`
		Upper int    `cbor:"upper"`
		Used  int    `cbor:"used"`
	}](ctx, db, "SELECT state,upper,used FROM array::map($ids,|$i| type::record($i))", map[string]any{"ids": []string{"message_embedding_charge:" + original, "message_embedding_charge:retry_" + original}})
	if err != nil || holds == nil || len(*holds) != 1 || len((*holds)[0].Result) != 2 {
		t.Fatal("cannot read retry ledger")
	}
	old, newCount := 0, 0
	for _, x := range (*holds)[0].Result {
		if x.State == "reserved" && x.Upper == rr.PlannedTokenUpper && x.Used == 0 {
			old++
		}
		if x.State == "settled" && x.Upper == rr.PlannedTokenUpper && x.Used == 8 {
			newCount++
		}
	}
	if old != 1 || newCount != 1 {
		t.Fatal("original hold changed or retry not settled")
	}
	if err = store.finalizeMessagePartition(ctx, retryReq); err != nil {
		t.Fatal(err)
	}
	// A run cannot reset allowance or replay an uncertain request.
	query("UPDATE message_embedding_budget:human SET limit=used+reserved+100;")
	type raceResult struct {
		id  string
		err error
	}
	results := make(chan raceResult, 2)
	go func() { results <- raceResult{"fixture_race_a", store.reserveMessageTokens(ctx, "fixture_race_a", 70)} }()
	go func() { results <- raceResult{"fixture_race_b", store.reserveMessageTokens(ctx, "fixture_race_b", 70)} }()
	successes := 0
	winner := ""
	for range 2 {
		r := <-results
		if r.err == nil {
			successes++
			winner = r.id
		}
	}
	if successes != 1 {
		t.Fatalf("budget oversubscription: successes=%d", successes)
	}
	if store.reserveMessageTokens(ctx, "fixture_other", 31) == nil {
		t.Fatal("uncertain reservation failed closed")
	}
	if store.reserveMessageTokens(ctx, winner, 1) == nil {
		t.Fatal("duplicate reservation accepted")
	}
	if err := store.settleMessageTokens(ctx, winner, 5, 70); err != nil {
		t.Fatal(err)
	}
	if err := store.reserveMessageTokens(ctx, "fixture_after", 95); err != nil {
		t.Fatal("settled amount did not release unused reservation", err)
	}

	// The source post-accept hook discovers only exact affected corpora/day
	// scopes and never starts model calls while the automated ledger is paused.
	if _, err := store.acceptedMessagePartitions(ctx, "run_fixture"); err == nil {
		t.Fatal("automatic indexing not paused")
	}
	query("UPDATE message_embedding_budget:human SET automatic_enabled=true; DEFINE TABLE run SCHEMALESS; CREATE run:run_fixture SET status='completed',tables=['sms_raw']; UPDATE sms_raw:raw1 SET runs=['run_fixture']; UPDATE sms_raw:a SET runs=['run_fixture'],thread_key='raw-thread',element='sms',date='1796083200000',type='2'; DEFINE INDEX message_raw_link ON message FIELDS raw;")
	scopes, err := store.acceptedMessagePartitions(ctx, "run_fixture")
	if err != nil || len(scopes) != 2 {
		t.Fatalf("accepted source discovery: %v scopes=%+v", err, scopes)
	}
	if scopes[0].SourceTable != "" || scopes[0].Thread != "thread:test" || scopes[1].SourceTable != "sms_raw" || scopes[1].Thread != "raw-thread" {
		t.Fatal("accepted source scope drift")
	}
	q, err := surrealdb.Query[any](ctx, db, "SELECT id FROM message WHERE raw INSIDE [sms_raw:a] EXPLAIN", nil)
	if err != nil || q == nil || len(*q) != 1 || (*q)[0].Status != "OK" {
		t.Fatal("raw link index explain failed")
	}
	explain, _ := json.Marshal((*q)[0].Result)
	if !strings.Contains(string(explain), "message_raw_link") {
		t.Fatalf("raw link lookup did not use intended index: %s", explain)
	}
}
