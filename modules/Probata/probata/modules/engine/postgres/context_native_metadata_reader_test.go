// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

// metadataTestDB records transaction policy without opening a connection.
// Inputs: one controlled transaction or begin error. Outputs: that boundary response; no SQL authority claim.
type metadataTestDB struct {
	tx   *metadataTestTx
	err  error
	opts []pgx.TxOptions
}

// BeginTx records each acquisition so tests detect a second pool request during verification.
// Inputs: requested policy. Outputs: controlled transaction/error. Effects: in-memory accounting only.
func (d *metadataTestDB) BeginTx(_ context.Context, opts pgx.TxOptions) (pgx.Tx, error) {
	d.opts = append(d.opts, opts)
	return d.tx, d.err
}

// metadataTestRow supplies controlled scan output without database or provider I/O.
type metadataTestRow func(...any) error

// Scan invokes the single controlled row response; no query is performed.
func (r metadataTestRow) Scan(dest ...any) error { return r(dest...) }

// metadataTestRows supplies bounded registered-result rows; unimplemented operations fail rather than fabricate data.
type metadataTestRows struct {
	pgx.Rows
	values []metadataTestRow
	index  int
	closed bool
}

// Next advances one controlled row; no effects outside this cursor.
func (r *metadataTestRows) Next() bool { r.index++; return r.index <= len(r.values) }

// Scan returns the current row and preserves its exact controlled scan failure.
func (r *metadataTestRows) Scan(dest ...any) error { return r.values[r.index-1](dest...) }

// Err reports no cursor error for these data-shape fixtures; SQL failures use Query's error path.
func (r *metadataTestRows) Err() error { return nil }

// Close records cursor closure without releasing any external resource.
func (r *metadataTestRows) Close() { r.closed = true }

// metadataTestTx rejects unintended writes while allowing role/scope setup and explicit read callbacks.
// Inputs: controlled role/setup/read responses. Outputs: recorded read behavior; not PostgreSQL/RLS proof.
type metadataTestTx struct {
	pgx.Tx
	t          *testing.T
	admitted   bool
	roleErr    error
	setupErr   error
	rolledBack int
	scopes     [][]any
	row        func(string, []any) pgx.Row
	rows       func(string, []any) (pgx.Rows, error)
}

// QueryRow asserts the actual dedicated-role restriction before delegating explicit metadata SELECTs.
func (tx *metadataTestTx) QueryRow(_ context.Context, sql string, args ...any) pgx.Row {
	if strings.Contains(sql, "pg_has_role") {
		for _, predicate := range []string{"'context_collection_writer','USAGE'", "NOT rolsuper", "NOT rolbypassrls", "NOT rolcreatedb", "NOT rolcreaterole"} {
			if !strings.Contains(sql, predicate) {
				tx.t.Fatalf("role restriction lost: %s", predicate)
			}
		}
		return metadataTestRow(func(dest ...any) error { *dest[0].(*bool) = tx.admitted; return tx.roleErr })
	}
	if !strings.HasPrefix(sql, "SELECT ") {
		tx.t.Fatalf("unexpected non-read row: %s", sql)
	}
	if tx.row == nil {
		return metadataTestRow(func(...any) error { return pgx.ErrNoRows })
	}
	return tx.row(sql, args)
}

// Query delegates a bounded SELECT only; missing fixture callbacks fail the test immediately.
func (tx *metadataTestTx) Query(_ context.Context, sql string, args ...any) (pgx.Rows, error) {
	if !strings.HasPrefix(sql, "SELECT ") || tx.rows == nil {
		tx.t.Fatalf("unexpected query: %s", sql)
	}
	return tx.rows(sql, args)
}

