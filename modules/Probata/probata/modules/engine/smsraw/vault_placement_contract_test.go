package smsraw

import (
	"encoding/json"
	"testing"
)

// The worker marshals the workflow request into the Python vault mover.
// A legacy reviewed plan must omit operation_id altogether; an explicitly
// supplied operation ID must still reach the strictly validated branch.
func TestVaultPlacementRequestSerialization(t *testing.T) {
	for _, tc := range []struct {
		name          string
		input         string
		wantOperation string
		wantRevision  int
	}{
		{"approved plan", `{"cell":"fixture-cell","revision":139,"packages":["fixture-package"],"actor":"fixture-owner"}`, "", 139},
		{"approved operation", `{"operation_id":"fixture123"}`, "fixture123", 0},
		{"invalid explicit operation", `{"operation_id":"fixture-invalid"}`, "fixture-invalid", 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var request cellVaultPlacement
			if err := json.Unmarshal([]byte(tc.input), &request); err != nil {
				t.Fatal(err)
			}
			payload, err := json.Marshal(request)
			if err != nil {
				t.Fatal(err)
			}
			var got map[string]json.RawMessage
			if err = json.Unmarshal(payload, &got); err != nil {
				t.Fatal(err)
			}
			if tc.wantOperation == "" {
				if _, exists := got["operation_id"]; exists {
					t.Fatalf("legacy plan must omit operation_id: %s", payload)
				}
				if request.Revision != tc.wantRevision || request.Cell != "fixture-cell" || len(request.Packages) != 1 || request.Actor != "fixture-owner" {
					t.Fatalf("legacy plan lost its approved coordinates: %+v", request)
				}
			} else {
				var operation string
				if err := json.Unmarshal(got["operation_id"], &operation); err != nil || operation != tc.wantOperation {
					t.Fatalf("operation must reach Python validation unchanged: %s %v", payload, err)
				}
			}
		})
	}
}
