package surrealsink

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// TestGraphFieldTypeMetadataCompatibility preserves exact admission across server renderings.
// Inputs include real 3.2.4 optional-type output and incompatible unions; output is
// assertions. No I/O occurs; the opt-in real-server test separately verifies SQL.
func TestGraphFieldTypeMetadataCompatibility(t *testing.T) {
	for _, tc := range []struct {
		actual, expected string
		want             bool
	}{
		{"none | datetime", "option<datetime>", true},
		{"none | string", "option<string>", true},
		{"option<datetime>", "option<datetime>", true},
		{"array<object>", "array<object>", true},
		{"string", "string", true},
		{"none | datetime | string", "option<datetime>", false},
		{"none | string", "string", false},
		{"string | int", "string", false},
		{"array<object | string>", "array<object>", false},
		{"record<ctx_content_unit>", "record", false},
		{"any", "option<string>", false},
	} {
		t.Run(tc.actual+"/"+tc.expected, func(t *testing.T) {
			definition := "DEFINE FIELD fixture ON test TYPE " + tc.actual + " PERMISSIONS FULL"
			if got := graphFieldTypeMatches(definition, tc.expected); got != tc.want {
				t.Fatalf("got %v want %v", got, tc.want)
			}
		})
	}
}

// realGraphTransport observes transaction attempts while delegating to the real HTTP transport.
// Input is an actual sink request; output is the actual server response. It never
// substitutes a response or injects a failure; use recoveryRPC for controlled faults.
type realGraphTransport struct {
	base     http.RoundTripper
	writes   int
	failures []json.RawMessage
}

// RoundTrip counts real transaction requests and delegates their unchanged bodies.
// Input is an HTTP request; output is its actual response. Network effects belong
// to the underlying transport; pick for observation, never failure simulation.
func (r *realGraphTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	raw, err := io.ReadAll(req.Body)
	if err != nil {
		return nil, err
	}
	req.Body = io.NopCloser(bytes.NewReader(raw))
	var wire rpcRequest
	if err := json.Unmarshal(raw, &wire); err != nil {
		return nil, err
	}
	if len(wire.Params) > 0 {
		if sql, ok := wire.Params[0].(string); ok && strings.HasPrefix(strings.TrimPrefix(sql, graphJSONBindingPrefix), "BEGIN TRANSACTION;") {
			r.writes++
		}
	}
	response, err := r.base.RoundTrip(req)
	if err != nil {
		return nil, err
	}
	body, err := io.ReadAll(response.Body)
	_ = response.Body.Close()
	if err != nil {
		return nil, err
	}
	response.Body = io.NopCloser(bytes.NewReader(body))
	var result rpcResponse
	if json.Unmarshal(body, &result) == nil {
		failed := result.Error != nil
		for _, statement := range result.Result {
			failed = failed || statement.Status != "OK"
		}
		if failed {
			r.failures = append(r.failures, append(json.RawMessage(nil), body...))
		}
	}
	return response, nil
}

// realGraphPacket supplies synthetic graph content for the isolated real-server proof.
// Inputs none; output is a validated fixture-shaped bundle. No I/O occurs; it is
// distinct from managed canonical Activity admission and does not use case data.
func realGraphPacket() ContextGraphBundle {
	b := graphFormatPacket()
	b.Scope = ContextGraphScope{MatterID: "u17-synthetic-matter", CaseID: "u17-synthetic-case", AccessPolicyID: "u17-synthetic-policy", CreatedByService: "u17-synthetic-proof"}
	b.GenerationID = "u17-real-server-generation-1"
	b.ExtractionRunRef = "file:///u17-synthetic/extraction.json"
	return b
}

