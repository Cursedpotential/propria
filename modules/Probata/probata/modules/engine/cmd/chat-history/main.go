// Command chat-history runs a single read on behalf of the private Platform API.
// Requests and results travel through pipes and are never Temporal payloads.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"time"

	"github.com/Cursedpotential/probata/engine/chatshistory"
	"github.com/Cursedpotential/probata/engine/historyagent"
)

type request struct {
	Op                 string                        `json:"op"`
	Instruction        string                        `json:"instruction"`
	Pin                chatshistory.PlanPin          `json:"pin"`
	Chunk              string                        `json:"chunk_id"`
	MessageSourceTable string                        `json:"message_source_table,omitempty"`
	MessageThread      string                        `json:"message_thread,omitempty"`
	Query              string                        `json:"query"`
	Scope              chatshistory.HistoricalScope  `json:"scope"`
	Selectors          []chatshistory.SourceSelector `json:"selectors"`
	Expected           []string                      `json:"expected"`
	Excluded           map[string]string             `json:"excluded"`
	Failed             map[string]string             `json:"failed"`
	Limit              int                           `json:"limit"`
}

func run(ctx context.Context, req request) (any, error) {
	if req.Op != "message-search" {
		if err := req.Pin.Validate(); err != nil {
			return nil, err
		}
	}
	if req.Op == "ask" {
		config, err := historyagent.PlatformModel()
		if err != nil {
			return nil, err
		}
		return historyagent.Run(ctx, historyagent.Request{PackageID: req.Pin.PackageID, Instruction: req.Instruction, Scope: req.Scope, Pin: &req.Pin}, config, os.Getenv("PLATFORM_API_URL"))
	}
	openRuntime := chatshistory.OpenRuntime
	if req.Op == "message-search" {
		openRuntime = chatshistory.OpenMessageRuntime
	}
	store, close, err := openRuntime(ctx, req.Op == "message-search")
	if err != nil {
		return nil, err
	}
	defer close()
	switch req.Op {
	case "message-search":
		return store.SearchScopedMessagePassages(ctx, req.Query, req.MessageSourceTable, req.MessageThread)
	case "coverage":
		return store.Coverage(ctx, req.Pin, req.Expected, req.Failed, req.Excluded)
	case "search":
		return store.Search(ctx, req.Pin, req.Query, req.Scope, req.Limit)
	case "resolve":
		return store.ResolveCitation(ctx, req.Pin, req.Chunk, req.Scope, req.Selectors)
	case "corrections":
		if len(req.Selectors) != 1 || req.Limit < 1 || req.Limit > 20 {
			return nil, errors.New("invalid graph request")
		}
		return store.Corrections(ctx, req.Pin, req.Scope, req.Chunk, req.Selectors[0], req.Limit)
	default:
		return nil, errors.New("unknown read")
	}
}

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Minute)
	defer cancel()
	var req request
	dec := json.NewDecoder(io.LimitReader(os.Stdin, 8<<20))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&req); err != nil {
		os.Exit(2)
	}
	value, err := run(ctx, req)
	if errors.Is(err, chatshistory.ErrPassageNotFound) {
		os.Exit(4)
	}
	if err != nil && req.Op == "ask" {
		os.Exit(5)
	}
	if err != nil {
		os.Exit(1)
	}
	if err = json.NewEncoder(os.Stdout).Encode(value); err != nil {
		os.Exit(1)
	}
}
