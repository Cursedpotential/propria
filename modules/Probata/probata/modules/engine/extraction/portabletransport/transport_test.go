package portabletransport

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"io"
	"net/url"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"strconv"
	"strings"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/credentials"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"go.temporal.io/sdk/testsuite"
)

type fakeVersions struct {
	raw   []byte
	fail  bool
	opens int
}

func (f *fakeVersions) OpenVersion(_ context.Context, b, k, v string) (io.ReadCloser, error) {
	f.opens++
	if b != "synthetic" || k != "package.zip" || v != "version-1" {
		return nil, errors.New("wrong source version")
	}
	if f.fail {
		f.fail = false
		return io.NopCloser(&brokenRead{raw: f.raw}), nil
	}
	return io.NopCloser(bytes.NewReader(f.raw)), nil
}
func (f *fakeVersions) PutRecoveredVersion(context.Context, string, string, io.ReadSeeker, int64, string, string, func(int64)) (string, error) {
	return "", errors.New("unexpected write")
}

type brokenRead struct {
	raw  []byte
	done bool
}

func (b *brokenRead) Read(p []byte) (int, error) {
	if b.done {
		return 0, errors.New("synthetic dropped GET")
	}
	b.done = true
	return copy(p, b.raw[:len(b.raw)/2]), nil
}

// fixture retains all synthetic attempt files on the server for independent failure inspection.
// Inputs: test/raw; outputs: bounded spool/source. Effects: unique scratch directory, no cleanup.
func fixture(t *testing.T, raw []byte) (Spool, Source, *fakeVersions) {
	t.Helper()
	root := os.Getenv("U01_TEST_RETAIN_ROOT")
	if root == "" {
		t.Skip("server-side integration test: requires U01_TEST_RETAIN_ROOT naming disposable retained server storage")
	}
	if e := os.MkdirAll(root, 0700); e != nil {
		t.Fatal(e)
	}
	dir, e := os.MkdirTemp(root, "transport-")
	if e != nil {
		t.Fatal(e)
	}
	store := &fakeVersions{raw: raw}
	return Spool{Source: store, Policy: Policy{Root: dir, MaxBytes: 64 << 20, Attempts: 3}}, Source{Provider: "linode", Bucket: "synthetic", Key: "package.zip", Version: "version-1", Bytes: int64(len(raw))}, store
}

func TestSpoolInterruptedRetryRestartAndTamper(t *testing.T) {
	s, source, store := fixture(t, []byte("retained transport bytes"))
	store.fail = true
	if _, e := s.Materialize(context.Background(), "operation", source); e == nil {
		t.Fatal("accepted partial transfer")
	}
	l, e := s.Materialize(context.Background(), "operation", source)
	if e != nil {
		t.Fatal(e)
	}
	s.Source = nil // A fresh worker must reopen without a provider call.
	again, e := s.Materialize(context.Background(), "operation", source)
	if e != nil || again != l || store.opens != 2 {
		t.Fatalf("restart replay: %+v %v opens=%d", again, e, store.opens)
	}
	if _, e = os.Stat(filepath.Join(s.directory("operation"), "attempt-0")); e != nil {
		t.Fatal("failed attempt was not retained")
	}
	wrong := l
	wrong.Source.Version = "other-version"
	if _, e = s.Open(context.Background(), wrong); e == nil {
		t.Fatal("accepted foreign source binding")
	}
	if e = os.WriteFile(l.Path, bytes.Repeat([]byte("x"), int(source.Bytes)), 0600); e != nil {
		t.Fatal(e)
	}
	if _, e = s.Materialize(context.Background(), "operation", source); e == nil {
		t.Fatal("accepted corrupted complete spool")
	}
}

func TestSpoolBoundsCancellationAndExhaustion(t *testing.T) {
	for _, delta := range []int64{-1, 1} {
		s, source, _ := fixture(t, []byte("123456"))
		source.Bytes += delta
		if _, e := s.Materialize(context.Background(), "operation", source); e == nil {
			t.Fatal("accepted different exact length")
		}
	}
	s, source, store := fixture(t, []byte("123456"))
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, e := s.Materialize(ctx, "cancelled", source); !errors.Is(e, context.Canceled) || store.opens != 0 {
		t.Fatal("cancelled call performed GET")
	}
	for i := 0; i < 3; i++ {
		store.fail = true
		if _, e := s.Materialize(context.Background(), "exhaust", source); e == nil {
			t.Fatal("accepted dropped stream")
		}
	}
	if _, e := s.Materialize(context.Background(), "exhaust", source); e == nil || store.opens != 3 {
		t.Fatal("attempt budget not enforced")
	}
	source.SHA256 = strings.Repeat("0", 64)
	if _, e := s.Materialize(context.Background(), "digest", source); e == nil {
		t.Fatal("accepted known digest mismatch")
	}
}