// saveRealGraphProof exclusively creates a synthetic proof file without overwriting history.
// Inputs are an explicit proof directory, filename and JSON value; output is none.
// Effects create one local file; pick for this opt-in test's receipts only.
func saveRealGraphProof(t *testing.T, dir, name string, value any) {
	t.Helper()
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	file, err := os.OpenFile(filepath.Join(dir, name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = file.Write(append(raw, '\n')); err != nil {
		t.Fatal(err)
	}
	if err = file.Close(); err != nil {
		t.Fatal(err)
	}
}

// realGraphSnapshot independently reads all synthetic records with actual relation endpoints.
// Inputs are the real client/context; output is canonical JSON for exact before/after
// comparisons. Effects are read-only SQL in the isolated target; it never filters away extras.
func realGraphSnapshot(t *testing.T, ctx context.Context, c *Client) json.RawMessage {
	t.Helper()
	rows, err := c.Query(ctx, "SELECT * FROM ana_projection_generation ORDER BY id; SELECT * FROM ctx_content_unit ORDER BY id; SELECT *, type::string(in) AS actual_in, type::string(out) AS actual_out FROM depends_on ORDER BY id;", nil)
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != 3 {
		t.Fatalf("snapshot result count=%d", len(rows))
	}
	var value any
	raw, _ := json.Marshal(rows)
	if err = json.Unmarshal(raw, &value); err != nil {
		t.Fatal(err)
	}
	raw, err = json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

// TestContextGraphRealServer verifies real SurrealQL persistence only on an explicit isolated target.
// Inputs are U17_REAL_RUN=u17-surreal-real-20261025, U17_REAL_PHASE=schema/project/cold,
// U17_REAL_PROOF_DIR, and existing ANALYSIS_SURREAL_* file credentials. Output is
// synthetic schema/receipts/snapshots. Schema phase has no network; project creates
// two scoped generations; cold reads and refuses changed input without writing.
// Pick only after the runner proves container/network/volume separation. It is not
// Temporal/managed-case admission, production acceptance or commit-loss simulation.
func TestContextGraphRealServer(t *testing.T) {
	if os.Getenv("U17_REAL_RUN") != "u17-surreal-real-20261025" {
		t.Skip("explicit isolated real-server proof not requested")
	}
	dir := os.Getenv("U17_REAL_PROOF_DIR")
	if !filepath.IsAbs(dir) {
		t.Fatal("absolute synthetic proof directory required")
	}
	phase := os.Getenv("U17_REAL_PHASE")
	b := realGraphPacket()
	prior := realGraphPacket()
	prior.GenerationID = "u17-prior-generation"
	prior.Scope.MatterID = "u17-unrelated-synthetic-matter"
	if phase == "schema" {
		sql, err := MinimalContextGraphSchema(b)
		if err != nil {
			t.Fatal(err)
		}
		file, err := os.OpenFile(filepath.Join(dir, "schema.surql"), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
		if err != nil {
			t.Fatal(err)
		}
		if _, err = file.WriteString(sql); err != nil {
			t.Fatal(err)
		}
		if err = file.Close(); err != nil {
			t.Fatal(err)
		}
		saveRealGraphProof(t, dir, "bundle.json", b)
		return
	}
	if phase != "project" && phase != "cold" {
		t.Fatal("explicit project or cold phase required")
	}
	cfg, err := AnalysisConfigFromEnv()
	if err != nil {
		t.Fatal(err)
	}
	var target struct {
		Endpoint string `json:"endpoint"`
		Name     string `json:"name"`
		ImageID  string `json:"image_id"`
	}
	rawTarget, err := os.ReadFile(filepath.Join(dir, "target-separation-active.json"))
	if err != nil || json.Unmarshal(rawTarget, &target) != nil {
		t.Fatal("verified isolated target receipt required")
	}
	endpoint, err := url.Parse(cfg.URL)
	if err != nil {
		t.Fatal(err)
	}
	ip := net.ParseIP(endpoint.Hostname())
	if cfg.URL != target.Endpoint || target.Name != "u17-surreal-real-20261025" || target.ImageID != "sha256:51baed8709f57f67dcf04b30e3177db846803fa9342dae2be58c6fa5f8d59843" || ip == nil || !ip.IsPrivate() || endpoint.Port() != "8000" || cfg.User != "u17_synthetic_writer" {
		t.Fatal("verified isolated private endpoint and synthetic identity required")
	}
	c, err := NewAnalysis(cfg)
	if err != nil {
		t.Fatal(err)
	}
	transport := &realGraphTransport{base: c.http.Transport}
	t.Cleanup(func() {
		if len(transport.failures) > 0 {
			saveRealGraphProof(t, dir, phase+"-rpc-failures.json", transport.failures)
		}
	})
	c.http.Transport = transport
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()
	var first ContextGraphReceipt
	if phase == "project" {
		if _, err = c.VerifyContextGraph(ctx, b); !errors.Is(err, errGraphGenerationAbsent) {
			t.Fatalf("new target not empty: %v", err)
		}
		if _, err = c.ProjectContextGraph(ctx, prior); err != nil {
			t.Fatal(err)
		}
		first, err = c.ProjectContextGraph(ctx, b)
		if err != nil {
			t.Fatal(err)
		}
		if transport.writes != 2 {
			t.Fatalf("initial transactions=%d", transport.writes)
		}
	} else {
		raw, err := os.ReadFile(filepath.Join(dir, "project-receipt.json"))
		if err != nil {
			t.Fatal(err)
		}
		if err = json.Unmarshal(raw, &first); err != nil {
			t.Fatal(err)
		}
	}
	verified, err := c.VerifyContextGraph(ctx, b)
	if err != nil || verified != first || first.BundleHash != graphBase(b).BundleHash || first.NodeCount != 2 || first.EdgeCount != 1 || first.CheckpointRef != "context-graph:"+first.BundleHash || !first.Active {
		t.Fatalf("complete independent equality failed: %+v / %+v: %v", verified, first, err)
	}
	if _, err = c.VerifyContextGraph(ctx, prior); err != nil {
		t.Fatalf("unrelated prior generation: %v", err)
	}
	before := realGraphSnapshot(t, ctx, c)
	if phase == "cold" {
		raw, err := os.ReadFile(filepath.Join(dir, "project-snapshot.json"))
		if err != nil {
			t.Fatal(err)
		}
		var compact bytes.Buffer
		if err = json.Compact(&compact, raw); err != nil {
			t.Fatal(err)
		}
		if !bytes.Equal(compact.Bytes(), before) {
			t.Fatal("separate-process cold snapshot differs")
		}
	}
	writes := transport.writes
	retry, err := c.ProjectContextGraph(ctx, b)
	if err != nil || retry != first || transport.writes != writes {
		t.Fatalf("exact retry wrote or changed receipt: %+v %v writes=%d", retry, err, transport.writes)
	}
	b.Nodes[0].Body = "u17 synthetic changed payload at immutable generation"
	changed, err := c.ProjectContextGraph(ctx, b)
	if err == nil || changed != (ContextGraphReceipt{}) || !strings.Contains(err.Error(), "expected graph readback differs") || transport.writes != writes {
		t.Fatalf("changed generation not refused before write: %+v %v writes=%d", changed, err, transport.writes)
	}
	after := realGraphSnapshot(t, ctx, c)
	if !bytes.Equal(before, after) {
		t.Fatal("retry/conflict modified synthetic graph or unrelated generation")
	}
	saveRealGraphProof(t, dir, phase+"-receipt.json", first)
	saveRealGraphProof(t, dir, phase+"-snapshot.json", after)
	saveRealGraphProof(t, dir, phase+"-execution.json", map[string]any{"pid": os.Getpid(), "phase": phase, "transactions": transport.writes, "exact_retry_added_transactions": transport.writes - writes, "conflict_added_transactions": transport.writes - writes, "snapshot_equal": true, "prior_generation_preserved": true, "real_server": true, "commit_loss_simulated": false})
}
