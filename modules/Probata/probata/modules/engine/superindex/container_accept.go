package superindex

import (
	"fmt"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// ContainerAcceptWorkflowName identifies Container Studio's Accept (plan C4): record an accepted container in the
// platform catalog after marking and moving its copies. Inputs: none. Outputs: the registered name. Effects: none.
const ContainerAcceptWorkflowName = "ContainerAcceptWorkflow"

// ContainerAcceptV2WorkflowName is reserved for workers that can move before publishing.
const ContainerAcceptV2WorkflowName = "ContainerAcceptWorkflowV2"

// ContainerAcceptV2Workflow runs the move-first contract under a distinct Temporal name.
// Inputs: exact staged bundle reference. Output: transfer and Intake catalog receipt.
// Effects: same Activities as ContainerAcceptWorkflow; use for new Studio Accept calls.
func ContainerAcceptV2Workflow(ctx workflow.Context, command ContainerAcceptCommand) (ContainerAcceptReceipt, error) {
	return ContainerAcceptWorkflow(ctx, command)
}

// Python Activity names for Accept (registered by the Intake worker beside register_declaration).
const (
	containerAcceptRowsActivity = "intake_accept_container_rows_activity"
	containerAcceptMarkActivity = "intake_accept_superindex_mark_activity"
	containerAcceptMoveActivity = "intake_accept_container_move_activity"
)

// ContainerAcceptCommand names one staged Container Studio bundle by its outbox ID and hash.
// Inputs: trusted actor and matter, the kit outbox ID and bundle SHA-256, the Python Activity queue. Outputs:
// workflow payload. Effects: none. The Studio outbox bundle reaches the worker through its exact
// B2 handoff version, so the complete bundle never travels through Temporal history.
type ContainerAcceptCommand struct {
	Subject           string `json:"subject"`
	MatterID          string `json:"matter_id"`
	OutboxID          string `json:"outbox_id"`
	BundleHash        string `json:"bundle_hash"`
	BundleVersion     string `json:"bundle_version,omitempty"`
	ContainerID       string `json:"container_id"`
	ActivityTaskQueue string `json:"activity_task_queue"`
	TransferVersion   string `json:"transfer_version,omitempty"`
}

// ContainerAcceptReceipt is what Accept hands back to Container Studio to acknowledge its outbox.
// Inputs: Activity results. Outputs: receipt echoing the exact bundle hash and the platform record ID (the
// container ID). Effects: none.
type ContainerAcceptReceipt struct {
	BundleHash       string            `json:"bundle_hash"`
	PlatformRecordID string            `json:"platform_record_id"`
	ContainerID      string            `json:"container_id"`
	CatalogRevision  int64             `json:"catalog_revision"`
	UnitIDs          map[string]string `json:"unit_ids"`
	MemberCount      int64             `json:"member_count"`
	Destination      string            `json:"destination"`
	SuperindexMarked int64             `json:"si_marked"`
	SuperindexSkip   int64             `json:"si_unmarked"`
	SuperindexDetail string            `json:"si_detail"`
	TransferVersion  string            `json:"transfer_version,omitempty"`
}

// containerAcceptRows is the catalog Activity's result.
type containerAcceptRows struct {
	CatalogRevision int64             `json:"catalog_revision"`
	UnitIDs         map[string]string `json:"unit_ids"`
	MemberCount     int64             `json:"member_count"`
	Destination     string            `json:"destination"`
}

// containerAcceptMark is the Superindex Activity's result.
type containerAcceptMark struct {
	Marked   int64  `json:"marked"`
	Unmarked int64  `json:"unmarked"`
	Detail   string `json:"detail"`
}

// ContainerAcceptWorkflow marks the container, verifies its Case Vault move, then publishes the Intake catalog.
// Inputs: ContainerAcceptCommand. Output: ContainerAcceptReceipt with the B2 transfer receipt version.
// Effects: durable Superindex mark, version-pinned B2 move, then Intake rows. Processing starts separately.
// Choose this for Container Studio Accept. The version marker keeps older histories replayable.
func ContainerAcceptWorkflow(ctx workflow.Context, command ContainerAcceptCommand) (ContainerAcceptReceipt, error) {
	var receipt ContainerAcceptReceipt
	for name, value := range map[string]string{"subject": command.Subject, "matter_id": command.MatterID,
		"outbox_id": command.OutboxID, "bundle_hash": command.BundleHash, "container_id": command.ContainerID} {
		if strings.TrimSpace(value) == "" {
			return receipt, temporal.NewNonRetryableApplicationError("Accept needs "+name, "ContainerAccept", nil)
		}
	}
	queue := command.ActivityTaskQueue
	if queue == "" {
		queue = TaskQueue
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		TaskQueue: queue, ScheduleToStartTimeout: PythonScheduleToStart, StartToCloseTimeout: 20 * time.Minute,
		HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 30 * time.Second, MaximumAttempts: 5,
			NonRetryableErrorTypes: []string{"ContainerAcceptRefused"}},
	})
	var rows containerAcceptRows
	var mark containerAcceptMark
	if workflow.GetVersion(ctx, "container-mark-move-catalog", workflow.DefaultVersion, 1) == workflow.DefaultVersion {
		if err := workflow.ExecuteActivity(ctx, containerAcceptRowsActivity, command).Get(ctx, &rows); err != nil {
			return receipt, err
		}
		if err := workflow.ExecuteActivity(ctx, containerAcceptMarkActivity, command).Get(ctx, &mark); err != nil {
			return receipt, fmt.Errorf("legacy catalog rows written, Superindex mark failed: %w", err)
		}
	} else {
		if command.BundleVersion == "" {
			return receipt, temporal.NewNonRetryableApplicationError("Accept needs the exact B2 bundle version", "ContainerAcceptRefused", nil)
		}
		if err := workflow.ExecuteActivity(ctx, containerAcceptMarkActivity, command).Get(ctx, &mark); err != nil {
			return receipt, fmt.Errorf("container mark failed: %w", err)
		}
		if mark.Marked == 0 || mark.Unmarked != 0 {
			return receipt, temporal.NewNonRetryableApplicationError("whole container must be marked before move", "ContainerAcceptRefused", nil)
		}
		moveCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
			TaskQueue: queue, ScheduleToStartTimeout: PythonScheduleToStart, StartToCloseTimeout: 12 * time.Hour,
			HeartbeatTimeout: 2 * time.Minute,
			RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 30 * time.Second,
				MaximumAttempts: 5, NonRetryableErrorTypes: []string{"ContainerAcceptRefused"}},
		})
		if err := workflow.ExecuteActivity(moveCtx, containerAcceptMoveActivity, command).Get(ctx, &command.TransferVersion); err != nil {
			return receipt, fmt.Errorf("Case Vault move failed before catalog publication: %w", err)
		}
		if command.TransferVersion == "" {
			return receipt, temporal.NewNonRetryableApplicationError("Case Vault move returned no pinned receipt", "ContainerAcceptRefused", nil)
		}
		if err := workflow.ExecuteActivity(ctx, containerAcceptRowsActivity, command).Get(ctx, &rows); err != nil {
			return receipt, fmt.Errorf("container moved; Intake catalog publication failed: %w", err)
		}
	}
	receipt = ContainerAcceptReceipt{BundleHash: command.BundleHash, PlatformRecordID: command.ContainerID,
		ContainerID: command.ContainerID, CatalogRevision: rows.CatalogRevision, UnitIDs: rows.UnitIDs,
		MemberCount: rows.MemberCount, Destination: rows.Destination, SuperindexMarked: mark.Marked,
		SuperindexSkip: mark.Unmarked, SuperindexDetail: mark.Detail, TransferVersion: command.TransferVersion}
	return receipt, nil
}
