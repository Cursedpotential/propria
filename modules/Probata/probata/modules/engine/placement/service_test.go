package placement

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"reflect"
	"sync"
	"testing"

	"go.temporal.io/sdk/testsuite"
)

// fixtureCatalog is a test-only transactional catalog double with independent stored copies.
// Inputs: synthetic records and fault switches; outputs: CAS/reservation/readback behavior. Effects: test memory only; never use as a production authoritative catalog.
type fixtureCatalog struct {
	mu              sync.Mutex
	units           map[string]Unit
	ops             map[string]Operation
	receipts        map[string]Receipt
	reservations    map[string]string
	unavailable     bool
	receiptOutage   bool
	corruptReceipt  bool
	failJournalOnce bool
}

// clone detaches test fixture reads from durable values; inputs: JSON value; outputs: copy. Effects: test allocation; choose to catch unjournaled mutation bugs.
func clone[T any](v T) T {
	raw, _ := json.Marshal(v)
	var out T
	_ = json.Unmarshal(raw, &out)
	return out
}

// ReadUnit returns detached catalog records; inputs: unit ID; outputs: unit/error. Effects: test lock; choose for independent persistence readback.
func (c *fixtureCatalog) ReadUnit(_ context.Context, id string) (Unit, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Unit{}, ErrUnavailable
	}
	v, ok := c.units[id]
	if !ok {
		return Unit{}, ErrNotFound
	}
	return clone(v), nil
}

// RegisterUnit validates synthetic identity uniqueness; inputs: acquisition unit; outputs: registered record. Effects: test catalog insertion; choose without byte deduplication.
func (c *fixtureCatalog) RegisterUnit(_ context.Context, u Unit) (Unit, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Unit{}, ErrUnavailable
	}
	if _, ok := c.units[u.UnitID]; ok {
		return Unit{}, ErrConflict
	}
	for _, prior := range c.units {
		if prior.IdentityRef == u.IdentityRef {
			return Unit{}, ErrConflict
		}
	}
	u.IdentityVerified = true
	u.Revision = 1
	c.units[u.UnitID] = clone(u)
	return clone(u), nil
}

// EditUnit performs optimistic independent declaration updates; inputs: edit; outputs: persisted unit. Effects: test catalog CAS; choose to simulate Sources/Intake concurrency.
func (c *fixtureCatalog) EditUnit(_ context.Context, e UnitEdit) (Unit, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Unit{}, ErrUnavailable
	}
	u, ok := c.units[e.UnitID]
	if !ok {
		return Unit{}, ErrNotFound
	}
	if u.Revision != e.ExpectedRevision {
		return Unit{}, ErrConflict
	}
	if e.Boundary != nil {
		u.Boundary = *e.Boundary
	}
	if e.Category != nil {
		u.Category = *e.Category
	}
	if e.PackageFormat != nil {
		u.PackageFormat = *e.PackageFormat
	}
	if e.Members != nil {
		u.Members = clone(*e.Members)
		u.MemberRevision++
	}
	if e.ContentVersion != nil {
		u.ContentVersion = *e.ContentVersion
	}
	u.DecisionRef = e.DecisionRef
	u.Revision++
	c.units[u.UnitID] = clone(u)
	return clone(u), nil
}

// CreateOperation atomically reserves synthetic destinations and freezes the plan.
// Inputs: exact plan; outputs: replayed/new journal. Effects: fixture mutations; choose to detect equal-byte identity collisions before provider writes.
func (c *fixtureCatalog) CreateOperation(_ context.Context, p Plan) (Operation, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Operation{}, ErrUnavailable
	}
	if old, ok := c.ops[p.OperationID]; ok {
		if old.Plan.Fingerprint != p.Fingerprint {
			return Operation{}, ErrConflict
		}
		return clone(old), nil
	}
	for _, m := range p.Members {
		key := keyOf(m.Destination)
		if owner, ok := c.reservations[key]; ok && owner != p.Unit.UnitID+"/"+p.Unit.ContentVersion {
			return Operation{}, ErrConflict
		}
	}
	for _, m := range p.Members {
		c.reservations[keyOf(m.Destination)] = p.Unit.UnitID + "/" + p.Unit.ContentVersion
	}
	op := Operation{Plan: clone(p), Revision: 1, State: "planned"}
	c.ops[p.OperationID] = op
	return clone(op), nil
}

// ReadOperation returns an independent durable attempt snapshot.
// Inputs: operation ID; outputs: detached journal. Effects: fixture lock; choose to validate recovery after constructing a new service instance.
func (c *fixtureCatalog) ReadOperation(_ context.Context, id string) (Operation, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Operation{}, ErrUnavailable
	}
	op, ok := c.ops[id]
	if !ok {
		return Operation{}, ErrNotFound
	}
	return clone(op), nil
}

