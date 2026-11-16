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
	"time"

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
	DecisionID string `json:"decision_id"`
	Action     string `json:"action"`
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
	return nil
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
		err = workflow.ExecuteActivity(actx, ExecuteActivity,
			map[string]string{"proposal_id": in.ProposalID, "decision_id": decision.DecisionID}).Get(ctx, &result)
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
