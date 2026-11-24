// Package studioproposal runs a Container Studio proposal's approval as a Temporal workflow.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4 of E1).
//
// Owner, 2026-11-15 23:58: "Needs to be a temporal activity. That way it can be paused, it can wait, it can wait for
// me for three days. And then it's tracked and traced and everything else. So just adopt the process that we have.
// But in temporal." Owner, 2026-11-16 00:22 (C1): one block-based approval creates the container and adopts its
// packages together.
//
// Shape: this Go workflow and its two Go Activities (activities.go) run on the proffer worker, on the workflow's own
// task queue. Each Activity runs one child step of this worker (engine/steprunner; server/studio/steps.py), which
// calls Container Studio's own ProposalRunner, the code that owns the stored decision and the create/adopt:
// Container Studio does the work, Proffer orchestrates (owner, 2026-11-16 09:20), with no HTTP hop (owner, 2026-11-16
// 10:27-10:32, S4 option B; task steps). Only references travel through history: the proposal ID and the ID of
// Matt's stored decision. The Activities ran on the Intake Python worker (queue "superindex") until that worker was
// retired with the Superindex (owner, 2026-11-16 09:18; moved by Claude Code · Opus 5.5 · 2026-11-16, task s4move).
package studioproposal

import (
	"errors"
	"fmt"
	"regexp"
	"sort"
	"time"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	// WorkflowName is the registered workflow type the Platform API starts, one run per proposal.
	WorkflowName = "ContainerStudioProposalWorkflow"
	// DecisionUpdate is the Update the Platform API sends after it has stored Matt's decision.
	DecisionUpdate = "proposal_decision"
	// ProgressQuery reads where the run is.
	ProgressQuery = "progress"
	// ExecuteActivity carries out a stored approval (Activities.Execute, proffer worker).
	ExecuteActivity = "execute_container_studio_proposal"
	// RemindActivity counts a 24-hour reminder on the proposal (Activities.Remind, proffer worker).
	RemindActivity = "remind_container_studio_proposal"
	// ReminderInterval is how long the run waits between reminders. There is no terminal timeout (E1 §2c).
	ReminderInterval = 24 * time.Hour
	// activityScheduleToStart bounds how long an Activity waits for a worker before it is retried.
	activityScheduleToStart = 10 * time.Minute
)

var (
	// reminderInterval is ReminderInterval; only this package's dev-server end-to-end test shortens it.
	reminderInterval = ReminderInterval
	proposalPattern  = regexp.MustCompile(`^prop_[a-f0-9]{32}$`)
	decisionPattern  = regexp.MustCompile(`^dec_[a-f0-9]{32}$`)
)

// Request starts the approval run of one proposal.
// Inputs: the proposal ID. The Activities run on the workflow's own task queue, so there is no queue to choose.
// Effects: none; the proposal itself stays in the Container Studio store.
type Request struct {
	ProposalID string `json:"proposal_id"`
}

// Decision is the Update payload: a reference to a decision Matt has already stored on the proposal.
// Action is "approve" or "reject". The Platform API checks Matt's identity before it stores and sends a decision;
// the Activity checks again that the stored decision is his.
type Decision struct {
	DecisionID   string `json:"decision_id"`
	Action       string `json:"action"`
	RetainSource bool   `json:"retain_source,omitempty"`
}

// Outcome is what the Update returns once the run has carried the decision out: the HTTP status the Platform API
// gives Matt and a body of references (container ID, membership revision, receipt, or the error).
type Outcome struct {
	DecisionID string         `json:"decision_id"`
	Action     string         `json:"action"`
	Status     int            `json:"status"`
	Body       map[string]any `json:"body"`
}

// Progress is the queryable state of the run.
// State is "waiting" (for Matt), "running" (carrying out his approval), "approved", "rejected" or "closed" (the
// proposal was decided elsewhere and the run ended at a reminder).
type Progress struct {
	ProposalID     string `json:"proposal_id"`
	State          string `json:"state"`
	Reminders      int    `json:"reminders"`
	Runs           int    `json:"runs"`
	LastDecisionID string `json:"last_decision_id,omitempty"`
	LastStatus     int    `json:"last_status,omitempty"`
	LastError      string `json:"last_error,omitempty"`
}

type remindResult struct {
	Waiting bool   `json:"waiting"`
	State   string `json:"state"`
}

type executeResult struct {
	Status int            `json:"status"`
	Body   map[string]any `json:"body"`
}

func (in Request) normalized() (Request, error) {
	if !proposalPattern.MatchString(in.ProposalID) {
		return in, errors.New("proposal_id must be an exact Container Studio proposal ID")
	}
	return in, nil
}

