package surrealsink

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
)

// recoveryRPC is a stateful HTTP contract fixture, not a SurrealQL interpreter.
// It retains bound projection rows and returns them through the real Client.Query
// boundary. Only synthetic memory is mutated; no database or schema is created.
type recoveryRPC struct {
	t             *testing.T
	mu            sync.Mutex
	rows          map[string]map[string][]graphRow
	writes        int
	reads         int
	mode          string
	unavailable   bool
	badGeneration any
	tamper        func(map[string][]graphRow)
	cancel        context.CancelFunc
}

// newRecoveryRPC returns an admitted real sink client backed by local synthetic HTTP.
// Inputs are test ownership; outputs are client and fixture. Cleanup closes HTTP
// only. Pick for lost-response/retry checks, never database acceptance.
func newRecoveryRPC(t *testing.T) (*Client, *recoveryRPC) {
	t.Helper()
	f := &recoveryRPC{t: t, rows: map[string]map[string][]graphRow{}}
	srv := httptest.NewServer(http.HandlerFunc(f.serve))
	t.Cleanup(srv.Close)
	c, err := NewAnalysis(Config{URL: srv.URL, Namespace: "propria", Database: "platform", AuthLevel: "database", User: "synthetic", Password: "synthetic"})
	if err != nil {
		t.Fatal(err)
	}
	return c, f
}

// seed stores the plan's bound rows without interpreting SQL; used for prior generations.
// Input is a synthetic bundle; output is its generation key. Effects are fixture memory.
func (f *recoveryRPC) seed(b ContextGraphBundle) string {
	_, vars, err := contextGraphProjectionPlan(b)
	if err != nil {
		f.t.Fatal(err)
	}
	f.store(vars)
	return vars["generation_key"].(string)
}

// store retains projection variables and actual relation endpoints in fixture memory.
// Input is a generated plan; output none. Pick only inside this HTTP boundary fixture.
func (f *recoveryRPC) store(vars map[string]any) {
	decode := func(v any) graphRow {
		raw, _ := json.Marshal(v)
		var row graphRow
		if err := json.Unmarshal(raw, &row); err != nil {
			f.t.Error(err)
		}
		return row
	}
	g := decode(vars["generation"])
	rows := map[string][]graphRow{contextGenerationTable: {g}}
	kinds := map[string]string{}
	for i := 0; i < g.NodeCount; i++ {
		n := decode(vars[fmt.Sprintf("n%d", i)])
		rows[n.Kind] = append(rows[n.Kind], n)
		kinds[n.NodeID] = n.Kind
	}
	for i := 0; i < g.EdgeCount; i++ {
		e := decode(vars[fmt.Sprintf("e%d", i)])
		e.FromRecordRef = kinds[e.FromNodeID] + ":" + vars[fmt.Sprintf("e%d_from", i)].(string)
		e.ToRecordRef = kinds[e.ToNodeID] + ":" + vars[fmt.Sprintf("e%d_to", i)].(string)
		rows[e.Kind] = append(rows[e.Kind], e)
	}
	f.rows[g.GenerationKey] = rows
}

