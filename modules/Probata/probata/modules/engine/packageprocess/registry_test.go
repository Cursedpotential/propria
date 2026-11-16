package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1: the tracked format registry loads and agrees with routing).

import (
	"context"
	"encoding/json"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

func trackedRegistry(t *testing.T) *FormatRegistry {
	t.Helper()
	registry, err := LoadFormatRegistry(filepath.Join("..", "..", "..", "registry", "formats.yaml"))
	if err != nil {
		t.Fatal(err)
	}
	return registry
}

func TestTrackedRegistryLoadsAndAgreesWithTheRoutingTable(t *testing.T) {
	registry := trackedRegistry(t)
	if len(registry.Version) != 16 || registry.Len() < len(routeTable) {
		t.Fatalf("registry version %q with %d formats", registry.Version, registry.Len())
	}
	for _, row := range routeTable {
		entry, ok := registry.Lookup(row.Format)
		if !ok || entry.EngineRoute() != row.Route || entry.Template != row.Template {
			t.Fatalf("%s: registry %+v vs table %+v", row.Format, entry, row)
		}
	}
	// Old names are aliases, never renames (E1 §2g).
	if entry, ok := registry.Lookup("chatgpt_native_json"); !ok || entry.ID != "chatgpt_official_json" {
		t.Fatalf("alias chatgpt_native_json -> %+v", entry)
	}
	if entry, _ := registry.Lookup("media_image"); entry.EngineRoute() != RouteDeferred {
		t.Fatalf("registry deferred must map to %s", RouteDeferred)
	}
}

func TestRegistryFailsLoudly(t *testing.T) {
	cases := map[string]string{
		"unknown route":    "formats:\n  - id: csv\n    route: maybe\n    source_type: document\n",
		"duckdb template":  "formats:\n  - id: csv\n    route: duckdb\n    source_type: document\n",
		"missing detector": "formats:\n  - id: csv\n    route: duckdb\n    template: csv\n    source_type: document\n",
		"empty":            "formats: []\n",
	}
	for name, raw := range cases {
		if _, err := ParseFormatRegistry([]byte(raw)); err == nil {
			t.Fatalf("%s: accepted", name)
		}
	}
	if _, err := LoadFormatRegistry(""); err == nil || !strings.Contains(err.Error(), FormatRegistryEnv) {
		t.Fatalf("unset registry path: %v", err)
	}
}

func TestBindingsNameTheMissingSetting(t *testing.T) {
	if _, err := (&Activities{}).ProcessBindings(context.Background(), BindingsRequest{}); err == nil || !strings.Contains(err.Error(), FormatRegistryEnv) {
		t.Fatalf("no registry: %v", err)
	}
	a := &Activities{Registry: trackedRegistry(t), PlatformStore: "propria"}
	if _, err := a.ProcessBindings(context.Background(), BindingsRequest{}); err == nil || !strings.Contains(err.Error(), PlatformStoreEnv) {
		t.Fatalf("malformed store: %v", err)
	}
	a.PlatformStore = "propria/platform"
	got, err := a.ProcessBindings(context.Background(), BindingsRequest{})
	if err != nil || got.PlatformStore != "propria/platform" || got.RegistryVersion != a.Registry.Version || got.BrainStagesEnabled {
		t.Fatalf("bindings %+v %v", got, err)
	}
}

func TestRegistryDetectRefusesAChangedRegistry(t *testing.T) {
	a := &Activities{Registry: trackedRegistry(t)}
	_, err := a.DetectMemberFromRegistry(context.Background(), RegistryDetectRequest{RegistryVersion: "something-else"})
	if err == nil || !strings.Contains(err.Error(), "changed since the run started") {
		t.Fatalf("changed registry: %v", err)
	}
}

func TestMetadataProposalListsEveryP1FieldWithItsSource(t *testing.T) {
	proposal, err := (&Activities{}).ProposeFileMetadata(context.Background(), MetadataProposalRequest{FileKey: "f1", PackageID: "pkg", SourceType: "document"})
	if err != nil || proposal.Revision != 1 || len(proposal.Fields) != 16 {
		t.Fatalf("proposal %+v %v", proposal, err)
	}
	for _, field := range proposal.Fields {
		if field.Source == "" || field.Field == "route" || field.Field == "parser" || field.Field == "format" {
			t.Fatalf("field %+v", field)
		}
	}
}

func TestMessageRecordFromBothParsers(t *testing.T) {
	when := time.Date(2025, 2, 18, 2, 59, 55, 0, time.UTC)
	record := parseonly.Record{Status: parseonly.StatusParsed, Kind: "mms", SourcePos: "element:2", Sender: "+18102689630", Content: "see you at six", OccurredAt: &when,
		Recipients: []parseonly.Recipient{{Identity: "+15551234567"}},
		Attachments: []parseonly.Attachment{{AttachmentOrdinal: 0, ParentSourcePos: "element:2", OriginalName: "photo.png", MIME: "image/png", ByteCount: 9,
			DigestSHA256: strings.Repeat("a", 64), Locator: parseonly.ArtifactLocator{URI: "b2://bucket/key"}}}}
	sbvMessage, err := MessageFromSBV("smsbackuprestore_xml", 1, record, func(pos string, ordinal uint64) (string, bool) {
		return "sms-20250218025955.attachments/element-2/photo.png", pos == "element:2" && ordinal == 0
	})
	if err != nil || sbvMessage.Kind != "message" || sbvMessage.Parser != "sbv" || len(sbvMessage.Attachments) != 1 ||
		sbvMessage.Attachments[0].RelativePath != "sms-20250218025955.attachments/element-2/photo.png" || sbvMessage.Recipients[0] != "+15551234567" {
		t.Fatalf("SBV message %+v %v", sbvMessage, err)
	}
	content, role := "hello", "user"
	row := DuckDBContextRow{NativeID: "/@duckdb/records/0", Ordinal: 0, Kind: "duckdb.message", Content: &content, Role: &role,
		Native: json.RawMessage(`{"fields":{"sender":"Steffon Gordon","conversation_id":"c1","attachments":["photos/1.jpg"]}}`)}
	duck, err := MessageFromDuckDB("facebook_messenger_json", row)
	if err != nil || duck.Kind != "message" || duck.Sender != "Steffon Gordon" || duck.ConversationID != "c1" || len(duck.Attachments) != 1 || duck.SpeakerRole != "user" {
		t.Fatalf("DuckDB message %+v %v", duck, err)
	}
	for _, message := range []MessageRecord{sbvMessage, duck} {
		raw, _ := json.Marshal(message)
		var shape map[string]json.RawMessage
		_ = json.Unmarshal(raw, &shape)
		for _, required := range []string{"schema_version", "source_format", "parser", "native_id", "ordinal", "kind", "status", "body", "occurred_at", "attachments", "native"} {
			if _, ok := shape[required]; !ok {
				t.Fatalf("%s lacks %s: %s", message.Parser, required, raw)
			}
		}
	}
}
