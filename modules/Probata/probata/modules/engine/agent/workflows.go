package agent

import (
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// Names of the agent's own workflows and Activity. They run on the worker's existing task queue once
// RegisterWorkflows is called from profferworker.Run (pending: worker.go is owned by another session until its
// branches merge; see the package report).
const (
	// RunContainerWorkflowName starts each package of a container, in order, as a PackageProcessWorkflow child.
	RunContainerWorkflowName = "agent_run_container_workflow"
	// ToolWorkflowName runs one allowed Activity for the agent, so the call is durable and traced.
	ToolWorkflowName = "agent_tool_workflow"
	// BrainReadActivityName is the read-only Brain HTTP read.
	BrainReadActivityName = "agent_brain_read_activity"
	// RunContainerProgressQuery reports which packages were started or skipped so far.
	RunContainerProgressQuery = "progress"
)

// toolActivities is the closed list of Activities ToolWorkflow may run, with their timeouts. Anything else is
// refused: the agent cannot reach a decision, membership write, container or commit Activity through it (the
// membership entry below is the read-only read).
var toolActivities = map[string]workflow.ActivityOptions{
	superindex.SBVExtractContextActivityName: {
		StartToCloseTimeout: 72 * time.Hour, HeartbeatTimeout: 10 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3},
	},
	BrainReadActivityName: {
		StartToCloseTimeout: 2 * time.Minute,
		RetryPolicy:         &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 10 * time.Second, MaximumAttempts: 3},
	},
	// The read-only Container Studio read of Matt's containers, adopted packages and processing queue (list_queue;
	// Claude Code · Opus 5.5 · 2026-11-20, task queuebuild).
	studioproposal.MembershipReadActivity: {
		StartToCloseTimeout: 10 * time.Minute, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3,
			NonRetryableErrorTypes: []string{studioproposal.ErrorInvalid, studioproposal.ErrorConfiguration}},
	},
	studioproposal.SplitChatExportActivity: {
		StartToCloseTimeout: 20 * time.Minute, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3,
			NonRetryableErrorTypes: []string{studioproposal.ErrorInvalid, studioproposal.ErrorConfiguration}},
	},
	studioproposal.RecoverChatWorksActivity: {
		StartToCloseTimeout: 20 * time.Minute, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3,
			NonRetryableErrorTypes: []string{studioproposal.ErrorInvalid, studioproposal.ErrorConfiguration}},
	},
}

// ToolRequest is ToolWorkflow's input: one allowed Activity and its JSON argument.
type ToolRequest struct {
	Activity string          `json:"activity"`
	Input    json.RawMessage `json:"input"`
}

// ToolWorkflow runs exactly one allowed Activity and returns its JSON result.
// Inputs: a ToolRequest. Outputs: the Activity's result as raw JSON. Effects: those of the one Activity. Pick it for
// every agent tool that is an Activity rather than a workflow start, query or signal (§2f: every step durable and
// traced). It refuses any Activity not in toolActivities.
func ToolWorkflow(ctx workflow.Context, request ToolRequest) (json.RawMessage, error) {
	options, ok := toolActivities[request.Activity]
	if !ok {
		return nil, temporal.NewNonRetryableApplicationError("activity is not an agent tool: "+request.Activity, "AgentToolRefused", nil)
	}
	var result json.RawMessage
	err := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), request.Activity, request.Input).Get(ctx, &result)
	return result, err
}

// RunContainerRequest is RunContainerWorkflow's input.
// PackageIDs are the container's adopted packages in the order Matt wants them run. RequestKey names each package's
// run together with its package ID (PackageWorkflowID), so running the same container again with the same key skips
// every package whose run already exists.
type RunContainerRequest struct {
	ContainerID       string   `json:"container_id"`
	PackageIDs        []string `json:"package_ids"`
	RequestKey        string   `json:"request_key"`
	Subject           string   `json:"subject"`
	MatterID          string   `json:"matter_id"`
	ActivityTaskQueue string   `json:"activity_task_queue"`
}

// Validate refuses a request without a container, packages, key or identity.
// Inputs: none. Outputs: an error naming the problem. Effects: none.
func (r RunContainerRequest) Validate() error {
	if strings.TrimSpace(r.ContainerID) == "" || strings.TrimSpace(r.RequestKey) == "" || strings.TrimSpace(r.Subject) == "" || strings.TrimSpace(r.MatterID) == "" {
		return errors.New("container, request key, subject and matter required")
	}
	if len(r.PackageIDs) == 0 || len(r.PackageIDs) > 500 {
		return errors.New("1-500 package IDs required")
	}
	seen := map[string]bool{}
	for _, id := range r.PackageIDs {
		if strings.TrimSpace(id) == "" || seen[id] {
			return errors.New("package IDs must be non-empty and distinct")
		}
		seen[id] = true
	}
	return nil
}

