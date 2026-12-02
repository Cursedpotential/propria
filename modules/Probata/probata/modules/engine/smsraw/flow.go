// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 2).
//
// The SMS raw copy as Temporal workflows on the worker; the platform API's /v1/sms/* operations start them with the Temporal
// client (no starter hop). The names below are the one definition; the platform API's server/api/sms_routes.py uses the same
// strings.
//
//	sms_raw_query_workflow  one read (sources, threads, runs, run, messages, attachments, attachment_link) -> JSON
//	sms_raw_start_workflow  prepare the run, start sms_raw_copy_workflow under the run id, answer {run_id, status, counts, tables}
//	sms_raw_copy_workflow   the copy itself; its workflow id is the run id
package smsraw

import (
	"context"
	"encoding/json"
	"errors"
	"time"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	QueryWorkflow   = "sms_raw_query_workflow"
	StartWorkflow   = "sms_raw_start_workflow"
	CopyWorkflow    = "sms_raw_copy_workflow"
	QueryActivity   = "sms_raw_query"
	PrepareActivity = "sms_raw_prepare"
	CopyActivity    = "sms_raw_copy"
	// NotFoundType is the ApplicationError type of an unknown source, run or attachment; the API answers 404 for it.
	NotFoundType = "SMSRawNotFound"
)

// Request is one read. Op is sources, threads, runs, run, messages, attachments or attachment_link.
type Request struct {
	Op       string `json:"op"`
	SourceID string `json:"source_id,omitempty"`
	RunID    string `json:"run_id,omitempty"`
	Cursor   int    `json:"cursor,omitempty"`
	Limit    int    `json:"limit,omitempty"`
	Index    int    `json:"index,omitempty"`
}

// StartRequest is POST /v1/sms/runs.
type StartRequest struct {
	SourceID   string   `json:"source_id"`
	ThreadKeys []string `json:"thread_keys"`
}

// Activities are the Temporal Activities over one Service.
type Activities struct{ Svc *Service }

func wrap(err error) error {
	if errors.Is(err, ErrNotFound) {
		return temporal.NewNonRetryableApplicationError(err.Error(), NotFoundType, err)
	}
	return err
}

// Query answers one read as the JSON body the API returns.
func (a Activities) Query(ctx context.Context, r Request) (json.RawMessage, error) {
	var out any
	var err error
	switch r.Op {
	case "sources":
		var items []Source
		items, err = a.Svc.Sources(ctx)
		out = map[string]any{"items": items}
	case "threads":
		var items []Thread
		items, err = a.Svc.Threads(ctx, r.SourceID)
		out = map[string]any{"items": items}
	case "runs":
		var items []json.RawMessage
		items, err = a.Svc.Runs(ctx, r.SourceID)
		out = map[string]any{"items": items}
	case "run":
		out, err = a.Svc.Run(ctx, r.RunID)
	case "messages":
		var items []json.RawMessage
		var next int
		items, next, err = a.Svc.Messages(ctx, r.RunID, r.Cursor, r.Limit)
		var nextCursor any
		if next > 0 {
			nextCursor = next
		}
		out = map[string]any{"items": items, "next_cursor": nextCursor}
	case "attachments":
		var items []Attachment
		items, err = a.Svc.Attachments(ctx, r.RunID)
		out = map[string]any{"items": items}
	case "attachment_link":
		var link string
		link, err = a.Svc.AttachmentLink(ctx, r.RunID, r.Index)
		out = map[string]any{"url": link}
	default:
		return nil, temporal.NewNonRetryableApplicationError("unknown sms raw read "+r.Op, "SMSRawBadRequest", nil)
	}
	if err != nil {
		return nil, wrap(err)
	}
	return json.Marshal(out)
}

// Prepare mints the run and its copy options.
func (a Activities) Prepare(ctx context.Context, r StartRequest) (*Prepared, error) {
	p, err := a.Svc.Prepare(ctx, r.SourceID, r.ThreadKeys)
	return p, wrap(err)
}

// Copy runs SBV over the source. It heartbeats while SBV runs so a dead worker is noticed.
func (a Activities) Copy(ctx context.Context, p Prepared) error {
	done := make(chan struct{})
	defer close(done)
	go func() {
		tick := time.NewTicker(30 * time.Second)
		defer tick.Stop()
		for {
			select {
			case <-done:
				return
			case <-tick.C:
				activity.RecordHeartbeat(ctx)
			}
		}
	}()
	return a.Svc.Copy(ctx, p)
}

var once = &temporal.RetryPolicy{MaximumAttempts: 1}

// QueryFlow runs one read. Threads parses a backup the first time, so the bound is generous.
func QueryFlow(ctx workflow.Context, r Request) (json.RawMessage, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: time.Hour, RetryPolicy: once})
	var out json.RawMessage
	err := workflow.ExecuteActivity(ctx, QueryActivity, r).Get(ctx, &out)
	return out, err
}

// StartFlow prepares the run and starts its copy as its own workflow (id = run id) that outlives this one.
func StartFlow(ctx workflow.Context, r StartRequest) (*Started, error) {
	actx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 2 * time.Minute, RetryPolicy: once})
	var p Prepared
	if err := workflow.ExecuteActivity(actx, PrepareActivity, r).Get(actx, &p); err != nil {
		return nil, err
	}
	cctx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
		WorkflowID: p.Started.RunID, ParentClosePolicy: enums.PARENT_CLOSE_POLICY_ABANDON,
	})
	child := workflow.ExecuteChildWorkflow(cctx, CopyWorkflow, p)
	if err := child.GetChildWorkflowExecution().Get(ctx, nil); err != nil {
		return nil, err
	}
	return &p.Started, nil
}

// CopyFlow copies once; a failed copy is recorded on the run row and is never retried into the same tables.
func CopyFlow(ctx workflow.Context, p Prepared) error {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 2 * time.Hour, HeartbeatTimeout: 2 * time.Minute, RetryPolicy: once,
	})
	return workflow.ExecuteActivity(ctx, CopyActivity, p).Get(ctx, nil)
}

// Registrar is what the worker registers on.
type Registrar interface {
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register installs the three workflows and three Activities under their names.
func Register(r Registrar, a Activities) {
	r.RegisterWorkflowWithOptions(QueryFlow, workflow.RegisterOptions{Name: QueryWorkflow})
	r.RegisterWorkflowWithOptions(StartFlow, workflow.RegisterOptions{Name: StartWorkflow})
	r.RegisterWorkflowWithOptions(CopyFlow, workflow.RegisterOptions{Name: CopyWorkflow})
	r.RegisterActivityWithOptions(a.Query, activity.RegisterOptions{Name: QueryActivity})
	r.RegisterActivityWithOptions(a.Prepare, activity.RegisterOptions{Name: PrepareActivity})
	r.RegisterActivityWithOptions(a.Copy, activity.RegisterOptions{Name: CopyActivity})
}
