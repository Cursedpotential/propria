package studioproposal

// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild). The engine's Go read of Matt's containers, the
// packages he adopted into them, and his processing queue (Matt 2026-11-20 16:42-16:43: the agent checks for packages
// he approved and queued, and processes them). Same shape as the detections (detection.go): a Go Activity that runs
// Container Studio as a child step of this worker (server/studio/steps.py container_studio_membership_read_step), no
// HTTP hop. Read-only: it never writes a container, a package, a membership revision or the queue mark.

import (
	"context"
	"encoding/json"
	"errors"
	"regexp"

	"go.temporal.io/sdk/temporal"
)

const (
	// MembershipReadStep reads containers, adopted packages or the processing queue (server/studio/steps.py).
	MembershipReadStep = "container_studio_membership_read_step"
	// MembershipReadActivity runs MembershipReadStep (Activities.ReadMembership).
	MembershipReadActivity = "read_container_studio_membership"
	// MembershipReadQueue, MembershipReadContainers and MembershipReadContainer are the three reads.
	MembershipReadQueue      = "queue"
	MembershipReadContainers = "containers"
	MembershipReadContainer  = "container"
)

// MembershipReadRequest is the Activity's input: which read, and that read's own fields.
// Read "queue" takes nothing else; "containers" takes After (the previous page's next_cursor) and Limit (1-1000,
// default 100); "container" takes ContainerID.
type MembershipReadRequest struct {
	Read        string `json:"read"`
	ContainerID string `json:"container_id,omitempty"`
	After       string `json:"after,omitempty"`
	Limit       int    `json:"limit,omitempty"`
}

// Validate refuses any request the step would refuse, so nothing malformed reaches the child.
// Inputs: none. Outputs: an error naming the problem. Effects: none.
func (r MembershipReadRequest) Validate() error {
	switch r.Read {
	case MembershipReadQueue:
		if r.ContainerID != "" || r.After != "" || r.Limit != 0 {
			return errors.New("the queue read takes no other field")
		}
	case MembershipReadContainers:
		if r.ContainerID != "" || len(r.After) > 200 || r.Limit < 0 || r.Limit > 1000 {
			return errors.New("the containers read takes after (at most 200 characters) and limit (1-1000)")
		}
	case MembershipReadContainer:
		if !containerIDPattern.MatchString(r.ContainerID) || r.After != "" || r.Limit != 0 {
			return errors.New("the container read takes one container_id")
		}
	default:
		return errors.New("read must be queue, containers or container")
	}
	return nil
}

// stepInput is the exact JSON object the step accepts (omitted fields stay out).
func (r MembershipReadRequest) stepInput() map[string]any {
	input := map[string]any{"read": r.Read}
	switch r.Read {
	case MembershipReadContainer:
		input["container_id"] = r.ContainerID
	case MembershipReadContainers:
		if r.After != "" {
			input["after"] = r.After
		}
		if r.Limit != 0 {
			input["limit"] = r.Limit
		}
	}
	return input
}

// budgetReporter is the part of the step runner that reports its memory budget (*steprunner.Runner.BudgetMB).
type budgetReporter interface {
	BudgetMB() int
}

// ReadMembership reads Matt's containers, adopted packages or processing queue (Activity
// read_container_studio_membership).
// Inputs: a MembershipReadRequest. Outputs: the step's JSON object: for "queue" {defined, packages: [{package_id,
// container_id, group_key, kind, processing_queued_by, processing_queue_order, processing_queued_at}], truncated} plus
// step_budget_mb (the worker's step-runner memory budget, which the queue loop sizes its batch by; 0 when the runner
// does not report one); for "containers" {containers, next_cursor}; for "container" {container, packages,
// packages_truncated}. Effects: one read-only child step (container_studio_membership_read_step) on Container
// Studio's hosted working database. Errors keep the proposal error classes (ProposalInvalid final, ProposalActivityFailed
// retried when the database is down). Choose it from the agent's queue loop and its read tools; it never writes.
func (a *Activities) ReadMembership(ctx context.Context, request MembershipReadRequest) (map[string]any, error) {
	if err := request.Validate(); err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	result, err := a.run(ctx, MembershipReadStep, request.stepInput())
	if err != nil {
		return nil, err
	}
	if request.Read == MembershipReadQueue {
		budget := 0
		if reporter, ok := a.Runner.(budgetReporter); ok {
			budget = reporter.BudgetMB()
		}
		result["step_budget_mb"] = budget
	}
	return result, nil
}

// QueueEntry is one queued package as the queue read returns it: identifiers first, then the time.
type QueueEntry struct {
	PackageID            string `json:"package_id"`
	ContainerID          string `json:"container_id"`
	GroupKey             string `json:"group_key,omitempty"`
	Kind                 string `json:"kind,omitempty"`
	ProcessingQueuedBy   string `json:"processing_queued_by"`
	ProcessingQueueOrder int    `json:"processing_queue_order"`
	ProcessingLastRunID  string `json:"processing_last_run_id,omitempty"`
	ProcessingLastStatus string `json:"processing_last_status,omitempty"`
	ProcessingQueuedAt   string `json:"processing_queued_at"`
	// ProcessingLastClosedAt is when the queue loop recorded ProcessingLastRunID closed.
	ProcessingLastClosedAt string `json:"processing_last_closed_at,omitempty"`
}