func TestSpoolRejectsSymlinkRoot(t *testing.T) {
	s, source, store := fixture(t, []byte("x"))
	link := s.Policy.Root + "-link"
	if e := os.Symlink(s.Policy.Root, link); e != nil {
		t.Fatal(e)
	}
	s.Policy.Root = filepath.Join(link, "child")
	if _, e := s.Materialize(context.Background(), "op", source); e == nil || store.opens != 0 {
		t.Fatal("accepted symlink ancestor")
	}
}

func zipBytes(t *testing.T) []byte {
	t.Helper()
	var b bytes.Buffer
	w := zip.NewWriter(&b)
	for _, v := range []struct{ name, text string }{{"duplicate.txt", "first"}, {"duplicate.txt", "second"}, {"../literal-name.txt", "last"}} {
		f, e := w.Create(v.name)
		if e != nil {
			t.Fatal(e)
		}
		if _, e = f.Write([]byte(v.text)); e != nil {
			t.Fatal(e)
		}
	}
	if e := w.Close(); e != nil {
		t.Fatal(e)
	}
	return b.Bytes()
}

func TestMemberContinuationDuplicateNamesAndPolicyPin(t *testing.T) {
	s, source, _ := fixture(t, zipBytes(t))
	l, e := s.Materialize(context.Background(), "zip", source)
	if e != nil {
		t.Fatal(e)
	}
	p := ReadPolicy{PageEntries: 1, PageBytes: 64, MemberBytes: 64, TotalBytes: 64, RetainedBytes: 1 << 20}
	c := Cursor{}
	var got []string
	for i := 0; i < 3; i++ {
		page, e := s.ReadPage(context.Background(), l, p, c)
		if e != nil {
			t.Fatal(e)
		}
		if len(page.Members) != 1 || page.Members[0].Ordinal != i {
			t.Fatal("ordinal lost")
		}
		got = append(got, string(page.Members[0].Data))
		if page.EnumerationDone != (i == 2) {
			t.Fatal("enumeration state differs")
		}
		receipt, e := s.RetainPage(context.Background(), l, p, c)
		if e != nil {
			t.Fatal(e)
		}
		replayed, e := s.RetainPage(context.Background(), l, p, c)
		if e != nil || receipt != replayed {
			t.Fatal("page replay differs")
		}
		c = page.Next
	}
	if !reflect.DeepEqual(got, []string{"first", "second", "last"}) {
		t.Fatalf("duplicate contents lost: %v", got)
	}
	p.PageEntries = 2
	if _, e := s.ReadPage(context.Background(), l, p, c); e == nil {
		t.Fatal("accepted changed continuation policy")
	}
	if _, e = os.Stat(filepath.Join(s.Policy.Root, "literal-name.txt")); !os.IsNotExist(e) {
		t.Fatal("extracted native path")
	}
}

func TestOversizedMemberRemainsExplicit(t *testing.T) {
	s, source, _ := fixture(t, zipBytes(t))
	l, e := s.Materialize(context.Background(), "zip", source)
	if e != nil {
		t.Fatal(e)
	}
	p := ReadPolicy{PageEntries: 32, PageBytes: 64, MemberBytes: 5, TotalBytes: 6, RetainedBytes: 1 << 20}
	page, e := s.ReadPage(context.Background(), l, p, Cursor{})
	if e != nil {
		t.Fatal(e)
	}
	if !page.EnumerationDone || !page.HasIssues || len(page.Members) != 3 || page.Members[1].Issue == "" || page.Members[2].Issue == "" {
		t.Fatal("partial coverage hidden")
	}
}

type fakeCAS struct {
	mu      sync.Mutex
	current *Generation
	lost    bool
	badRead bool
}