func (d Decision) valid() error {
	if !decisionPattern.MatchString(d.DecisionID) {
		return errors.New("decision_id must be the ID of a decision stored on the proposal")
	}
	if d.Action != "approve" && d.Action != "reject" {
		return errors.New("action must be approve or reject")
	}
	if d.RetainSource && d.Action != "approve" {
		return errors.New("source retention applies only to an adoption")
	}
	return nil
}

const (
	// approvalStartsMoveChange versions the step that starts the approved move (2026-11-23).
	approvalStartsMoveChange = "approval-starts-move-v1"
	// placementWorkflowName is superindex.ContainerPlacementWorkflowName, the one move implementation, registered on
	// this same worker and task queue; named here so this package does not import the superindex package.
	placementWorkflowName = "ContainerPlacementWorkflow"
	// placementExecutionTimeout matches the Platform API's start of the same workflow (server/studio/placement.py).
	placementExecutionTimeout = 7 * 24 * time.Hour
)

// startMoves starts ContainerPlacementWorkflow for every move the execute step reserved, as an abandoned child.
//
// Input: the execute outcome's body; "placements" maps a container ID to {state, plan_id, plan_digest, ...}. Each entry
// in state "reserved" is started with workflow ID = plan ID (the Platform API reads a plan's run by that ID) and the
// plan reference as input, then marked "started" in the body; one already running counts as started. A move that
// cannot start is marked "start_failed" with the error and the plan's own start route (POST
// /api/placement/plans/{plan_id}/start, Matt's session, the same plan digest), and the others are still started: the
// proposal is already approved, so approving again cannot retry it. Containers are taken in sorted order
// (deterministic replay). Output: the first start failure, else nil. The child outlives this approval run
// (ParentClosePolicy ABANDON); the run waits only until each child has started.
// Byline: Claude Code · Opus 5.5 · 2026-11-23 (Matt 17:03: "once I approve it ... it gets moved").
func startMoves(ctx workflow.Context, body map[string]any, retainSource bool) error {
	placements, _ := body["placements"].(map[string]any)
	ids := make([]string, 0, len(placements))
	for id := range placements {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	var first error
	failed := func(id string, entry map[string]any, err error) {
		entry["state"], entry["error"] = "start_failed", err.Error()
		if planID, _ := entry["plan_id"].(string); planID != "" {
			entry["retry"] = "POST /api/placement/plans/" + planID + "/start"
		}
		if first == nil {
			first = fmt.Errorf("starting the move of %s: %w", id, err)
		}
	}
	for _, id := range ids {
		entry, _ := placements[id].(map[string]any)
		state, _ := entry["state"].(string)
		planID, _ := entry["plan_id"].(string)
		digest, _ := entry["plan_digest"].(string)
		if state != "reserved" {
			continue
		}
		if body["container_id"] == id {
			body["placement"] = entry
		}
		if planID == "" || digest == "" {
			failed(id, entry, errors.New("the move has no plan reference"))
			continue
		}
		childCtx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
			WorkflowID:               planID,
			TaskQueue:                workflow.GetInfo(ctx).TaskQueueName,
			ParentClosePolicy:        enums.PARENT_CLOSE_POLICY_ABANDON,
			WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY,
			WorkflowExecutionTimeout: placementExecutionTimeout,
		})
		input := map[string]any{"plan_id": planID, "plan_digest": digest}
		if retainSource {
			input["retain_source"] = true
		}
		child := workflow.ExecuteChildWorkflow(childCtx, placementWorkflowName, input)
		var execution workflow.Execution
		if err := child.GetChildWorkflowExecution().Get(ctx, &execution); err != nil &&
			!temporal.IsWorkflowExecutionAlreadyStartedError(err) {
			failed(id, entry, err)
			continue
		}
		entry["state"], entry["workflow_id"] = "started", planID
	}
	return first
}

