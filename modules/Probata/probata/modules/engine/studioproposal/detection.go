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

	"github.com/Cursedpotential/probata/engine/sbvsummary"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	// SmsProposeWorkflowName is the registered type of the SMS Backup & Restore folder detection (one run per start).
	SmsProposeWorkflowName = "ContainerStudioSmsProposeWorkflow"
	// smsProposeTimeout bounds one detection: a directory walk of the vault mount and 64 KB per backup.
	smsProposeTimeout = 30 * time.Minute
	// smsSummaryTimeout bounds one backup's SBV summary: one streamed read of the whole XML (1.5 GB backups exist);
	// the Activity heartbeats every MiB, so a stall is seen within two minutes.
	smsSummaryTimeout = 4 * time.Hour
	// smsSummaryVersion marks runs that summarize each backup after the proposal (task sbvsummary, 2026-11-23).
	smsSummaryVersion = "sms-sbv-summaries"
	// maxSummaryFailures bounds the failure list the workflow result carries.
	maxSummaryFailures = 50
	// RescanWorkflowName is the registered type of the stored-candidate rescan (replaces the CLI command).
	RescanWorkflowName = "ContainerStudioCandidatesRescanWorkflow"
	// rescanTimeout bounds one rescan of every stored candidate (92 containers on 2026-11-17, with Unity lookups for
	// sources not found under the roots); the step heartbeats throughout, so a stall is seen within two minutes.
	rescanTimeout = 4 * time.Hour
)

var (
	rootIDPattern      = regexp.MustCompile(`^[A-Za-z0-9_.-]{1,200}$`)
	containerIDPattern = regexp.MustCompile(`^[A-Za-z0-9_.:-]{1,200}$`)
)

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

// SmsBackupRef is one backup XML of a proposed candidate, as propose_container_studio_sms lists it: its candidate
// package, member path, object locator (b2://bucket/key), registry format ID and size.
type SmsBackupRef struct {
	PackageID string `json:"package_id"`
	Path      string `json:"path"`
	SourceRef string `json:"source_ref"`
	Format    string `json:"format"`
	Size      int64  `json:"size,omitempty"`
}

// SmsProposeWorkflow suggests one folder of SMS Backup & Restore backups as one candidate container and records what
// each backup holds.
//
// Inputs: SmsProposeRequest (scan root ID and folder). Output: the step's result, references and counts only:
// {candidate_container_id, packages, files, attachments, saved, backups, summaries: {saved, failed: [{path,
// error}]}}. Effects:
//   - propose_container_studio_sms runs container_studio_sms_propose_step: the SMS detector matches file names and
//     root elements on the read-only vault mount (files of a provisional Takeout are skipped) and saves candidate
//     rows only. A repeat of the same folder gives the same candidate ID.
//   - Then, one backup at a time, summarize_sms_backup_activity streams the XML once through SBV in constant memory
//     (message count by type, people with contact names, first and last dates, declared count versus records seen;
//     no message text, nothing stored) and save_container_studio_sms_summary stores that summary on the candidate
//     package. A backup whose summary fails is listed under summaries.failed and the run goes on; the failure stays
//     visible as that Activity's failure in Temporal.
//
// Nothing is hashed, indexed, split, moved, copied or renamed, and no message is stored. Owner 2026-11-23 08:36:
// "A Go step in the worker streams the XML once through SBV's parser in constant memory and records the message
// count by type, the people (number and contact name) and the first and last dates on the candidate. Python only
// saves that result". Choose it to detect SMS backups from the engine (the Platform API's POST
// /api/studio/api/sms/sets/propose starts it); container creation and adoption stay Matt's, on /proposals.
// Summaries: Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary).
func SmsProposeWorkflow(ctx workflow.Context, request SmsProposeRequest) (map[string]any, error) {
	if err := request.valid(); err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	actx := workflow.WithActivityOptions(ctx, detectionActivityOptions(smsProposeTimeout))
	var summary map[string]any
	proposed := workflow.ExecuteActivity(actx, SmsProposeActivity,
		map[string]string{"root_id": request.RootID, "folder": request.Folder})
	if err := proposed.Get(ctx, &summary); err != nil {
		return summary, err
	}
	if workflow.GetVersion(ctx, smsSummaryVersion, workflow.DefaultVersion, 1) == workflow.DefaultVersion {
		return summary, nil
	}
	var refs struct {
		Backups []SmsBackupRef `json:"backups"`
	}
	if err := proposed.Get(ctx, &refs); err != nil {
		return summary, err
	}
	sctx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		ScheduleToStartTimeout: activityScheduleToStart,
		StartToCloseTimeout:    smsSummaryTimeout, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 10 * time.Second, MaximumInterval: time.Minute,
			MaximumAttempts: 3, NonRetryableErrorTypes: []string{sbvsummary.ErrorInvalid, sbvsummary.ErrorConfiguration}},
	})
	saved := 0
	failed := []map[string]string{}
	fail := func(path string, err error) {
		if len(failed) < maxSummaryFailures {
			failed = append(failed, map[string]string{"path": path, "error": err.Error()})
		}
	}
	for _, backup := range refs.Backups {
		var result sbvsummary.SummaryResult
		err := workflow.ExecuteActivity(sctx, sbvsummary.SummaryActivityName, sbvsummary.SummaryRequest{
			SourceRef: backup.SourceRef, Format: backup.Format}).Get(ctx, &result)
		if err != nil {
			fail(backup.Path, err)
			continue
		}
		err = workflow.ExecuteActivity(actx, SmsSummarySaveActivity, map[string]any{"package_id": backup.PackageID,
			"path": backup.Path, "source": result.Source, "summary": result.Summary}).Get(ctx, nil)
		if err != nil {
			fail(backup.Path, err)
			continue
		}
		saved++
	}
	if summary == nil {
		summary = map[string]any{}
	}
	summary["summaries"] = map[string]any{"saved": saved, "failed": failed, "backups": len(refs.Backups)}
	return summary, nil
}