// Exec permits only transaction-local actor/case/timeouts; DML and DDL fail the test.
func (tx *metadataTestTx) Exec(_ context.Context, sql string, args ...any) (pgconn.CommandTag, error) {
	want := "SELECT set_config('context_review.actor',$1,true),set_config('context_review.matter',$2,true),set_config('context_review.court',$3,true),set_config('statement_timeout','5000',true),set_config('lock_timeout','2000',true)"
	if sql != want {
		tx.t.Fatalf("unexpected scope/setup/write SQL: %s", sql)
	}
	tx.scopes = append(tx.scopes, append([]any(nil), args...))
	return pgconn.CommandTag{}, tx.setupErr
}

// Rollback records cleanup and requires the query-path defer to survive request cancellation.
func (tx *metadataTestTx) Rollback(ctx context.Context) error {
	if ctx.Err() != nil {
		tx.t.Fatal("rollback inherited canceled read context")
	}
	tx.rolledBack++
	return nil
}

// Commit is forbidden for both metadata reader paths.
func (tx *metadataTestTx) Commit(context.Context) error {
	tx.t.Fatal("metadata read committed")
	return nil
}

// metadataScope returns canonical test scope; it grants no actual actor or database authority.
func metadataScope() collectionreview.Scope {
	return collectionreview.Scope{OperatingMode: caseidentity.ModeLive, ActorSubjectUID: "metadata-test-owner", MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID}
}

const metadataTestID = "11111111-1111-4111-8111-111111111111"

// TestNativeMetadataCapabilityBoundary rejects dependencies/invalid selectors without exposing writer methods.
// Inputs: nil/zero/constructed readers and invalid selectors. Outputs: exact failure ordering and capability shape.
// Effects: controlled memory only; positive HTTP reader interface assertions live in composition.
func TestNativeMetadataCapabilityBoundary(t *testing.T) {
	if reader, err := NewNativeMetadataReader(nil); reader != nil || !errors.Is(err, collectionreview.ErrUnavailable) {
		t.Fatal("nil DB admitted")
	}
	for _, reader := range []*NativeMetadataReader{nil, {}} {
		if _, err := reader.Read(context.Background(), metadataScope(), "bad", 0); !errors.Is(err, collectionreview.ErrUnavailable) {
			t.Fatalf("unit dependency ordering: %v", err)
		}
		if _, err := reader.ResolveNativeResultVersion(context.Background(), metadataScope(), "bad", 0, "bad"); !errors.Is(err, collectionreview.ErrInvalid) {
			t.Fatalf("result selector ordering: %v", err)
		}
		if _, err := reader.ResolveNativeResultVersion(context.Background(), metadataScope(), metadataTestID, 1, strings.Repeat("a", 64)); !errors.Is(err, collectionreview.ErrUnavailable) {
			t.Fatalf("zero reader: %v", err)
		}
	}
	db := &metadataTestDB{}
	reader, err := NewNativeMetadataReader(db)
	if err != nil {
		t.Fatal(err)
	}
	if len(db.opts) != 0 {
		t.Fatal("constructor acquired a transaction")
	}
	value := any(reader)
	if _, ok := value.(nativereview.Store); ok {
		t.Fatal("metadata reader exposes native mutation/original resolution")
	}
	if _, ok := value.(collectionreview.Registry); ok {
		t.Fatal("metadata reader exposes collection registry")
	}
	if _, ok := value.(collectionreview.MembershipResolver); ok {
		t.Fatal("metadata reader exposes membership resolver")
	}
	if _, ok := value.(interface {
		RegisterResult(context.Context, collectionreview.Scope, collectionreview.ResultBinding) error
	}); ok {
		t.Fatal("metadata reader exposes registration")
	}
	typ := reflect.TypeOf(reader)
	if typ.NumMethod() != 2 {
		t.Fatalf("unexpected exported capability count: %d", typ.NumMethod())
	}
	for _, name := range []string{"Read", "ResolveNativeResultVersion"} {
		if _, ok := typ.MethodByName(name); !ok {
			t.Fatalf("missing %s", name)
		}
	}
	if _, err := reader.Read(context.Background(), metadataScope(), "not-a-uuid", 1); !errors.Is(err, nativereview.ErrInvalid) {
		t.Fatal(err)
	}
	if _, err := reader.ResolveNativeResultVersion(context.Background(), metadataScope(), metadataTestID, 1, strings.Repeat("A", 64)); !errors.Is(err, collectionreview.ErrInvalid) {
		t.Fatal(err)
	}
	wrong := metadataScope()
	wrong.MatterID = metadataTestID
	if _, err := reader.Read(context.Background(), wrong, metadataTestID, 1); !errors.Is(err, collectionreview.ErrInvalid) {
		t.Fatal(err)
	}
	if _, err := reader.ResolveNativeResultVersion(context.Background(), wrong, metadataTestID, 1, strings.Repeat("a", 64)); !errors.Is(err, collectionreview.ErrInvalid) {
		t.Fatal(err)
	}
	if len(db.opts) != 0 {
		t.Fatal("invalid requests reached SQL")
	}
}