// UpdateOperation enforces journal CAS and immutable plans with an injected lost-journal fault.
// Inputs: journal/expected revision; outputs: stored journal. Effects: fixture update only; choose after provider writes to test crash windows.
func (c *fixtureCatalog) UpdateOperation(_ context.Context, op Operation, expected uint64) (Operation, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Operation{}, ErrUnavailable
	}
	old, ok := c.ops[op.Plan.OperationID]
	if !ok {
		return Operation{}, ErrNotFound
	}
	if old.Revision != expected || !reflect.DeepEqual(old.Plan, op.Plan) {
		return Operation{}, ErrConflict
	}
	if c.failJournalOnce && len(op.Members) > len(old.Members) {
		c.failJournalOnce = false
		return Operation{}, ErrUnavailable
	}
	op.Revision = expected + 1
	c.ops[op.Plan.OperationID] = clone(op)
	return clone(op), nil
}

// Finalize persists synthetic complete proof and home while preserving original member locators.
// Inputs: operation/revision; outputs: immutable receipt. Effects: test transaction; choose to expose the independent readback outage window.
func (c *fixtureCatalog) Finalize(_ context.Context, id string, expected uint64) (Receipt, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable {
		return Receipt{}, ErrUnavailable
	}
	op, ok := c.ops[id]
	if !ok {
		return Receipt{}, ErrNotFound
	}
	if op.State == "completed" {
		return clone(c.receipts[op.ReceiptID]), nil
	}
	if op.Revision != expected {
		return Receipt{}, ErrConflict
	}
	u := c.units[op.Plan.Unit.UnitID]
	if u.MemberRevision != op.Plan.Unit.MemberRevision || u.ContentVersion != op.Plan.Unit.ContentVersion {
		return Receipt{}, ErrConflict
	}
	if len(op.Members) != len(op.Plan.Members) {
		return Receipt{}, ErrConflict
	}
	for _, m := range op.Members {
		if !m.Verified {
			return Receipt{}, ErrConflict
		}
	}
	r := Receipt{ReceiptID: "receipt:" + id, OperationID: id, Fingerprint: op.Plan.Fingerprint, UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, Home: op.Plan.Home, Members: clone(op.Members)}
	c.receipts[r.ReceiptID] = clone(r)
	u.FinalHome = &r.Home
	u.FinalMembers = clone(r.Members)
	u.Revision++
	c.units[u.UnitID] = clone(u)
	op.State = "completed"
	op.ReceiptID = r.ReceiptID
	op.Revision++
	c.ops[id] = clone(op)
	return clone(r), nil
}

// ReadReceipt simulates independent catalog outage/corruption after finalization.
// Inputs: receipt ID; outputs: detached proof or injected error. Effects: fixture read only; choose to test completion cannot follow commit acknowledgement alone.
func (c *fixtureCatalog) ReadReceipt(_ context.Context, id string) (Receipt, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.unavailable || c.receiptOutage {
		return Receipt{}, ErrUnavailable
	}
	r, ok := c.receipts[id]
	if !ok {
		return Receipt{}, ErrNotFound
	}
	r = clone(r)
	if c.corruptReceipt {
		r.ContentVersion = "tampered"
	}
	return r, nil
}

// fixtureObject keeps retained versions and operation ownership independent in synthetic storage.
// Inputs: bytes/token; outputs: object state. Effects: none; choose for foreign-equal-byte and historical-reference tests.
type fixtureObject struct {
	raw   []byte
	token string
}

// fixtureProvider injects partial writes, response loss and independent read corruption.
// Inputs: synthetic exact objects; outputs: retained pins and fault behavior. Effects: test memory only; choose instead of production B2 writes.
type fixtureProvider struct {
	mu          sync.Mutex
	objects     map[Location]fixtureObject
	latest      map[string]Location
	writes      int
	lostOnce    bool
	unavailable bool
	corruptKey  string
	failKey     string
	opens       []Location
}

// keyOf names a synthetic physical object without merging provider versions.
// Inputs: location; outputs: provider/bucket/key tuple. Effects: none; choose only for fixture maps.
func keyOf(l Location) string { return l.Provider + "|" + l.Bucket + "|" + l.Key }

// Head resolves a current or exact retained synthetic version.
// Inputs: location; outputs: exact pin or confirmed absence. Effects: fixture lock; choose to distinguish outages from missing data.
func (p *fixtureProvider) Head(_ context.Context, l Location) (Location, error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.unavailable {
		return Location{}, ErrUnavailable
	}
	if l.VersionID != "" {
		if _, ok := p.objects[l]; ok {
			return l, nil
		}
		return Location{}, ErrNotFound
	}
	v, ok := p.latest[keyOf(l)]
	if !ok {
		return Location{}, ErrNotFound
	}
	return v, nil
}

// Open independently returns one exact retained version with optional corrupt readback.
// Inputs: exact location; outputs: streaming synthetic bytes. Effects: read log only; choose to detect unverified copy acknowledgements.
func (p *fixtureProvider) Open(_ context.Context, l Location) (io.ReadCloser, error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.unavailable {
		return nil, ErrUnavailable
	}
	v, ok := p.objects[l]
	if !ok {
		return nil, ErrNotFound
	}
	p.opens = append(p.opens, l)
	raw := append([]byte(nil), v.raw...)
	if l.Key == p.corruptKey {
		raw = append(raw, '!')
	}
	return io.NopCloser(bytes.NewReader(raw)), nil
}

