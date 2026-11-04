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
	"fmt"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/jackc/pgx/v5"
)

// metadataAuthoritySnapshots creates two members with two independently bound originals each.
// Inputs: pin-group fault selector. Outputs: validated observations and independent catalog payloads.
// Effects: memory only; these fixtures do not establish actual SQL, RLS or source authority.
func metadataAuthoritySnapshots(t *testing.T, splitPin bool) ([]nativereview.Snapshot, map[string]nativeCatalog) {
	t.Helper()
	snapshots := make([]nativereview.Snapshot, 2)
	catalogs := map[string]nativeCatalog{}
	for i := range snapshots {
		pin := nativereview.Pin{Closure: "closure", MasterID: "master", Generation: 1, ManifestSHA256: strings.Repeat("a", 64), ManifestBytes: 1, NativeUnitID: fmt.Sprintf("portable-%d", i)}
		if splitPin && i == 1 {
			pin.Generation = 2
		}
		o := nativereview.Observation{Pin: pin}
		for j := 0; j < 2; j++ {
			n := i*2 + j + 1
			label := fmt.Sprintf("source-%d", n)
			digest := nativeDigest(label)
			format, originalPath := "chatgpt", "original.json"
			if j == 1 {
				format, originalPath = "gemini_markdown", "original.md"
			}
			original := nativereview.Original{SourceLabel: label, WorkflowID: "workflow-" + label, SourceVersionID: fmt.Sprintf("%08d-1111-4111-8111-111111111111", n), RegistrationReceiptRef: fmt.Sprintf("%08d-2222-4222-8222-222222222222", n), SourceRef: "source-ref-" + label, ProviderVersionID: "provider-" + label, PackageRef: "package-" + label, SourceFormat: format, CatalogOperation: "operation-" + label, CatalogSHA256: digest, OriginalRef: "original-ref-" + label, OriginalObjectRef: "object-ref-" + label, OriginalObjectVersion: "version-" + label, OriginalSHA256: digest, OriginalBytes: int64(n)}
			o.Originals = append(o.Originals, original)
			locator := fmt.Sprintf("/messages/%d", j)
			mapping, err := json.Marshal(map[string]any{"contract": "ai-master-locator/v1", "source_version_id": label, "native_locator": locator, "master_id": pin.MasterID, "generation": pin.Generation, "unit_id": pin.NativeUnitID, "native_value_pointer": "/extensions/propria.native", "precision": "native_component"})
			if err != nil {
				t.Fatal(err)
			}
			o.Contributions = append(o.Contributions, nativereview.Contribution{Mapping: mapping, SourceLabel: label, NativeLocator: locator, MappingContract: "ai-master-locator/v1", NativeValuePointer: "/extensions/propria.native", ComponentSHA256: digest})
			catalogs[original.CatalogOperation] = nativeCatalog{Contract: "ai-context-catalog/v1", Operation: original.CatalogOperation, SourceVersionID: original.SourceVersionID, SourceRef: original.SourceRef, ProviderVersionID: original.ProviderVersionID, PackageRef: original.PackageRef, SourceFormat: original.SourceFormat, OriginalSHA256: original.OriginalSHA256, Members: []nativeCatalogMember{{Path: originalPath, SourceRef: original.OriginalRef, ObjectRef: original.OriginalObjectRef, VersionID: original.OriginalObjectVersion, SHA256: original.OriginalSHA256, Bytes: original.OriginalBytes}}}
		}
		if err := nativereview.ValidateObservation(o); err != nil {
			t.Fatal(err)
		}
		snapshots[i] = nativereview.Snapshot{UnitID: fmt.Sprintf("%08d-3333-4333-8333-333333333333", i+1), Revision: collectionreview.Revision(i + 3), Observation: o}
	}
	return snapshots, catalogs
}

