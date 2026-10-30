package datasets

import (
	"context"
	"errors"
	"strings"
	"time"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/sdk/client"
)

// Started identifies the actual durable processing execution.
// Inputs: Temporal start response. Outputs: workflow and run IDs. Effects: none.
// Choose for start responses and backend document status linkage.
type Started struct {
	WorkflowID string `json:"workflow_id"`
	RunID      string `json:"run_id"`
}

// Client uses the existing Temporal connection and existing workflow/Activity queues.
// Inputs: composition-root client and queues. Outputs: dataset workflow operations.
// Effects: Temporal RPCs only; choose instead of creating another worker or service.
type Client struct {
	temporal                     client.Client
	workflowQueue, activityQueue string
}

// NewClient validates existing runtime dependencies without opening a new connection.
// Inputs: shared Temporal client, Go worker queue and workspace Python queue. Outputs: client/error.
// Effects: none; choose during existing starter composition.
func NewClient(c client.Client, workflowQueue, activityQueue string) (*Client, error) {
	if c == nil || strings.TrimSpace(workflowQueue) == "" || strings.TrimSpace(activityQueue) == "" {
		return nil, errors.New("datasets require the existing Temporal client and explicit worker queues")
	}
	return &Client{c, workflowQueue, activityQueue}, nil
}

// Start begins or joins one idempotently identified processing execution.
// Inputs: actor-bound input with stable request ID. Outputs: actual Temporal identifiers.
// Effects: starts Go Workflow; choose for backend process requests, never an API background goroutine.
func (c *Client) Start(ctx context.Context, in Input) (Started, error) {
	in.ActivityTaskQueue = c.activityQueue
	if e := in.Validate(); e != nil {
		return Started{}, e
	}
	run, e := c.temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: in.RequestID, TaskQueue: c.workflowQueue, WorkflowExecutionTimeout: 12 * time.Hour, WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE, WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING}, WorkflowName, in)
	if e != nil {
		var started *serviceerror.WorkflowExecutionAlreadyStarted
		if errors.As(e, &started) {
			return Started{in.RequestID, started.RunId}, nil
		}
		return Started{}, e
	}
	return Started{run.GetID(), run.GetRunID()}, nil
}

// Status queries compact progress and reconciles terminal Temporal cancellation/failure state.
// Inputs: workflow ID. Outputs: stored actor/matter scope and processing references.
// Effects: bounded Temporal reads; choose for polling both open and retained closed executions.
func (c *Client) Status(ctx context.Context, id string) (Progress, error) {
	var out Progress
	value, e := c.temporal.QueryWorkflow(ctx, id, "", StatusQueryName)
	if e != nil {
		return out, e
	}
	if e = value.Get(&out); e != nil {
		return out, e
	}
	desc, e := c.temporal.DescribeWorkflowExecution(ctx, id, "")
	if e != nil {
		return out, e
	}
	switch desc.WorkflowExecutionInfo.Status {
	case enums.WORKFLOW_EXECUTION_STATUS_CANCELED:
		out.Status = "cancelled"
		out.Reason = "cancelled"
	case enums.WORKFLOW_EXECUTION_STATUS_FAILED:
		out.Status = "failed"
	case enums.WORKFLOW_EXECUTION_STATUS_TIMED_OUT:
		out.Status = "failed"
		out.Reason = "workflow_timed_out"
	case enums.WORKFLOW_EXECUTION_STATUS_TERMINATED:
		out.Status = "failed"
		out.Reason = "workflow_terminated"
	}
	return out, nil
}

// Cancel requests native Temporal cancellation of the existing execution.
// Inputs: workflow ID whose actor and matter have already been checked by the handler.
// Outputs: RPC error or nil. Effects: cancellation propagates through Activity heartbeats.
// Choose instead of deleting document records or terminating the entire worker.
func (c *Client) Cancel(ctx context.Context, id string) error {
	return c.temporal.CancelWorkflow(ctx, id, "")
}