// serve accepts only the sink's metadata/read/create-once HTTP operations.
// It injects response loss after synthetic commit; output is RPC JSON. This is
// transport/reconciliation verification, not SQL syntax or transactional DB proof.
func (f *recoveryRPC) serve(w http.ResponseWriter, r *http.Request) {
	f.mu.Lock()
	defer f.mu.Unlock()
	u, p, ok := r.BasicAuth()
	if r.Method != "POST" || r.URL.Path != "/rpc" || !ok || u != "synthetic" || p != "synthetic" || r.Header.Get("surreal-ns") != "propria" || r.Header.Get("surreal-db") != "platform" || r.Header.Get("surreal-auth-ns") != "propria" || r.Header.Get("surreal-auth-db") != "platform" {
		f.t.Error("incorrect HTTP or database-auth boundary")
		w.WriteHeader(400)
		return
	}
	var req rpcRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Method != "query" || len(req.Params) != 2 {
		f.t.Error("invalid RPC request")
		w.WriteHeader(400)
		return
	}
	sql, _ := req.Params[0].(string)
	vars, _ := req.Params[1].(map[string]any)
	encodedBindings := strings.HasPrefix(sql, graphJSONBindingPrefix)
	if encodedBindings {
		encoded, ok := vars["graph_rpc_json"].(string)
		if !ok || json.Unmarshal([]byte(encoded), &vars) != nil {
			f.t.Error("invalid exact JSON bindings")
			w.WriteHeader(400)
			return
		}
		sql = strings.ReplaceAll(strings.TrimPrefix(sql, graphJSONBindingPrefix), "$graph_rpc_vars.", "$")
	}
	respond := func(values ...any) {
		results := []map[string]any{}
		if encodedBindings {
			results = append(results, map[string]any{"status": "OK", "result": nil})
		}
		for _, v := range values {
			results = append(results, map[string]any{"status": "OK", "result": v})
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"result": results})
	}
	switch {
	case sql == "INFO FOR DB;":
		tables := map[string]string{contextGenerationTable: "SCHEMAFULL"}
		for _, k := range contextNodeKinds {
			tables[k] = "SCHEMAFULL"
		}
		for _, k := range contextEdgeKinds {
			tables[k] = "SCHEMAFULL TYPE RELATION"
		}
		respond(map[string]any{"tables": tables})
	case strings.HasPrefix(sql, "INFO FOR TABLE "):
		values := []any{}
		for _, line := range strings.Split(strings.TrimSpace(sql), "\n") {
			table := strings.TrimSuffix(strings.TrimPrefix(line, "INFO FOR TABLE "), ";")
			fields := map[string]string{}
			for name, typ := range graphFields(table) {
				fields[name] = "TYPE " + typ
			}
			values = append(values, map[string]any{"fields": fields})
		}
		respond(values...)
	case strings.HasPrefix(sql, "BEGIN TRANSACTION;"):
		f.writes++
		key := vars["generation_key"].(string)
		if !strings.Contains(sql, "immutable graph generation conflict") || !strings.Contains(sql, "IF $old = NONE") || !strings.HasSuffix(sql, "COMMIT TRANSACTION;") {
			f.t.Error("create-once transaction guard missing")
		}
		if f.rows[key] != nil {
			f.t.Error("existing generation was rewritten")
			w.WriteHeader(409)
			return
		}
		if f.mode != "absent" {
			f.store(vars)
			if f.tamper != nil {
				f.tamper(f.rows[key])
			}
		}
		if f.mode == "unavailable" {
			f.unavailable = true
		}
		if f.cancel != nil {
			f.cancel()
		}
		if f.mode == "timeout" {
			<-r.Context().Done()
			return
		}
		if f.mode != "" {
			// Close the socket without a response after applying (or withholding)
			// the commit, so the real transport sees a lost response.
			conn, _, err := w.(http.Hijacker).Hijack()
			if err != nil {
				f.t.Error(err)
				return
			}
			_ = conn.Close()
			return
		}
		respond(nil)
	case strings.HasPrefix(sql, "SELECT "):
		f.reads++
		if f.unavailable {
			w.WriteHeader(503)
			_, _ = w.Write([]byte("private fixture body"))
			return
		}
		key := vars["generation_key"].(string)
		if strings.HasPrefix(sql, "SELECT * FROM ana_projection_generation ") && f.badGeneration != nil {
			respond(f.badGeneration)
			return
		}
		values := []any{}
		for _, line := range strings.Split(strings.TrimSpace(sql), "\n") {
			_, tail, _ := strings.Cut(line, " FROM ")
			table, _, _ := strings.Cut(tail, " WHERE ")
			rows := f.rows[key][table]
			if rows == nil {
				rows = []graphRow{}
			}
			values = append(values, rows)
		}
		respond(values...)
	default:
		f.t.Errorf("unexpected SQL operation: %.80s", sql)
		w.WriteHeader(400)
	}
}

// writeCount reads fixture write attempts under its lock; it performs no I/O.
func (f *recoveryRPC) writeCount() int { f.mu.Lock(); defer f.mu.Unlock(); return f.writes }

// readCount reads fixture read attempts under its lock; it performs no I/O.
func (f *recoveryRPC) readCount() int { f.mu.Lock(); defer f.mu.Unlock(); return f.reads }

// snapshot returns exact synthetic rows for preservation assertions, without mutations.
// Inputs select generation keys (empty means all); output is JSON bytes; no I/O occurs.
func (f *recoveryRPC) snapshot(keys ...string) []byte {
	f.mu.Lock()
	defer f.mu.Unlock()
	rows := f.rows
	if len(keys) != 0 {
		rows = map[string]map[string][]graphRow{}
		for _, key := range keys {
			rows[key] = f.rows[key]
		}
	}
	raw, _ := json.Marshal(rows)
	return raw
}