func (f *fakeCAS) CompareAndSwap(_ context.Context, expected *Generation, next Generation) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.current != nil && *f.current == next {
		return nil
	}
	if !reflect.DeepEqual(expected, f.current) {
		return errors.New("conflict")
	}
	copy := next
	f.current = &copy
	if f.lost {
		return errors.New("lost reply")
	}
	return nil
}
func (f *fakeCAS) ReadGeneration(_ context.Context, _ string) (*Generation, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.badRead {
		return nil, errors.New("read failed")
	}
	if f.current == nil {
		return nil, nil
	}
	copy := *f.current
	return &copy, nil
}
func generation(op string, n int) Generation {
	r := libraryvalidation.ArtifactRef{URI: "b2://synthetic/manifest?versionId=v1", VersionID: "v1", SHA256: "sha256:" + strings.Repeat("a", 64), Bytes: 1}
	return Generation{Operation: op, MasterID: "master:synthetic", Number: n, Manifest: r, Closure: r}
}

func TestGenerationCASLostReplyConflictAndReadback(t *testing.T) {
	ctx := context.Background()
	next := generation("op1", 1)
	if _, e := PublishGeneration(ctx, nil, nil, next); e == nil {
		t.Fatal("unbound authority accepted")
	}
	db := &fakeCAS{lost: true}
	if got, e := PublishGeneration(ctx, db, nil, next); e != nil || got != next {
		t.Fatalf("lost response not reconciled: %v", e)
	}
	if _, e := PublishGeneration(ctx, db, nil, generation("conflict", 1)); e == nil {
		t.Fatal("competing generation accepted")
	}
	db.badRead = true
	if _, e := PublishGeneration(ctx, db, nil, next); e == nil {
		t.Fatal("missing readback accepted")
	}
}

func TestGenerationConcurrentWriters(t *testing.T) {
	db := &fakeCAS{}
	var wg sync.WaitGroup
	out := make(chan error, 2)
	for _, op := range []string{"a", "b"} {
		wg.Add(1)
		go func(op string) {
			defer wg.Done()
			_, e := PublishGeneration(context.Background(), db, nil, generation(op, 1))
			out <- e
		}(op)
	}
	wg.Wait()
	close(out)
	success := 0
	for e := range out {
		if e == nil {
			success++
		}
	}
	if success != 1 {
		t.Fatalf("wanted one winner, got %d", success)
	}
}

func TestActivityReferenceOnlyAndDevBlocked(t *testing.T) {
	s, source, _ := fixture(t, zipBytes(t))
	a := &Activities{Spool: s}
	if _, e := a.Materialize(context.Background(), MaterializeInput{Operation: "op", Source: source, OperatingMode: "DEV"}); e == nil {
		t.Fatal("DEV persisted")
	}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	a.Register(env)
	v, e := env.ExecuteActivity(MaterializeActivity, MaterializeInput{Operation: "op", Source: source, OperatingMode: "LIVE"})
	if e != nil {
		t.Fatal(e)
	}
	var l Lease
	if e = v.Get(&l); e != nil {
		t.Fatal(e)
	}
	r, e := env.ExecuteActivity(ReadMembersActivity, MembersInput{Lease: l, Policy: ReadPolicy{1, 64, 64, 64, 1 << 20}, OperatingMode: "LIVE"})
	if e != nil {
		t.Fatal(e)
	}
	var receipt PageReceipt
	if e = r.Get(&receipt); e != nil {
		t.Fatal(e)
	}
	raw, _ := json.Marshal(receipt)
	if bytes.Contains(raw, []byte("first")) || bytes.Contains(raw, []byte("duplicate.txt")) {
		t.Fatal("member bytes/names leaked into receipt")
	}
	if _, e = env.ExecuteActivity(PublishGenerationActivity, GenerationInput{Next: generation("p", 1), OperatingMode: "LIVE"}); e == nil {
		t.Fatal("unbound CAS dispatched")
	}
}

func TestPartialMetadataAttemptRecovers(t *testing.T) {
	s, _, _ := fixture(t, []byte("x"))
	name := filepath.Join(s.Policy.Root, "metadata.json")
	if e := os.WriteFile(name+".0.pending", []byte("partial"), 0600); e != nil {
		t.Fatal(e)
	}
	if e := retain(name, []byte("complete metadata")); e != nil {
		t.Fatal(e)
	}
	prior, e := os.ReadFile(name + ".0.pending")
	if e != nil || string(prior) != "partial" {
		t.Fatal("failed attempt was changed")
	}
	got, e := os.ReadFile(name)
	if e != nil || string(got) != "complete metadata" {
		t.Fatal("retry publication differs")
	}
}

