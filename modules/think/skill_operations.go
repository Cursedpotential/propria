package main

import (
	"errors"
	"strings"
)

func addSkillOperations(operations map[string]codeOperation) {
	registerCodeOperation[struct {
		Query string `json:"query,omitempty"`
	}](operations, "think_methods", "Find bundled thinking methods and workflows.", true, func(args map[string]any) (map[string]any, error) {
		methods, err := methodCatalog()
		if err != nil {
			return nil, err
		}
		query, _ := args["query"].(string)
		matches := make([]map[string]string, 0)
		for _, method := range methods {
			if strings.Contains(strings.ToLower(method["id"]+" "+method["family"]+" "+method["description"]), strings.ToLower(query)) {
				matches = append(matches, map[string]string{"id": method["id"], "family": method["family"], "description": method["description"]})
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
		return map[string]any{"name": name, "instructions": string(body)}, err
	})
}