// metadataForbiddenStatus forbids workflow access in constructor-rejection fixtures.
type metadataForbiddenStatus struct{}

// Status panics on any call; no successful authority or workflow result is fabricated.
func (metadataForbiddenStatus) Status(context.Context, string) (proffer.ContextProgress, error) {
	panic("unexpected workflow read")
}

// TestNativeMetadataDoesNotRelaxMutatorConstruction preserves genuine workflow/root requirements.
// Inputs: incomplete mutator dependencies. Outputs: existing constructor refusals. Effects: no SQL/workflow/file reads.
func TestNativeMetadataDoesNotRelaxMutatorConstruction(t *testing.T) {
	db := &metadataTestDB{}
	root := filepath.Join(t.TempDir(), "unused-catalog")
	if _, err := NewNativeReviewStore(db, nil, root); !errors.Is(err, collectionreview.ErrUnavailable) {
		t.Fatal("missing workflow admitted")
	}
	for _, root := range []string{"", "relative-catalog"} {
		if _, err := NewNativeReviewStore(db, metadataForbiddenStatus{}, root); !errors.Is(err, collectionreview.ErrUnavailable) {
			t.Fatal("missing absolute root admitted")
		}
	}
	if _, err := NewMixedContextCollectionRegistry(nil); !errors.Is(err, collectionreview.ErrUnavailable) {
		t.Fatal("nil mixed authority admitted")
	}
	if _, err := NewMixedCollectionMembership(nil); !errors.Is(err, collectionreview.ErrUnavailable) {
		t.Fatal("nil mixed membership admitted")
	}
	if len(db.opts) != 0 {
		t.Fatal("constructor read SQL")
	}
}

