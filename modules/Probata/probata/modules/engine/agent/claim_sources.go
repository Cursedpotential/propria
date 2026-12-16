package agent

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"os/exec"
	"sort"
	"strings"
	"unicode/utf8"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/chatshistory"
	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"go.temporal.io/sdk/activity"
)

type ClaimPin struct {
	Candidate string `json:"candidate"`
	Revision  int    `json:"rev"`
}
type Match struct {
	ID     string  `json:"id"`
	Digest string  `json:"digest"`
	Score  float64 `json:"score"`
}
type Retrieval struct {
	Hits    []Match `json:"hits"`
	Scanned int     `json:"scanned"`
	Terms   int     `json:"terms"`
	Tool    string  `json:"tool"`
}
type messageHit struct {
	ID     string  `cbor:"mid" json:"id"`
	Text   string  `cbor:"body" json:"text"`
	Pin    string  `cbor:"pin" json:"-"`
	Weight float64 `cbor:"weight" json:"-"`
}

// RAGFlow produces the query terms. Use only the single matter's already
// selected, normalized message index, never raw backups or an owner's drafts.
func candidates(ctx context.Context, db *surrealdb.DB, words []string, limit int) ([]messageHit, int, error) {
	if limit <= 0 || limit > 1024 {
		return nil, 0, errors.New("invalid candidate limit")
	}
	found := map[string]messageHit{}
	seen := map[string]bool{}
	for _, word := range words {
		word = strings.TrimSpace(word)
		if utf8.RuneCountInString(word) < 3 || seen[word] {
			continue
		}
		seen[word] = true
		rows, err := surrealdb.Query[[]messageHit](ctx, db,
			"SELECT <string>id AS mid, body, crypto::sha256(encoding::json::encode([id, raw, thread, date, body, direction, sender, recipients, attachments])) AS pin, search::score(0) AS weight FROM message WHERE body @0@ $word AND raw.id != NONE ORDER BY weight DESC, mid ASC LIMIT $limit",
			map[string]any{"word": word, "limit": limit})
		if err != nil || rows == nil || len(*rows) != 1 || (*rows)[0].Status != "OK" {
			return nil, 0, errors.New("message index unavailable")
		}
		for _, row := range (*rows)[0].Result {
			if !strings.HasPrefix(row.ID, "message:") || row.Text == "" {
				return nil, 0, errors.New("invalid native message")
			}
			if old, ok := found[row.ID]; ok {
				if old.Pin != row.Pin {
					return nil, 0, errors.New("message changed during retrieval")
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
		return nil, 0, errors.New("no searchable terms")
	}
	out := make([]messageHit, 0, len(found))
	for _, row := range found {
		out = append(out, row)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Weight == out[j].Weight {
			return out[i].ID < out[j].ID
		}
		return out[i].Weight > out[j].Weight
	})
	return out[:min(limit, len(out))], len(seen), nil
}

func rankMessages(ctx context.Context, pin ClaimPin) (Retrieval, error) {
	var result Retrieval
	db, closeDB, err := chatshistory.OpenAnalysis(ctx, true)
	if err != nil {
		return result, err
	}
	defer closeDB()
	rows, err := surrealdb.Query[[]string](ctx, db,
		"SELECT VALUE published_target.proposition FROM analysis_candidate WHERE id=type::record('analysis_candidate',$candidate) AND source_kind='ai_conversation' AND status IN ['accepted','edited'] AND decision=published_target.kept AND published_target.rev=$rev AND published_target.review_state='reviewed' AND published_target.matter_ref=$matter AND matter_ref=$matter",
		map[string]any{"candidate": pin.Candidate, "rev": pin.Revision, "matter": caseidentity.AuthoritativeMatterID})
	if err != nil || rows == nil || len(*rows) != 1 || len((*rows)[0].Result) != 1 {
		return result, errors.New("approved claim unavailable for this matter")
	}
	question := (*rows)[0].Result[0]
	reader, writer, err := os.Pipe()
	if err != nil {
		return result, err
	}
	defer reader.Close()
	defer writer.Close()
	proc := exec.CommandContext(ctx, "propria-ragflow")
	proc.ExtraFiles = []*os.File{writer}
	proc.Env = []string{"GOMAXPROCS=1", "GOMEMLIMIT=256MiB"}
	stdin, err := proc.StdinPipe()
	if err != nil {
		return result, err
	}
	defer stdin.Close()
	if err = proc.Start(); err != nil {
		return result, err
	}
	defer func() {
		if proc.ProcessState == nil {
			_ = proc.Process.Kill()
			_ = proc.Wait()
		}
	}()
	_ = writer.Close()
	send := json.NewEncoder(stdin)
	receive := json.NewDecoder(io.LimitReader(reader, 1<<20))
	if err = send.Encode(map[string]any{"tenant": caseidentity.AuthoritativeMatterID, "dataset": "message", "question": question, "limit": 8}); err != nil {
		return result, err
	}
	var request struct {
		Terms []string
		Limit int
	}
	if err = receive.Decode(&request); err != nil || request.Limit == 0 {
		return result, errors.New("RAGFlow query preparation failed")
	}
	docs, terms, err := candidates(ctx, db, request.Terms, request.Limit)
	if err != nil {
		return result, err
	}
	if err = send.Encode(docs); err != nil {
		return result, err
	}
	_ = stdin.Close()
	var ranked struct {
		Hits     []Match
		Ingested int
	}
	if err = receive.Decode(&ranked); err != nil || proc.Wait() != nil || ranked.Hits == nil || ranked.Ingested != len(docs) {
		return result, errors.New("RAGFlow ingestion or retrieval failed")
	}
	digests := map[string]string{}
	for _, d := range docs {
		digests[d.ID] = d.Pin
	}
	for i, h := range ranked.Hits {
		if len(digests[h.ID]) != 64 || h.Score <= 0 {
			return result, errors.New("unbound retrieval result")
		}
		ranked.Hits[i].Digest = digests[h.ID]
		delete(digests, h.ID)
	}
	return Retrieval{Hits: ranked.Hits, Scanned: ranked.Ingested, Terms: terms}, nil
}