// Copy reconciles owned retained versions before any write and refuses foreign equal bytes.
// Inputs: exact source/destination, reservation token and byte pins; outputs: retained pin. Effects: synthetic add-only write or response loss; choose to exercise provider contract.
func (p *fixtureProvider) Copy(_ context.Context, src, dst Location, token, digest string, size int64) (Location, error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.unavailable || dst.Key == p.failKey {
		return Location{}, ErrUnavailable
	}
	if prior, ok := p.latest[keyOf(dst)]; ok {
		v := p.objects[prior]
		if v.token != token || digestOf(v.raw) != digest || int64(len(v.raw)) != size {
			return Location{}, ErrConflict
		}
		p.opens = append(p.opens, prior)
		return prior, nil
	}
	v, ok := p.objects[src]
	if !ok {
		return Location{}, ErrNotFound
	}
	if digestOf(v.raw) != digest || int64(len(v.raw)) != size {
		return Location{}, ErrConflict
	}
	p.writes++
	dst.VersionID = fmt.Sprintf("retained-%d", p.writes)
	p.objects[dst] = fixtureObject{raw: append([]byte(nil), v.raw...), token: token}
	p.latest[keyOf(dst)] = dst
	if p.lostOnce {
		p.lostOnce = false
		return Location{}, ErrUnavailable
	}
	return dst, nil
}

// digestOf pins synthetic bytes; inputs: raw fixture; outputs: canonical SHA-256. Effects: none; choose for test data only.
func digestOf(raw []byte) string { sum := sha256.Sum256(raw); return hex.EncodeToString(sum[:]) }

// fixture creates an explicit ordinary document/SMS/calls/mixed native set.
// Inputs: test and category/member paths; outputs: service and independent catalog/provider doubles. Effects: synthetic fixture allocation only.
func fixture(t *testing.T, category string, paths ...string) (*Service, *fixtureCatalog, *fixtureProvider, Unit) {
	t.Helper()
	c := &fixtureCatalog{units: map[string]Unit{}, ops: map[string]Operation{}, receipts: map[string]Receipt{}, reservations: map[string]string{}}
	p := &fixtureProvider{objects: map[Location]fixtureObject{}, latest: map[string]Location{}}
	u := Unit{UnitID: "existing-catalog-unit-41", UnitSlug: "original-unit-41", IdentityRef: "acquisition:41", IdentityVerified: true, IdentityProvenance: IdentityProvenance{Kind: "new-upload", AcquisitionID: "41", AcquisitionRef: "upload://received", ValidationRef: "receipt:received-41"}, ContentVersion: "received-v1", MemberRevision: 1, Revision: 1, Boundary: "atomic-package", Category: category, DecisionRef: "decision:synthetic"}
	if len(paths) == 1 {
		u.Boundary = "independent"
	}
	for i, name := range paths {
		raw := []byte("received synthetic bytes: " + name)
		loc := Location{Provider: "upload", Key: digestOf(raw), VersionID: digestOf(raw)}
		m := Member{MemberID: fmt.Sprintf("native-%d", i), NativePath: name, Required: true, SHA256: digestOf(raw), Bytes: int64(len(raw)), Source: loc}
		u.Members = append(u.Members, m)
		p.objects[loc] = fixtureObject{raw: raw}
		p.latest[keyOf(loc)] = loc
	}
	c.units[u.UnitID] = clone(u)
	s, e := NewService(c, p, Config{Bucket: "synthetic-bucket", Prefix: "consignatio/casevault/SourceCorpus", MaxMemberBytes: 1 << 20, MaxMembers: 32})
	if e != nil {
		t.Fatal(e)
	}
	return s, c, p, u
}

// planFixture persists one explicit client operation; inputs: service/unit/ID; outputs: plan. Effects: synthetic catalog reservation; choose before execution tests.
func planFixture(t *testing.T, s *Service, u Unit, id string) Operation {
	t.Helper()
	op, e := s.Plan(context.Background(), PlanRequest{OperationID: id, UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: u.MemberRevision, ExpectedRevision: u.Revision})
	if e != nil {
		t.Fatal(e)
	}
	return op
}

// assertBlock checks useful blocker action/context; inputs: expected code/error; outputs: assertion. Effects: test failures only; choose beyond checking generic non-nil errors.
func assertBlock(t *testing.T, e error, code string) *Blocker {
	t.Helper()
	var b *Blocker
	if !errors.As(e, &b) || b.Code != code || b.Action == "" {
		t.Fatalf("expected actionable %s, got %#v", code, e)
	}
	return b
}

