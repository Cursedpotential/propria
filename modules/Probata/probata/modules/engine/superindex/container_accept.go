package superindex

import (
	"fmt"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// ContainerAcceptWorkflowName identifies Container Studio's Accept (plan C4): record an accepted container in the
// platform catalog and mark its copies in the Superindex. Inputs: none. Outputs: the registered name. Effects: none.
const ContainerAcceptWorkflowName = "ContainerAcceptWorkflow"

// Python Activity names for Accept (registered by the Intake worker beside register_declaration).
const (
	containerAcceptRowsActivity = "intake_accept_container_rows_activity"
	containerAcceptMarkActivity = "intake_accept_superindex_mark_activity"
)

// ContainerAcceptCommand names one staged Container Studio bundle by its outbox ID and hash.
// Inputs: trusted actor and matter, the kit outbox ID and bundle SHA-256, the Python Activity queue. Outputs:
// workflow payload. Effects: none. The bundle itself stays in the platform catalog's import record
// (context_container_import), so a 30,000-member Takeout never travels through Temporal history.
type ContainerAcceptCommand struct {
	Subject           string `json:"subject"`
	MatterID          string `json:"matter_id"`
	OutboxID          string `json:"outbox_id"`
	BundleHash        string `json:"bundle_hash"`
	ContainerID       string `json:"container_id"`
	ActivityTaskQueue string `json:"activity_task_queue"`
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

// ContainerAcceptWorkflow writes one accepted container to the platform catalog, then marks its copies in si.
// Inputs: ContainerAcceptCommand. Outputs: ContainerAcceptReceipt. Effects: two Python Activities in order —
// catalog rows in SurrealDB intake/context (container, members, package members, one unit row per kept package),
// then si.si_intake_mark rows. Both are idempotent, so the workflow ID "accept-"+outbox_id makes a second Accept
// return the same receipt. Pick it over ContainerWorkflow (the retired PR 49 marking flow) for anything Container
// Studio accepts; it never moves bytes (that is C5) and never starts processing.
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
	if err := workflow.ExecuteActivity(ctx, containerAcceptRowsActivity, command).Get(ctx, &rows); err != nil {
		return receipt, err
	}
	var mark containerAcceptMark
	if err := workflow.ExecuteActivity(ctx, containerAcceptMarkActivity, command).Get(ctx, &mark); err != nil {
		return receipt, fmt.Errorf("catalog rows written, Superindex mark failed: %w", err)
	}
	receipt = ContainerAcceptReceipt{BundleHash: command.BundleHash, PlatformRecordID: command.ContainerID,
		ContainerID: command.ContainerID, CatalogRevision: rows.CatalogRevision, UnitIDs: rows.UnitIDs,
		MemberCount: rows.MemberCount, Destination: rows.Destination, SuperindexMarked: mark.Marked,
		SuperindexSkip: mark.Unmarked, SuperindexDetail: mark.Detail}
	return receipt, nil
}
