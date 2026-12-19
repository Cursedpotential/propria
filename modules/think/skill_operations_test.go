package main

import (
	"strings"
	"testing"
)

func TestShortlistAndLookup(t *testing.T) {
	ops := map[string]codeOperation{}
	addSkillOperations(ops)
	list := func(query string) []map[string]string {
		t.Helper()
		out, err := ops["think_methods"].run(map[string]any{"query": query})
		if err != nil {
			t.Fatal(err)
		}
		return out["methods"].([]map[string]string)
	}
	for _, q := range []string{"", " Core "} {
		core := list(q)
		if len(core) != 30 {
			t.Fatalf("core count %d", len(core))
		}
		for _, m := range core {
			if m["group"] != "core" || m["family"] == "workflows" {
				t.Fatal(m)
			}
		}
	}
	if len(list("Workflows")) != 6 || len(list("all")) != 90 {
		t.Fatal("lost workflows or legacy methods")
	}
	for _, term := range []string{"graph thinking", "second order", "monte carlo"} {
		if len(list(term)) == 0 {
			t.Fatalf("no match for %q", term)
		}
	}
	all := list("all")
	for id := range bundledSkills {
		all = append(all, map[string]string{"id": id})
	}
	for _, m := range all {
		out, err := ops["think_skill"].run(map[string]any{"name": m["id"]})
		if err != nil || strings.TrimSpace(out["instructions"].(string)) == "" {
			t.Fatalf("missing %s: %v", m["id"], err)
		}
	}
}