// TestNativeMetadataResultAuthorityChain exercises the new reader through every persisted authority gate.
// Inputs: two members/four originals and faults on the second member's second original.
// Outputs: exact binding or gate-specific error, exact query arguments/order and one read-only transaction.
// Effects: controlled in-memory rows only; no PostgreSQL, workflow, provider, filesystem or RLS verification.
func TestNativeMetadataResultAuthorityChain(t *testing.T) {
	cases := []struct {
		name string
		want error
	}{
		{"valid", nil},
		{"nonmember", collectionreview.ErrConflict},
		{"pin-group", collectionreview.ErrConflict},
		{"changed-observation", collectionreview.ErrConflict},
		{"changed-contributor", collectionreview.ErrUnavailable},
		{"registration-false", nativereview.Dependency("original_registration_coordinates_mismatch")},
		{"registration-error", collectionreview.ErrUnavailable},
		{"catalog-empty", nativereview.Dependency("catalog_independent_readback_unavailable")},
		{"catalog-error", nativereview.Dependency("catalog_independent_readback_unavailable")},
		{"catalog-oversized", nativereview.Dependency("catalog_independent_readback_unavailable")},
		{"catalog-malformed", nativereview.Dependency("catalog_original_coordinates_mismatch")},
		{"catalog-wrong-source", nativereview.Dependency("catalog_original_coordinates_mismatch")},
		{"catalog-wrong-provider", nativereview.Dependency("catalog_original_coordinates_mismatch")},
		{"catalog-wrong-package", nativereview.Dependency("catalog_original_coordinates_mismatch")},
		{"catalog-wrong-format", nativereview.Dependency("catalog_original_coordinates_mismatch")},
		{"catalog-missing-original", nativereview.Dependency("catalog_original_member_mismatch")},
		{"catalog-duplicate-original", nativereview.Dependency("catalog_original_member_mismatch")},
		{"catalog-wrong-object-version", nativereview.Dependency("catalog_original_member_mismatch")},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			snapshots, catalogs := metadataAuthoritySnapshots(t, tc.name == "pin-group")
			binding := metadataResultFixture()
			binding.Members = []collectionreview.Member{nativeCollectionMember(snapshots[0]), nativeCollectionMember(snapshots[1])}
			members := append([]collectionreview.Member(nil), binding.Members...)
			if tc.name == "nonmember" {
				binding.Members[1].UnitID = "99999999-3333-4333-8333-333333333333"
			}
			if err := collectionreview.ValidateRegisteredResult(binding); err != nil {
				t.Fatal(err)
			}
			marshal := func(value any) []byte {
				raw, err := json.Marshal(value)
				if err != nil {
					t.Fatal(err)
				}
				return raw
			}
			var trace []string
			var cursors []*metadataTestRows
			reads := [2]int{}
			var initialOrder []int
			argsEqual := func(got, want []any) {
				if !reflect.DeepEqual(got, want) {
					t.Fatalf("query arguments got %v want %v; trace=%v", got, want, trace)
				}
			}
			unitIndex := func(args []any) int {
				for i, snapshot := range snapshots {
					if len(args) == 2 && args[0] == snapshot.UnitID {
						argsEqual(args, []any{snapshot.UnitID, snapshot.Revision})
						return i
					}
				}
				t.Fatalf("unexpected unit selector: %v", args)
				return -1
			}
			newRows := func(values ...metadataTestRow) *metadataTestRows {
				rows := &metadataTestRows{values: values}
				cursors = append(cursors, rows)
				return rows
			}
			tx := &metadataTestTx{t: t, admitted: true}
			tx.row = func(sql string, args []any) pgx.Row {
				switch {
				case strings.Contains(sql, "FROM context_review.collection_revision "):
					trace = append(trace, "collection")
					argsEqual(args, []any{binding.CollectionID, binding.CollectionRevision})
					return metadataTestRow(func(dest ...any) error {
						*dest[0].(*string), *dest[1].(*collectionreview.Revision), *dest[2].(*string) = binding.CollectionID, binding.CollectionRevision, "historical collection"
						*dest[3].(*[]byte), *dest[4].(*time.Time) = marshal(members), time.Unix(1, 0).UTC()
						return nil
					})
				case strings.Contains(sql, "FROM context_review.native_unit_revision "):
					i := unitIndex(args)
					reads[i]++
					if reads[i] == 1 {
						initialOrder = append(initialOrder, i)
					}
					trace = append(trace, fmt.Sprintf("unit%d", i))
					snapshot := snapshots[i]
					if tc.name == "changed-observation" && i == 1 && reads[i] == 2 {
						snapshot.Observation.Pin.ManifestBytes++
					}
					return metadataTestRow(func(dest ...any) error {
						*dest[0].(*string), *dest[1].(*collectionreview.Revision) = snapshot.UnitID, snapshot.Revision
						*dest[2].(*[]byte), *dest[3].(*time.Time) = marshal(snapshot.Observation), time.Unix(1, 0).UTC()
						return nil
					})
				case strings.Contains(sql, "SELECT EXISTS(SELECT 1 FROM context.source_version"):
					for i, snapshot := range snapshots {
						for j, o := range snapshot.Observation.Originals {
							if len(args) != 9 || args[0] != o.SourceVersionID {
								continue
							}
							trace = append(trace, fmt.Sprintf("registration%d/%d", i, j))
							scope := metadataScope()
							argsEqual(args, []any{o.SourceVersionID, o.RegistrationReceiptRef, o.WorkflowID, scope.MatterID, scope.CourtCaseID, o.SourceRef, o.ProviderVersionID, o.PackageRef, o.SourceFormat})
							return metadataTestRow(func(dest ...any) error {
								if i == 1 && j == 1 && tc.name == "registration-error" {
									return errors.New("controlled registration query failure")
								}
								*dest[0].(*bool) = !(i == 1 && j == 1 && tc.name == "registration-false")
								return nil
							})
						}
					}
				case sql == "SELECT source_occurrence_api.read_ai_context_package($1::text,$2::text)":
					for i, snapshot := range snapshots {
						for j, o := range snapshot.Observation.Originals {
							if len(args) != 2 || args[0] != o.CatalogOperation {
								continue
							}
							trace = append(trace, fmt.Sprintf("catalog%d/%d", i, j))
							argsEqual(args, []any{o.CatalogOperation, o.CatalogSHA256})
							c := catalogs[o.CatalogOperation]
							c.Members = append([]nativeCatalogMember(nil), c.Members...)
							return metadataTestRow(func(dest ...any) error {
								if i == 1 && j == 1 {
									switch tc.name {
									case "catalog-error":
										return errors.New("controlled catalog query failure")
									case "catalog-empty":
										*dest[0].(*[]byte) = nil
										return nil
									case "catalog-oversized":
										*dest[0].(*[]byte) = make([]byte, (256<<10)+1)
										return nil
									case "catalog-malformed":
										*dest[0].(*[]byte) = []byte("{")
										return nil
									case "catalog-wrong-source":
										c.SourceVersionID = snapshots[0].Observation.Originals[0].SourceVersionID
									case "catalog-wrong-provider":
										c.ProviderVersionID = "other-provider"
									case "catalog-wrong-package":
										c.PackageRef = "other-package"
									case "catalog-wrong-format":
										c.SourceFormat = "chatgpt"
									case "catalog-missing-original":
										c.Members = nil
									case "catalog-duplicate-original":
										c.Members = append(c.Members, c.Members[0])
									case "catalog-wrong-object-version":
										c.Members[0].VersionID = "other-version"
									}
								}
								*dest[0].(*[]byte) = marshal(c)
								return nil
							})
						}
					}
				}
				t.Fatalf("unexpected row query: %s %v", sql, args)
				return nil
			}
			tx.rows = func(sql string, args []any) (pgx.Rows, error) {
				switch {
				case strings.Contains(sql, "FROM context_review.collection_result"):
					trace = append(trace, "result")
					if !strings.Contains(sql, "LIMIT 2") {
						t.Fatal("unbounded result query")
					}
					argsEqual(args, []any{binding.CollectionID, binding.CollectionRevision, binding.ResultVersion, collectionreview.NativeSemanticaProfile})
					return newRows(func(dest ...any) error {
						key := sha256.Sum256([]byte(binding.ResultRef + "\x00" + binding.ResultVersion))
						*dest[0].(*string), *dest[1].(*string), *dest[2].(*string), *dest[3].(*[]byte) = binding.ResultRef, binding.ResultVersion, hex.EncodeToString(key[:]), marshal(binding)
						return nil
					}), nil
				case strings.Contains(sql, "FROM context_review.collection_native_member "):
					trace = append(trace, "members")
					argsEqual(args, []any{binding.CollectionID, binding.CollectionRevision})
					if !strings.Contains(sql, "ORDER BY ordinal") {
						t.Fatal("unordered native members")
					}
					rows := newRows()
					for i, member := range members {
						rows.values = append(rows.values, func(dest ...any) error {
							*dest[0].(*int), *dest[1].(*string), *dest[2].(*collectionreview.Revision), *dest[3].(*string) = i, member.UnitID, member.UnitRevision, member.Native.ObservationSHA256
							return nil
						})
					}
					return rows, nil
				case strings.Contains(sql, "FROM context_review.native_contributor "):
					i := unitIndex(args)
					trace = append(trace, fmt.Sprintf("contributors%d", i))
					if !strings.Contains(sql, "ORDER BY ordinal") {
						t.Fatal("unordered native contributors")
					}
					rows := newRows()
					for j, c := range snapshots[i].Observation.Contributions {
						o := snapshots[i].Observation.Originals[j]
						rows.values = append(rows.values, func(dest ...any) error {
							*dest[0].(*int), *dest[1].(*string), *dest[2].(*string) = j, o.SourceVersionID, o.RegistrationReceiptRef
							*dest[3].(*string), *dest[4].(*string), *dest[5].(*string) = c.SourceLabel, c.NativeLocator, c.ComponentSHA256
							if tc.name == "changed-contributor" && i == 1 && j == 1 && reads[i] == 2 {
								*dest[5].(*string) = strings.Repeat("f", 64)
							}
							return nil
						})
					}
					return rows, nil
				}
				t.Fatalf("unexpected rows query: %s %v", sql, args)
				return nil, nil
			}
			db := &metadataTestDB{tx: tx}
			reader, err := NewNativeMetadataReader(db)
			if err != nil {
				t.Fatal(err)
			}
			out, err := reader.ResolveNativeResultVersion(context.Background(), metadataScope(), binding.CollectionID, binding.CollectionRevision, binding.ResultVersion)
			if !errors.Is(err, tc.want) {
				t.Fatalf("got %v want %v; trace=%v", err, tc.want, trace)
			}
			if tc.want == nil && !reflect.DeepEqual(out, binding) {
				t.Fatalf("historical binding changed: %+v", out)
			}
			if tc.want != nil && !reflect.DeepEqual(out, collectionreview.ResultBinding{}) {
				t.Fatal("failed authority exposed a partial binding")
			}
			// Collection reopen iterates a map; accept either initial member order only.
			if len(initialOrder) != 2 || initialOrder[0] == initialOrder[1] {
				t.Fatalf("historical members not both reopened: %v", initialOrder)
			}
			wantTrace := []string{"result", "collection", "members"}
			for _, i := range initialOrder {
				wantTrace = append(wantTrace, fmt.Sprintf("unit%d", i), fmt.Sprintf("contributors%d", i))
			}
			for i := 0; i < 2; i++ {
				if i == 1 && tc.name == "nonmember" {
					break
				}
				wantTrace = append(wantTrace, fmt.Sprintf("unit%d", i), fmt.Sprintf("contributors%d", i))
				if i == 1 && (tc.name == "changed-observation" || tc.name == "changed-contributor") {
					break
				}
				for j := 0; j < 2; j++ {
					wantTrace = append(wantTrace, fmt.Sprintf("registration%d/%d", i, j))
					if i == 1 && j == 1 && strings.HasPrefix(tc.name, "registration-") {
						break
					}
					wantTrace = append(wantTrace, fmt.Sprintf("catalog%d/%d", i, j))
				}
				if i == 1 && (strings.HasPrefix(tc.name, "registration-") || strings.HasPrefix(tc.name, "catalog-")) {
					break
				}
				wantTrace = append(wantTrace, fmt.Sprintf("unit%d", i), fmt.Sprintf("contributors%d", i))
			}
			if !reflect.DeepEqual(trace, wantTrace) {
				t.Fatalf("gate not reached in order:\ngot  %v\nwant %v", trace, wantTrace)
			}
			if len(db.opts) != 1 || db.opts[0] != (pgx.TxOptions{AccessMode: pgx.ReadOnly, IsoLevel: pgx.RepeatableRead}) || tx.rolledBack != 1 {
				t.Fatalf("transaction policy/cleanup: %v rollbacks=%d", db.opts, tx.rolledBack)
			}
			scope := metadataScope()
			if len(tx.scopes) != 1 || !reflect.DeepEqual(tx.scopes[0], []any{scope.ActorSubjectUID, scope.MatterID, scope.CourtCaseID}) {
				t.Fatalf("actor/case scope: %v", tx.scopes)
			}
			for _, cursor := range cursors {
				if !cursor.closed {
					t.Fatal("unclosed read cursor")
				}
			}
		})
	}
}