// PackageStart records what RunContainerWorkflow did with one package.
type PackageStart struct {
	PackageID  string `json:"package_id"`
	WorkflowID string `json:"workflow_id"`
	// Outcome is "started", "skipped_existing" (a run with this ID already exists) or "failed".
	Outcome string `json:"outcome"`
	Error   string `json:"error,omitempty"`
}

// RunContainerResult is RunContainerWorkflow's result and its progress query answer.
type RunContainerResult struct {
	ContainerID string         `json:"container_id"`
	Packages    []PackageStart `json:"packages"`
}

// RunContainerWorkflow starts each package of a container, in order, as an abandoned PackageProcessWorkflow child.
// Inputs: a RunContainerRequest. Outputs: one PackageStart per package. Effects: one child start per package, with
// the same workflow ID scheme, payload and reuse policy as the Intake starter; nothing else. A package whose run
// already exists is skipped, not started twice. It does not wait for the runs to finish: each run waits on Matt at
// its pauses for as long as he takes, and keeps running after this workflow closes (ParentClosePolicy ABANDON).
// Which packages exist and are adopted is decided by each run's own resolve step, which reads only the Platform's
// committed members; the agent adds no gate of its own.
func RunContainerWorkflow(ctx workflow.Context, request RunContainerRequest) (RunContainerResult, error) {
	result := RunContainerResult{ContainerID: request.ContainerID}
	if err := workflow.SetQueryHandler(ctx, RunContainerProgressQuery, func() (RunContainerResult, error) { return result, nil }); err != nil {
		return result, err
	}
	if err := request.Validate(); err != nil {
		return result, temporal.NewNonRetryableApplicationError(err.Error(), "AgentRunContainerRequest", nil)
	}
	for _, packageID := range request.PackageIDs {
		start := PackageStart{PackageID: packageID}
		workflowID, err := PackageWorkflowID(packageID, request.RequestKey)
		if err != nil {
			start.Outcome, start.Error = "failed", err.Error()
			result.Packages = append(result.Packages, start)
			continue
		}
		start.WorkflowID = workflowID
		childCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
			WorkflowID:            workflowID,
			TaskQueue:             workflow.GetInfo(ctx).TaskQueueName,
			ParentClosePolicy:     enums.PARENT_CLOSE_POLICY_ABANDON,
			WorkflowIDReusePolicy: enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY,
		})
		child := workflow.ExecuteChildWorkflow(childCtx, packageprocess.PackageProcessWorkflowName, packageRequest(packageID, request.RequestKey, request.Subject, request.MatterID, request.ActivityTaskQueue))
		var execution workflow.Execution
		if err := child.GetChildWorkflowExecution().Get(ctx, &execution); err != nil {
			if temporal.IsWorkflowExecutionAlreadyStartedError(err) {
				start.Outcome = "skipped_existing"
			} else {
				start.Outcome, start.Error = "failed", err.Error()
			}
		} else {
			start.Outcome = "started"
		}
		result.Packages = append(result.Packages, start)
	}
	return result, nil
}

// packageRequest builds the PackageProcessWorkflow start payload exactly as the Intake starter does.
// Inputs: package ID, request key, the agent's subject, the matter and the activity queue. Outputs: the payload.
// Effects: none.
func packageRequest(packageID, requestKey, subject, matterID, queue string) packageprocess.ProcessRequest {
	return packageprocess.ProcessRequest{
		Subject: subject, MatterID: matterID, RequestKey: requestKey, PackageID: packageID,
		ActivityTaskQueue: queue, ContextProductsVersion: ContextProductsVersion,
	}
}

// Registrar is the part of a Temporal worker RegisterWorkflows needs.
type Registrar interface {
	RegisterWorkflowWithOptions(w interface{}, options workflow.RegisterOptions)
	RegisterActivityWithOptions(a interface{}, options activity.RegisterOptions)
}

// RegisterWorkflows registers the agent's workflows (run container, tool, processing queue and queue status), its Brain
// read Activity and the queue's run-state Activity on the worker.
// Inputs: the worker and the Brain reader (nil when BRAIN_BASE_URL is unset: the Activity then fails with a
// non-retryable error naming the setting). Outputs: none. Effects: registration only. Call it once from
// profferworker.Run, beside the other registrations; sbv_extract_context_activity is already registered there.
func RegisterWorkflows(registrar Registrar, brain *BrainReader) {
	registrar.RegisterWorkflowWithOptions(RunContainerWorkflow, workflow.RegisterOptions{Name: RunContainerWorkflowName})
	registrar.RegisterWorkflowWithOptions(ToolWorkflow, workflow.RegisterOptions{Name: ToolWorkflowName})
	registrar.RegisterActivityWithOptions(brain.Read, activity.RegisterOptions{Name: BrainReadActivityName})
	registerQueue(registrar)
}

// toolWorkflowID names one tool call: the tool, then a hash of its input, so the same call joins the same run.
// Inputs: the Activity name and the input JSON. Outputs: the workflow ID. Effects: none.
func toolWorkflowID(activityName string, input []byte) string {
	return fmt.Sprintf("agent-tool-%s-%s", activityName, shortHash(input))
}