// Workflow waits for Matt's decision on one Container Studio proposal and carries it out.
//
// Inputs: Request (proposal ID). Output: the final Progress. Behaviour:
//   - It waits with no terminal timeout. Every 24 hours it runs RemindActivity, which counts a reminder on the
//     proposal; a reminder that fails is recorded and the wait goes on. A reminder that reports the proposal is no
//     longer waiting (decided or rejected elsewhere) ends the run.
//   - The Platform API stores Matt's decision first and then sends DecisionUpdate. The validator refuses a malformed
//     decision, a second decision while one is being carried out, a decision ID already used, and any decision after
//     the run has finished; the API answers those with 409.
//   - An approval runs ExecuteActivity (the same create/adopt code the direct route uses). A 200 outcome ends the run
//     as approved. Any other outcome (a refused or failed command) is returned to Matt and the run waits again, so he
//     can approve once more after fixing the cause. A rejection ends the run without any Activity; the API has
//     already recorded it on the proposal.
//   - The Update returns the Outcome when the decision has been carried out.
//
// Choose this for agent proposals that must wait for Matt; Matt's own direct create/adopt routes do not use it.
func Workflow(ctx workflow.Context, request Request) (Progress, error) {
	progress := Progress{ProposalID: request.ProposalID, State: "waiting"}
	if err := workflow.SetQueryHandler(ctx, ProgressQuery, func() (Progress, error) { return progress, nil }); err != nil {
		return progress, err
	}
	in, err := request.normalized()
	if err != nil {
		progress.State = "failed"
		return progress, temporal.NewNonRetryableApplicationError(err.Error(), "ContainerStudioProposalContract", nil)
	}
	var pending *Decision
	running, finished := false, false
	outcomes := map[string]*Outcome{}
	err = workflow.SetUpdateHandlerWithOptions(ctx, DecisionUpdate,
		func(ctx workflow.Context, decision Decision) (Outcome, error) {
			chosen := decision
			pending = &chosen
			if err := workflow.Await(ctx, func() bool { return outcomes[decision.DecisionID] != nil }); err != nil {
				return Outcome{}, err
			}
			return *outcomes[decision.DecisionID], nil
		},
		workflow.UpdateHandlerOptions{Validator: func(ctx workflow.Context, decision Decision) error {
			if err := decision.valid(); err != nil {
				return err
			}
			if finished {
				return fmt.Errorf("this proposal is already %s", progress.State)
			}
			if running || pending != nil {
				return errors.New("another decision on this proposal is being carried out")
			}
			if outcomes[decision.DecisionID] != nil {
				return errors.New("this decision was already carried out")
			}
			return nil
		}})
	if err != nil {
		return progress, err
	}

	activityOptions := workflow.ActivityOptions{
		ScheduleToStartTimeout: activityScheduleToStart,
		StartToCloseTimeout:    30 * time.Minute, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute,
			MaximumAttempts: 5, NonRetryableErrorTypes: []string{"ProposalInvalid", "ProposalConfiguration"}},
	}
	actx := workflow.WithActivityOptions(ctx, activityOptions)
	ref := map[string]string{"proposal_id": in.ProposalID}

	for !finished {
		decided, err := workflow.AwaitWithTimeout(ctx, reminderInterval, func() bool { return pending != nil })
		if err != nil {
			return progress, err // cancelled
		}
		if !decided {
			var reminded remindResult
			if err := workflow.ExecuteActivity(actx, RemindActivity, ref).Get(ctx, &reminded); err != nil {
				progress.LastError = "reminder failed: " + err.Error()
				continue
			}
			progress.Reminders++
			if !reminded.Waiting {
				progress.State, finished = "closed", true
			}
			continue
		}
		decision := *pending
		pending = nil
		progress.LastDecisionID = decision.DecisionID
		if decision.Action == "reject" {
			outcomes[decision.DecisionID] = &Outcome{DecisionID: decision.DecisionID, Action: "reject", Status: 200,
				Body: map[string]any{"state": "rejected"}}
			progress.State, progress.LastStatus, finished = "rejected", 200, true
			continue
		}
		running = true
		progress.State = "running"
		progress.Runs++
		var result executeResult
		input := map[string]any{"proposal_id": in.ProposalID, "decision_id": decision.DecisionID}
		if decision.RetainSource {
			input["retain_source"] = true
		}
		err = workflow.ExecuteActivity(actx, ExecuteActivity, input).Get(ctx, &result)
		running = false
		outcome := &Outcome{DecisionID: decision.DecisionID, Action: "approve"}
		if err != nil {
			outcome.Status = 503
			outcome.Body = map[string]any{"error": map[string]any{"code": "run_failed",
				"message": "The approval could not be carried out: " + err.Error()}}
			progress.LastError = err.Error()
		} else {
			outcome.Status, outcome.Body = result.Status, result.Body
			progress.LastError = ""
			// Approving a package IS the move (Matt 2026-11-23 17:03): the execute step planned the move and reserved
			// its destinations; this run starts it. Guarded so runs that were waiting before this change replay.
			// The proposal is already recorded approved, so a start that fails is reported on the move itself
			// (state "start_failed", with the plan's own start route), not as a failed approval.
			if outcome.Status == 200 && workflow.GetVersion(ctx, approvalStartsMoveChange, workflow.DefaultVersion, 1) == 1 {
				if err := startMoves(ctx, outcome.Body, decision.RetainSource); err != nil {
					progress.LastError = err.Error()
				}
			}
		}
		progress.LastStatus = outcome.Status
		outcomes[decision.DecisionID] = outcome
		if outcome.Status == 200 {
			progress.State, finished = "approved", true
		} else {
			progress.State = "waiting"
		}
	}
	if err := workflow.Await(ctx, func() bool { return workflow.AllHandlersFinished(ctx) }); err != nil {
		return progress, err
	}
	return progress, nil
}