// TestOrdinaryFixtures checks native path preservation, exact final proof and explicit admission across accepted source types.
// Inputs: synthetic documents/SMS/calls/mixed exports; outputs: verified receipt/admission assertions. Effects: fake I/O only; choose as the complete ordinary-source vertical slice.
func TestOrdinaryFixtures(t *testing.T) {
	for _, tc := range []struct {
		category string
		paths    []string
	}{{"documents", []string{"received.pdf"}}, {"sms", []string{"sms.xml", "attachments/photo.jpg"}}, {"calls", []string{"calls.xml"}}, {"exports", []string{"sms/messages.xml", "calls/calls.csv", "documents/readme.txt"}}} {
		t.Run(tc.category, func(t *testing.T) {
			s, c, p, u := fixture(t, tc.category, tc.paths...)
			ctx := context.Background()
			op := planFixture(t, s, u, "intake-operation-1")
			for i, m := range op.Plan.Members {
				want := "consignatio/casevault/SourceCorpus/" + tc.category + "/" + u.UnitSlug + "/" + tc.paths[i]
				if m.Destination.Key != want {
					t.Fatalf("native path changed: %s", m.Destination.Key)
				}
			}
			proof, e := s.Recover(ctx, op.Plan.OperationID)
			if e != nil {
				t.Fatal(e)
			}
			if p.writes != len(tc.paths) {
				t.Fatalf("writes %d", p.writes)
			}
			admit, e := s.Admit(ctx, AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ReceiptID: proof.ReceiptID, MemberIDs: []string{u.Members[0].MemberID}})
			if e != nil {
				t.Fatal(e)
			}
			if len(admit.Members) != 1 || admit.Members[0].Location.VersionID == "" {
				t.Fatal("admission lost exact pins")
			}
			current, _ := c.ReadUnit(ctx, u.UnitID)
			if !reflect.DeepEqual(current.Members, u.Members) || current.IdentityRef != u.IdentityRef || current.ContentVersion != u.ContentVersion {
				t.Fatal("placement changed received source identity/version/pins")
			}
			if _, e = s.Recover(ctx, op.Plan.OperationID); e != nil || p.writes != len(tc.paths) {
				t.Fatalf("replay recopied: writes %d error %v", p.writes, e)
			}
		})
	}
}

// TestLostCopyResponseAndLostJournalRecoverWithoutRecopy covers two distinct provider/catalog crash windows.
// Inputs: synthetic package and response/journal faults; outputs: one physical write per member and one receipt. Effects: fake I/O only; choose recovery proof beyond happy-path retries.
func TestLostCopyResponseAndLostJournalRecoverWithoutRecopy(t *testing.T) {
	for _, fault := range []string{"provider-response", "catalog-journal"} {
		t.Run(fault, func(t *testing.T) {
			s, c, p, u := fixture(t, "sms", "sms.xml", "attachments/image.jpg")
			op := planFixture(t, s, u, "shared-intake-sources")
			if fault == "provider-response" {
				p.lostOnce = true
			} else {
				c.failJournalOnce = true
			}
			_, e := s.Recover(context.Background(), op.Plan.OperationID)
			assertBlock(t, e, "service_unavailable")
			if p.writes != 1 {
				t.Fatalf("first failed write count %d", p.writes)
			}
			again, _ := NewService(c, p, s.config)
			proof, e := again.Recover(context.Background(), op.Plan.OperationID)
			if e != nil {
				t.Fatal(e)
			}
			if p.writes != 2 || proof.ReceiptID != "receipt:shared-intake-sources" {
				t.Fatalf("recovery failed one-write/one-receipt: %d %#v", p.writes, proof)
			}
			if len(c.receipts) != 1 {
				t.Fatal("recovery forked receipt")
			}
			original, _ := p.Open(context.Background(), u.Members[0].Source)
			raw, _ := io.ReadAll(original)
			_ = original.Close()
			if digestOf(raw) != u.Members[0].SHA256 {
				t.Fatal("local/upload original changed")
			}
		})
	}
}

// TestPartialMemberFailureKeepsAdmissionBlockedAndResumesSameOperation verifies per-member durable recovery.
// Inputs: second-member storage outage; outputs: incomplete blocker then exact same-operation completion. Effects: fake I/O; choose for Intake-to-Sources handoff behavior.
func TestPartialMemberFailureKeepsAdmissionBlockedAndResumesSameOperation(t *testing.T) {
	s, c, p, u := fixture(t, "calls", "calls.csv", "manifest.json")
	op := planFixture(t, s, u, "from-intake")
	p.failKey = op.Plan.Members[1].Destination.Key
	_, e := s.Recover(context.Background(), "from-intake")
	assertBlock(t, e, "service_unavailable")
	saved, _ := c.ReadOperation(context.Background(), "from-intake")
	if len(saved.Members) != 1 || !saved.Members[0].Verified || saved.State != "incomplete" {
		t.Fatalf("lost partial proof: %#v", saved)
	}
	_, e = s.Admit(context.Background(), AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1})
	assertBlock(t, e, "needs_placement")
	p.failKey = ""
	sources, _ := NewService(c, p, s.config)
	_, e = sources.Recover(context.Background(), "from-intake")
	if e != nil || p.writes != 2 {
		t.Fatalf("same operation resume %d %v", p.writes, e)
	}
}

