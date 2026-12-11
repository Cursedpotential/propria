package studioproposal

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task s4move: the two approval Activities moved from the Intake Python
// worker to this Go package on the proffer worker; owner 2026-11-16 09:18-09:20: "Kill the Super index. It needs to
// just go."; Container Studio does the work, the orchestration belongs in Proffer).
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps, S4 option B; Matt 10:27-10:32: no HTTP hop, "registered as
// an Activity and a workflow in Temporal and it all stays neat together"): the Activities run Container Studio's own
// ProposalRunner as child steps of this worker (server/studio/steps.py) instead of POSTing to the Platform API's
// private /v1/studio/proposals/... routes. Names, reference validation and error classes are unchanged. The removed
// HTTP code is in docs/archive/ARCHIVED-CODE-SNIPPETS.md.

import (
	"context"
	"encoding/json"
	"errors"
	"strings"

	"github.com/Cursedpotential/probata/engine/steprunner"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// Error types the Activities return. ProposalInvalid and ProposalConfiguration are always final;
// ProposalActivityFailed is final for Container Studio's 400/403/404/409/422 refusals and for a step that ran out of
// memory, and retried otherwise; ProposalConnection is retried.
const (
	ErrorInvalid       = "ProposalInvalid"
	ErrorConfiguration = "ProposalConfiguration"
	ErrorFailed        = "ProposalActivityFailed"
	ErrorConnection    = "ProposalConnection"
)

// The two child steps (server/pystep.py STEPS -> server/studio/steps.py). They are called by the two Activities
// below through the worker's runner and are not registered as Activities under their own names.
const (
	ExecuteStep = "container_studio_proposal_execute_step"
	RemindStep  = "container_studio_proposal_remind_step"
	// SmsProposeStep suggests one folder of SMS Backup & Restore backups as one candidate container (names and root
	// elements only; server/studio/steps.py). Claude Code · Opus · 2026-11-17.
	SmsProposeStep = "container_studio_sms_propose_step"
	// SmsProposeActivity runs SmsProposeStep (Activities.ProposeSms).
	SmsProposeActivity = "propose_container_studio_sms"
	// SmsSummarySaveStep stores one backup's SBV summary on its candidate package (server/studio/steps.py); it reads
	// no record. SmsSummarySaveActivity runs it (Activities.SaveSmsSummary). Claude Code · Opus 5.5 · 2026-11-23
	// (task sbvsummary).
	SmsSummarySaveStep     = "container_studio_sms_summary_save_step"
	SmsSummarySaveActivity = "save_container_studio_sms_summary"
	// RescanStep re-runs today's detectors on stored candidate containers (locations.rescan_candidates;
	// server/studio/steps.py). Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
	RescanStep = "container_studio_candidates_rescan_step"
	// RescanActivity runs RescanStep (Activities.RescanCandidates).
	RescanActivity = "rescan_container_studio_candidates"
)

// stepEnv is exactly what the two steps may see: Container Studio's hosted working database login (as the Platform
// API's mount reads it), its scan roots and location settings, Matt's subjects, the B2 store for the .propria/ home
// and Unity for the containers volume check. Values come from deploy/proffer-worker.yaml (copied from deploy/exec.yaml).
var stepEnv = []steprunner.EnvBinding{
	{Child: "CS_DB_MODE"}, {Child: "CS_DB_URL"}, {Child: "CS_DB_NAMESPACE"}, {Child: "CS_DB_DATABASE"},
	{Child: "CS_DB_USERNAME"}, {Child: "CS_DB_PASSWORD_FILE"}, {Child: "CS_DB_AUTH_LEVEL"},
	{Child: "CS_DB_ENGINE_SERIES"}, {Child: "CS_DB_INSECURE_REMOTE_OK"},
	{Child: "CS_SCAN_ROOTS_JSON"}, {Child: "CS_MOUNT_ALIASES_JSON"}, {Child: "CS_SUPERINDEX_PREFIXES_JSON"},
	{Child: "CS_RETIRED_KEY_PREFIXES_JSON"}, {Child: "CS_OWNER_SUBJECTS"},
	{Child: "OBJECT_STORES_JSON"}, {Child: "PROPRIA_PLACEMENT_UNITY_URL"},
	{Child: "PROPRIA_PRIMARY_STORAGE_SCHEME"}, {Child: "PROPRIA_PRIMARY_STORAGE_BUCKET"},
	{Child: "PROPRIA_PRIMARY_STORAGE_HOME_PREFIX"}, {Child: "PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES"},
	{Child: "PROPRIA_PRIMARY_STORAGE_VOLUME_NAME"}, {Child: "PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT"},
	{Child: "PROPRIA_UPLOAD_STORAGE_SCHEME"}, {Child: "PROPRIA_UPLOAD_STORAGE_BUCKET"},
	{Child: "CS_SOURCE_BUCKET"},
	// The kit's search client reads the Platform API's internal address from PLATFORM_API_URL only (2026-11-25; the
	// SMS proposal's copy-quality lookup and the rescan's Unity re-find both call it).
	{Child: "PLATFORM_API_URL"},
}

// Steps is the two approval steps with their default caps (MiB of RLIMIT_DATA, steprunner): one database connection
// and the kit's create/adopt code; override with STEP_CONTAINER_STUDIO_PROPOSAL_EXECUTE_STEP_MEMORY_MB and friends.
// The execute step starts the approved move. Its cap was measured 2026-11-25 when the move's source lookup still scanned
// the Unity file index (aborted under 1024 MiB, finished under 2048 MiB at 1.47 GB peak RSS); since 2026-12-02 the
// lookup reads the selected file's path and makes one B2 HEAD (server/studio/source_location.py), so the cap is
// generous; it is left as measured until re-measured. One at a time, so two never take the worker's whole budget.
var Steps = []steprunner.Step{
	{Name: ExecuteStep, MemoryMB: 2048, MaxParallel: 1, Env: stepEnv},
	{Name: RemindStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	// One directory walk of the vault mount plus 64 KB per backup and one candidate write; cap not measured.
	{Name: SmsProposeStep, MemoryMB: 1024, MaxParallel: 1, Env: stepEnv},
	// One connect, one candidate package read and one update with a summary of at most 256 KB; the remind step's 512.
	{Name: SmsSummarySaveStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	// Every stored candidate's rows, one container at a time, and the detectors over its files; cap not measured
	// (the 2026-11-17 hand run covered 92 containers). PLATFORM_API_URL is the search module for the Unity re-find.
	{Name: RescanStep, MemoryMB: 2048, MaxParallel: 1, Env: stepEnv},
	// One connect and one capped page of document reads (membership.go); cap not measured, the remind step's 512.
	{Name: MembershipReadStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	// One connect and one guarded update (membership.go, RecordQueueRun); cap not measured, the remind step's 512.
	{Name: QueueRunStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	// One connect and one cs_audit CREATE (membership.go, RecordRunCleared; task runclear); the remind step's 512.
	{Name: RunClearedStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	// The upload workflow's four steps (upload.go; task upload, Claude Code · Opus 5.5 · 2026-11-23). Caps not
	// measured; the place step loads the kit's create/adopt code like the execute step.
	{Name: UploadFilesStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	{Name: UploadHashesStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	{Name: UploadPlaceStep, MemoryMB: 1024, MaxParallel: 1, Env: stepEnv},
	{Name: UploadFailedStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	{Name: splitChatExportStep, MemoryMB: 2048, MaxParallel: 1, Env: chatExportEnv},
	{Name: recoverChatWorksStep, MemoryMB: 2048, MaxParallel: 1, Env: chatExportEnv},
	// The Unity index refresh for one batch's landing prefix (upload.go, UnityIndexWorkflow): the whole Delta table goes
	// through a DuckDB working file capped at 1.5 GB and is rewritten one Parquet file at a time; the script stays under
	// about 3 GB (its own note), so 3.5 GB. One at a time on a worker; one writer across workers by the fixed workflow ID.
	{Name: UploadIndexStep, MemoryMB: 3584, MaxParallel: 1, Env: unityIndexEnv,
		Fixed: map[string]string{"ARROW_DEFAULT_MEMORY_POOL": "system"}},
}

// unityIndexEnv is stepEnv plus where the one writer of casevault.index.files lives (default /opt/casebible-tools).
var unityIndexEnv = append(append([]steprunner.EnvBinding{}, stepEnv...), steprunner.EnvBinding{Child: "UNITY_REFRESH_TOOLS_DIR"})

// StepRunner is the part of the worker's step runner the Activities use (*steprunner.Runner).
type StepRunner interface {
	Run(ctx context.Context, name string, input []byte, beat func(details any)) (json.RawMessage, steprunner.Usage, error)
}

// Activities carries out Container Studio approvals for the workflow through the worker's step runner.
//
// Runner is the worker's one step runner (nil when it could not be built; Reason then says why). A nil *Activities
// is valid: every call fails non-retryably as unconfigured.
type Activities struct {
	Runner StepRunner
	Reason string
	// Hasher streams an uploaded object's exact B2 version through SHA-256 (upload.go, UploadHasherFromEnv); nil when
	// no b2 store is configured, and HasherReason then says why (task upload, 2026-11-23).
	Hasher       UploadObjectHasher
	HasherReason string
}

// Registrar is the part of a Temporal worker registry the Activities need.
type Registrar interface {
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// RegisterActivities registers execute_container_studio_proposal and remind_container_studio_proposal.
// Inputs: the worker registry and the Activities (nil registers fail-closed Activities). Outputs: none. Effects:
// registration only. Choose it on the worker that runs ContainerStudioProposalWorkflow, so the Activities are
// served on the workflow's own task queue.
func RegisterActivities(registrar Registrar, a *Activities) {
	registrar.RegisterActivityWithOptions(a.Execute, activity.RegisterOptions{Name: ExecuteActivity})
	registrar.RegisterActivityWithOptions(a.Remind, activity.RegisterOptions{Name: RemindActivity})
	registrar.RegisterActivityWithOptions(a.ProposeSms, activity.RegisterOptions{Name: SmsProposeActivity})
	registrar.RegisterActivityWithOptions(a.SaveSmsSummary, activity.RegisterOptions{Name: SmsSummarySaveActivity})
	registrar.RegisterActivityWithOptions(a.RescanCandidates, activity.RegisterOptions{Name: RescanActivity})
	registrar.RegisterActivityWithOptions(a.ReadMembership, activity.RegisterOptions{Name: MembershipReadActivity})
	registrar.RegisterActivityWithOptions(a.RecordQueueRun, activity.RegisterOptions{Name: QueueRunActivity})
	registrar.RegisterActivityWithOptions(a.RecordRunCleared, activity.RegisterOptions{Name: RunClearedActivity})
	registrar.RegisterActivityWithOptions(a.SplitChatExport, activity.RegisterOptions{Name: SplitChatExportActivity})
	registrar.RegisterActivityWithOptions(a.RecoverChatWorks, activity.RegisterOptions{Name: RecoverChatWorksActivity})
	registerUploadActivities(registrar, a)
}

// RescanCandidates re-runs today's detectors on stored candidate containers (Activity
// rescan_container_studio_candidates).
// Inputs: {"apply": bool (required), "container_ids": [string] (optional), "unity": bool (optional)}, nothing else.
// Outputs: the step's totals and one compact row per container (counts and status, no example paths). Effects: one
// child step (container_studio_candidates_rescan_step) that reads the candidate rows and, with apply true, replaces
// each rescanned candidate's rows; a provisional Takeout is re-detected only by the Takeout detector and any other
// candidate with a file inside one is left as it is. Never touches a created container, an adopted package or a
// source file. Choose it from ContainerStudioCandidatesRescanWorkflow; it replaces the CLI command.
func (a *Activities) RescanCandidates(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	request, err := RescanReference(raw)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.run(ctx, RescanStep, request)
}

// RescanReference checks the rescan Activity's input and returns it unchanged in shape. Pure.
// Errors for an unknown key, a missing or non-boolean apply, a non-boolean unity, or container IDs that are not a
// list of at most 1000 short IDs.
func RescanReference(raw json.RawMessage) (map[string]any, error) {
	var command map[string]any
	if err := json.Unmarshal(raw, &command); err != nil || command == nil {
		return nil, errors.New("the rescan Activity takes {apply, container_ids, unity}")
	}
	for key := range command {
		if key != "apply" && key != "container_ids" && key != "unity" {
			return nil, errors.New("the rescan Activity takes only apply, container_ids and unity")
		}
	}
	if _, ok := command["apply"].(bool); !ok {
		return nil, errors.New("apply is required and must be true or false")
	}
	if unity, present := command["unity"]; present {
		if _, ok := unity.(bool); !ok {
			return nil, errors.New("unity must be true or false")
		}
	}
	if ids, present := command["container_ids"]; present {
		list, ok := ids.([]any)
		if !ok || len(list) > 1000 {
			return nil, errors.New("container_ids must be a list of at most 1000 IDs")
		}
		for _, id := range list {
			text, ok := id.(string)
			if !ok || !containerIDPattern.MatchString(text) {
				return nil, errors.New("each container ID must be a candidate container ID")
			}
		}
	}
	return command, nil
}

// ProposeSms suggests one folder of SMS Backup & Restore backups as one candidate container (Activity
// propose_container_studio_sms).
// Inputs: {"root_id", "folder"}: a configured scan root and the folder of backups under it ("" for the root), nothing
// else. Outputs: references only (candidate container ID, package IDs, counts, and one {package_id, path,
// source_ref, format, size} per backup XML for the SBV summaries). Effects: one child step
// (container_studio_sms_propose_step) that matches file names and root elements on the read-only vault mount and
// writes candidate rows only; it reads no record and hashes, indexes, moves, copies or renames nothing. Choose it to
// detect SMS backups from the Go engine; container creation and adoption stay Matt's.
func (a *Activities) ProposeSms(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	var command map[string]any
	if err := json.Unmarshal(raw, &command); err != nil || command == nil {
		return nil, temporal.NewNonRetryableApplicationError("the SMS propose Activity takes {root_id, folder}", ErrorInvalid, nil)
	}
	root, _ := command["root_id"].(string)
	folder, folderOK := command["folder"].(string)
	_, hasFolder := command["folder"]
	for key := range command {
		if key != "root_id" && key != "folder" {
			return nil, temporal.NewNonRetryableApplicationError("the SMS propose Activity takes only root_id and folder", ErrorInvalid, nil)
		}
	}
	if root == "" || (hasFolder && !folderOK) {
		return nil, temporal.NewNonRetryableApplicationError("a scan root ID is required and folder must be text", ErrorInvalid, nil)
	}
	return a.run(ctx, SmsProposeStep, map[string]string{"root_id": root, "folder": folder})
}

// maxSummaryBytes bounds one saved summary (the SBV summary lists at most 200 people).
const maxSummaryBytes = 256 << 10

// SmsSummaryReference checks the save Activity's input: {"package_id", "path", "source", "summary"}, nothing else;
// the package ID a candidate package ID, the path a member path, source and summary JSON objects of at most 256 KB
// together. Returns the input unchanged in shape. Pure.
func SmsSummaryReference(raw json.RawMessage) (map[string]any, error) {
	if len(raw) > maxSummaryBytes {
		return nil, errors.New("the SMS summary is larger than 256 KB")
	}
	var command map[string]any
	if err := json.Unmarshal(raw, &command); err != nil || command == nil {
		return nil, errors.New("the SMS summary Activity takes {package_id, path, source, summary}")
	}
	for key := range command {
		if key != "package_id" && key != "path" && key != "source" && key != "summary" {
			return nil, errors.New("the SMS summary Activity takes only package_id, path, source and summary")
		}
	}
	id, _ := command["package_id"].(string)
	path, _ := command["path"].(string)
	if !containerIDPattern.MatchString(id) {
		return nil, errors.New("package_id must be a candidate package ID")
	}
	if path == "" || len(path) > 2000 || strings.HasPrefix(path, "/") {
		return nil, errors.New("path must be a member path of the candidate package")
	}
	for _, part := range strings.Split(path, "/") {
		if part == ".." {
			return nil, errors.New("path must stay under its root")
		}
	}
	if _, ok := command["source"].(map[string]any); !ok {
		return nil, errors.New("source must be the summary Activity's source pins")
	}
	if _, ok := command["summary"].(map[string]any); !ok {
		return nil, errors.New("summary must be the SBV summary object")
	}
	return command, nil
}

// SaveSmsSummary stores one backup's SBV summary on its candidate package (Activity
// save_container_studio_sms_summary).
// Inputs: {"package_id", "path", "source", "summary"}: the candidate package, the backup's member path, the pins the
// summary Activity read and its summary (summarize_sms_backup_activity). Outputs: {package_id, path, saved}.
// Effects: one child step (container_studio_sms_summary_save_step) that updates that candidate package's
// sms_summaries in Container Studio's working database. It reads no record and never touches an adopted package or
// a source file. Choose it after summarize_sms_backup_activity in ContainerStudioSmsProposeWorkflow.
func (a *Activities) SaveSmsSummary(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	command, err := SmsSummaryReference(raw)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.run(ctx, SmsSummarySaveStep, command)
}

// ProposalReference checks a workflow's reference and returns the proposal ID and, when decision is true, the
// decision ID.
// Inputs: the Activity's JSON input: {"proposal_id"} or {"proposal_id", "decision_id"}, nothing else, both exact IDs
// (prop_ or dec_ plus 32 lowercase hex). Outputs: the IDs. Errors for any other shape, key or value, so nothing
// else ever reaches the step. Pure.
func ProposalReference(raw json.RawMessage, decision bool) (string, string, error) {
	var command map[string]any
	if err := json.Unmarshal(raw, &command); err != nil || command == nil {
		return "", "", errors.New("proposal Activities accept only a proposal ID and, to carry one out, a decision ID")
	}
	for key := range command {
		if key != "proposal_id" && !(decision && key == "decision_id") {
			return "", "", errors.New("proposal Activities accept only a proposal ID and, to carry one out, a decision ID")
		}
	}
	proposal, ok := command["proposal_id"].(string)
	if !ok || !proposalPattern.MatchString(proposal) {
		return "", "", errors.New("an exact proposal ID is required")
	}
	if !decision {
		return proposal, "", nil
	}
	chosen, ok := command["decision_id"].(string)
	if !ok || !decisionPattern.MatchString(chosen) {
		return "", "", errors.New("an exact stored decision ID is required")
	}
	return proposal, chosen, nil
}

// Execute carries out Matt's stored decision once (Activity execute_container_studio_proposal).
// Inputs: {"proposal_id", "decision_id"}. Outputs: {"status", "body"} with references only (the kit's status and
// the outcome references, server/studio/approvals.outcome_refs). Effects: one child step (container_studio_proposal_
// execute_step) that connects to Container Studio's working database and runs its ProposalRunner.execute: the
// approved create/adopt, the .propria/ home and the outcome on the proposal row; a repeat returns the recorded
// outcome. A failed command is an outcome (status in the body), not an error. Choose it only from the approval
// workflow after Matt's decision is stored.
func (a *Activities) Execute(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	proposal, decision, err := ProposalReference(raw, true)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.run(ctx, ExecuteStep, map[string]string{"proposal_id": proposal, "decision_id": decision})
}

// Remind counts one 24-hour reminder on a waiting proposal (Activity remind_container_studio_proposal).
// Inputs: {"proposal_id"}. Outputs: the kit's answer; "waiting" false tells the workflow the proposal was decided
// elsewhere. Effects: one child step (container_studio_proposal_remind_step) that updates the proposal row's
// reminder count. Push notifications are later (owner, 2026-11-16 C6: "send links for now"). Choose it only from
// the approval workflow's reminder timer.
func (a *Activities) Remind(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	proposal, _, err := ProposalReference(raw, false)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.run(ctx, RemindStep, map[string]string{"proposal_id": proposal})
}

// run starts one step with the reference, heartbeating, and classifies its answer.
// Output: the step's JSON object (null is an empty map). Errors keep the proposal error classes: the step's own
// ProposalActivityFailed / ProposalConfiguration / ProposalInvalid pass through; a runner that is not configured is
// a final ProposalConfiguration; a crash or timeout of the child is a retried ProposalActivityFailed, an
// out-of-memory one a final ProposalActivityFailed; anything else from the step is a retried ProposalActivityFailed.
func (a *Activities) run(ctx context.Context, step string, reference any) (map[string]any, error) {
	if a == nil || a.Runner == nil {
		reason := "the step runner is not configured on this worker"
		if a != nil && a.Reason != "" {
			reason += ": " + a.Reason
		}
		return nil, temporal.NewNonRetryableApplicationError(reason, ErrorConfiguration, nil)
	}
	input, _ := json.Marshal(reference)
	var beat func(any)
	if activity.IsActivity(ctx) {
		beat = func(details any) { activity.RecordHeartbeat(ctx, details) }
	}
	out, _, err := a.Runner.Run(ctx, step, input, beat)
	if err != nil {
		return nil, classify(err)
	}
	data := map[string]any{}
	if len(out) > 0 && json.Unmarshal(out, &data) != nil {
		return nil, temporal.NewApplicationError("the "+step+" step answered something other than a JSON object", ErrorFailed)
	}
	if data == nil {
		data = map[string]any{}
	}
	return data, nil
}

// classify maps a step error to the proposal error classes (see run). Pure.
func classify(err error) error {
	var app *temporal.ApplicationError
	if !errors.As(err, &app) {
		return err // a cancelled context: Temporal handles it
	}
	switch app.Type() {
	case ErrorInvalid, ErrorConfiguration, ErrorFailed, ErrorConnection:
		return err
	case steprunner.ErrTypeUnconfigured, steprunner.ErrTypeInvalid:
		return temporal.NewNonRetryableApplicationError(app.Message(), ErrorConfiguration, nil)
	case steprunner.ErrTypeOutOfMemory:
		return temporal.NewNonRetryableApplicationError(app.Message(), ErrorFailed, nil)
	}
	if app.NonRetryable() {
		return temporal.NewNonRetryableApplicationError(app.Message(), ErrorFailed, nil)
	}
	return temporal.NewApplicationError(app.Message(), ErrorFailed)
}
