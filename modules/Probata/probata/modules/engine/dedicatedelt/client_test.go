package dedicatedelt

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"strings"
	"testing"
)

func protocolStream(body string) *Stream {
	source := sha256.New()
	source.Write([]byte("original"))
	return &Stream{decoder: json.NewDecoder(strings.NewReader(body)), body: io.NopCloser(strings.NewReader("")), source: source, template: "csv", templateHash: TemplateHash("retained SQL")}
}
func terminalFrame(t *testing.T, changes map[string]any) string {
	t.Helper()
	sum := sha256.Sum256([]byte("original"))
	f := map[string]any{"complete": true, "count": 1, "duckdb_version": "2.0.0", "template": "csv", "template_sha256": TemplateHash("retained SQL"), "source_sha256": hex.EncodeToString(sum[:]), "columns": []string{"stored_bytes", "native_fields", "native_metadata"}}
	for k, v := range changes {
		f[k] = v
	}
	raw, err := json.Marshal(f)
	if err != nil {
		t.Fatal(err)
	}
	return string(raw) + "\n"
}

const protocolRecord = `{"record":{"stored_bytes":"raw\nsource","native_fields":"{\"body\":\"preserved\"}","native_metadata":"{\"duckdb_template\":\"csv_v1\"}"}}` + "\n"

func TestProtocolRequiresVerifiedCompleteness(t *testing.T) {
	tests := map[string]string{"missing": "", "failed": terminalFrame(t, map[string]any{"complete": false}), "count": terminalFrame(t, map[string]any{"count": 2}), "version": terminalFrame(t, map[string]any{"duckdb_version": "other"}), "template": terminalFrame(t, map[string]any{"template": "ndjson"}), "sqlhash": terminalFrame(t, map[string]any{"template_sha256": TemplateHash("other")}), "sourcehash": terminalFrame(t, map[string]any{"source_sha256": "other"}), "columns": terminalFrame(t, map[string]any{"columns": []string{"stored_bytes"}}), "trailing": terminalFrame(t, nil) + "{}"}
	for name, ending := range tests {
		t.Run(name, func(t *testing.T) {
			s := protocolStream(protocolRecord + ending)
			if _, err := s.Next(context.Background()); err != nil {
				t.Fatal(err)
			}
			if _, err := s.Next(context.Background()); err == nil || err == io.EOF {
				t.Fatalf("invalid stream succeeded: %v", err)
			}
		})
	}
}
func TestProtocolPreservesRecordAndVerifiedEOF(t *testing.T) {
	s := protocolStream(protocolRecord + terminalFrame(t, nil))
	raw, err := s.Next(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	var record map[string]string
	if err := json.Unmarshal(raw, &record); err != nil {
		t.Fatal(err)
	}
	if record["stored_bytes"] != "raw\nsource" || record["native_fields"] != `{"body":"preserved"}` {
		t.Fatalf("record changed: %s", raw)
	}
	if _, err = s.Next(context.Background()); err != io.EOF {
		t.Fatalf("completion failed: %v", err)
	}
}
func TestTemplateHashNormalizesOnlyLineEndings(t *testing.T) {
	if TemplateHash("a\r\nb") != TemplateHash("a\nb") {
		t.Fatal("checkout newline affected hash")
	}
	if TemplateHash("a\nb") == TemplateHash("a\nb ") {
		t.Fatal("SQL content difference hidden")
	}
}
