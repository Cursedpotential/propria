package postgres

import (
	"context"
	"errors"
	"os"
	"reflect"
	"strings"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

// TestContextCollectionRegistryIsolated proves real PostgreSQL revision/replay/RLS and cold readback.
// Inputs: explicit U01_COLLECTION_TEST_DSN with u01_collection_ database prefix. Outputs: assertions.
// Effects: retained synthetic schema/data only; choose on isolated VPS PostgreSQL, never production.
func TestContextCollectionRegistryIsolated(t *testing.T) {
	dsn := os.Getenv("U01_COLLECTION_TEST_DSN")
	if dsn == "" {
		t.Skip("explicit isolated PostgreSQL required")
	}
	ctx := context.Background()
	admin, e := pgxpool.New(ctx, dsn)
	if e != nil {
		t.Fatal(e)
	}
	defer admin.Close()
	var name string
	if e = admin.QueryRow(ctx, "SELECT current_database()").Scan(&name); e != nil || !strings.HasPrefix(name, "u01_collection_") {
		t.Fatal("refusing non-fixture database")
	}
	prepareCollectionSourceFixture(t, ctx, admin)
	sql, e := os.ReadFile("context_collection_registry.sql")
	if e != nil {
		t.Fatal(e)
	}
	if _, e = admin.Exec(ctx, string(sql)); e != nil {
		t.Fatal(e)
	}
	newPool := func() *pgxpool.Pool {
		t.Helper()
		cfg, e := pgxpool.ParseConfig(dsn)
		if e != nil {
			t.Fatal(e)
		}
		cfg.AfterConnect = func(ctx context.Context, c *pgx.Conn) error {
			_, e := c.Exec(ctx, "SET ROLE context_collection_writer")
			return e
		}
		pool, e := pgxpool.NewWithConfig(ctx, cfg)
		if e != nil {
			t.Fatal(e)
		}
		return pool
	}
	pool := newPool()
	defer pool.Close()
	store, _ := NewContextCollectionRegistry(pool)
	scope := collectionreview.Scope{OperatingMode: caseidentity.ModeLive, ActorSubjectUID: "synthetic-owner", MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID}
	m := verifyCollectionSourceUnit(t, ctx, admin, pool, scope)
	forged := m
	forged.SourceVersionID = "11111111-1111-4111-8111-111111111111"
	if _, e = store.Append(ctx, scope, collectionreview.Change{Title: "Forged member", IdempotencyKey: "forged-member", Members: []collectionreview.Member{forged}}); e == nil {
		t.Fatal("syntactically valid unregistered member accepted")
	}
	var forgedRows int
	if e = admin.QueryRow(ctx, "SELECT count(*) FROM context_review.collection").Scan(&forgedRows); e != nil || forgedRows != 0 {
		t.Fatalf("rejected membership left a partial collection: %d %v", forgedRows, e)
	}
	create := collectionreview.Change{Title: "Synthetic review", IdempotencyKey: "create-1", Members: []collectionreview.Member{m}}
	one, e := store.Append(ctx, scope, create)
	if e != nil || one.Revision != 1 {
		t.Fatalf("create: %+v %v", one, e)
	}
	replay, e := store.Append(ctx, scope, create)
	if e != nil || !reflect.DeepEqual(replay, one) {
		t.Fatalf("create replay: %+v %v", replay, e)
	}
	changed := create
	changed.Title = "changed replay"
	if _, e = store.Append(ctx, scope, changed); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatalf("changed replay accepted: %v", e)
	}
	appendChange := collectionreview.Change{CollectionID: one.CollectionID, ExpectedRevision: 1, IdempotencyKey: "append-1", Title: "New membership", Members: []collectionreview.Member{}}
	two, e := store.Append(ctx, scope, appendChange)
	if e != nil || two.Revision != 2 {
		t.Fatalf("append: %+v %v", two, e)
	}
	replay, e = store.Append(ctx, scope, appendChange)
	if e != nil || !reflect.DeepEqual(replay, two) {
		t.Fatalf("append replay: %v", e)
	}
	appendChange.IdempotencyKey = "stale"
	if _, e = store.Append(ctx, scope, appendChange); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatalf("stale append: %v", e)
	}
	coldPool := newPool()
	defer coldPool.Close()
	cold, _ := NewContextCollectionRegistry(coldPool)
	old, e := cold.Read(ctx, scope, one.CollectionID, 1)
	if e != nil || !reflect.DeepEqual(old, one) {
		t.Fatalf("cold original revision changed: %v", e)
	}
	other := scope
	other.ActorSubjectUID = "another-owner"
	if _, e = cold.Read(ctx, other, one.CollectionID, 1); !errors.Is(e, collectionreview.ErrNotFound) {
		t.Fatalf("cross-actor read: %v", e)
	}
	dev := scope
	dev.OperatingMode = caseidentity.ModeDev
	if _, e = store.Append(ctx, dev, create); !errors.Is(e, caseidentity.ErrDevWrite) {
		t.Fatalf("DEV write: %v", e)
	}
	foreign := scope
	foreign.MatterID = "11111111-1111-4111-8111-111111111111"
	if _, e = store.Read(ctx, foreign, one.CollectionID, 1); !errors.Is(e, collectionreview.ErrInvalid) {
		t.Fatalf("foreign case: %v", e)
	}
	var count int
	if e = pool.QueryRow(ctx, "SELECT count(*) FROM context_review.collection_revision").Scan(&count); e != nil || count != 0 {
		t.Fatalf("pooled actor scope leaked: %d %v", count, e)
	}
	if _, e = pool.Exec(ctx, "UPDATE context_review.collection_revision SET title='rewrite'"); e == nil {
		t.Fatal("revision UPDATE privilege exposed")
	}
	binding := collectionreview.ResultBinding{CollectionID: one.CollectionID, CollectionRevision: 1, ResultRef: "file:///synthetic/result.json", ResultVersion: "actual-producer-version", Profile: "retained-window/v2", SHA256: strings.Repeat("a", 64), Bytes: 200, Generation: m.Generation, SupportRef: m.SupportRef, Extractor: "kimi", ExtractorVersion: "kimi-v1", ToolRevision: "tool-revision", RequestID: "actual-request", Members: []collectionreview.Member{m}}
	if e = store.RegisterResult(ctx, scope, binding); e != nil {
		t.Fatal(e)
	}
	if e = store.RegisterResult(ctx, scope, binding); e != nil {
		t.Fatalf("result replay: %v", e)
	}
	selection := collectionreview.ResultSelection{CollectionID: one.CollectionID, CollectionRevision: 1, ResultRef: binding.ResultRef, ResultVersion: binding.ResultVersion}
	got, e := cold.ResolveResult(ctx, scope, selection)
	if e != nil || !reflect.DeepEqual(got, binding) {
		t.Fatalf("cold result binding: %+v %v", got, e)
	}
	if _, e = cold.ResolveResult(ctx, other, selection); !errors.Is(e, collectionreview.ErrNotFound) {
		t.Fatalf("cross-actor result: %v", e)
	}
	bad := binding
	bad.Bytes++
	if e = store.RegisterResult(ctx, scope, bad); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatalf("result overwrite: %v", e)
	}
	bad = binding
	bad.CollectionRevision = 2
	if e = store.RegisterResult(ctx, scope, bad); !errors.Is(e, collectionreview.ErrConflict) {
		t.Fatalf("member absent in revision accepted: %v", e)
	}
	var wg sync.WaitGroup
	results := make(chan error, 2)
	for _, key := range []string{"race-a", "race-b"} {
		wg.Add(1)
		go func(key string) {
			defer wg.Done()
			c := appendChange
			c.ExpectedRevision = 2
			c.IdempotencyKey = key
			_, e := store.Append(ctx, scope, c)
			results <- e
		}(key)
	}
	wg.Wait()
	close(results)
	success, conflict := 0, 0
	for e := range results {
		if e == nil {
			success++
		} else if errors.Is(e, collectionreview.ErrConflict) {
			conflict++
		} else {
			t.Fatal(e)
		}
	}
	if success != 1 || conflict != 1 {
		t.Fatalf("CAS race successes=%d conflicts=%d", success, conflict)
	}
	if _, e = cold.Read(ctx, scope, one.CollectionID, 1); e != nil {
		t.Fatalf("history lost after race: %v", e)
	}
	t.Log("actual PostgreSQL migration, owner RLS, immutable history, exact replay, stale/conflicting CAS, concurrent CAS, DEV refusal and independent cold result readback passed")
}
