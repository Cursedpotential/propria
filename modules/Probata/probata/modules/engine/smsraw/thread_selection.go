package smsraw

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"

	"github.com/lowcarbdev/sbv/pkg/rawcopy"
)

type threadDecision struct {
	Key      string `json:"thread_key"`
	Decision string `json:"decision"`
}

// selectThreads is the workflow boundary between the temporary SQLite cache and raw publication.
// Decisions are keyed by the complete, unchanged key SBV put in the cache.
func (s *Service) selectThreads(ctx context.Context, cache string, p Prepared) ([]string, error) {
	if p.Options.RawTable != Names.RawTable {
		return p.Options.Threads, nil
	}
	result, err := s.query(ctx, "SELECT thread_key, decision FROM sms_thread_decision;")
	if err != nil {
		return nil, fmt.Errorf("read saved SMS thread decisions: %w", err)
	}
	if len(result) != 1 {
		return nil, errors.New("SMS thread decision query returned an unexpected result")
	}
	var decisions []threadDecision
	if err := json.Unmarshal(result[0], &decisions); err != nil {
		return nil, fmt.Errorf("read saved SMS thread decisions: %w", err)
	}
	if !p.UseKeptThreads {
		for _, d := range decisions {
			if d.Decision == "always_remove" && slices.Contains(p.Options.Threads, d.Key) {
				return nil, errors.New("the selection contains an Always Remove SMS thread")
			}
		}
		return p.Options.Threads, nil
	}
	keep := make([]string, 0, len(decisions))
	for _, d := range decisions {
		if d.Decision == "keep" {
			keep = append(keep, d.Key)
		}
	}
	return rawcopy.MatchThreadKeys(cache, keep)
}