// TestCompletionRequiresIndependentCatalogAndByteReadback rejects commit/copy acknowledgement alone.
// Inputs: corrupted provider bytes, catalog readback outage and tampered receipt; outputs: blockers without source loss. Effects: synthetic faults only.
func TestCompletionRequiresIndependentCatalogAndByteReadback(t *testing.T) {
	t.Run("provider-corrupt", func(t *testing.T) {
		s, c, p, u := fixture(t, "documents", "report.txt")
		op := planFixture(t, s, u, "corrupt")
		p.corruptKey = op.Plan.Members[0].Destination.Key
		_, e := s.Recover(context.Background(), "corrupt")
		assertBlock(t, e, "revision_conflict")
		if len(c.receipts) != 0 {
			t.Fatal("corrupt byte read admitted completion")
		}
		p.corruptKey = ""
		_, e = s.Recover(context.Background(), "corrupt")
		if e != nil || p.writes != 1 {
			t.Fatalf("readback recovery recopied: %d %v", p.writes, e)
		}
	})
	t.Run("catalog-outage-after-commit", func(t *testing.T) {
		s, c, p, u := fixture(t, "documents", "report.txt")
		planFixture(t, s, u, "readback")
		c.receiptOutage = true
		_, e := s.Recover(context.Background(), "readback")
		assertBlock(t, e, "service_unavailable")
		if len(c.receipts) != 1 {
			t.Fatal("fault not after durable commit")
		}
		_, e = s.Status(context.Background(), "readback")
		assertBlock(t, e, "service_unavailable")
		c.receiptOutage = false
		_, e = s.Recover(context.Background(), "readback")
		if e != nil || p.writes != 1 {
			t.Fatalf("catalog outage recovery recopied: %d %v", p.writes, e)
		}
		c.corruptReceipt = true
		_, e = s.Status(context.Background(), "readback")
		assertBlock(t, e, "invalid_receipt")
	})
}

// TestExistingFinalRetainCategoryCorrectionAndOldPins checks stable identity/home with no extra writes.
// Inputs: completed source, separate category correction and missing original landing copy; outputs: verified retain receipt and historical pinned bytes. Effects: fake reads/catalog edits only.
func TestExistingFinalRetainCategoryCorrectionAndOldPins(t *testing.T) {
	s, c, p, u := fixture(t, "documents", "original.txt")
	planFixture(t, s, u, "first")
	_, e := s.Recover(context.Background(), "first")
	if e != nil {
		t.Fatal(e)
	}
	current, _ := c.ReadUnit(context.Background(), u.UnitID)
	home := *current.FinalHome
	category := "public-record"
	edited, e := s.EditUnit(context.Background(), UnitEdit{UnitID: u.UnitID, ExpectedRevision: current.Revision, Category: &category, DecisionRef: "decision:correction"})
	if e != nil {
		t.Fatal(e)
	}
	if *edited.FinalHome != home || edited.Boundary != current.Boundary || edited.MemberRevision != current.MemberRevision {
		t.Fatal("category correction relocated or changed boundary")
	}
	delete(p.objects, u.Members[0].Source)
	retained := planFixture(t, s, edited, "verify-existing")
	if !retained.Plan.Members[0].Retain || retained.Plan.Home != home {
		t.Fatal("existing source not retained")
	}
	proof, e := s.Recover(context.Background(), "verify-existing")
	if e != nil || p.writes != 1 {
		t.Fatalf("retain recopied %d %v", p.writes, e)
	}
	if _, e = s.Admit(context.Background(), AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ReceiptID: proof.ReceiptID, MemberIDs: []string{u.Members[0].MemberID}}); e != nil {
		t.Fatal(e)
	}
	old := c.receipts["receipt:first"].Members[0]
	r, e := p.Open(context.Background(), old.Location)
	if e != nil {
		t.Fatal(e)
	}
	raw, _ := io.ReadAll(r)
	_ = r.Close()
	if digestOf(raw) != u.Members[0].SHA256 {
		t.Fatal("historical reference changed")
	}
}

