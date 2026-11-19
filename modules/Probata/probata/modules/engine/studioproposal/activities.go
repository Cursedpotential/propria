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
}

// Steps is the two approval steps with their default caps (MiB of RLIMIT_DATA, steprunner): one database connection
// and the kit's create/adopt code; override with STEP_CONTAINER_STUDIO_PROPOSAL_EXECUTE_STEP_MEMORY_MB and friends.
// Not measured on real data (that would carry out a decision); the cap is a guess above the placement steps' 512.
var Steps = []steprunner.Step{
	{Name: ExecuteStep, MemoryMB: 1024, MaxParallel: 2, Env: stepEnv},
	{Name: RemindStep, MemoryMB: 512, MaxParallel: 2, Env: stepEnv},
	// One directory walk of the vault mount plus 64 KB per backup and one candidate write; cap not measured.
	{Name: SmsProposeStep, MemoryMB: 1024, MaxParallel: 1, Env: stepEnv},
}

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
}

// ProposeSms suggests one folder of SMS Backup & Restore backups as one candidate container (Activity
// propose_container_studio_sms).
// Inputs: {"root_id", "folder"}: a configured scan root and the folder of backups under it ("" for the root), nothing
// else. Outputs: references only (candidate container ID, package IDs, counts). Effects: one child step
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
func (a *Activities) run(ctx context.Context, step string, reference map[string]string) (map[string]any, error) {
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