func TestPagePolicyBudgetAndUncommittedCursor(t *testing.T) {
	s, source, _ := fixture(t, zipBytes(t))
	l, e := s.Materialize(context.Background(), "zip", source)
	if e != nil {
		t.Fatal(e)
	}
	p := ReadPolicy{1, 64, 64, 64, 1 << 20}
	page, e := s.ReadPage(context.Background(), l, p, Cursor{})
	if e != nil {
		t.Fatal(e)
	}
	if _, e = s.RetainPage(context.Background(), l, p, page.Next); e == nil {
		t.Fatal("accepted uncommitted predecessor")
	}
	r, e := s.RetainPage(context.Background(), l, p, Cursor{})
	if e != nil {
		t.Fatal(e)
	}
	p.PageEntries = 2
	if _, e = s.RetainPage(context.Background(), l, p, Cursor{}); e == nil {
		t.Fatal("operation allowed second read policy")
	}
	p.PageEntries = 1
	if _, e = s.RetainPage(context.Background(), l, p, r.Next); e != nil {
		t.Fatal(e)
	}
	s2, src2, _ := fixture(t, zipBytes(t))
	l2, e := s2.Materialize(context.Background(), "zip", src2)
	if e != nil {
		t.Fatal(e)
	}
	p.RetainedBytes = 10
	if _, e = s2.RetainPage(context.Background(), l2, p, Cursor{}); e == nil {
		t.Fatal("ignored retained page storage cap")
	}
}

func TestZIPDirectoryPreflightCountsActualEntries(t *testing.T) {
	var b bytes.Buffer
	w := zip.NewWriter(&b)
	for i := 0; i < 1025; i++ {
		if _, e := w.Create("empty"); e != nil {
			t.Fatal(e)
		}
	}
	if e := w.Close(); e != nil {
		t.Fatal(e)
	}
	raw := b.Bytes()
	binary.LittleEndian.PutUint16(raw[len(raw)-22+8:], 1)
	binary.LittleEndian.PutUint16(raw[len(raw)-22+10:], 1)
	if e := boundedDirectory(bytes.NewReader(raw), int64(len(raw))); e == nil {
		t.Fatal("trusted forged directory count")
	}
}

type headsDB struct {
	mu         sync.Mutex
	heads      map[string]RetainedHead
	operations map[string]HeadsPublication
	lost       bool
	commits    int
}

func (db *headsDB) ReadPublication(_ context.Context, op string) (*HeadsPublication, error) {
	db.mu.Lock()
	defer db.mu.Unlock()
	p, ok := db.operations[op]
	if !ok {
		return nil, nil
	}
	return &p, nil
}
func (db *headsDB) CommitHeads(_ context.Context, p HeadsPublication) error {
	db.mu.Lock()
	defer db.mu.Unlock()
	db.commits++
	if old, ok := db.operations[p.Operation]; ok {
		if reflect.DeepEqual(old, p) {
			return nil
		}
		return errors.New("operation conflict")
	}
	before := map[string]bool{}
	for _, h := range p.Before {
		if !reflect.DeepEqual(db.heads[h.Pin.MasterID], h) {
			return errors.New("stale predecessor")
		}
		before[h.Pin.MasterID] = true
	}
	for _, h := range p.After {
		if _, ok := db.heads[h.Pin.MasterID]; ok && !before[h.Pin.MasterID] {
			return errors.New("sibling exists")
		}
	}
	for _, h := range p.Before {
		delete(db.heads, h.Pin.MasterID)
	}
	for _, h := range p.After {
		db.heads[h.Pin.MasterID] = h
	}
	db.operations[p.Operation] = p
	if db.lost {
		return errors.New("lost reply")
	}
	return nil
}
func retainedHead(op, master string, n int) RetainedHead {
	g := generation(op, n)
	g.MasterID = master
	return RetainedHead{Pin: HeadPin{MasterID: master, Generation: n, StateDigest: StateDigest{Algorithm: "sha256", Value: strings.Repeat("b", 64), ByteLength: 100}}, Retained: g}
}