// QueueRead is the queue read's answer, decoded.
type QueueRead struct {
	Defined      bool         `json:"defined"`
	Packages     []QueueEntry `json:"packages"`
	Truncated    bool         `json:"truncated"`
	StepBudgetMB int          `json:"step_budget_mb"`
}

// DecodeQueueRead decodes ReadMembership's "queue" answer. Pure. Errors for a shape it cannot read.
func DecodeQueueRead(raw map[string]any) (QueueRead, error) {
	encoded, err := json.Marshal(raw)
	if err != nil {
		return QueueRead{}, err
	}
	var out QueueRead
	if err := json.Unmarshal(encoded, &out); err != nil {
		return QueueRead{}, err
	}
	return out, nil
}

const (
	// QueueRunStep records a queued package's closed run on its mark, and clears a completed one
	// (server/studio/steps.py).
	QueueRunStep = "container_studio_processing_queue_run_step"
	// QueueRunActivity runs QueueRunStep (Activities.RecordQueueRun).
	QueueRunActivity = "record_container_studio_queue_run"
)

var (
	packageRunPattern = regexp.MustCompile(`^package-process-[0-9a-f]{64}$`)
	runStatusPattern  = regexp.MustCompile(`^[a-z_]{1,40}$`)
)

// QueueRunRecord names a closed run, the queue mark it was started for and how it closed.
type QueueRunRecord struct {
	PackageID          string `json:"package_id"`
	WorkflowID         string `json:"workflow_id"`
	ProcessingQueuedAt string `json:"processing_queued_at"`
	Status             string `json:"status"`
	// ResetMark (task runclear, Matt 2026-11-21 01:21 "Clear failed runs on each fail") also takes a run that closed
	// any other way than completed off the queue; the queue loop sets it while PROPRIA_CLEAR_FAILED_RUNS is on.
	ResetMark bool `json:"reset_mark,omitempty"`
}

// Validate refuses anything the step would refuse, and any status that is not a closed one.
// Inputs: none. Outputs: an error. Effects: none.
func (r QueueRunRecord) Validate() error {
	if !containerIDPattern.MatchString(r.PackageID) || !packageRunPattern.MatchString(r.WorkflowID) ||
		r.ProcessingQueuedAt == "" || len(r.ProcessingQueuedAt) > 64 || !runStatusPattern.MatchString(r.Status) {
		return errors.New("the queue run record takes a package ID, a package run's workflow ID, the queue time and a status")
	}
	switch r.Status {
	case "not_started", "running", "waiting_on_matt":
		return errors.New("only a closed run is recorded")
	}
	return nil
}

// RecordQueueRun records a queued package's closed run on its mark; a completed run takes it off the queue
// (Activity record_container_studio_queue_run).
// Matt, 2026-11-20 23:40 ("Yes, automatically"): a package leaves the queue when its run completes. Any other closed
// run keeps the mark for Matt to see, and the recorded outcome keeps the agent's queue loop from starting that package
// again for the same queue time after Temporal's 30-day history retention forgets the run. The system's only write
// to the mark; only the queue loop calls it. Inputs: a QueueRunRecord. Outputs: {package_id, workflow_id, status,
// recorded, cleared[, reason]}. Effects: one child step (container_studio_processing_queue_run_step): a guarded
// update of the adopted package document and one cs_audit row with actor system:<workflow ID>. Never touches
// membership or a candidate. It is not an agent tool.
func (a *Activities) RecordQueueRun(ctx context.Context, request QueueRunRecord) (map[string]any, error) {
	if err := request.Validate(); err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	reference := map[string]any{"package_id": request.PackageID, "workflow_id": request.WorkflowID,
		"processing_queued_at": request.ProcessingQueuedAt, "status": request.Status}
	if request.ResetMark {
		reference["reset_mark"] = true
	}
	return a.run(ctx, QueueRunStep, reference)
}

const (
	// RunClearedStep records a cleared package run in cs_audit (server/studio/steps.py; task runclear).
	RunClearedStep = "container_studio_run_cleared_step"
	// RunClearedActivity runs RunClearedStep (Activities.RecordRunCleared).
	RunClearedActivity = "record_container_studio_run_cleared"
)

// RunClearedRecord names a cleared run, who asked and the clear's answer (counts by table).
type RunClearedRecord struct {
	PackageID  string         `json:"package_id"`
	WorkflowID string         `json:"workflow_id"`
	Actor      string         `json:"actor"`
	Result     map[string]any `json:"result"`
}

// RecordRunCleared writes the audit line of a cleared package run (Activity record_container_studio_run_cleared).
// Inputs: a RunClearedRecord. Outputs: {package_id, workflow_id, recorded}. Effects: one child step
// (container_studio_run_cleared_step): one cs_audit CREATE, kind package_run_cleared. Never touches the package
// document, membership or a source. Called only by packageprocess.PackageRunClearWorkflow after a real clear.
// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task runclear).
func (a *Activities) RecordRunCleared(ctx context.Context, request RunClearedRecord) (map[string]any, error) {
	if !containerIDPattern.MatchString(request.PackageID) || !packageRunPattern.MatchString(request.WorkflowID) ||
		request.Actor == "" || len(request.Actor) > 512 || request.Result == nil {
		return nil, temporal.NewNonRetryableApplicationError("the run cleared record takes a package ID, a package run's workflow ID, an actor and the result", ErrorInvalid, nil)
	}
	return a.run(ctx, RunClearedStep, request)
}