// TestConflictsAndUnavailableRemainActionable tests replay, declarations, identity, collision and dependency failures.
// Inputs: selected-source fault matrix; outputs: specific Sources actions and zero false completion. Effects: fake fixture changes only.
func TestConflictsAndUnavailableRemainActionable(t *testing.T) {
	t.Run("changed-replay", func(t *testing.T) {
		s, _, _, u := fixture(t, "documents", "a.txt")
		op := planFixture(t, s, u, "key")
		r := op.Plan.Request
		r.MemberRevision++
		_, e := s.Plan(context.Background(), r)
		assertBlock(t, e, "changed_replay")
	})
	t.Run("missing-boundary-category", func(t *testing.T) {
		s, c, _, u := fixture(t, "documents", "a.txt")
		u.Boundary = ""
		c.units[u.UnitID] = u
		_, e := s.Plan(context.Background(), PlanRequest{OperationID: "a", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ExpectedRevision: 1})
		assertBlock(t, e, "missing_boundary")
		u.Boundary = "independent"
		u.Category = ""
		c.units[u.UnitID] = u
		_, e = s.Plan(context.Background(), PlanRequest{OperationID: "b", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ExpectedRevision: 1})
		assertBlock(t, e, "missing_category")
	})
	t.Run("concurrent-edits", func(t *testing.T) {
		s, _, _, u := fixture(t, "documents", "a.txt")
		cat := "public-record"
		boundary := "atomic-package"
		saved, e := s.EditUnit(context.Background(), UnitEdit{UnitID: u.UnitID, ExpectedRevision: 1, Category: &cat, DecisionRef: "decision:one"})
		if e != nil || saved.Boundary != u.Boundary {
			t.Fatal("category not separate")
		}
		_, e = s.EditUnit(context.Background(), UnitEdit{UnitID: u.UnitID, ExpectedRevision: 1, Boundary: &boundary, DecisionRef: "decision:two"})
		assertBlock(t, e, "revision_conflict")
		saved, e = s.EditUnit(context.Background(), UnitEdit{UnitID: u.UnitID, ExpectedRevision: saved.Revision, Boundary: &boundary, DecisionRef: "decision:two"})
		if e != nil || saved.Category != cat {
			t.Fatal("boundary lost category")
		}
	})
	t.Run("foreign-equal-bytes-after-plan", func(t *testing.T) {
		s, _, p, u := fixture(t, "documents", "a.txt")
		op := planFixture(t, s, u, "ownership")
		foreign := op.Plan.Members[0].Destination
		foreign.VersionID = "foreign-retained"
		p.objects[foreign] = fixtureObject{raw: p.objects[u.Members[0].Source].raw, token: "another-acquisition"}
		p.latest[keyOf(foreign)] = foreign
		_, e := s.Recover(context.Background(), "ownership")
		assertBlock(t, e, "revision_conflict")
		if p.writes != 0 {
			t.Fatal("foreign destination overwritten")
		}
	})
	t.Run("catalog-outage", func(t *testing.T) {
		s, c, p, u := fixture(t, "documents", "a.txt")
		c.unavailable = true
		_, e := s.Plan(context.Background(), PlanRequest{OperationID: "outage", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ExpectedRevision: 1})
		assertBlock(t, e, "service_unavailable")
		if p.writes != 0 {
			t.Fatal("outage produced copy")
		}
	})
	t.Run("unverified-legacy", func(t *testing.T) {
		s, c, p, u := fixture(t, "documents", "a.txt")
		u.IdentityVerified = false
		c.units[u.UnitID] = u
		_, e := s.Plan(context.Background(), PlanRequest{OperationID: "legacy", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ExpectedRevision: 1})
		assertBlock(t, e, "identity_conflict")
		if p.writes != 0 {
			t.Fatal("invented identity copy")
		}
	})
}

// TestAdmissionRejectsMismatchedMembershipSelectionAndOutage proves the backend gate independently of UI.
// Inputs: completed receipt and changed/missing/foreign selection pins; outputs: blockers with intact final home. Effects: fake reads only.
func TestAdmissionRejectsMismatchedMembershipSelectionAndOutage(t *testing.T) {
	s, c, p, u := fixture(t, "sms", "sms.xml", "manifest.json")
	planFixture(t, s, u, "proof")
	proof, e := s.Recover(context.Background(), "proof")
	if e != nil {
		t.Fatal(e)
	}
	r := AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ReceiptID: proof.ReceiptID, MemberIDs: []string{u.Members[0].MemberID}}
	changed := r
	changed.MemberRevision = 2
	_, e = s.Admit(context.Background(), changed)
	assertBlock(t, e, "invalid_receipt")
	changed = r
	changed.UnitID = "another-acquisition"
	_, e = s.Admit(context.Background(), changed)
	assertBlock(t, e, "invalid_receipt")
	changed = r
	changed.MemberIDs = []string{"outside"}
	_, e = s.Admit(context.Background(), changed)
	assertBlock(t, e, "membership_conflict")
	p.unavailable = true
	_, e = s.Admit(context.Background(), r)
	assertBlock(t, e, "service_unavailable")
	p.unavailable = false
	current, _ := c.ReadUnit(context.Background(), u.UnitID)
	if current.FinalHome == nil || p.writes != 2 {
		t.Fatal("outage erased placement")
	}
	if _, e = s.Admit(context.Background(), r); e != nil {
		t.Fatal(e)
	}
}

// TestWorkflowSchedulesSeparateReferenceOnlyActivities exercises the actual Temporal workflow with the synthetic service.
// Inputs: persisted mixed-source plan; outputs: one exact completion with independent Activity dispatches. Effects: SDK test environment only; choose to verify orchestration rather than call service-only substitutes.
func TestWorkflowSchedulesSeparateReferenceOnlyActivities(t *testing.T) {
	s, _, p, u := fixture(t, "exports", "sms.xml", "calls.csv", "readme.txt")
	planFixture(t, s, u, "temporal")
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	Register(env, s)
	env.ExecuteWorkflow(WorkflowName, OperationRef{OperationID: "temporal"})
	if e := env.GetWorkflowError(); e != nil {
		t.Fatal(e)
	}
	var result Completion
	if e := env.GetWorkflowResult(&result); e != nil {
		t.Fatal(e)
	}
	if result.ReceiptID != "receipt:temporal" || p.writes != 3 {
		t.Fatalf("workflow result %#v writes %d", result, p.writes)
	}
}

