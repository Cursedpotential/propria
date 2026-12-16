package agent

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"sort"
	"strconv"
	"strings"
	"unicode/utf8"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"go.temporal.io/sdk/activity"
)

const messagePinSQL = "crypto::sha256(encoding::json::encode([id, raw, thread, date, body, direction, sender, recipients, attachments]))"

type messageRef struct {
	ID     string  `cbor:"mid" json:"id"`
	Size   int64   `cbor:"nbytes"`
	Pin    string  `cbor:"pin" json:"-"`
	Weight float64 `cbor:"weight" json:"-"`
}

type retrievalBounds struct {
	batch        int
	maxBytes     int64
	maxIndexRows int64
}

func loadBounds() (retrievalBounds, error) {
	read := func(key string, fallback int64) (int64, error) {
		raw, ok := os.LookupEnv(key)
		if !ok || raw == "" {
			return fallback, nil
		}
		value, err := strconv.ParseInt(raw, 10, 64)
		if err != nil || value <= 0 {
			return 0, errors.New("invalid " + key)
		}
		return value, nil
	}
	batch, err := read("PROFFER_RETRIEVAL_BATCH_ROWS", 8)
	if err != nil || batch > 1024 {
		return retrievalBounds{}, errors.New("invalid retrieval batch size")
	}
	maxRows, err := read("PROFFER_RETRIEVAL_MAX_INDEX_ROWS", 65536)
	if err != nil {
		return retrievalBounds{}, err
	}
	maxBytes, err := read("PROFFER_RETRIEVAL_MAX_BYTES", 8<<20)
	return retrievalBounds{batch: int(batch), maxBytes: maxBytes, maxIndexRows: maxRows}, err
}

// RAGFlow produces the query terms. Use only the single matter's already
// selected, normalized message index, never raw backups or an owner's drafts.
func candidates(ctx context.Context, db *surrealdb.DB, words []string, limit int, bounds retrievalBounds, stats *Retrieval) ([]messageRef, error) {
	if limit <= 0 || limit > 1024 {
		return nil, errors.New("invalid candidate limit")
	}
	found := map[string]messageRef{}
	seen := map[string]bool{}
	for _, word := range words {
		word = strings.TrimSpace(word)
		if utf8.RuneCountInString(word) < 3 || seen[word] {
			continue
		}
		seen[word] = true
		rows, err := surrealdb.Query[[]messageRef](ctx, db,
			"SELECT <string>id AS mid, bytes::len(<bytes>body) AS nbytes, "+messagePinSQL+" AS pin, search::score(0) AS weight FROM message WHERE body @0@ $word AND raw.id != NONE ORDER BY weight DESC, mid ASC LIMIT $limit",
			map[string]any{"word": word, "limit": limit})
		if err != nil || rows == nil || len(*rows) != 1 || (*rows)[0].Status != "OK" {
			return nil, errors.New("message index unavailable")
		}
		for _, row := range (*rows)[0].Result {
			if !strings.HasPrefix(row.ID, "message:") || row.Size < 1 || len(row.Pin) != 64 {
				return nil, errors.New("invalid native message")
			}
			if int64(stats.IndexRows) >= bounds.maxIndexRows {
				return nil, errors.New("claim retrieval index budget exceeded")
			}
			stats.IndexRows++
			stats.IndexBodyBytes += row.Size
			if old, ok := found[row.ID]; ok {
				if old.Pin != row.Pin {
					return nil, errors.New("message changed during retrieval")
				}
				row.Weight += old.Weight
			}
			found[row.ID] = row
		}
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, len(seen))
		}
	}
	if len(seen) == 0 {
		return nil, errors.New("no searchable terms")
	}
	out := make([]messageRef, 0, len(found))
	for _, row := range found {
		out = append(out, row)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Weight == out[j].Weight {
			return out[i].ID < out[j].ID
		}
		return out[i].Weight > out[j].Weight
	})
	stats.Terms = len(seen)
	stats.UniqueCandidates = len(found)
	// Avoid retaining the entire deduplicated set while fetching winners.
	return append([]messageRef(nil), out[:min(limit, len(out))]...), nil
}

// Write a single JSON array to the existing RAGFlow pipe, one verified row
// at a time. Only one bounded batch of native text is held by the worker.
func streamWinners(ctx context.Context, db *surrealdb.DB, w io.Writer, refs []messageRef, bounds retrievalBounds, stats *Retrieval) error {
	var total int64
	for _, r := range refs {
		if r.Size > bounds.maxBytes-total {
			return errors.New("ranked messages exceed retrieval byte budget")
		}
		total += r.Size
	}
	if _, err := io.WriteString(w, "["); err != nil {
		return err
	}
	enc := json.NewEncoder(w)
	type nativeMessage struct {
		ID   string `cbor:"mid" json:"id"`
		Text string `cbor:"body" json:"text"`
		Pin  string `cbor:"pin" json:"-"`
	}
	for start := 0; start < len(refs); start += bounds.batch {
		batch := refs[start:min(start+bounds.batch, len(refs))]
		ids := make([]string, len(batch))
		pins := make(map[string]string, len(batch))
		for i, r := range batch {
			ids[i] = r.ID
			pins[r.ID] = r.Pin
		}
		// Reject any changed source on the database side, before its replacement
		// text could enter the worker. The Go check also binds each exact result.
		rows, err := surrealdb.Query[[]nativeMessage](ctx, db,
			"SELECT <string>id AS mid, body, "+messagePinSQL+" AS pin FROM array::map($ids, |$i| type::record($i)) WHERE raw.id != NONE AND "+messagePinSQL+" = $pins[<string>id]",
			map[string]any{"ids": ids, "pins": pins})
		if err != nil || rows == nil || len(*rows) != 1 || (*rows)[0].Status != "OK" {
			return errors.New("message source batch unavailable")
		}
		byID := make(map[string]nativeMessage, len(batch))
		for _, m := range (*rows)[0].Result {
			byID[m.ID] = m
		}
		if len(byID) != len(batch) || len((*rows)[0].Result) != len(batch) {
			return errors.New("message changed or disappeared before retrieval")
		}
		for _, ref := range batch {
			m, ok := byID[ref.ID]
			if !ok || m.Pin != ref.Pin || int64(len(m.Text)) != ref.Size {
				return errors.New("native message revision mismatch")
			}
			if stats.LoadedRows > 0 {
				if _, err := io.WriteString(w, ","); err != nil {
					return err
				}
			}
			if err := enc.Encode(m); err != nil {
				return err
			}
			stats.LoadedRows++
			stats.LoadedBytes += ref.Size
		}
		stats.Batches++
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, stats.Terms+stats.LoadedRows)
		}
	}
	_, err := io.WriteString(w, "]\n")
	return err
}