// TestNativeMetadataReadAdmission preserves role, scope, read policy and rollback for both entry points.
// Inputs: denied/error role, setup error, not-found reads and canceled request after admission.
// Outputs: safe errors, one transaction, no commits/writes and exact transaction-local scope. No real RLS claim.
func TestNativeMetadataReadAdmission(t *testing.T) {
	for _, kind := range []string{"unit", "result"} {
		for _, failure := range []string{"role-denied", "role-error", "scope-error", "not-found", "canceled"} {
			t.Run(kind+"/"+failure, func(t *testing.T) {
				tx := &metadataTestTx{t: t, admitted: true}
				db := &metadataTestDB{tx: tx}
				reader, _ := NewNativeMetadataReader(db)
				ctx, cancel := context.WithCancel(context.Background())
				defer cancel()
				switch failure {
				case "role-denied":
					tx.admitted = false
				case "role-error":
					tx.roleErr = errors.New("private role lookup")
				case "scope-error":
					tx.setupErr = errors.New("private setup")
				}
				tx.row = func(_ string, _ []any) pgx.Row {
					return metadataTestRow(func(...any) error {
						if failure == "canceled" {
							cancel()
							return context.Canceled
						}
						return pgx.ErrNoRows
					})
				}
				tx.rows = func(sql string, args []any) (pgx.Rows, error) {
					if !strings.Contains(sql, "LIMIT 2") || len(args) != 4 || args[1] != collectionreview.Revision(7) {
						t.Fatalf("historical selector changed: %s %v", sql, args)
					}
					if failure == "canceled" {
						cancel()
						return nil, context.Canceled
					}
					return &metadataTestRows{}, nil
				}
				var err error
				if kind == "unit" {
					_, err = reader.Read(ctx, metadataScope(), metadataTestID, 7)
				} else {
					_, err = reader.ResolveNativeResultVersion(ctx, metadataScope(), metadataTestID, 7, strings.Repeat("a", 64))
				}
				want := collectionreview.ErrUnavailable
				if failure == "not-found" {
					want = collectionreview.ErrNotFound
				}
				if failure == "canceled" {
					want = context.Canceled
				}
				if !errors.Is(err, want) {
					t.Fatalf("got %v want %v", err, want)
				}
				if len(db.opts) != 1 || db.opts[0] != (pgx.TxOptions{AccessMode: pgx.ReadOnly, IsoLevel: pgx.RepeatableRead}) {
					t.Fatalf("transaction policy/acquisition: %+v", db.opts)
				}
				if tx.rolledBack != 1 {
					t.Fatalf("rollbacks=%d", tx.rolledBack)
				}
				if failure != "role-denied" && failure != "role-error" {
					scope := metadataScope()
					if len(tx.scopes) != 1 || !reflect.DeepEqual(tx.scopes[0], []any{scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID}) {
						t.Fatalf("scope binding: %v", tx.scopes)
					}
				}
			})
		}
	}
}

// metadataResultFixture creates syntax-valid metadata solely for decoder and identity rejection tests.
// Inputs: none. Outputs: one binding; no SQL or source authority is asserted by this fixture.
func metadataResultFixture() collectionreview.ResultBinding {
	digest := strings.Repeat("a", 64)
	ref := "file:///synthetic/native-result.json"
	member := collectionreview.Member{Kind: collectionreview.MemberNativeAI, UnitID: metadataTestID, UnitRevision: 3, Native: &collectionreview.NativeMember{ObservationSHA256: digest, Contributors: []collectionreview.NativeContributor{{SourceVersionID: metadataTestID, RegistrationReceiptRef: "22222222-2222-4222-8222-222222222222", SourceLabel: "source", NativeLocator: "/messages/0", ComponentSHA256: digest}}}}
	return collectionreview.ResultBinding{CollectionID: metadataTestID, CollectionRevision: 7, ResultRef: ref, ResultVersion: digest, Profile: collectionreview.NativeSemanticaProfile, SHA256: digest, Bytes: 100, Extractor: "semantica", ExtractorVersion: "test", ToolRevision: digest, RequestID: "test-request", Members: []collectionreview.Member{member}, Native: &collectionreview.NativeResultMetadata{Request: collectionreview.ResultSectionReference{ResultRef: ref, Pointer: "/request"}, Support: collectionreview.ResultSectionReference{ResultRef: ref, Pointer: "/support"}, Coverage: collectionreview.ResultSectionReference{ResultRef: ref, Pointer: "/coverage"}, ConfigSHA256: digest, Python: "3.12", Pydantic: "2.11"}}
}

