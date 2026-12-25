package smsraw

import (
	"context"
	"encoding/json"
	"os"
	"strings"
	"testing"

	"github.com/lowcarbdev/sbv/pkg/rawcopy"
)

// Opt-in fixture only. The designated remote test builder starts an
// isolated memory server on this loopback port with synthetic credentials.
// Do not point this test at a deployed database.
func TestNativeRawReplayAndCollisionFixture(t *testing.T) {
	if os.Getenv("PROPRIA_NATIVE_REPLAY_FIXTURE") != "1" {
		t.Skip("requires isolated SurrealDB memory fixture")
	}
	ctx := context.Background()
	s := &Service{session: &analysisSession{target: rawcopy.Target{
		URL: "ws://127.0.0.1:18424/rpc", Namespace: "fixture_native_raw", Database: "fixture_native_raw", User: "fixture", Pass: "fixture",
	}}}
	defer s.session.close(nil)
	table := "fixture_google_fi_usage_raw"
	if _, err := s.query(ctx, "DEFINE TABLE "+table+" SCHEMALESS"); err != nil {
		t.Fatal(err)
	}
	n := NativeInput{Format: formatGoogleFiHistory, SHA256: "fixture-source"}
	r := ProcessRequest{SourceID: "fixture-source-id", VersionID: "fixture-version1"}
	fields := map[string]any{"record_kind": "object", "event_type": "call", "direction": "inbound",
		"raw_timestamp": "fixture source", "occurred_at": "2026-01-01T00:00:00Z", "time_precision": "minute",
		"usage_type": "Incoming call", "message_body_available": false, "remote_phone_as_recorded": "Unknown"}
	source := map[string]any{"Phone #": "Unknown", "Type": "Incoming call"}
	project := func() map[string]any {
		row, err := structuredNativeRow(n, r, "fixture-source", "fixture-template", 1, structuredFixture(t, n.Format, 1, source, fields))
		if err != nil {
			t.Fatal(err)
		}
		return row
	}
	write := func(row map[string]any, run string) (int, error) {
		raw, err := json.Marshal(row)
		if err != nil {
			t.Fatal(err)
		}
		return s.writeNative(ctx, json.NewDecoder(strings.NewReader(string(raw))), table, run, "")
	}
	if added, err := write(project(), "fixture-run1"); err != nil || added != 1 {
		t.Fatalf("initial insert %d %v", added, err)
	}
	r.VersionID = "fixture-version2"
	if added, err := write(project(), "fixture-run2"); err != nil || added != 0 {
		t.Fatalf("identical byte source replay %d %v", added, err)
	}
	fields["direction"] = "outbound"
	if _, err := write(project(), "fixture-run3"); err == nil {
		t.Fatal("changed projection was silently attached to existing raw source ordinal")
	}
	read, err := s.query(ctx, "SELECT run,runs,source_b2_version_id,direction FROM "+table)
	if err != nil || len(read) != 1 {
		t.Fatalf("readback failed: %v", err)
	}
	var got []struct {
		Run       string   `json:"run"`
		Runs      []string `json:"runs"`
		Version   string   `json:"source_b2_version_id"`
		Direction string   `json:"direction"`
	}
	if err := json.Unmarshal(read[0], &got); err != nil || len(got) != 1 {
		t.Fatalf("wrong row count: %s %v", read[0], err)
	}
	if got[0].Run != "fixture-run1" || len(got[0].Runs) != 2 || got[0].Version != "fixture-version1" || got[0].Direction != "inbound" {
		t.Fatalf("collision changed authoritative source or run references: %+v", got)
	}
}
