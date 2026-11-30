package superindex

import (
	"encoding/json"
	"errors"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// ContainerWorkflowName identifies select-and-mark orchestration for containers and packages (ADR-0101).
// Inputs: none. Outputs: the registered workflow name. Effects: none.
const ContainerWorkflowName = "ContainerWorkflow"

// ContainerProgressQuery is the Temporal query that returns the live ContainerProgress.
// Inputs: none. Outputs: the query name. Effects: none.
const ContainerProgressQuery = "progress"

// Container kinds, step states and workflow states reported by ContainerProgress.
const (
	ContainerKindContainer = "container"
	ContainerKindPackage   = "package"
	// ContainerKindPackageManifest republishes an existing package's manifest from its stored member rows.
	ContainerKindPackageManifest = "package_manifest"

	ContainerStepPending   = "pending"
	ContainerStepRunning   = "running"
	ContainerStepCompleted = "completed"
	ContainerStepSkipped   = "skipped"
	// ContainerStepBlocked means the step could not run for want of configuration (no manifest write credential).
	ContainerStepBlocked = "blocked"
	ContainerStepFailed  = "failed"

	ContainerStateRunning              = "running"
	ContainerStateCompleted            = "completed"
	ContainerStateCompletedWithWarning = "completed_with_warnings"
	ContainerStateFailed               = "failed"

	containerMaxError = 500
)

// Python Activity names (registered on the Go worker's queue).
const (
	containerMembersActivity   = "intake_container_members_activity"
	containerInventoryActivity = "intake_archive_inventory_activity"
	containerManifestActivity  = "intake_write_manifest_activity"
	containerMarkActivity      = "intake_mark_container_activity"
	packageMembersActivity     = "intake_package_members_activity"
	packageMarkActivity        = "intake_mark_package_activity"
)

// ContainerCommand is the complete select-and-mark command for one container or package.
// Inputs: trusted LIVE actor/matter, request key, the selected path inside a root, and for a package its
// name and member selectors. Outputs: workflow payload. Effects: none; it carries no member list for a
// container (members are paged in the catalog, so there is no member-count or body-size cap) and no bytes.
type ContainerCommand struct {
	Kind              string          `json:"kind"`
	Subject           string          `json:"subject"`
	MatterID          string          `json:"matter_id"`
	RequestKey        string          `json:"request_key"`
	ContainerID       string          `json:"container_id"`
	Root              string          `json:"root"`
	Path              string          `json:"path"`
	Base              string          `json:"base"`
	PathKind          string          `json:"path_kind"`
	Label             string          `json:"label"`
	PackageID         string          `json:"package_id,omitempty"`
	PackageName       string          `json:"package_name,omitempty"`
	Fingerprint       string          `json:"fingerprint,omitempty"`
	Members           json.RawMessage `json:"members,omitempty"`
	ActivityTaskQueue string          `json:"activity_task_queue,omitempty"`
}

// ContainerStep is the observable state of one step.
// Inputs: workflow bookkeeping. Outputs: JSON for the progress query and final result. Effects: none.
type ContainerStep struct {
	Name   string `json:"name"`
	State  string `json:"state"`
	Detail string `json:"detail,omitempty"`
}

// ContainerProgress is both the `progress` query answer and the workflow result.
// Inputs: workflow bookkeeping. Outputs: ids, overall state and ordered steps. Effects: none.
type ContainerProgress struct {
	ContainerID string          `json:"container_id"`
	PackageID   string          `json:"package_id,omitempty"`
	State       string          `json:"state"`
	Steps       []ContainerStep `json:"steps"`
}

// containerStepInput is what each Python Activity receives: the command plus earlier steps' small results.
type containerStepInput struct {
	Command    ContainerCommand       `json:"command"`
	Members    map[string]interface{} `json:"members,omitempty"`
	Inventory  map[string]interface{} `json:"inventory,omitempty"`
	Manifest   map[string]interface{} `json:"manifest,omitempty"`
	MarkedAt   string                 `json:"marked_at"`
	WorkflowID string                 `json:"workflow_id"`
}

func (p *ContainerProgress) snapshot() ContainerProgress {
	out := *p
	out.Steps = append([]ContainerStep(nil), p.Steps...)
	return out
}

func (c ContainerCommand) validate() error {
	for _, v := range []string{c.Subject, c.MatterID, c.RequestKey, c.ContainerID, c.Root, c.Path, c.Base} {
		if strings.TrimSpace(v) == "" {
			return errors.New("subject, matter, request key, container, root and path required")
		}
	}
	switch c.Kind {
	case ContainerKindContainer:
		if c.PathKind != "folder" && c.PathKind != "archive" {
			return errors.New("path_kind must be folder or archive")
		}
	case ContainerKindPackage:
		if strings.TrimSpace(c.PackageID) == "" || strings.TrimSpace(c.PackageName) == "" || len(c.Members) == 0 {
			return errors.New("package needs an id, a name and member selectors")
		}
	case ContainerKindPackageManifest:
		if strings.TrimSpace(c.PackageID) == "" || strings.TrimSpace(c.PackageName) == "" {
			return errors.New("package manifest republish needs the package id and name")
		}
		if len(c.Members) != 0 {
			return errors.New("package manifest republish keeps the pinned members; send no member selectors")
		}
	default:
		return errors.New("kind must be container, package or package_manifest")
	}
	return nil
}

func containerFailureMessage(err error) string {
	message := err.Error()
	var app *temporal.ApplicationError
	if errors.As(err, &app) && app.Message() != "" {
		message = app.Message()
	}
	if len(message) > containerMaxError {
		message = message[:containerMaxError]
	}
	return message
}

func resultDetail(result map[string]interface{}) string {
	if detail, ok := result["detail"].(string); ok {
		return detail
	}
	return ""
}

// ContainerWorkflow selects and marks one container or package: pin members, inventory, write the manifest, record the mark.
// Inputs: a LIVE ContainerCommand. Outputs: the final ContainerProgress (also served by the `progress` query
// while running: ordered steps with state and detail). Effects: Python Activities on the command's
// ActivityTaskQueue or the workflow's own queue, strictly in order. A container runs intake_container_members_activity
// (pin every member's B2 version into the catalog, paged), intake_archive_inventory_activity (only when it has
// an archive: zip central directory by ranged GET, tar.gz streamed, entries mapped to extracted files with every
// mismatch recorded), intake_write_manifest_activity (the `.propria.json` next to the files, as a new B2
// version) and intake_mark_container_activity. A package runs intake_package_members_activity,
// intake_write_manifest_activity and intake_mark_package_activity. A package_manifest run (republish after a
// manifest that could not be written) skips member resolution: the Activities read the package's stored
// member rows, so the package keeps its ID and pinned members, and it runs only intake_write_manifest_activity
// and intake_mark_package_activity. A manifest that cannot be written for want
// of the write credential is a `blocked` step, never a silent success: the mark is still recorded with the
// manifest explicitly pending and the run ends completed_with_warnings. Marking moves, copies and deletes
// nothing. Choose it to select an export; processing is a separate later workflow.
func ContainerWorkflow(ctx workflow.Context, in ContainerCommand) (ContainerProgress, error) {
	progress := &ContainerProgress{ContainerID: in.ContainerID, PackageID: in.PackageID, State: ContainerStateRunning, Steps: []ContainerStep{}}
	if err := workflow.SetQueryHandler(ctx, ContainerProgressQuery, func() (ContainerProgress, error) {
		return progress.snapshot(), nil
	}); err != nil {
		return *progress, err
	}
	if err := in.validate(); err != nil {
		progress.State = ContainerStateFailed
		return progress.snapshot(), temporal.NewNonRetryableApplicationError("Exact LIVE container selection required: "+err.Error(), "ContainerSelection", nil)
	}
	names := []string{"pin_members", "archive_inventory", "write_manifest", "mark_catalog"}
	switch in.Kind {
	case ContainerKindPackage:
		names = []string{"resolve_members", "write_manifest", "mark_catalog"}
	case ContainerKindPackageManifest:
		names = []string{"write_manifest", "mark_catalog"}
	}
	for _, name := range names {
		progress.Steps = append(progress.Steps, ContainerStep{Name: name, State: ContainerStepPending})
	}
	queue := in.ActivityTaskQueue
	if queue == "" {
		queue = workflow.GetInfo(ctx).TaskQueueName
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		TaskQueue: queue, ScheduleToStartTimeout: PythonScheduleToStart, StartToCloseTimeout: 6 * time.Hour, HeartbeatTimeout: 10 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3,
			NonRetryableErrorTypes: []string{"ContainerSelection"}},
	})
	step := containerStepInput{Command: in, MarkedAt: workflow.Now(ctx).UTC().Format(time.RFC3339), WorkflowID: workflow.GetInfo(ctx).WorkflowExecution.ID}
	run := func(index int, activityName string, input containerStepInput) (map[string]interface{}, error) {
		progress.Steps[index].State = ContainerStepRunning
		var result map[string]interface{}
		if err := workflow.ExecuteActivity(ctx, activityName, input).Get(ctx, &result); err != nil {
			progress.Steps[index].State, progress.Steps[index].Detail = ContainerStepFailed, containerFailureMessage(err)
			progress.State = ContainerStateFailed
			return nil, err
		}
		progress.Steps[index].State, progress.Steps[index].Detail = ContainerStepCompleted, resultDetail(result)
		return result, nil
	}
	manifestStep := func(index int, input containerStepInput) (map[string]interface{}, error) {
		manifest, err := run(index, containerManifestActivity, input)
		if err != nil {
			return nil, err
		}
		status, _ := manifest["status"].(string)
		switch status {
		case "written":
		case "credential_missing":
			progress.Steps[index].State, progress.Steps[index].Detail = ContainerStepBlocked, resultDetail(manifest)
		default:
			progress.Steps[index].State, progress.Steps[index].Detail = ContainerStepFailed, resultDetail(manifest)
		}
		return manifest, nil
	}
	var manifest map[string]interface{}
	var err error
	if in.Kind == ContainerKindPackageManifest {
		// No Members: the Activities count the stored package member rows instead of re-resolving selectors.
		if manifest, err = manifestStep(0, step); err != nil {
			return progress.snapshot(), err
		}
		step.Manifest = manifest
		if _, err = run(1, packageMarkActivity, step); err != nil {
			return progress.snapshot(), err
		}
	} else if in.Kind == ContainerKindPackage {
		if step.Members, err = run(0, packageMembersActivity, step); err != nil {
			return progress.snapshot(), err
		}
		if manifest, err = manifestStep(1, step); err != nil {
			return progress.snapshot(), err
		}
		step.Manifest = manifest
		if _, err = run(2, packageMarkActivity, step); err != nil {
			return progress.snapshot(), err
		}
	} else {
		if step.Members, err = run(0, containerMembersActivity, step); err != nil {
			return progress.snapshot(), err
		}
		if step.Members["archive"] != nil {
			if step.Inventory, err = run(1, containerInventoryActivity, step); err != nil {
				return progress.snapshot(), err
			}
		} else {
			progress.Steps[1].State, progress.Steps[1].Detail = ContainerStepSkipped, "no archive"
		}
		if manifest, err = manifestStep(2, step); err != nil {
			return progress.snapshot(), err
		}
		step.Manifest = manifest
		if _, err = run(3, containerMarkActivity, step); err != nil {
			return progress.snapshot(), err
		}
	}
	progress.State = ContainerStateCompleted
	if status, _ := manifest["status"].(string); status != "written" {
		progress.State = ContainerStateCompletedWithWarning
	}
	return progress.snapshot(), nil
}
