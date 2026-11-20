package studioproposal

// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task smsflow). Container Studio's detections as Temporal workflows on
// the proffer worker, so a detection is started, tracked and traced by the engine instead of running inside an HTTP
// request or a hand-run CLI command (Matt: "You fix the process and fucking run it again."; E1 §2j). Modelled on
// ContainerStudioProposalWorkflow (workflow.go): the same task queue, Activity options and error classes, and the
// Activities run Container Studio as child steps of this worker (server/studio/steps.py), no HTTP hop.
//
// A detection writes candidate rows only. It creates no container, adopts nothing and moves nothing: container
// creation, package membership and the final commit stop at Matt (owner, 2026-11-16 11:13). Agents may start these
// flows (same ruling: "You should be able to start a flow").

import (
	"errors"
	"regexp"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	// SmsProposeWorkflowName is the registered type of the SMS Backup & Restore folder detection (one run per start).
	SmsProposeWorkflowName = "ContainerStudioSmsProposeWorkflow"
	// smsProposeTimeout bounds one detection: a directory walk of the vault mount and 64 KB per backup.
	smsProposeTimeout = 30 * time.Minute
)

var rootIDPattern = regexp.MustCompile(`^[A-Za-z0-9_.-]{1,200}$`)

// SmsProposeRequest names one folder of SMS Backup & Restore backups under a configured scan root.
// RootID is a key of CS_SCAN_ROOTS_JSON; Folder is the folder under it ("" for the root itself).
type SmsProposeRequest struct {
	RootID string `json:"root_id"`
	Folder string `json:"folder"`
}

func (in SmsProposeRequest) valid() error {
	if !rootIDPattern.MatchString(in.RootID) {
		return errors.New("root_id must be a configured scan root ID")
	}
	if len(in.Folder) > 2000 {
		return errors.New("folder must be at most 2000 characters")
	}
	for _, part := range strings.Split(in.Folder, "/") {
		if part == ".." {
			return errors.New("folder must stay under its root")
		}
	}
	return nil
}

// detectionActivityOptions are the proposal workflow's Activity options with a timeout for the job at hand: invalid
// input and configuration errors are final, anything else is retried a few times.
func detectionActivityOptions(timeout time.Duration) workflow.ActivityOptions {
	return workflow.ActivityOptions{
		ScheduleToStartTimeout: activityScheduleToStart,
		StartToCloseTimeout:    timeout, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute,
			MaximumAttempts: 3, NonRetryableErrorTypes: []string{ErrorInvalid, ErrorConfiguration}},
	}
}

// SmsProposeWorkflow suggests one folder of SMS Backup & Restore backups as one candidate container.
//
// Inputs: SmsProposeRequest (scan root ID and folder). Output: the step's summary, references only:
// {candidate_container_id, packages, files, attachments, saved}. Effects: one Activity, propose_container_studio_sms,
// which runs container_studio_sms_propose_step: the SMS detector matches file names and root elements on the
// read-only vault mount (no record read, nothing hashed, indexed, moved, copied or renamed; files of a provisional
// Takeout are skipped) and saves candidate rows only. A repeat of the same folder gives the same candidate ID.
// Choose it to detect SMS backups from the engine (the Platform API's POST /api/studio/api/sms/sets/propose starts
// it); container creation and adoption stay Matt's, on /proposals.
func SmsProposeWorkflow(ctx workflow.Context, request SmsProposeRequest) (map[string]any, error) {
	if err := request.valid(); err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	actx := workflow.WithActivityOptions(ctx, detectionActivityOptions(smsProposeTimeout))
	var summary map[string]any
	err := workflow.ExecuteActivity(actx, SmsProposeActivity,
		map[string]string{"root_id": request.RootID, "folder": request.Folder}).Get(ctx, &summary)
	return summary, err
}
