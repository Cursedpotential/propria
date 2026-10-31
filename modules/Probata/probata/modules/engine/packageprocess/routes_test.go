package packageprocess

import (
	"encoding/json"
	"os"
	"path/filepath"
	"sort"
	"testing"

	"github.com/Cursedpotential/probata/engine/activities"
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
		case RouteSBV, RouteDeferred, RouteNeedsParser:
			if row.Template != "" {
				t.Errorf("%s row %q must not name a DuckDB template", row.Route, row.Format)
			}
			if row.Note == "" && row.Route != RouteSBV {
				t.Errorf("%s row %q needs a reason", row.Route, row.Format)
			}
		default:
			t.Errorf("row %q has unknown route %q", row.Format, row.Route)
		}
	}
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
	for _, route := range []string{RouteSBV, RouteDuckDB, RouteDeferred, RouteNeedsParser} {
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