// TestContextGraphRecoveryCommittedLostResponse verifies full readback and write-free retry.
// Inputs are two prior synthetic generations plus a new bundle; effects are HTTP
// fixture memory only. Output proves sink behavior, not actual Surreal persistence.
func TestContextGraphRecoveryCommittedLostResponse(t *testing.T) {
	c, f := newRecoveryRPC(t)
	b := graphFormatPacket()
	prior := graphFormatPacket()
	prior.GenerationID = "prior-generation"
	priorKey := f.seed(prior)
	unrelated := graphFormatPacket()
	unrelated.Scope.MatterID = "unrelated-matter"
	unrelatedKey := f.seed(unrelated)
	before := f.snapshot()
	f.mode = "lost"
	r, err := c.ProjectContextGraph(context.Background(), b)
	if err != nil || r.BundleHash != graphBase(b).BundleHash || r.NodeCount != 2 || r.EdgeCount != 1 || !r.Active {
		t.Fatalf("receipt=%+v err=%v", r, err)
	}
	r2, err := c.ProjectContextGraph(context.Background(), b)
	if err != nil || r2 != r || f.writeCount() != 1 || f.readCount() != 5 {
		t.Fatalf("retry=%+v err=%v writes=%d reads=%d", r2, err, f.writeCount(), f.readCount())
	}
	after := f.snapshot(priorKey, unrelatedKey)
	if string(before) != string(after) {
		t.Fatal("prior generation or unrelated sentinel changed")
	}
}

// TestContextGraphRecoveryAbsentCommitAndUnavailableReadback checks unresolved outcomes.
// Inputs are lost responses with absent or unreadable commits; output is assertions.
// Effects are synthetic HTTP only; retry requires fresh readable reconciliation.
func TestContextGraphRecoveryAbsentCommitAndUnavailableReadback(t *testing.T) {
	for _, mode := range []string{"absent", "unavailable"} {
		t.Run(mode, func(t *testing.T) {
			c, f := newRecoveryRPC(t)
			f.mode = mode
			b := graphFormatPacket()
			r, err := c.ProjectContextGraph(context.Background(), b)
			if !errors.Is(err, ErrContextGraphOutcomeUnknown) || r != (ContextGraphReceipt{}) || f.writeCount() != 1 || strings.Contains(err.Error(), "private fixture") {
				t.Fatalf("receipt=%+v err=%v writes=%d", r, err, f.writeCount())
			}
			if mode == "unavailable" {
				if _, err = c.ProjectContextGraph(context.Background(), b); err == nil || f.writeCount() != 1 {
					t.Fatal("blind rewrite while readback unavailable")
				}
			}
			f.mu.Lock()
			f.mode = ""
			f.unavailable = false
			f.mu.Unlock()
			if _, err = c.ProjectContextGraph(context.Background(), b); err != nil {
				t.Fatal(err)
			}
			wantWrites := 1
			if mode == "absent" {
				wantWrites = 2
			}
			if f.writeCount() != wantWrites {
				t.Fatalf("writes=%d want=%d", f.writeCount(), wantWrites)
			}
		})
	}
}

// TestContextGraphRecoveryRejectsConflictsAndTampering checks every independent equality gate.
// Inputs are altered synthetic generations; effects are fixture memory and HTTP.
// Output proves corrupt/inactive/changed generations never yield saved receipts or rewrites.
func TestContextGraphRecoveryRejectsConflictsAndTampering(t *testing.T) {
	cases := map[string]func(map[string][]graphRow){
		"payload": func(rows map[string][]graphRow) {
			rows["ctx_content_unit"][0].PayloadJSON = strings.Replace(rows["ctx_content_unit"][0].PayloadJSON, "format only", "changed body", 1)
		},
		"endpoints":  func(rows map[string][]graphRow) { rows["depends_on"][0].FromRecordRef = "ctx_content_unit:wrong" },
		"count":      func(rows map[string][]graphRow) { rows[contextGenerationTable][0].NodeCount++ },
		"checkpoint": func(rows map[string][]graphRow) { rows[contextGenerationTable][0].CheckpointRef = "wrong" },
		"scope":      func(rows map[string][]graphRow) { rows[contextGenerationTable][0].CaseID = "different-case" },
		"inactive":   func(rows map[string][]graphRow) { rows[contextGenerationTable][0].Active = false },
	}
	for name, tamper := range cases {
		t.Run(name, func(t *testing.T) {
			c, f := newRecoveryRPC(t)
			f.mode = "lost"
			f.tamper = tamper
			b := graphFormatPacket()
			r, err := c.ProjectContextGraph(context.Background(), b)
			if !errors.Is(err, ErrContextGraphOutcomeUnknown) || r != (ContextGraphReceipt{}) {
				t.Fatalf("accepted invalid readback: %+v %v", r, err)
			}
			if _, err = c.ProjectContextGraph(context.Background(), b); err == nil || f.writeCount() != 1 {
				t.Fatal("invalid generation rewritten")
			}
		})
	}
	t.Run("changed expected generation", func(t *testing.T) {
		c, f := newRecoveryRPC(t)
		b := graphFormatPacket()
		f.seed(b)
		b.Nodes[0].Body = "new content at old generation"
		if _, err := c.ProjectContextGraph(context.Background(), b); err == nil || !strings.Contains(err.Error(), "expected graph readback differs") || f.writeCount() != 0 {
			t.Fatalf("conflict=%v writes=%d", err, f.writeCount())
		}
	})
}