// RescanRequest says whether a rescan writes, which candidates it covers and whether it looks for missing sources in
// Unity. Apply has no default: a nil Apply is refused.
type RescanRequest struct {
	Apply        *bool    `json:"apply"`
	ContainerIDs []string `json:"container_ids,omitempty"`
	Unity        *bool    `json:"unity,omitempty"`
}

func (in RescanRequest) activityInput() (map[string]any, error) {
	if in.Apply == nil {
		return nil, errors.New("apply is required: true replaces the candidate rows, false is a dry run")
	}
	if len(in.ContainerIDs) > 1000 {
		return nil, errors.New("at most 1000 container IDs")
	}
	for _, id := range in.ContainerIDs {
		if !containerIDPattern.MatchString(id) {
			return nil, errors.New("each container ID must be a candidate container ID")
		}
	}
	input := map[string]any{"apply": *in.Apply}
	if len(in.ContainerIDs) > 0 {
		input["container_ids"] = in.ContainerIDs
	}
	if in.Unity != nil {
		input["unity"] = *in.Unity
	}
	return input, nil
}

// RescanWorkflow re-runs today's detectors on stored candidate containers over their sources' current locations.
//
// Inputs: RescanRequest (apply required; optional container IDs and Unity lookup). Output: the step's totals and one
// compact row per container (status and counts). Effects: one Activity, rescan_container_studio_candidates, which
// runs container_studio_candidates_rescan_step (Container Studio's locations.rescan_candidates): a dry run writes
// nothing; with apply each rescanned candidate's rows are replaced. A provisional Takeout is re-detected only by the
// Takeout detector, and a candidate with a file inside one is left as it is (Matt 2026-11-18 08:52). Adopted
// packages, created containers and source files are never touched. Choose it instead of the removed CLI command
// `container-studio candidates rescan`; the Platform API's POST /api/studio/api/candidates/rescan starts it.
func RescanWorkflow(ctx workflow.Context, request RescanRequest) (map[string]any, error) {
	input, err := request.activityInput()
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	actx := workflow.WithActivityOptions(ctx, detectionActivityOptions(rescanTimeout))
	var summary map[string]any
	err = workflow.ExecuteActivity(actx, RescanActivity, input).Get(ctx, &summary)
	return summary, err
}