// TestNativeMetadataResultRejectsCorruptBindings preserves strict decode/identity and 0/1/many semantics.
// Inputs: controlled stored rows. Outputs: safe failures before any successful authority claim; one rollback.
// Effects: in-memory SQL boundary only; independent catalog/member/registration success needs real SQL verification.
func TestNativeMetadataResultRejectsCorruptBindings(t *testing.T) {
	for _, failure := range []string{"zero", "duplicate", "malformed", "unknown-field", "trailing", "oversized", "wrong-profile", "wrong-key", "wrong-collection", "missing-historical-collection"} {
		t.Run(failure, func(t *testing.T) {
			binding := metadataResultFixture()
			if err := collectionreview.ValidateRegisteredResult(binding); err != nil {
				t.Fatal(err)
			}
			raw, _ := json.Marshal(binding)
			keyDigest := sha256.Sum256([]byte(binding.ResultRef + "\x00" + binding.ResultVersion))
			key := hex.EncodeToString(keyDigest[:])
			count := 1
			want := collectionreview.ErrUnavailable
			switch failure {
			case "zero":
				count = 0
				want = collectionreview.ErrNotFound
			case "duplicate":
				count = 2
				want = collectionreview.ErrConflict
			case "malformed":
				raw = []byte("{")
			case "unknown-field":
				raw = append(raw[:len(raw)-1], []byte(",\"unexpected\":true}")...)
			case "trailing":
				raw = append(raw, []byte(" {}")...)
			case "oversized":
				raw = make([]byte, (1<<20)+1)
			case "wrong-profile":
				binding.Profile = "other"
				raw, _ = json.Marshal(binding)
			case "wrong-key":
				key = strings.Repeat("b", 64)
				want = collectionreview.ErrConflict
			case "wrong-collection":
				binding.CollectionID = "33333333-3333-4333-8333-333333333333"
				raw, _ = json.Marshal(binding)
				want = collectionreview.ErrConflict
			case "missing-historical-collection":
				want = collectionreview.ErrNotFound
			}
			rows := &metadataTestRows{}
			for i := 0; i < count; i++ {
				rows.values = append(rows.values, func(dest ...any) error {
					*dest[0].(*string) = binding.ResultRef
					*dest[1].(*string) = binding.ResultVersion
					*dest[2].(*string) = key
					*dest[3].(*[]byte) = raw
					return nil
				})
			}
			tx := &metadataTestTx{t: t, admitted: true, rows: func(string, []any) (pgx.Rows, error) { return rows, nil }}
			tx.row = func(sql string, args []any) pgx.Row {
				if failure != "missing-historical-collection" || !strings.Contains(sql, "collection_revision") || args[1] != collectionreview.Revision(7) {
					t.Fatalf("unexpected read after invalid binding: %s %v", sql, args)
				}
				return metadataTestRow(func(...any) error { return pgx.ErrNoRows })
			}
			db := &metadataTestDB{tx: tx}
			reader, _ := NewNativeMetadataReader(db)
			_, err := reader.ResolveNativeResultVersion(context.Background(), metadataScope(), metadataTestID, 7, strings.Repeat("a", 64))
			if !errors.Is(err, want) {
				t.Fatalf("got %v want %v", err, want)
			}
			if len(db.opts) != 1 || tx.rolledBack != 1 || !rows.closed {
				t.Fatalf("transaction/cursor cleanup: %d %d %v", len(db.opts), tx.rolledBack, rows.closed)
			}
		})
	}
}

