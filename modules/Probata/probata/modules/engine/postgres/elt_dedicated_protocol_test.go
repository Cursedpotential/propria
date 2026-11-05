package postgres

import (
	"encoding/json"
	"testing"
)

func TestDedicatedStructuredRowPreservesNativeFields(t *testing.T) {
	input := map[string]any{"stored_bytes": "\noriginal Ω\r\n", "native_fields": `{"body":"all fields","nested":{"x":1}}`, "native_metadata": `{"duckdb_template":"chatgpt_json_array_v2","node_id":"n","source_locator":{"pointer":"/a"}}`, "record_status": "pending", "status_reason": "retained reason"}
	raw, _ := json.Marshal(input)
	row, err := decodeDedicatedStructuredRow(raw, true)
	if err != nil {
		t.Fatal(err)
	}
	if string(row.StoredBytes) != input["stored_bytes"] || string(row.NativeFields) != input["native_fields"] || string(row.NativeMetadata) != input["native_metadata"] || string(row.RecordStatus) != "pending" || row.StatusReason != "retained reason" {
		t.Fatalf("native fields changed: %#v", row)
	}
	delete(input, "record_status")
	raw, _ = json.Marshal(input)
	if _, err := decodeDedicatedStructuredRow(raw, true); err == nil {
		t.Fatal("missing native status accepted")
	}
}
func TestDedicatedTemplateManifestPreservesLegacyAndNativePins(t *testing.T) {
	templates, err := DedicatedELTTemplates()
	if err != nil {
		t.Fatal(err)
	}
	if len(templates) != 12 {
		t.Fatalf("templates=%d", len(templates))
	}
	if templates[string(legacyChatGPTQueryFormat)] == templates["chatgpt_json_array"] {
		t.Fatal("legacy and native template pins collapsed")
	}
	bracketed := templates["bracketed_message_transcript_v1"]
	if bracketed == "" || bracketed == templates["imessage_text"] {
		t.Fatal("bracketed and legacy transcript template pins collapsed")
	}
}