// TestMissingSlotsSidecarsAndPortablePaths checks preparation remains inspectable while exact placement fails closed.
// Inputs: missing companion slots, uploaded sidecars and equivalent/unsafe paths; outputs: actionable preparation/placement behavior. Effects: synthetic fixtures only.
func TestMissingSlotsSidecarsAndPortablePaths(t *testing.T) {
	t.Run("missing-slot-association", func(t *testing.T) {
		s, c, _, u := fixture(t, "sms", "sms.xml", "attachments/image.jpg")
		received := u.Members[1]
		u.Members[1].Source = Location{}
		u.Members[1].SHA256 = ""
		u.Members[1].Bytes = 0
		c.units = map[string]Unit{}
		registered, e := s.RegisterUnit(context.Background(), u)
		if e != nil {
			t.Fatal(e)
		}
		_, e = s.Plan(context.Background(), PlanRequest{OperationID: "missing", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ExpectedRevision: 1})
		assertBlock(t, e, "missing_member")
		members := clone(registered.Members)
		members[1] = received
		revision := registered.MemberRevision
		associated, e := s.EditUnit(context.Background(), UnitEdit{UnitID: u.UnitID, ExpectedRevision: registered.Revision, ExpectedMemberRevision: &revision, Members: &members, DecisionRef: "decision:associate"})
		if e != nil {
			t.Fatal(e)
		}
		if associated.ContentVersion != u.ContentVersion || associated.MemberRevision != 2 {
			t.Fatal("association lost logical content or member revision")
		}
		planFixture(t, s, associated, "resolved")
		if _, e = s.Recover(context.Background(), "resolved"); e != nil {
			t.Fatal(e)
		}
	})
	t.Run("independent-sidecars-and-upload-bucket", func(t *testing.T) {
		s, c, p, u := fixture(t, "photos", "image.jpg", "image.jpg.json")
		u.Boundary = "independent"
		old := u.Members[0].Source
		changed := old
		changed.Bucket = ""
		p.objects[changed] = p.objects[old]
		u.Members[0].Source = changed
		c.units[u.UnitID] = clone(u)
		planFixture(t, s, u, "sidecar")
		if _, e := s.Recover(context.Background(), "sidecar"); e != nil {
			t.Fatal(e)
		}
	})
	for _, names := range [][]string{{"A.txt", "a.txt"}, {"caf\u00e9.txt", "cafe\u0301.txt"}, {"CON.txt", "normal.txt"}, {"folder/trailing.", "normal.txt"}, {"a:b.txt", "normal.txt"}} {
		t.Run(names[0], func(t *testing.T) {
			s, c, _, u := fixture(t, "exports", names...)
			c.units[u.UnitID] = u
			_, e := s.Plan(context.Background(), PlanRequest{OperationID: "paths", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ExpectedRevision: 1})
			if e == nil {
				t.Fatal("unsafe/equivalent paths accepted")
			}
			var b *Blocker
			if !errors.As(e, &b) || b.Action != "review-members" {
				t.Fatalf("unactionable path blocker %v", e)
			}
		})
	}
}

// TestMissingExactPinnedVersionDoesNotRecopyAndRequiredMembersCannotBeWaived guards recovery/association invariants.
// Inputs: retained-version loss and attempted required-member waiver; outputs: actionable blockers and unchanged copy count. Effects: synthetic fixture mutation only.
func TestMissingExactPinnedVersionDoesNotRecopyAndRequiredMembersCannotBeWaived(t *testing.T) {
	s, c, p, u := fixture(t, "sms", "sms.xml", "manifest.json")
	op := planFixture(t, s, u, "pinned")
	if _, e := s.Resolve(context.Background(), OperationRef{OperationID: op.Plan.OperationID}); e != nil {
		t.Fatal(e)
	}
	in := MemberActivityRequest{OperationID: op.Plan.OperationID, MemberID: u.Members[0].MemberID}
	pin, e := s.CopyMember(context.Background(), in)
	if e != nil {
		t.Fatal(e)
	}
	delete(p.objects, pin.Location)
	_, e = s.CopyMember(context.Background(), in)
	assertBlock(t, e, "missing_member")
	if p.writes != 1 {
		t.Fatal("missing pinned version blindly recopied")
	}
	members := clone(u.Members)
	members[1].Required = false
	revision := u.MemberRevision
	_, e = s.EditUnit(context.Background(), UnitEdit{UnitID: u.UnitID, ExpectedRevision: u.Revision, ExpectedMemberRevision: &revision, Members: &members, DecisionRef: "decision:waive"})
	assertBlock(t, e, "membership_conflict")
	current, _ := c.ReadUnit(context.Background(), u.UnitID)
	if !current.Members[1].Required {
		t.Fatal("required member waived")
	}
}

