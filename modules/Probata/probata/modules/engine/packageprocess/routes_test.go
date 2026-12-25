package packageprocess

import (
	"encoding/json"
	"os"
	"path/filepath"
	"sort"
	"testing"

	"github.com/Cursedpotential/probata/engine/activities"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/postgres"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

func keys[V any](m map[string]V) []string {
	out := make([]string, 0, len(m))
	for k := range m {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

// TestRouteTableCoversEveryRetainedTemplateAndEveryRoute checks the one name-mapping table against the engine's
// retained DuckDB templates, the deployed template file, the legacy declared-format mapping and the four routes.
func TestRouteTableCoversEveryRetainedTemplateAndEveryRoute(t *testing.T) {
	engine, err := postgres.DedicatedELTTemplates()
	if err != nil {
		t.Fatal(err)
	}
	deployed := map[string]json.RawMessage{}
	raw, err := os.ReadFile(filepath.Join("..", "..", "..", "deploy", "duckdb-elt", "templates.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &deployed); err != nil {
		t.Fatal(err)
	}
	// sms_xml_threads is the locator-only SMS conversation preview projection,
	// implemented by the dedicated service, not a package extraction route.
	if _, ok := deployed["sms_xml_threads"]; !ok {
		t.Fatal("deployed SMS conversation preview template is missing")
	}
	delete(deployed, "sms_xml_threads")
	if got, want := keys(deployed), keys(engine); len(got) != len(want) {
		t.Fatalf("deployed templates %v differ from the engine's %v", got, want)
	} else {
		for i := range got {
			if got[i] != want[i] {
				t.Fatalf("deployed templates %v differ from the engine's %v", got, want)
			}
		}
	}

	routed := map[string]bool{}
	formats := map[string]bool{}
	routes := map[string]bool{}
	for _, row := range RouteTable() {
		if formats[row.Format] {
			t.Errorf("format %q appears twice in the route table", row.Format)
		}
		formats[row.Format] = true
		routes[row.Route] = true
		switch row.Route {
		case RouteDuckDB:
			if row.Template == "" {
				t.Errorf("duckdb route for %q has no template", row.Format)
			}
			if _, ok := engine[row.Template]; !ok {
				t.Errorf("template %q of %q is not a retained DuckDB template", row.Template, row.Format)
			}
			routed[row.Template] = true
			// The legacy declared-format mapping must name the same template.
			legacy, err := activities.StructuredELTFormatForDeclaredFormat(row.Format)
			if err != nil || string(legacy) != row.Template {
				t.Errorf("legacy mapping of %q = %q (%v), table says %q", row.Format, legacy, err, row.Template)
			}
		case RouteDuckDBNativeRaw:
			if row.Template != row.Format || engine[row.Template] == "" {
				t.Errorf("native raw route %q lacks its exact retained template", row.Format)
			}
			if row.Note == "" {
				t.Errorf("native raw route %q lacks owner approval handoff", row.Format)
			}
			routed[row.Template] = true
		case RouteSBV, RoutePhotoMetadata, RouteDeferred, RouteNeedsParser:
			if row.Template != "" {
				t.Errorf("%s row %q must not name a DuckDB template", row.Route, row.Format)
			}
			if row.Note == "" && (row.Route == RouteDeferred || row.Route == RouteNeedsParser) {
				t.Errorf("%s row %q needs a reason", row.Route, row.Format)
			}
		default:
			t.Errorf("row %q has unknown route %q", row.Format, row.Route)
		}
	}
	bracketed := routeForDetection("messages_transcript", "bracketed_message_transcript_v1")
	if bracketed.Route != RouteDuckDB || bracketed.Template != "bracketed_message_transcript_v1" {
		t.Fatalf("bracketed transcript route = %+v", bracketed)
	}
	routed[bracketed.Template] = true
	for _, exception := range UnroutedTemplates() {
		if exception.Reason == "" {
			t.Errorf("unrouted template %q has no reason", exception.Template)
		}
		if routed[exception.Template] {
			t.Errorf("template %q is both routed and listed as unrouted", exception.Template)
		}
		routed[exception.Template] = true
	}
	for name := range engine {
		if !routed[name] {
			t.Errorf("retained DuckDB template %q is neither routed nor listed as deliberately unrouted", name)
		}
	}
	for name := range routed {
		if _, ok := engine[name]; !ok {
			t.Errorf("table names %q, which is not a retained DuckDB template", name)
		}
	}
	for _, route := range []string{RouteSBV, RouteDuckDB, RouteDuckDBNativeRaw, RoutePhotoMetadata, RouteDeferred, RouteNeedsParser} {
		if !routes[route] {
			t.Errorf("route %q is not used by any table row", route)
		}
	}
}

// TestRouteTableCoversEverySBVFormat requires every SBV importer format to have a row, so none is silently skipped.
func TestRouteTableCoversEverySBVFormat(t *testing.T) {
	for _, format := range parseonly.Formats() {
		if _, ok := RouteFor(format); !ok {
			t.Errorf("SBV format %q has no route table row", format)
		}
	}
	entry, ok := RouteFor("a_format_nobody_knows")
	if ok || entry.Route != RouteNeedsParser || entry.Note == "" {
		t.Fatalf("unknown format must be a visible needs_parser row, got %+v (known=%v)", entry, ok)
	}
}

// expectedSourceKinds is the checked mapping from every routed format to the source kind it registers with. A new
// route-table format fails the coverage test below until it is listed here.
var expectedSourceKinds = map[string]string{
	"smsbackuprestore_sms_xml":    "human_messaging",
	"facebook_messenger_json":     "human_messaging",
	"facebook_messenger_html":     "human_messaging",
	"messages_transcript":         "human_messaging",
	"chatgpt_official_json":       "ai_conversation",
	"claude_ai_export_json":       "ai_conversation",
	"media_image":                 "image",
	"media_video":                 "document",
	"media_audio":                 "document",
	"csv":                         "document",
	"ndjson":                      "document",
	"generic_html_document":       "document",
	"document_txt":                "document",
	"smsbackuprestore_calls_xml":  "human_messaging",
	"imessage_html":               "human_messaging",
	"imessage_txt":                "human_messaging",
	"google_voice_html":           "human_messaging",
	"google_chat_json":            "human_messaging",
	"google_fi_records_tsv":       "document",
	"google_fi_history_csv":       "document",
	"google_photos_comments_json": "document",
	"textnow_html":                "human_messaging",
	"chat_chatgpt_md":             "ai_conversation",
	"chat_claude_md":              "ai_conversation",
	"chat_gemini_md":              "ai_conversation",
	"json":                        "document",
	"xml":                         "document",
	"document_pdf":                "document",
	"document_docx":               "document",
	"archive":                     "document",
	"binary":                      "document",
	"email_eml":                   "human_messaging",
	"email_mbox":                  "human_messaging",
	"empty":                       "document",
}

// TestSourceKindForCoversEveryDetectedFormat checks the mapping for each row of the route table, that only Intake
// source kinds are produced, and that re-applying ApplySourceKind with the derived kind never downgrades a route the
// table chose (the guards hold, and SMS keeps SBV).
func TestSourceKindForCoversEveryDetectedFormat(t *testing.T) {
	allowed := map[string]bool{"ai_conversation": true, "human_messaging": true, "document": true, "image": true, "geodata": true}
	seen := map[string]bool{}
	for _, row := range RouteTable() {
		seen[row.Format] = true
		want, listed := expectedSourceKinds[row.Format]
		if !listed {
			t.Errorf("format %q has no expected source kind; add it to expectedSourceKinds", row.Format)
			continue
		}
		detection := finish(Detection{DetectedFormat: row.Format})
		got := SourceKindFor(detection)
		if got != want || !allowed[got] {
			t.Errorf("format %q: source kind %q, want %q", row.Format, got, want)
		}
		if after := ApplySourceKind(detection, got); after.Route != detection.Route || after.Template != detection.Template {
			t.Errorf("format %q: route %s/%s was downgraded to %s/%s by its own derived kind", row.Format, detection.Route, detection.Template, after.Route, after.Template)
		}
	}
	for format := range expectedSourceKinds {
		if !seen[format] {
			t.Errorf("expected source kind for %q, which is not in the route table", format)
		}
	}
	if got := SourceKindFor(Detection{DetectedFormat: "a-future-format"}); got != "document" {
		t.Errorf("an unknown format must be a document, got %q", got)
	}
}

// TestSBVRoutesAreExactlyTheStreamingFormats requires the formats routed to SBV and the formats the SBV Extract
// Activity parses to be the same set, so no format is routed to an Activity that refuses it and no streaming format
// sits unrouted. Byline: Claude Code Â· Opus 5.5 Â· 2026-11-21 (task sbvroutes).
func TestSBVRoutesAreExactlyTheStreamingFormats(t *testing.T) {
	routed := map[string]bool{}
	for _, row := range RouteTable() {
		if row.Route == RouteSBV {
			routed[row.Format] = true
		}
	}
	streaming := map[string]bool{}
	for _, format := range sbvadapter.StreamingFormats() {
		streaming[format] = true
		if !routed[format] {
			t.Errorf("SBV streaming format %q is not routed to sbv", format)
		}
	}
	for format := range routed {
		if !streaming[format] {
			t.Errorf("format %q is routed to sbv but the SBV Extract Activity does not parse it", format)
		}
		if SourceKindFor(Detection{DetectedFormat: format}) != "human_messaging" {
			t.Errorf("SBV-routed format %q must register as human_messaging", format)
		}
	}
}
