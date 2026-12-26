package agent

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
)

// ValidatedPackageTask carries the verified caller and adopted package selection from
// the Platform's existing membership reader. It contains no evidence bytes and
// cannot select a format, parser or destination. The optional vault queue is
// resolved by the existing Platform placement configuration, not the user.
type ValidatedPackageTask struct {
	PackageID              string `json:"package_id"`
	RequestKey             string `json:"request_key"`
	Subject                string `json:"subject"`
	MatterID               string `json:"matter_id"`
	VaultActivityTaskQueue string `json:"vault_activity_task_queue,omitempty"`
}

// PackageTaskStarter submits an already validated package task to the existing
// durable PackageProcessWorkflow. A required vault queue is separate from the
// workflow and default activity queues. Configuration belongs to the worker.
type PackageTaskStarter struct {
	Temporal      TemporalAPI
	WorkflowQueue string
	ActivityQueue string
}

// Start decodes the private command and starts or joins the package workflow.
// The caller is the Platform API after committed membership and identity checks;
// do not expose this method as an unrestricted model tool. The exact package
// ID/request key selects an existing workflow on repeat submission. Only failed
// runs may be restarted; the workflow owns all decisions, progress and retries.
// Start returns the durable workflow and run IDs without waiting for review.
func (s PackageTaskStarter) Start(ctx context.Context, raw json.RawMessage) (any, error) {
	var task ValidatedPackageTask
	if err := decodeStrict(raw, &task); err != nil {
		return nil, err
	}
	if len(task.PackageID) < 1 || len(task.PackageID) > 512 || len(task.RequestKey) < 1 || len(task.RequestKey) > 512 {
		return nil, errors.New("package_id and request_key must be 1-512 characters")
	}
	if s.Temporal == nil || strings.TrimSpace(s.WorkflowQueue) == "" || strings.TrimSpace(s.ActivityQueue) == "" {
		return nil, errors.New("package workflow and activity queues are required")
	}
	request := packageRequest(task.PackageID, task.RequestKey, task.Subject, task.MatterID, s.ActivityQueue)
	if err := request.Validate(); err != nil {
		return nil, err
	}
	request.VaultActivityTaskQueue = task.VaultActivityTaskQueue
	return startPackageWorkflow(ctx, s.Temporal, s.WorkflowQueue, request)
}

// startPackageWorkflow is the shared durable submission operation. Callers
// must establish authority before dispatch. No source or review state is
// changed here; the existing workflow handles the complete package process.
func startPackageWorkflow(ctx context.Context, temporalClient TemporalAPI, queue string, request packageprocess.ProcessRequest) (map[string]string, error) {
	workflowID, err := PackageWorkflowID(request.PackageID, request.RequestKey)
	if err != nil {
		return nil, err
	}
	run, err := temporalClient.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
		ID:                       workflowID,
		TaskQueue:                queue,
		WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
		WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY,
	}, packageprocess.PackageProcessWorkflowName, request)
	if err != nil {
		return nil, fmt.Errorf("start refused: %w", err)
	}
	return map[string]string{"workflow_id": run.GetID(), "run_id": run.GetRunID()}, nil
}