// TestOptionalUnreceivedDeclarationStaysCatalogedWhileReceivedOptionalIsVerified checks required membership without silently dropping originals.
// Inputs: one required member, one optional received member and one optional absent slot; outputs: two exact copied members with all three declarations retained. Effects: synthetic fixtures only.
func TestOptionalUnreceivedDeclarationStaysCatalogedWhileReceivedOptionalIsVerified(t *testing.T) {
	s, c, p, u := fixture(t, "exports", "required.xml", "optional-readme.txt")
	u.Members[1].Required = false
	u.Members = append(u.Members, Member{MemberID: "optional-absent", NativePath: "optional-absent.txt", Required: false})
	c.units[u.UnitID] = clone(u)
	op := planFixture(t, s, u, "optional")
	if len(op.Plan.Members) != 2 || len(op.Plan.Unit.Members) != 3 {
		t.Fatal("optional omission lost boundary declaration or received bytes")
	}
	proof, e := s.Recover(context.Background(), "optional")
	if e != nil || p.writes != 2 {
		t.Fatalf("optional placement writes %d %v", p.writes, e)
	}
	current, _ := c.ReadUnit(context.Background(), u.UnitID)
	if len(current.Members) != 3 {
		t.Fatal("absent optional declaration discarded")
	}
	_, e = s.Admit(context.Background(), AdmissionRequest{UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: 1, ReceiptID: proof.ReceiptID, MemberIDs: []string{u.Members[1].MemberID}})
	if e != nil {
		t.Fatal(e)
	}
	current.Members[1].Source.VersionID = "null"
	c.units[u.UnitID] = current
	_, e = s.Plan(context.Background(), PlanRequest{OperationID: "optional-invalid", UnitID: u.UnitID, ContentVersion: u.ContentVersion, MemberRevision: current.MemberRevision, ExpectedRevision: current.Revision})
	assertBlock(t, e, "missing_member")
}

// TestExactUploadPinsAndPortableUnitNamesRejectAmbiguity checks sealed upload/version identity and organizer portability.
// Inputs: forged upload versions/control characters/reserved names; outputs: rejection. Effects: none; choose at the catalog/provider reference boundary.
func TestExactUploadPinsAndPortableUnitNamesRejectAmbiguity(t *testing.T) {
	digest := digestOf([]byte("synthetic"))
	if !exact(Location{Provider: "upload", Key: digest, VersionID: digest}) {
		t.Fatal("sealed upload rejected")
	}
	for _, l := range []Location{{Provider: "upload", Key: digest, VersionID: "another"}, {Provider: "upload", Bucket: "foreign", Key: digest, VersionID: digest}, {Provider: "b2", Bucket: "bucket", Key: "valid.txt", VersionID: "version\nforged"}} {
		if exact(l) {
			t.Fatalf("ambiguous exact pin accepted %#v", l)
		}
	}
	for _, slug := range []string{"CON", "NUL.txt", "COM1", "LPT9.log"} {
		if safeSlug(slug) {
			t.Fatalf("reserved unit name accepted %s", slug)
		}
	}
}

// TestCompetingFinalHomeStopsBeforeProviderWrite checks cross-operation category/home races do not create a second physical placement.
// Inputs: frozen plan followed by a separately established conflicting final home; outputs: explicit comparison blocker and zero copy writes. Effects: synthetic catalog mutation only.
func TestCompetingFinalHomeStopsBeforeProviderWrite(t *testing.T) {
	s, c, p, u := fixture(t, "documents", "original.txt")
	planFixture(t, s, u, "older-plan")
	competing := Location{Provider: "b2", Bucket: s.config.Bucket, Key: s.config.Prefix + "/public-record/" + u.UnitSlug}
	u.FinalHome = &competing
	c.units[u.UnitID] = clone(u)
	_, e := s.Recover(context.Background(), "older-plan")
	assertBlock(t, e, "location_conflict")
	if p.writes != 0 {
		t.Fatal("competing final home triggered another physical placement")
	}
}

// TestProviderBlockerKeepsSelectedRecoveryContext checks uncertain writes remain actionable across client reloads.
// Inputs: provider blocker without source/catalog IDs; outputs: contextual copy preserving original action/cause. Effects: none; choose at injected-provider error boundaries.
func TestProviderBlockerKeepsSelectedRecoveryContext(t *testing.T) {
	original := &Blocker{Code: "uncertain_write", Message: "A prior write may still be completing.", Action: "recheck-write-intent", Cause: ErrUnavailable}
	e := problem(original, "unit-41", "operation-41", "member-41")
	b := assertBlock(t, e, "uncertain_write")
	if b.UnitID != "unit-41" || b.OperationID != "operation-41" || b.MemberID != "member-41" || !errors.Is(e, ErrUnavailable) || original.UnitID != "" {
		t.Fatalf("provider recovery context lost or shared error mutated: %#v", b)
	}
}
