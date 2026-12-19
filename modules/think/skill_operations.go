package main

import (
	"errors"
	"strings"
)

func addSkillOperations(operations map[string]codeOperation) {
	registerCodeOperation[struct {
		Query string `json:"query,omitempty"`
	}](operations, "think_methods", "List core methods by default. Query workflows, all, or a search term. For automatic selection load think_skill(name=thinking-model-router).", true, func(args map[string]any) (map[string]any, error) {
		methods, err := methodCatalog()
		if err != nil {
			return nil, err
		}
		query, _ := args["query"].(string)
		query = strings.ToLower(strings.TrimSpace(query))
		matches := make([]map[string]string, 0)
		for _, method := range methods {
			match := false
			switch query {
			case "", "core":
				match = method["group"] == "core"
			case "workflows":
				match = method["kind"] == "workflow"
			case "all":
				match = true
			default:
				haystack := method["id"] + " " + method["family"] + " " + method["description"]
				match = strings.Contains(strings.ReplaceAll(strings.ToLower(haystack), "-", " "), strings.ReplaceAll(query, "-", " "))
			}
			if match {
				matches = append(matches, map[string]string{"id": method["id"], "group": method["group"], "family": method["family"], "description": method["description"]})
			}
		}
		return map[string]any{"methods": matches, "depths": []string{"micro", "focused", "full"}}, nil
	})
	registerCodeOperation[struct {
		Name string `json:"name"`
	}](operations, "think_skill", "Read the full bundled instructions for an exact skill, method, or workflow.", true, func(args map[string]any) (map[string]any, error) {
		name, _ := args["name"].(string)
		file := bundledSkills[name]
		if file == "" {
			methods, err := methodCatalog()
			if err != nil {
				return nil, err
			}
			for _, method := range methods {
				if method["id"] == name {
					file = method["path"]
					break
				}
			}
		}
		if file == "" {
			return nil, errors.New("unknown skill or method; discover it with think_methods")
		}
		body, err := skillFiles.ReadFile(file)
		if name == "graph-thinking" && err == nil {
			body = append([]byte("For a decision, load think_skill(name=reasoning) and follow its live option checks.\n\n"), body...)
		}
		return map[string]any{"name": name, "instructions": string(body)}, err
	})
}
