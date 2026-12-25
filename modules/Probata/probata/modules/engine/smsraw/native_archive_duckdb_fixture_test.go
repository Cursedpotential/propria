package smsraw

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// Captured from the actual DuckDB 2.0.0 /extract HTTP fixture in
// deploy/duckdb-elt/tests/test_google_communication_http.py. Both sources are
// synthetic; no case data is in this fixture. Exercise the real client and
// structured stage against the exact retained SQL/hash receipt.
func TestArchiveNativeStageDuckDBFixture(t *testing.T) {
	raw, err := os.ReadFile("testdata/archive_native_duckdb_outputs.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixtures []struct {
		Format  string            `json:"format"`
		Source  string            `json:"source_base64"`
		Receipt json.RawMessage   `json:"receipt"`
		Records []json.RawMessage `json:"records"`
	}
	if err := json.Unmarshal(raw, &fixtures); err != nil {
		t.Fatal(err)
	}
	if len(fixtures) != 2 {
		t.Fatal("Expected real Fi TSV and Photos JSON fixture outputs")
	}
	for _, f := range fixtures {
		t.Run(f.Format, func(t *testing.T) {
			body, err := base64.StdEncoding.DecodeString(f.Source)
			if err != nil {
				t.Fatal(err)
			}
			digest := sha256.Sum256(body)
			token := strings.Repeat("f", 32)
			tokenFile := filepath.Join(t.TempDir(), "fixture-token")
			if err := os.WriteFile(tokenFile, []byte(token), 0600); err != nil {
				t.Fatal(err)
			}
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
				payload, e := io.ReadAll(req.Body)
				if e != nil || !bytes.Equal(payload, body) || req.URL.Path != "/extract" ||
					req.Header.Get("X-Propria-Template") != f.Format ||
					req.Header.Get("Authorization") != "Bearer "+token {
					t.Error("Dedicated template request does not contain the exact selected derivative")
					w.WriteHeader(http.StatusBadRequest)
					return
				}
				w.Header().Set("Content-Type", "application/x-ndjson")
				encoder := json.NewEncoder(w)
				for _, record := range f.Records {
					if e := encoder.Encode(map[string]json.RawMessage{"record": record}); e != nil {
						t.Error(e)
					}
				}
				if e := encoder.Encode(f.Receipt); e != nil {
					t.Error(e)
				}
			}))
			defer server.Close()
			t.Setenv("PROPRIA_DUCKDB_ELT_URL", server.URL)
			t.Setenv("PROPRIA_DUCKDB_ELT_TOKEN_FILE", tokenFile)
			n := NativeInput{Format: f.Format, ExpectedCount: len(f.Records), SHA256: hex.EncodeToString(digest[:]), ArchiveMemberOperation: "member"}
			lineage := &VaultArchiveLineage{MemberOperation: "member", Member: "Takeout/fixture", CRC32: "12345678",
				Original: RetainedArchiveOriginal{Operation: "outer-original", Commit: "outer-commit", Path: "/Cell/Package/Original.zip"}}
			r := ProcessRequest{SourceID: "fixture", VersionID: "derivative-version", SourceSize: int64(len(body)),
				SourceStore: &SourceStore{Pin: &VaultPin{Member: "member", Manifest: "sealed-manifest", Archive: lineage}}}
			var rows bytes.Buffer
			count, err := stageStructuredNative(context.Background(), n, r, "seafile:fixture/derived", bytes.NewReader(body), &rows)
			if err != nil || count != len(f.Records) {
				t.Fatalf("Actual DuckDB fixture failed: %d %v", count, err)
			}
			decoder := json.NewDecoder(&rows)
			for ordinal := 1; ordinal <= count; ordinal++ {
				var row map[string]any
				if err := decoder.Decode(&row); err != nil {
					t.Fatal(err)
				}
				line, ok := row["archive_lineage"].(map[string]any)
				if !ok || line["archive_member_operation"] != lineage.MemberOperation ||
					row["archive_member"] != lineage.Member || row["source_manifest_sha256"] != "sealed-manifest" ||
					row["source_sha256"] != n.SHA256 || row["source_b2_version_id"] != r.VersionID ||
					row["ordinal"] != float64(ordinal) || row["record_payload_kind"] != "duckdb_canonical_source_row_json" {
					t.Fatal("Actual DuckDB output lost derivative or original provenance")
				}
			}
		})
	}
}
