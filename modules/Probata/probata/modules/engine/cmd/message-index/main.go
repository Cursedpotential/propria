// Command message-index runs one bounded message-index page in the configured
// engine environment as an explicit maintenance job. It is not a service.
// No source body, vectors, credentials or request content is emitted.
package main

import (
	"context"
	"encoding/json"
	"io"
	"os"
	"time"

	"github.com/Cursedpotential/probata/engine/chatshistory"
)

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Minute)
	defer cancel()
	var req chatshistory.MessageIndexRequest
	dec := json.NewDecoder(io.LimitReader(os.Stdin, 64<<10))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&req); err != nil {
		emitDiagnostic(os.Stderr, "input", err)
		os.Exit(2)
	}
	// One-page invocation is intentional. Receipt cursor can be re-fed after
	// validation and durable recording by the existing remote job runner.
	req.LimitPages = 1
	if req.Finalize {
		if err := chatshistory.MessageFinalizeActivity(ctx, req); err != nil {
			emitDiagnostic(os.Stderr, "finalize", err)
			os.Exit(1)
		}
		_ = json.NewEncoder(os.Stdout).Encode(map[string]bool{"finalized": true})
		return
	}
	stage := "index"
	if req.PlanOnly {
		stage = "plan"
	}
	receipt, err := chatshistory.MessageIndexActivity(ctx, req)
	if err != nil {
		emitDiagnostic(os.Stderr, stage, err)
		os.Exit(1)
	}
	if err = json.NewEncoder(os.Stdout).Encode(receipt); err != nil {
		emitDiagnostic(os.Stderr, "receipt", err)
		os.Exit(1)
	}
}
