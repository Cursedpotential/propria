package datasets

import (
	"context"
	"encoding/json"
	"testing"

	"github.com/stretchr/testify/require"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/api/workflow/v1"
	"go.temporal.io/api/workflowservice/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/converter"
)

type temporalFixture struct {
	client.Client
	input     Input
	options   client.StartWorkflowOptions
	name      string
	progress  Progress
	state     enums.WorkflowExecutionStatus
	startErr  error
	cancelled string
}
type workflowRunFixture struct {
	client.WorkflowRun
	id string
}

// GetID returns the synthetic server-assigned workflow identity.
// Inputs: none. Outputs: ID. Effects: none; choose for client seam tests.
func (f workflowRunFixture) GetID() string { return f.id }

// GetRunID returns the synthetic server-assigned run identity.
// Inputs: none. Outputs: run ID. Effects: none; choose for client seam tests.
func (f workflowRunFixture) GetRunID() string { return "run-1" }

// ExecuteWorkflow captures queue and workflow options without opening another connection.
// Inputs: SDK request. Outputs: synthetic run or configured failure. Effects: test recorder only.
func (f *temporalFixture) ExecuteWorkflow(_ context.Context, o client.StartWorkflowOptions, w interface{}, args ...interface{}) (client.WorkflowRun, error) {
	f.options = o
	f.name = w.(string)
	f.input = args[0].(Input)
	return workflowRunFixture{id: o.ID}, f.startErr
}

type encodedFixture struct{ value any }

// HasValue reports the presence of a synthetic Temporal query value.
// Inputs: none. Outputs: true. Effects: none; choose for query response tests.
func (f encodedFixture) HasValue() bool { return true }

// Get decodes a synthetic query value using the same JSON field contract.
// Inputs: destination pointer. Outputs: decoding error or nil. Effects: destination assignment only.
func (f encodedFixture) Get(out interface{}) error {
	b, e := json.Marshal(f.value)
	if e != nil {
		return e
	}
	return json.Unmarshal(b, out)
}

// QueryWorkflow returns compact actor/matter progress without fetching source content.
// Inputs: query coordinates. Outputs: synthetic progress. Effects: none; choose for status tests.
func (f *temporalFixture) QueryWorkflow(context.Context, string, string, string, ...interface{}) (converter.EncodedValue, error) {
	return encodedFixture{f.progress}, nil
}

// DescribeWorkflowExecution returns authoritative synthetic terminal state.
// Inputs: workflow coordinates. Outputs: execution description. Effects: none; choose for status reconciliation tests.
func (f *temporalFixture) DescribeWorkflowExecution(context.Context, string, string) (*workflowservice.DescribeWorkflowExecutionResponse, error) {
	return &workflowservice.DescribeWorkflowExecutionResponse{WorkflowExecutionInfo: &workflow.WorkflowExecutionInfo{Status: f.state}}, nil
}

// CancelWorkflow records native cancellation without terminating a worker.
// Inputs: workflow ID. Outputs: nil. Effects: recorder assignment only.
func (f *temporalFixture) CancelWorkflow(_ context.Context, id, run string) error {
	f.cancelled = id
	return nil
}

// TestDatasetClientStartsOnExistingQueuesAndRejoinsClosedRun verifies durable identity and queue selection.
// Inputs: shared client and explicit existing queues. Outputs: actual IDs and stable duplicate result.
// Effects: SDK test recorder only; no new runtime resource is created.
func TestDatasetClientStartsOnExistingQueuesAndRejoinsClosedRun(t *testing.T) {
	f := &temporalFixture{}
	c, e := NewClient(f, "proffer-v1", "proffer-v1")
	require.NoError(t, e)
	in := datasetFixture()
	in.ActivityTaskQueue = "caller-cannot-select-queue"
	started, e := c.Start(context.Background(), in)
	require.NoError(t, e)
	require.Equal(t, Started{in.RequestID, "run-1"}, started)
	require.Equal(t, "proffer-v1", f.options.TaskQueue)
	require.Equal(t, "proffer-v1", f.input.ActivityTaskQueue)
	require.Equal(t, WorkflowName, f.name)
	require.Equal(t, enums.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE, f.options.WorkflowIDReusePolicy)
	f.startErr = serviceerror.NewWorkflowExecutionAlreadyStarted("already completed", "request", "original-run")
	started, e = c.Start(context.Background(), in)
	require.NoError(t, e)
	require.Equal(t, "original-run", started.RunID)
}

// TestDatasetClientStatusAndCancellationRespectTemporalTerminalState reconciles query progress with final server state.
// Inputs: a retained actor-scoped query and cancelled execution. Outputs: cancelled progress and native RPC.
// Effects: test recorder only; source and artifact content are never queried.
func TestDatasetClientStatusAndCancellationRespectTemporalTerminalState(t *testing.T) {
	f := &temporalFixture{progress: Progress{ActorSubjectUID: "owner", MatterID: "matter-1", Status: "running", ParsedRef: "artifact:parsed"}, state: enums.WORKFLOW_EXECUTION_STATUS_CANCELED}
	c, e := NewClient(f, "proffer-v1", "proffer-v1")
	require.NoError(t, e)
	out, e := c.Status(context.Background(), "dataset-document:test")
	require.NoError(t, e)
	require.Equal(t, "cancelled", out.Status)
	require.Equal(t, "artifact:parsed", out.ParsedRef)
	require.Equal(t, "owner", out.ActorSubjectUID)
	require.NoError(t, c.Cancel(context.Background(), "dataset-document:test"))
	require.Equal(t, "dataset-document:test", f.cancelled)
}
