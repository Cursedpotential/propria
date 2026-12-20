package main

import (
	"os"
	"strings"
	"testing"
)

func auxOps(t *testing.T) map[string]codeOperation {
	t.Helper()
	ops := map[string]codeOperation{}
	addSkillOperations(ops)
	addAuxOperation(ops)
	return ops
}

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

func TestAuxAssistRegisteredCodeOnly(t *testing.T) {
	ops := auxOps(t)
	op, ok := ops["think.aux_assist"]
	if !ok {
		t.Fatal("think.aux_assist not registered")
	}
	if !op.CodeOnly {
		t.Fatal("aux_assist must be code-mode only (buried, not a top-level MCP tool)")
	}
	if !op.ReadOnly {
		t.Fatal("aux_assist must be read-only")
	}
	if op.Input == nil {
		t.Fatal("aux_assist must have an input schema")
	}
	// Required field present, prompt not required to be set for validation of shape.
	if err := op.validate(map[string]any{}); err == nil {
		t.Fatal("aux_assist should reject an empty prompt")
	}
}

func TestAuxAssistDisabledWhenEnvUnset(t *testing.T) {
	// Hereditary: the test process never sets THINK_AUX_* so the lazy client
	// initializes from unset env and reports disabled without any network call.
	for _, name := range []string{"THINK_AUX_API_BASE", "THINK_AUX_API_KEY", "THINK_AUX_MODEL", "THINK_AUX_FALLBACK_MODEL"} {
		os.Unsetenv(name)
	}
	ops := auxOps(t)
	out, err := ops["think.aux_assist"].run(map[string]any{"prompt": "summarize the open options"})
	if err != nil {
		t.Fatalf("aux_assist should return a structured disabled result, not error: %v", err)
	}
	if out["status"] != "disabled" {
		t.Fatalf("expected status:disabled, got %v", out["status"])
	}
	if out["error"] == nil || out["error"] == "" {
		t.Fatal("expected an error explaining inference is disabled")
	}
	if out["result"] != nil {
		t.Fatal("no result text should be produced when inference is disabled")
	}
	if out["model_used"] != nil && out["model_used"] != "" {
		t.Fatalf("no model should be reported when disabled, got %v", out["model_used"])
	}
}

func TestAuxAssistRejectsInvalidTaskKind(t *testing.T) {
	for _, name := range []string{"THINK_AUX_API_BASE", "THINK_AUX_API_KEY", "THINK_AUX_MODEL", "THINK_AUX_FALLBACK_MODEL"} {
		os.Unsetenv(name)
	}
	ops := auxOps(t)
	if _, err := ops["think.aux_assist"].run(map[string]any{"prompt": "hello", "task_kind": "not_a_real_kind"}); err == nil {
		t.Fatal("aux_assist should reject an unknown task_kind")
	}
	if _, err := ops["think.aux_assist"].run(map[string]any{"prompt": "hello", "task_kind": "second_opinion"}); err != nil {
		t.Fatalf("valid task_kind should be accepted: %v", err)
	}
}

func TestOrchestrationOpsRegistered(t *testing.T) {
	ops := auxOps(t)
	registerOrchestrationOperations(&store{}, ops) // store is only closed over; no calls are exercised here
	for _, name := range []string{"think.orchestrate", "think.ultrathink", "think.multi_perspective", "think.constructive_dissent"} {
		op, ok := ops[name]
		if !ok {
			t.Fatalf("%s not registered", name)
		}
		if op.CodeOnly {
			t.Fatalf("%s must not be code-only? (orchestration ops are executed through code mode)", name)
		}
		if op.Input == nil {
			t.Fatalf("%s must have an input schema", name)
		}
	}
	if _, ok := ops["think.commands_list"]; !ok {
		t.Fatal("think.commands_list not registered")
	}
}
