package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1: the format registry, read at worker start).

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"sort"
	"strings"

	"gopkg.in/yaml.v3"
)

// FormatRegistryEnv names the setting that points the Go worker at the tracked format registry
// (modules/Probata/probata/registry/formats.yaml, copied into the worker image).
const FormatRegistryEnv = "FORMAT_REGISTRY_FILE"

// Registry route values as the data file spells them (E1 §2g). The progress contract keeps the engine constants;
// registry "deferred" is the engine's deferred_embedded_material.
const (
	registryRouteSBV             = "sbv"
	registryRouteDuckDB          = "duckdb"
	registryRouteDuckDBNativeRaw = "duckdb_native_raw"
	registryRoutePhoto           = "photo_metadata"
	registryRouteDeferred        = "deferred"
	registryRouteNeedsParser     = "needs_parser"
)

// RegistryFormat is one entry of the format registry.
// Inputs: one `formats[]` element of formats.yaml. Outputs: the format's route, template and source type.
// Effects: none. Aliases are other names for the same format; they never rename it (E1 §2g).
type RegistryFormat struct {
	ID         string `yaml:"id" json:"id"`
	Route      string `yaml:"route" json:"route"`
	Template   string `yaml:"template,omitempty" json:"template,omitempty"`
	Adapter    string `yaml:"adapter,omitempty" json:"adapter,omitempty"`
	SourceType string `yaml:"source_type" json:"source_type"`
	Note       string `yaml:"note,omitempty" json:"note,omitempty"`
	Aliases    []struct {
		Alias string `yaml:"alias" json:"alias"`
	} `yaml:"aliases,omitempty" json:"-"`
}

// EngineRoute converts the registry's route spelling into the engine's progress-contract route.
// Inputs: none. Outputs: sbv, duckdb, deferred_embedded_material or needs_parser. Effects: none.
func (f RegistryFormat) EngineRoute() string {
	switch f.Route {
	case registryRouteSBV:
		return RouteSBV
	case registryRouteDuckDB:
		return RouteDuckDB
	case registryRouteDuckDBNativeRaw:
		return RouteDuckDBNativeRaw
	case registryRoutePhoto:
		return RoutePhotoMetadata
	case registryRouteDeferred:
		return RouteDeferred
	}
	return RouteNeedsParser
}

// FormatRegistry is the loaded, validated registry.
// Inputs: LoadFormatRegistry. Outputs: lookups by format ID or alias, and the registry version.
// Effects: none after loading. Version is the first 16 hex characters of the SHA-256 of the file's bytes, so a
// run pins exactly the bytes it routed with (E1 §2e: the registry version is an input pinned at start).
type FormatRegistry struct {
	Version string
	formats map[string]RegistryFormat
	aliases map[string]string
}

type registryFile struct {
	Formats []RegistryFormat `yaml:"formats"`
}

// LoadFormatRegistry reads and validates the format registry at path.
// Inputs: the file path (FORMAT_REGISTRY_FILE). Outputs: the registry, or an error naming exactly what is wrong.
// Effects: one file read. It fails loudly on: an unreadable or empty file; a route outside sbv | duckdb | deferred |
// needs_parser; a duckdb entry without a template; a duplicated ID or alias; any format the byte detectors can emit
// (the routing table) that the registry does not list; and any format whose registry route or template differs
// from the engine's routing table. The last check keeps `duckdb:<template>` stable, because the template feeds
// GenerationID and a silent change would orphan kept generations (E1 §2g alias rule). Choose it once, at worker
// start; workflow code never reads the registry.
func LoadFormatRegistry(path string) (*FormatRegistry, error) {
	if strings.TrimSpace(path) == "" {
		return nil, errors.New("format registry not configured: set " + FormatRegistryEnv + " to the tracked registry/formats.yaml")
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("format registry %s unreadable: %w", path, err)
	}
	return ParseFormatRegistry(raw)
}

// ParseFormatRegistry validates registry bytes; LoadFormatRegistry's checks without the file read.
// Inputs: the YAML bytes. Outputs: the registry or the first problem found. Effects: none.
func ParseFormatRegistry(raw []byte) (*FormatRegistry, error) {
	var file registryFile
	if err := yaml.Unmarshal(raw, &file); err != nil {
		return nil, fmt.Errorf("format registry is not valid YAML: %w", err)
	}
	if len(file.Formats) == 0 {
		return nil, errors.New("format registry lists no formats")
	}
	sum := sha256.Sum256(raw)
	registry := &FormatRegistry{Version: hex.EncodeToString(sum[:])[:16], formats: map[string]RegistryFormat{}, aliases: map[string]string{}}
	seen := map[string]bool{}
	for _, entry := range file.Formats {
		id := strings.TrimSpace(entry.ID)
		if id == "" {
			return nil, errors.New("format registry has an entry without an id")
		}
		switch entry.Route {
		case registryRouteSBV, registryRouteDuckDB, registryRouteDuckDBNativeRaw, registryRoutePhoto, registryRouteDeferred, registryRouteNeedsParser:
		default:
			return nil, fmt.Errorf("format registry entry %q has unknown route %q (allowed: sbv, duckdb, deferred, needs_parser)", id, entry.Route)
		}
		if (entry.Route == registryRouteDuckDB || entry.Route == registryRouteDuckDBNativeRaw) && strings.TrimSpace(entry.Template) == "" {
			return nil, fmt.Errorf("format registry entry %q routes to duckdb without a template", id)
		}
		if seen[id] {
			return nil, fmt.Errorf("format registry lists %q twice", id)
		}
		seen[id] = true
		registry.formats[id] = entry
		for _, alias := range entry.Aliases {
			name := strings.TrimSpace(alias.Alias)
			if name == "" {
				continue
			}
			if seen[name] {
				return nil, fmt.Errorf("format registry alias %q is already an id or alias", name)
			}
			seen[name] = true
			registry.aliases[name] = id
		}
	}
	var problems []string
	for _, row := range routeTable {
		entry, ok := registry.formats[row.Format]
		if !ok {
			problems = append(problems, fmt.Sprintf("detector format %q is not in the registry", row.Format))
			continue
		}
		if entry.EngineRoute() != row.Route || entry.Template != row.Template {
			problems = append(problems, fmt.Sprintf("format %q: registry says %s/%q, engine routing table says %s/%q", row.Format, entry.EngineRoute(), entry.Template, row.Route, row.Template))
		}
	}
	if len(problems) > 0 {
		sort.Strings(problems)
		return nil, errors.New("format registry and engine routing disagree: " + strings.Join(problems, "; "))
	}
	return registry, nil
}

// Lookup resolves a format ID or alias to its registry entry.
// Inputs: a detected format ID or an alias (for example Container Studio's chatgpt_native_json). Outputs: the entry
// and true, or false when the registry does not know the name. Effects: none.
func (r *FormatRegistry) Lookup(name string) (RegistryFormat, bool) {
	if r == nil {
		return RegistryFormat{}, false
	}
	if entry, ok := r.formats[name]; ok {
		return entry, true
	}
	if id, ok := r.aliases[name]; ok {
		return r.formats[id], true
	}
	return RegistryFormat{}, false
}

// Len returns how many formats the registry lists.
// Inputs: none. Outputs: the count. Effects: none.
func (r *FormatRegistry) Len() int {
	if r == nil {
		return 0
	}
	return len(r.formats)
}
