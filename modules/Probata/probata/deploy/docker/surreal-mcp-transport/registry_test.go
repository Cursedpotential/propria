package main

import (
	"os"
	"testing"
)

const mixedRegistryJSON = `[
	{"id":"primary","kind":"database","upstream_url":"https://surreal-primary.example/mcp","default_ns":"analysis","default_db":"main"},
	{"id":"cloud","kind":"cloud","upstream_url":"https://surreal-cloud.example/mcp","default_ns":"probata","default_db":"docs"},
	{"id":"mem","kind":"memory","upstream_url":"https://surreal-memory.example/mcp","memory_context":"shared-graph"}
]`

func TestLoadRegistryMixedKindsLoadsWithoutXORFailure(t *testing.T) {
	t.Setenv("SURREAL_INSTANCES_JSON", mixedRegistryJSON)

	reg, err := LoadRegistry()
	if err != nil {
		t.Fatalf("LoadRegistry() failed: %v (database and memory instances must load in one registry)", err)
	}
	got := reg.List()
	if len(got) != 3 {
		t.Fatalf("expected 3 instances, got %d", len(got))
	}
	byID := map[string]*Instance{}
	for _, inst := range got {
		byID[inst.ID] = inst
	}
	if byID["primary"].Kind != KindDatabase || byID["primary"].DefaultNS != "analysis" || byID["primary"].DefaultDB != "main" {
		t.Errorf("primary instance mismatch: %+v", byID["primary"])
	}
	if byID["cloud"].Kind != KindCloud || byID["cloud"].DefaultDB != "docs" {
		t.Errorf("cloud instance mismatch: %+v", byID["cloud"])
	}
	if byID["mem"].Kind != KindMemory || byID["mem"].MemoryContext != "shared-graph" {
		t.Errorf("memory instance mismatch: %+v", byID["mem"])
	}
	if !byID["mem"].IsMemoryKind() || byID["primary"].IsDatabaseKind() != true {
		t.Errorf("kind classifiers wrong")
	}
}

func TestLoadRegistryRejects(t *testing.T) {
	cases := []struct {
		name string
		json string
	}{
		{"empty registry", "[]"},
		{"duplicate instance id", `[{"id":"a","kind":"database","upstream_url":"https://x/mcp"},{"id":"a","kind":"database","upstream_url":"https://x/mcp"}]`},
		{"unknown kind", `[{"id":"a","kind":"queue","upstream_url":"https://x/mcp"}]`},
		{"non-https upstream", `[{"id":"a","kind":"database","upstream_url":"ftp://x/mcp"}]`},
		{"upstream with embedded credentials", `[{"id":"a","kind":"database","upstream_url":"https://user:pass@x/mcp"}]`},
		{"memory instance without context", `[{"id":"a","kind":"memory","upstream_url":"https://x/mcp"}]`},
		{"invalid json", `{not json}`},
		{"not an array", `"string"`},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			t.Setenv("SURREAL_INSTANCES_JSON", tc.json)
			if _, err := LoadRegistry(); err == nil {
				t.Errorf("expected LoadRegistry() to reject %q", tc.name)
			}
		})
	}
}

func TestLoadRegistryFromFile(t *testing.T) {
	t.Setenv("SURREAL_INSTANCES_JSON", "")
	file := t.TempDir() + "/instances.json"
	if err := os.WriteFile(file, []byte(mixedRegistryJSON), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("SURREAL_INSTANCES_FILE", file)

	reg, err := LoadRegistry()
	if err != nil {
		t.Fatalf("LoadRegistry() from file failed: %v", err)
	}
	if len(reg.List()) != 3 {
		t.Fatalf("expected 3 instances from file, got %d", len(reg.List()))
	}
}

func TestRegistryGet(t *testing.T) {
	t.Setenv("SURREAL_INSTANCES_JSON", mixedRegistryJSON)
	reg, err := LoadRegistry()
	if err != nil {
		t.Fatal(err)
	}
	inst, ok := reg.Get("cloud")
	if !ok || inst.ID != "cloud" || inst.UpstreamURL != "https://surreal-cloud.example/mcp" {
		t.Errorf("Get(cloud) = %v, %v", inst, ok)
	}
	if _, ok := reg.Get("nope"); ok {
		t.Error("Get(nope) should not be found")
	}
}
