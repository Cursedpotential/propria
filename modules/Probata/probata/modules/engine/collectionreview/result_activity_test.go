package collectionreview

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"go.temporal.io/sdk/testsuite"
)

type resultRegistry struct {
	binding ResultBinding
	owner   string
}

func (s *resultRegistry) Append(context.Context, Scope, Change) (Snapshot, error) {
	return Snapshot{}, ErrUnavailable
}
func (s *resultRegistry) Read(context.Context, Scope, string, Revision) (Snapshot, error) {
	return Snapshot{}, ErrUnavailable
}
func (s *resultRegistry) RegisterResult(context.Context, Scope, ResultBinding) error {
	return ErrUnavailable
}
func (s *resultRegistry) ResolveResult(_ context.Context, scope Scope, p ResultSelection) (ResultBinding, error) {
	if scope.ActorSubjectUID != s.owner {
		return ResultBinding{}, ErrNotFound
	}
	return s.binding, nil
}

type resultMapping struct{ value LaneMapping }

func (m *resultMapping) Lookup(context.Context, string, string, string) (LaneMapping, error) {
	return m.value, nil
}

// TestCollectionRevisionWire preserves large revisions and rejects ambiguous encodings.
// Inputs: canonical/noncanonical JSON. Outputs: exact roundtrip assertions. Effects: none.
func TestCollectionRevisionWire(t *testing.T) {
	for _, raw := range []string{`"0"`, `"1"`, `"9007199254740993"`, `"9223372036854775807"`} {
		var r Revision
		if e := json.Unmarshal([]byte(raw), &r); e != nil {
			t.Fatal(e)
		}
		back, e := json.Marshal(r)
		if e != nil || string(back) != raw {
			t.Fatalf("lossy revision %s %s %v", raw, back, e)
		}
	}
	for _, raw := range []string{`1`, `"01"`, `"+1"`, `"-1"`, `"1.0"`, `""`, `null`, `"9223372036854775808"`, `"\u0031"`} {
		var r Revision
		if json.Unmarshal([]byte(raw), &r) == nil {
			t.Fatalf("accepted alias %s", raw)
		}
	}
}

// TestCollectionResultActivity verifies registered bytes through the actual SDK Activity converter.
// Inputs: explicit retained fixture root. Outputs: body-free receipt and refusal assertions.
// Effects: retained synthetic files only; never cleans or deletes fixtures.
func TestCollectionResultActivity(t *testing.T) {
	base := os.Getenv("U01_COLLECTION_TEST_ROOT")
	if !filepath.IsAbs(base) {
		t.Skip("explicit retained fixture root required")
	}
	root := filepath.Join(base, fmt.Sprintf("result-%d", time.Now().UnixNano()))
	if e := os.MkdirAll(root, 0700); e != nil {
		t.Fatal(e)
	}
	body := []byte(`{"private_fixture_body":"Unicode 🌲 retained outside Temporal"}`)
	path := filepath.Join(root, "actual.json")
	if e := os.WriteFile(path, body, 0600); e != nil {
		t.Fatal(e)
	}
	digest := sha256.Sum256(body)
	b := ResultBinding{CollectionID: "11111111-1111-4111-8111-111111111111", CollectionRevision: 9007199254740993, ResultRef: (&url.URL{Scheme: "file", Path: path}).String(), ResultVersion: "actual-v1", Profile: "retained-window/v2", SHA256: hex.EncodeToString(digest[:]), Bytes: int64(len(body)), Generation: "original-generation", SupportRef: "source-support-ref", Extractor: "kimi", ExtractorVersion: "retained-window/v2", ToolRevision: "revision", RequestID: "request", Members: []Member{{UnitID: "unit", UnitRevision: 1, SourceRef: "source", SourceVersionRef: "original-version", SourceVersionID: "22222222-2222-4222-8222-222222222222"}}}
	store := &resultRegistry{binding: b, owner: "owner"}
	mapping := &resultMapping{LaneMapping{Lane: "evidence", Database: "isolated-test", Extractor: b.Extractor, ExtractorVersion: b.ExtractorVersion, MappingRevision: "installed-r1", VerificationRef: "fixture-deployment-verification", MaxBytes: 4 << 20}}
	a := &ResultActivity{Registry: store, Mappings: mapping, Root: root}
	in := ResultRequest{Scope: Scope{ActorSubjectUID: "owner", OperatingMode: caseidentity.ModeLive, MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID}, Selection: ResultSelection{CollectionID: b.CollectionID, CollectionRevision: b.CollectionRevision, ResultRef: b.ResultRef, ResultVersion: b.ResultVersion}}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	env.RegisterActivity(a.Verify)
	value, e := env.ExecuteActivity(a.Verify, in)
	if e != nil {
		t.Fatal(e)
	}
	var receipt VerifiedResult
	if e = value.Get(&receipt); e != nil {
		t.Fatal(e)
	}
	raw, _ := json.Marshal(receipt)
	if strings.Contains(string(raw), "private_fixture_body") || receipt.Binding.CollectionRevision != b.CollectionRevision {
		t.Fatal("body leaked or revision rounded")
	}
	other := in
	other.Scope.ActorSubjectUID = "other"
	if _, e = a.Verify(context.Background(), other); e != ErrNotFound {
		t.Fatalf("cross actor %v", e)
	}
	store.binding.SHA256 = strings.Repeat("0", 64)
	if _, e = a.Verify(context.Background(), in); e != ErrConflict {
		t.Fatalf("digest mismatch %v", e)
	}
	store.binding = b
	mapping.value.VerificationRef = ""
	if _, e = a.Verify(context.Background(), in); e != ErrInvalid {
		t.Fatalf("unverified mapping %v", e)
	}
	mapping.value.VerificationRef = "fixture-proof"
	mapping.value.MaxBytes = 1
	if _, e = a.Verify(context.Background(), in); e != ErrInvalid {
		t.Fatalf("oversize %v", e)
	}
	mapping.value.MaxBytes = 4 << 20
	outPath := filepath.Join(base, fmt.Sprintf("outside-%d.json", time.Now().UnixNano()))
	if e = os.WriteFile(outPath, body, 0600); e != nil {
		t.Fatal(e)
	}
	link := filepath.Join(root, "escape.json")
	if e = os.Symlink(outPath, link); e != nil {
		t.Fatal(e)
	}
	store.binding.ResultRef = (&url.URL{Scheme: "file", Path: link}).String()
	in.Selection.ResultRef = store.binding.ResultRef
	if _, e = a.Verify(context.Background(), in); e == nil {
		t.Fatal("symlink escape accepted")
	}
}