func TestAtomicSplitForwardUndoAndOperationRecovery(t *testing.T) {
	ctx := context.Background()
	base := retainedHead("base", "master:a", 1)
	db := &headsDB{heads: map[string]RetainedHead{base.Pin.MasterID: base}, operations: map[string]HeadsPublication{}, lost: true}
	ref := generation("ref", 1).Manifest
	split := HeadsPublication{Operation: "split", Before: []RetainedHead{base}, After: []RetainedHead{retainedHead("split", "master:a", 2), retainedHead("split", "master:b", 1)}, PreparedChange: ref, StagingVerification: ref}
	if _, e := PublishHeads(ctx, db, split); e != nil {
		t.Fatal(e)
	}
	if len(db.heads) != 2 {
		t.Fatal("split did not switch both heads")
	}
	undo := HeadsPublication{Operation: "undo", Before: split.After, After: []RetainedHead{retainedHead("undo", "master:a", 3)}, PreparedChange: ref, StagingVerification: ref}
	if _, e := PublishHeads(ctx, db, undo); e != nil {
		t.Fatal(e)
	}
	if len(db.heads) != 1 {
		t.Fatal("undo left active sibling")
	}
	if _, e := PublishHeads(ctx, db, split); e != nil || db.commits != 2 {
		t.Fatal("old-operation retry changed newer heads")
	}
	changed := split
	changed.StagingVerification.VersionID = "different"
	changed.StagingVerification.URI = "b2://synthetic/manifest?versionId=different"
	if _, e := PublishHeads(ctx, db, changed); e == nil {
		t.Fatal("operation reuse accepted changed inputs")
	}
	stale := split
	stale.Operation = "stale"
	stale.After = []RetainedHead{retainedHead("stale", "master:a", 2), retainedHead("stale", "master:b", 1)}
	if _, e := PublishHeads(ctx, db, stale); e == nil || db.heads["master:a"].Pin.Generation != 3 {
		t.Fatal("stale split changed current heads")
	}
	if _, e := PublishHeads(ctx, nil, split); e == nil {
		t.Fatal("missing G12 authority accepted")
	}
}

// TestNativeVersionStoreHTTP exercises the real resolver adapter against a server-local synthetic peer.
// Inputs: synthetic ZIP and versioned HTTP; outputs: exact-version lease and wrong-version refusal.
// Effects: loopback server and retained scratch only; no real credentials, B2, catalog or provider call.
func TestNativeVersionStoreHTTP(t *testing.T) {
	raw := zipBytes(t)
	wrong := false
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "GET" || r.URL.Path != "/synthetic/package.zip" || r.URL.Query().Get("versionId") != "version-1" {
			t.Error("native adapter did not pin requested version")
			w.WriteHeader(400)
			return
		}
		version := "version-1"
		if wrong {
			version = "wrong"
		}
		w.Header().Set("x-amz-version-id", version)
		w.Header().Set("Content-Length", strconv.Itoa(len(raw)))
		w.Write(raw)
	}))
	defer server.Close()
	client := s3.NewFromConfig(aws.Config{Region: "us-east-1", Credentials: credentials.NewStaticCredentialsProvider("synthetic", "synthetic", "")}, func(o *s3.Options) {
		o.BaseEndpoint = aws.String(server.URL)
		o.UsePathStyle = true
		o.Retryer = aws.NopRetryer{}
	})
	s, source, _ := fixture(t, raw)
	s.Source = &acquisition.HumanObjectSource{Clients: map[string]acquisition.ObjectGetter{source.Provider: client}}
	l, e := s.Materialize(context.Background(), "native", source)
	if e != nil {
		t.Fatal(e)
	}
	p, e := s.ReadPage(context.Background(), l, ReadPolicy{1, 64, 64, 64, 1 << 20}, Cursor{})
	if e != nil || string(p.Members[0].Data) != "first" {
		t.Fatalf("native ZIP read: %v", e)
	}
	wrong = true
	if _, e = s.Materialize(context.Background(), "wrong-response", source); e == nil {
		t.Fatal("accepted foreign provider response version")
	}
}

func (s *fakeVersions) Open(ctx context.Context, source humancontext.Source) (io.ReadCloser, humancontext.Source, error) {
	locator, err := url.Parse(source.SourceRef)
	if err != nil {
		return nil, source, err
	}
	body, err := s.OpenVersion(ctx, locator.Host, strings.TrimPrefix(locator.Path, "/"), source.ProviderVersionID)
	return body, source, err
}