// TestContextGraphRecoveryInvalidOrUnavailablePreReadNeverWrites rejects ambiguous absence.
// Inputs are invalid generation responses; effects are local HTTP only. Output is
// zero writes, unlike the valid empty-array case exercised by successful creation.
func TestContextGraphRecoveryInvalidOrUnavailablePreReadNeverWrites(t *testing.T) {
	for _, value := range []any{json.RawMessage("null"), map[string]any{}, []any{map[string]any{}, map[string]any{}}} {
		t.Run(fmt.Sprintf("%s", mustRecoveryJSON(value)), func(t *testing.T) {
			c, f := newRecoveryRPC(t)
			f.badGeneration = value
			if _, err := c.ProjectContextGraph(context.Background(), graphFormatPacket()); err == nil || f.writeCount() != 0 {
				t.Fatalf("invalid read allowed write: %v", err)
			}
		})
	}
	t.Run("unavailable", func(t *testing.T) {
		c, f := newRecoveryRPC(t)
		f.unavailable = true
		if _, err := c.ProjectContextGraph(context.Background(), graphFormatPacket()); err == nil || f.writeCount() != 0 {
			t.Fatalf("unavailable read allowed write: %v", err)
		}
	})
}

// mustRecoveryJSON labels synthetic test cases with their JSON representation.
// Input is fixture data; output is bytes. It has no effects and is test-only.
func mustRecoveryJSON(v any) []byte { raw, _ := json.Marshal(v); return raw }

// TestContextGraphRecoveryCancellationAndTimeout keeps the caller's cancellation bounds.
// Inputs are cancel/deadline/transport-timeout faults after a synthetic commit.
// Output checks unknown receipts followed by write-free reconciliation; effects are local HTTP.
func TestContextGraphRecoveryCancellationAndTimeout(t *testing.T) {
	for _, mode := range []string{"cancel", "deadline", "http-timeout"} {
		t.Run(mode, func(t *testing.T) {
			c, f := newRecoveryRPC(t)
			ctx, cancel := context.WithCancel(context.Background())
			defer cancel()
			if mode == "cancel" {
				f.mode = "lost"
				f.cancel = cancel
			} else {
				f.mode = "timeout"
				if mode == "deadline" {
					var stop context.CancelFunc
					ctx, stop = context.WithTimeout(ctx, 100*time.Millisecond)
					defer stop()
				} else {
					c.http.Timeout = 100 * time.Millisecond
				}
			}
			r, err := c.ProjectContextGraph(ctx, graphFormatPacket())
			if mode == "http-timeout" {
				if err != nil || r.BundleHash == "" {
					t.Fatalf("bounded transport loss was not reconciled: %+v %v", r, err)
				}
			} else if !errors.Is(err, ErrContextGraphOutcomeUnknown) || r != (ContextGraphReceipt{}) || (!errors.Is(err, context.Canceled) && !errors.Is(err, context.DeadlineExceeded)) {
				t.Fatalf("cancellation lost: %+v %v", r, err)
			}
			f.mu.Lock()
			f.mode = ""
			f.cancel = nil
			f.mu.Unlock()
			if _, err = c.ProjectContextGraph(context.Background(), graphFormatPacket()); err != nil || f.writeCount() != 1 {
				t.Fatalf("retry=%v writes=%d", err, f.writeCount())
			}
		})
	}
	t.Run("already canceled", func(t *testing.T) {
		c, f := newRecoveryRPC(t)
		ctx, cancel := context.WithCancel(context.Background())
		cancel()
		if _, err := c.ProjectContextGraph(ctx, graphFormatPacket()); !errors.Is(err, context.Canceled) || f.writeCount() != 0 {
			t.Fatalf("canceled preflight=%v", err)
		}
	})
}
