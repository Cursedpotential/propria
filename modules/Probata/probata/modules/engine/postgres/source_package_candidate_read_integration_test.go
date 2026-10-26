package postgres

import (
	"bytes"
	"context"
	"encoding/hex"
	"encoding/json"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/extraction/service"
	"github.com/jackc/pgx/v5/pgxpool"
)

// assertNativePackageCandidateListed reads the edited assertion through a fresh store and connection pool.
// Inputs: isolated fixture pool and expected current identity/content. Output: listed row with original support.
// Effects: read-only database/file access; choose after edits, replay and rollback to prove reopen fidelity.
func assertNativePackageCandidateListed(t *testing.T, pool *pgxpool.Pool, version, id, digest, state string, confidence float64) service.AIReviewRow {
	t.Helper()
	ctx := context.Background()
	cold, err := pgxpool.NewWithConfig(ctx, pool.Config())
	if err != nil {
		t.Fatal(err)
	}
	defer cold.Close()
	store := &EntityExtractionStore{db: cold}
	rows, err := store.ListAICandidates(ctx, version, "", 500)
	if err != nil {
		t.Fatalf("edited candidate list/reopen: %v", err)
	}
	for _, row := range rows {
		if row.ID != id {
			continue
		}
		var candidate service.AICandidate
		if err := json.Unmarshal(row.Candidate, &candidate); err != nil {
			t.Fatal(err)
		}
		if candidate.Statement != "Owner corrected assertion" || candidate.Confidence != confidence || candidate.EvidenceQuote != "source" || row.ContentSHA256 != digest || row.ReviewState != state {
			t.Fatalf("list replaced current assertion/digest/state: %+v %+v", row, candidate)
		}
		projected, err := aiCandidateForPersistence(candidate)
		if err != nil {
			t.Fatal(err)
		}
		hash := service.AICandidateDigest(projected)
		if hex.EncodeToString(hash[:]) != digest {
			t.Fatal("response projection changed saved digest")
		}
		// An anchor may precede or follow this one-row page; pagination must not hide it.
		after := ""
		for i := 0; i < len(rows); i++ {
			page, err := store.ListAICandidates(ctx, version, after, 1)
			if err != nil || len(page) != 1 {
				t.Fatalf("one-row list page: %v %v", page, err)
			}
			if page[0].ID == id {
				if page[0].ContentSHA256 != digest || !bytes.Equal(page[0].Candidate, row.Candidate) {
					t.Fatal("pagination changed replacement")
				}
				return row
			}
			after = page[0].ID
		}
		t.Fatal("replacement missing from one-row pages")
		return row
	}
	t.Fatalf("edited candidate %s absent from list", id)
	return service.AIReviewRow{}
}

