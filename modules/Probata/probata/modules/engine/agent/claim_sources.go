package agent

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"os/exec"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/chatshistory"
	surrealdb "github.com/surrealdb/surrealdb.go/v2"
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
	Hits             []Match `json:"hits"`
	Scanned          int     `json:"scanned"`
	Terms            int     `json:"terms"`
	Tool             string  `json:"tool"`
	IndexRows        int     `json:"index_rows"`
	IndexBodyBytes   int64   `json:"index_body_bytes"`
	UniqueCandidates int     `json:"unique_candidates"`
	LoadedRows       int     `json:"loaded_rows"`
	LoadedBytes      int64   `json:"loaded_bytes"`
	Batches          int     `json:"batches"`
}

func rankMessages(ctx context.Context, pin ClaimPin) (Retrieval, error) {
	var result Retrieval
	bounds, err := loadBounds()
	if err != nil {
		return result, err
	}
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
	memory := os.Getenv("PROFFER_RAGFLOW_GO_MEMORY")
	if memory == "" {
		memory = "256MiB"
	}
	proc.Env = []string{"GOMAXPROCS=1", "GOMEMLIMIT=" + memory}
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
	docs, err := candidates(ctx, db, request.Terms, request.Limit, bounds, &result)
	if err != nil {
		return result, err
	}
	if err = streamWinners(ctx, db, stdin, docs, bounds, &result); err != nil {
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
	result.Hits = ranked.Hits
	result.Scanned = ranked.Ingested
	return result, nil
}
