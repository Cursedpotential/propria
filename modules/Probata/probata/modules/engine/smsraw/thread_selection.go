package smsraw

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"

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
	keys, err := rawcopy.ThreadKeys(cache)
	if err != nil {
		return nil, err
	}
	byKey := make(map[string]string, len(decisions))
	for _, d := range decisions {
		byKey[d.Key] = d.Decision
	}
	var keep []string
	pending := 0
	for _, key := range keys {
		switch byKey[key] {
		case "keep":
			keep = append(keep, key)
		case "always_remove":
		default:
			pending++
		}
	}
	if pending > 0 {
		return nil, fmt.Errorf("review %d undecided SMS threads before copying; SQLite retained", pending)
	}
	if !p.UseKeptThreads {
		for _, key := range p.Options.Threads {
			if byKey[key] != "keep" {
				return nil, errors.New("the selection contains a thread without a Keep decision")
			}
		}
		return p.Options.Threads, nil
	}
	return keep, nil
}

// A retained-media receipt creates real threads for navigation only. Exclude
// those before resolving aliases in both SMS and native-export normalization.
const trackedSMS = `
LET $limited = array::distinct(array::flatten(SELECT VALUE retained_media.threads FROM run
    WHERE retained_media.threads != NONE));
LET $tracked = SELECT conversation_key, counterparts FROM thread
    WHERE platform = 'sms' AND is_group = false AND id NOTINSIDE $limited
    AND array::len(counterparts) = 1 AND record::tb(counterparts[0]) = 'person';
LET $people = array::distinct(array::flatten($tracked.counterparts));
LET $eligible = |$key: string| {
    LET $match = fn::resolve_identifier(fn::sbr_identifier($key), NONE);
    RETURN array::len($people) = 1 AND !string::contains($key, ',') AND !string::contains($key, '~')
        AND ($key IN $tracked.conversation_key OR ($match.status = 'resolved' AND $match.persons = $people));
};
`

// The completed run is the change boundary. Follow only reviewed conversations
// already in the normalized SMS timeline, including confirmed alternate lines.
func (s *Service) normalizeKeptThreads(ctx context.Context, runID string) error {
	// The heartbeating Copy activity owns the deadline for this bulk operation.
	_, err := s.queryWithClient(ctx, http.DefaultClient, fmt.Sprintf(`
		LET $run = type::record('run', %s);
		LET $kept = SELECT VALUE thread_key FROM sms_thread_decision WHERE decision = 'keep';
		`+trackedSMS+`
		LET $keys = array::intersect($run.selected_threads, $kept).filter(|$key| $eligible($key));
		IF array::len($keys) > 0 { fn::normalize_run($run, $keys).messages_added };
	`, lit(runID)))
	if err != nil {
		return fmt.Errorf("raw copy completed and cache flushed, SMS normalization failed: %w", err)
	}
	return nil
}
