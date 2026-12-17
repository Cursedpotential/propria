// Active storage scope applies to source coordinates, not historical text.
package libraryvalidation

import (
	"encoding/json"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"net/url"
	"strings"
)

func activeReference(ref string) bool {
	scheme, bucket, err := objectstores.RequirePrimary()
	if err != nil {
		return false
	}
	u, err := url.Parse(ref)
	return err == nil && u.Scheme == scheme && u.Host == bucket && u.Path != "" && u.User == nil && u.Fragment == ""
}

// retiredSource detects retired provider coordinates in current source fields while preserving personal text and migration history.
// Inputs: unchanged shared source fields; outputs: blocked-provider indication. Effects: none; never rewrites records or falls back.
// Choose before official fetch or currency approval; only active coordinate fields/containers are interpreted as storage references.
func retiredSource(fields map[string]json.RawMessage) bool {
	for key, raw := range fields {
		if !storageCoordinate(key) {
			continue
		}
		var value any
		if json.Unmarshal(raw, &value) == nil && retiredStorage(value, strings.ToLower(key)) {
			return true
		}
	}
	return false
}

// storageCoordinate identifies active source coordinates, excluding historical/audit records and free-text bodies.
// Inputs: field name; outputs: coordinate membership; effects: none.
func storageCoordinate(key string) bool {
	key = strings.ToLower(key)
	for _, prefix := range []string{"legacy_", "historical_", "migration_", "retired_"} {
		if strings.HasPrefix(key, prefix) {
			return false
		}
	}
	if strings.HasSuffix(key, "_ref") || strings.HasSuffix(key, "_uri") || strings.HasSuffix(key, "_url") {
		return true
	}
	switch key {
	case "url", "uri", "ref", "locator", "source_locator", "source", "storage", "object_storage", "artifact", "provider", "scheme", "store", "endpoint":
		return true
	}
	return false
}

// retiredStorage checks explicit R2 schemes/endpoints inside admitted coordinates and skips migration/history subtrees.
// Inputs: decoded coordinate value/name; outputs: retired provider use; effects: none.
func retiredStorage(value any, key string) bool {
	switch item := value.(type) {
	case string:
		text := strings.ToLower(strings.TrimSpace(item))
		if (key == "provider" || key == "scheme" || key == "store") && (text == "b2" || text == "backblaze" || text == "r2" || text == "cloudflare_r2") {
			return true
		}
		u, err := url.Parse(text)
		if err != nil {
			return false
		}
		for _, component := range strings.Split(u.Hostname(), ".") {
			if component == "backblazeb2" {
				return true
			}
		}
		if u.Scheme == "b2" {
			return true
		}
		return err == nil && (u.Scheme == "r2" || u.Hostname() == "r2.cloudflarestorage.com" || strings.HasSuffix(u.Hostname(), ".r2.cloudflarestorage.com"))
	case map[string]any:
		for child, nested := range item {
			if storageCoordinate(child) && retiredStorage(nested, strings.ToLower(child)) {
				return true
			}
		}
	case []any:
		for _, nested := range item {
			if retiredStorage(nested, key) {
				return true
			}
		}
	}
	return false
}