// testNativePackageReadRefusals rejects changed persisted support and external files on fresh list calls.
// Inputs: isolated fixture, edited row and original anchor IDs plus retained source paths. Output: refusal/readback assertions.
// Effects: reversible synthetic tampering only; restores each fixture before continuing and never changes original case data.
func testNativePackageReadRefusals(t *testing.T, pool *pgxpool.Pool, version, id, rootID, digest, bundlePath, originalPath string) {
	t.Helper()
	ctx := context.Background()
	var saved, anchor, anchorDigest []byte
	if err := pool.QueryRow(ctx, `SELECT attrs FROM working.candidate_event WHERE id=$1::uuid`, id).Scan(&saved); err != nil {
		t.Fatal(err)
	}
	if err := pool.QueryRow(ctx, `SELECT attrs,content_sha256 FROM working.candidate_event WHERE id=$1::uuid`, rootID).Scan(&anchor, &anchorDigest); err != nil {
		t.Fatal(err)
	}
	savedDigest, err := hex.DecodeString(digest)
	if err != nil {
		t.Fatal(err)
	}
	bundle, err := os.ReadFile(bundlePath)
	if err != nil {
		t.Fatal(err)
	}
	original, err := os.ReadFile(originalPath)
	if err != nil {
		t.Fatal(err)
	}
	for _, scenario := range []string{"current-digest", "missing-anchor", "wrong-kind-anchor", "cross-source-anchor", "anchor-digest", "self-consistent-support", "bundle-missing", "bundle-tampered", "original-tampered"} {
		t.Run("list-refuses-"+scenario, func(t *testing.T) {
			defer func() {
				if _, err := pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=$2::jsonb,content_sha256=$3 WHERE id=$1::uuid`, id, saved, savedDigest); err != nil {
					t.Fatal(err)
				}
				if _, err := pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=$2::jsonb,content_sha256=$3,source_raw_id=$4 WHERE id=$1::uuid`, rootID, anchor, anchorDigest, version); err != nil {
					t.Fatal(err)
				}
				if scenario == "bundle-missing" {
					if err := os.Rename(bundlePath+".held", bundlePath); err != nil {
						t.Fatal(err)
					}
				}
				if err := os.WriteFile(bundlePath, bundle, 0600); err != nil {
					t.Fatal(err)
				}
				if err := os.WriteFile(originalPath, original, 0600); err != nil {
					t.Fatal(err)
				}
			}()
			var err error
			switch scenario {
			case "current-digest":
				_, err = pool.Exec(ctx, `UPDATE working.candidate_event SET content_sha256=$2 WHERE id=$1::uuid`, id, bytes.Repeat([]byte{0}, 32))
			case "missing-anchor", "wrong-kind-anchor":
				item := "candidate_event:99999999-9999-4999-8999-999999999999"
				if scenario == "wrong-kind-anchor" {
					item = "candidate_fact:" + rootID
				}
				_, err = pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=jsonb_set(attrs,'{package_review_item_id}',to_jsonb($2::text)) WHERE id=$1::uuid`, id, item)
			case "cross-source-anchor":
				_, err = pool.Exec(ctx, `UPDATE working.candidate_event SET source_raw_id='99999999-9999-4999-8999-999999999999' WHERE id=$1::uuid`, rootID)
			case "anchor-digest":
				_, err = pool.Exec(ctx, `UPDATE working.candidate_event SET content_sha256=$2 WHERE id=$1::uuid`, rootID, bytes.Repeat([]byte{0}, 32))
			case "self-consistent-support":
				var attrs map[string]json.RawMessage
				if err = json.Unmarshal(saved, &attrs); err != nil {
					t.Fatal(err)
				}
				var candidate service.AICandidate
				if err = json.Unmarshal(attrs["candidate"], &candidate); err != nil {
					t.Fatal(err)
				}
				candidate.SourceSpan.Start = 1
				hash := service.AICandidateDigest(candidate)
				attrs["candidate"], _ = json.Marshal(candidate)
				raw, _ := json.Marshal(attrs)
				_, err = pool.Exec(ctx, `UPDATE working.candidate_event SET attrs=$2::jsonb,content_sha256=$3 WHERE id=$1::uuid`, id, raw, hash[:])
			case "bundle-missing":
				err = os.Rename(bundlePath, bundlePath+".held")
			case "bundle-tampered":
				err = os.WriteFile(bundlePath, []byte("changed"), 0600)
			case "original-tampered":
				err = os.WriteFile(originalPath, []byte("changed"), 0600)
			}
			if err != nil {
				t.Fatal(err)
			}
			store := &EntityExtractionStore{db: pool}
			rows, err := store.ListAICandidates(ctx, version, "", 500)
			if err == nil || len(rows) != 0 {
				t.Fatalf("invalid replacement list succeeded: %v %v", rows, err)
			}
		})
	}
}

// TestNativePackageCandidateColdReopen verifies the committed fixture from a separate test process.
// Inputs: explicit isolated database left by TestPackageReviewDurableTransitions. Output: current assertion readback.
// Effects: read-only synthetic database and retained files; run separately after the write suite, never on real data.
func TestNativePackageCandidateColdReopen(t *testing.T) {
	dsn := os.Getenv("PACKAGE_REVIEW_COLD_REOPEN_DSN")
	if dsn == "" {
		t.Skip("requires retained isolated fixture from the completed write suite")
	}
	ctx := context.Background()
	config, err := pgxpool.ParseConfig(dsn)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.HasPrefix(config.ConnConfig.Database, "backend_package_review_") {
		t.Fatal("refusing non-fixture database")
	}
	config.MaxConns = 1
	pool, err := pgxpool.NewWithConfig(ctx, config)
	if err != nil {
		t.Fatal(err)
	}
	defer pool.Close()
	version := "66666666-6666-4666-8666-666666666666"
	var id, digest, prepared string
	if err := pool.QueryRow(ctx, `SELECT id::text,encode(content_sha256,'hex'),attrs->'candidate'->>'prepared_ref' FROM working.candidate_event WHERE source_raw_id=$1 AND review_state='approved'`, version).Scan(&id, &digest, &prepared); err != nil {
		t.Fatal(err)
	}
	u, err := url.Parse(prepared)
	if err != nil || u.Scheme != "file" {
		t.Fatal("invalid synthetic prepared reference")
	}
	root := filepath.Dir(filepath.FromSlash(u.Path))
	base := os.Getenv("AI_NATIVE_REPAIR_TEST_ROOT")
	rel, err := filepath.Rel(base, root)
	if base == "" || err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
		t.Fatal("fixture outside retained root")
	}
	t.Setenv("AI_CONTEXT_ROOT", root)
	assertNativePackageCandidateListed(t, pool, version, id, digest, "approved", 0.8)
}