// TestNativeMetadataUnitPreservesContributorOrder rejects incomplete or reordered observation joins.
// Inputs: one valid observation and controlled contributor corruption. Outputs: exact historical snapshot/errors.
// Effects: one synthetic read transaction; no fresh original registration/catalog or byte-verification claim.
func TestNativeMetadataUnitPreservesContributorOrder(t *testing.T) {
	for _, failure := range []string{"valid", "malformed-observation", "missing-contributor", "extra-contributor", "reordered-contributors", "wrong-source"} {
		t.Run(failure, func(t *testing.T) {
			digest := strings.Repeat("a", 64)
			original := nativereview.Original{SourceLabel: "source", WorkflowID: "workflow", SourceVersionID: metadataTestID, RegistrationReceiptRef: "22222222-2222-4222-8222-222222222222", SourceRef: "source-ref", SourceFormat: "chatgpt", CatalogOperation: "operation", CatalogSHA256: digest, OriginalRef: "original-ref", OriginalObjectRef: "object-ref", OriginalObjectVersion: "version", OriginalSHA256: digest, OriginalBytes: 1}
			observation := nativereview.Observation{Pin: nativereview.Pin{Closure: "closure", MasterID: "master", Generation: 1, ManifestSHA256: digest, ManifestBytes: 1, NativeUnitID: "portable-unit"}, Originals: []nativereview.Original{original}}
			for _, locator := range []string{"/messages/0", "/messages/1"} {
				mapping, _ := json.Marshal(map[string]any{"contract": "ai-master-locator/v1", "source_version_id": "source", "native_locator": locator, "master_id": "master", "generation": 1, "unit_id": "portable-unit", "native_value_pointer": "/extensions/propria.native", "precision": "native_component"})
				observation.Contributions = append(observation.Contributions, nativereview.Contribution{Mapping: mapping, SourceLabel: "source", NativeLocator: locator, MappingContract: "ai-master-locator/v1", NativeValuePointer: "/extensions/propria.native", ComponentSHA256: digest})
			}
			if err := nativereview.ValidateObservation(observation); err != nil {
				t.Fatal(err)
			}
			raw, _ := json.Marshal(observation)
			if failure == "malformed-observation" {
				raw = []byte("{")
			}
			tx := &metadataTestTx{t: t, admitted: true}
			tx.row = func(sql string, args []any) pgx.Row {
				if !strings.Contains(sql, "native_unit_revision") || !reflect.DeepEqual(args, []any{metadataTestID, collectionreview.Revision(7)}) {
					t.Fatalf("unexpected unit lookup: %s %v", sql, args)
				}
				return metadataTestRow(func(dest ...any) error {
					*dest[0].(*string) = metadataTestID
					*dest[1].(*collectionreview.Revision) = 7
					*dest[2].(*[]byte) = raw
					*dest[3].(*time.Time) = time.Unix(1, 0).UTC()
					return nil
				})
			}
			rows := &metadataTestRows{}
			count := 2
			if failure == "missing-contributor" {
				count = 1
			}
			if failure == "extra-contributor" {
				count = 3
			}
			for ordinal := 0; ordinal < count; ordinal++ {
				index := ordinal % 2
				if failure == "reordered-contributors" {
					index = 1 - index
				}
				contributor := observation.Contributions[index]
				rows.values = append(rows.values, func(dest ...any) error {
					*dest[0].(*int) = ordinal
					*dest[1].(*string) = original.SourceVersionID
					if failure == "wrong-source" {
						*dest[1].(*string) = "33333333-3333-4333-8333-333333333333"
					}
					*dest[2].(*string) = original.RegistrationReceiptRef
					*dest[3].(*string) = contributor.SourceLabel
					*dest[4].(*string) = contributor.NativeLocator
					*dest[5].(*string) = contributor.ComponentSHA256
					return nil
				})
			}
			tx.rows = func(sql string, args []any) (pgx.Rows, error) {
				if failure == "malformed-observation" || !strings.Contains(sql, "native_contributor") || !strings.Contains(sql, "ORDER BY ordinal") {
					t.Fatalf("unexpected contributor lookup: %s", sql)
				}
				return rows, nil
			}
			db := &metadataTestDB{tx: tx}
			reader, _ := NewNativeMetadataReader(db)
			out, err := reader.Read(context.Background(), metadataScope(), metadataTestID, 7)
			if failure == "valid" {
				if err != nil || out.UnitID != metadataTestID || out.Revision != 7 || !reflect.DeepEqual(out.Observation, observation) {
					t.Fatalf("historical observation changed: %+v %v", out, err)
				}
			} else if !errors.Is(err, collectionreview.ErrUnavailable) {
				t.Fatalf("corrupt observation admitted: %v", err)
			}
			if len(db.opts) != 1 || tx.rolledBack != 1 {
				t.Fatalf("transaction cleanup: %d %d", len(db.opts), tx.rolledBack)
			}
		})
	}
}
