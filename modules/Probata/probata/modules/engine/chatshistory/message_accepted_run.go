package chatshistory

import (
	"context"
	"encoding/hex"
	"errors"
	"sort"
	"strings"
	"time"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const AcceptedMessageRunWorkflowName = "IndexAcceptedHumanMessageRun"
const AcceptedMessageScopesActivityName = "DiscoverAcceptedMessagePartitions"

type acceptedMessageScope struct {
	Thread      string `cbor:"thread" json:"thread"`
	Day         string `cbor:"day" json:"day"`
	SourceTable string `json:"source_table,omitempty"`
}

func DiscoverAcceptedMessagePartitions(ctx context.Context, run string) ([]acceptedMessageScope, error) {
	if !validAcceptedMessageRun(run) {
		return nil, errors.New("invalid accepted message run")
	}
	db, closeDB, err := OpenAnalysis(ctx, true)
	if err != nil {
		return nil, err
	}
	defer closeDB()
	store := &Store{db: db}
	return store.acceptedMessagePartitions(ctx, run)
}

func validAcceptedMessageRun(run string) bool {
	if strings.HasPrefix(run, "run_") && len(run) <= 128 {
		return true
	}
	// Native imports mint a SHA-256-derived run ID, not the legacy SMS/FB ID.
	digest, ok := strings.CutPrefix(run, "native_")
	if !ok || len(digest) != 64 || strings.ToLower(digest) != digest {
		return false
	}
	_, err := hex.DecodeString(digest)
	return err == nil
}

func (s *Store) acceptedMessagePartitions(ctx context.Context, run string) ([]acceptedMessageScope, error) {
	enabled, err := surrealdb.Query[bool](ctx, s.db, "RETURN message_embedding_budget:human.automatic_enabled = true", nil)
	if err != nil || enabled == nil || len(*enabled) != 1 || (*enabled)[0].Status != "OK" || !(*enabled)[0].Result {
		return nil, errors.New("automatic human-message embedding awaits approved activation")
	}
	runs, err := surrealdb.Query[[]struct {
		Tables []string `cbor:"tables"`
		Status string   `cbor:"status"`
	}](ctx, s.db, "SELECT tables,status FROM type::record('run',$run)", map[string]any{"run": run})
	if err != nil || runs == nil || len(*runs) != 1 || (*runs)[0].Status != "OK" || len((*runs)[0].Result) != 1 || (*runs)[0].Result[0].Status != "completed" {
		return nil, errors.New("message source run is not accepted and completed")
	}
	unique := map[string]acceptedMessageScope{}
	add := func(scope acceptedMessageScope) {
		if scope.Thread != "" && scope.Day != "" {
			unique[scope.SourceTable+"\x00"+scope.Thread+"\x00"+scope.Day] = scope
		}
	}
	for _, table := range (*runs)[0].Result[0].Tables {
		if !isRawMessageTable(table) {
			continue
		}
		p, err := rawProjection(table)
		if err != nil {
			return nil, err
		}
		raw, err := surrealdb.Query[[]acceptedMessageScope](ctx, s.db, "SELECT thread_key AS thread,<string>time::floor(("+p.date+"),1d) AS day FROM "+table+" WHERE runs CONTAINS $run AND "+p.eligible+" AND thread_key!=NONE GROUP BY thread,day", map[string]any{"run": run})
		if err != nil || raw == nil || len(*raw) != 1 || (*raw)[0].Status != "OK" {
			return nil, errors.New("accepted raw partition discovery failed")
		}
		for _, r := range (*raw)[0].Result {
			r.SourceTable = table
			add(r)
		}
		// Work only from actual raw IDs in this accepted run. The raw link
		// index on normalized message makes this selective, including combined
		// conversations whose normalized thread key differs from native raw.
		after := ""
		for {
			if err := ctx.Err(); err != nil {
				return nil, err
			}
			vars := map[string]any{"run": run}
			q := "SELECT id,<string>id AS rid FROM " + table + " WHERE runs CONTAINS $run"
			if after != "" {
				q += " AND id>type::record($after)"
				vars["after"] = after
			}
			q += " ORDER BY id ASC LIMIT 256"
			rr, err := surrealdb.Query[[]struct {
				ID string `cbor:"rid"`
			}](ctx, s.db, q, vars)
			if err != nil || rr == nil || len(*rr) != 1 || (*rr)[0].Status != "OK" {
				return nil, errors.New("accepted original IDs unavailable")
			}
			rows := (*rr)[0].Result
			if len(rows) == 0 {
				break
			}
			ids := make([]string, 0, len(rows))
			for _, r := range rows {
				ids = append(ids, r.ID)
			}
			norm, err := surrealdb.Query[[]acceptedMessageScope](ctx, s.db, "SELECT <string>thread AS thread,<string>time::floor(date,1d) AS day FROM message WHERE raw INSIDE array::map($ids,|$i| type::record($i)) AND thread!=NONE AND date!=NONE GROUP BY thread,day", map[string]any{"ids": ids})
			if err != nil || norm == nil || len(*norm) != 1 || (*norm)[0].Status != "OK" {
				return nil, errors.New("accepted normalized partition discovery failed")
			}
			for _, n := range (*norm)[0].Result {
				add(n)
			}
			if len(rows) < 256 {
				break
			}
			after = rows[len(rows)-1].ID
		}
	}
	keys := make([]string, 0, len(unique))
	for k := range unique {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	scopes := make([]acceptedMessageScope, 0, len(keys))
	for _, k := range keys {
		scopes = append(scopes, unique[k])
	}
	return scopes, nil
}

func AcceptedMessageRunWorkflow(ctx workflow.Context, run string) error {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 10 * time.Minute, RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1}})
	var scopes []acceptedMessageScope
	if err := workflow.ExecuteActivity(ctx, AcceptedMessageScopesActivityName, run).Get(ctx, &scopes); err != nil {
		return err
	}
	for _, scope := range scopes {
		start, err := time.Parse(time.RFC3339Nano, scope.Day)
		if err != nil {
			return err
		}
		request := MessageIndexRequest{SourceTable: scope.SourceTable, Thread: scope.Thread, PartitionStart: start.Format(time.RFC3339), BeforeDate: start.Add(24 * time.Hour).Format(time.RFC3339), LimitPages: 100, MaxTokens: messageBudgetCap}
		for {
			// Shared ledger enforces the cumulative cap, not each child's bound.
			var receipt MessageIndexReceipt
			if err := workflow.ExecuteChildWorkflow(ctx, MessageIndexWorkflowName, request).Get(ctx, &receipt); err != nil {
				return err
			}
			if receipt.Done {
				break
			}
			if receipt.NextID == "" || receipt.NextID == request.AfterID {
				return errors.New("accepted message cursor did not advance")
			}
			request.AfterID, request.AfterDate = receipt.NextID, receipt.NextDate
		}
	}
	return nil
}

// Called only after the existing accepted/materialized source workflow
// succeeded. A version marker at the calling workflow preserves old histories.
func StartAcceptedMessageRun(ctx workflow.Context, run string) {
	startAcceptedMessageRun(ctx, run, "")
}

// StartAcceptedMessageRunOnQueue is called by the file-host SMS worker. Only
// the platform's configured background queue registers the index workflow and
// its activities. Existing histories must reproduce their inherited queue.
func StartAcceptedMessageRunOnQueue(ctx workflow.Context, run, queue string) {
	if run == "" {
		return
	}
	if workflow.GetVersion(ctx, "human-message-index-target-queue", workflow.DefaultVersion, 1) == workflow.DefaultVersion {
		StartAcceptedMessageRun(ctx, run)
		return
	}
	if strings.TrimSpace(queue) == "" {
		workflow.GetLogger(ctx).Error("Accepted source stored; semantic follow-up queue missing", "run", run)
		return
	}
	startAcceptedMessageRun(ctx, run, queue)
}

func startAcceptedMessageRun(ctx workflow.Context, run, queue string) {
	if run == "" {
		return
	}
	child := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{WorkflowID: "human-message-index-" + run, TaskQueue: queue, ParentClosePolicy: enums.PARENT_CLOSE_POLICY_ABANDON, WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE})
	f := workflow.ExecuteChildWorkflow(child, AcceptedMessageRunWorkflowName, run)
	if err := f.GetChildWorkflowExecution().Get(ctx, nil); err != nil {
		workflow.GetLogger(ctx).Error("Accepted source stored; semantic follow-up not started", "run", run)
	}
}
