package superindex

import (
	"errors"
	"fmt"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// ProcessUnitWorkflowName identifies first-run unit processing (extract then verify context).
// Superseded by packageprocess.PackageProcessWorkflow (2026-10-31); kept registered only while the deployed
// /context/unit-catalog/{id}/process route still starts it.
// Inputs: none. Outputs: the registered workflow name. Effects: none.
const ProcessUnitWorkflowName = "ProcessUnitWorkflow"

// ProcessProgressQuery is the Temporal query that returns the live ProcessUnitProgress.
// Inputs: none. Outputs: the query name. Effects: none.
const ProcessProgressQuery = "progress"

// Per-source steps and whole-unit states reported by ProcessUnitProgress.
const (
	ProcessStepPending    = "pending"
	ProcessStepExtracting = "extracting"
	ProcessStepVerifying  = "verifying"
	ProcessStepVerified   = "verified"
	ProcessStepFailed     = "failed"

	ProcessStateRunning             = "running"
	ProcessStateCompleted           = "completed"
	ProcessStateCompletedWithErrors = "completed_with_errors"
	ProcessStateFailed              = "failed"

	processMaxSources = 200
	processMaxError   = 500
)

// ProcessUnitSource selects one registered original and the generation to create for it.
// Inputs: exact occurrence/version, retained DuckDB template name and deterministic generation ID.
// Outputs: one DuckDBContextRequest per source. Effects: none.
type ProcessUnitSource struct {
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	Format       string `json:"format"`
	GenerationID string `json:"generation_id"`
}

// ProcessUnitRequest is the complete first-run processing command for one registered unit.
// Inputs: trusted LIVE actor/matter, request key, unit and explicit sources. Outputs: workflow
// payload. Effects: none; carries no original bytes and no admission, custody or evidence gate.
type ProcessUnitRequest struct {
	Mode              string              `json:"mode"`
	Subject           string              `json:"subject"`
	MatterID          string              `json:"matter_id"`
	RequestKey        string              `json:"request_key"`
	UnitID            string              `json:"unit_id"`
	ActivityTaskQueue string              `json:"activity_task_queue,omitempty"`
	Sources           []ProcessUnitSource `json:"sources"`
}

// ProcessSourceProgress is the observable state of one source.
// Inputs: workflow bookkeeping. Outputs: JSON for the progress query and final result.
// Effects: none; RecordCount is set only after independent readback, Error only on failure.
type ProcessSourceProgress struct {
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	Format       string `json:"format"`
	GenerationID string `json:"generation_id"`
	Step         string `json:"step"`
	RecordCount  *int   `json:"record_count,omitempty"`
	Error        string `json:"error,omitempty"`
}

// ProcessUnitProgress is both the `progress` query answer and the workflow result.
// Inputs: workflow bookkeeping. Outputs: unit state plus per-source steps. Effects: none.
type ProcessUnitProgress struct {
	UnitID  string                  `json:"unit_id"`
	State   string                  `json:"state"`
	Sources []ProcessSourceProgress `json:"sources"`
}

// snapshot copies progress so a query never aliases state the workflow goes on mutating.
func (p *ProcessUnitProgress) snapshot() ProcessUnitProgress {
	out := ProcessUnitProgress{UnitID: p.UnitID, State: p.State, Sources: make([]ProcessSourceProgress, len(p.Sources))}
	for i, s := range p.Sources {
		if s.RecordCount != nil {
			n := *s.RecordCount
			s.RecordCount = &n
		}
		out.Sources[i] = s
	}
	return out
}

// processFailureMessage reduces a (possibly wrapped) Activity failure to a bounded message.
func processFailureMessage(err error) string {
	message := err.Error()
	var app *temporal.ApplicationError
	if errors.As(err, &app) && app.Message() != "" {
		message = app.Message()
	}
	if len(message) > processMaxError {
		message = message[:processMaxError]
	}
	return message
}

// validate rejects anything but an explicit LIVE command with unique, complete sources.
func (r ProcessUnitRequest) validate() error {
	if r.Mode != "LIVE" {
		return errors.New("LIVE mode required")
	}
	if strings.TrimSpace(r.Subject) == "" || strings.TrimSpace(r.MatterID) == "" || strings.TrimSpace(r.RequestKey) == "" || strings.TrimSpace(r.UnitID) == "" {
		return errors.New("subject, matter, request key and unit required")
	}
	if len(r.Sources) == 0 || len(r.Sources) > processMaxSources {
		return fmt.Errorf("between 1 and %d sources required", processMaxSources)
	}
	seen := map[string]bool{}
	for _, s := range r.Sources {
		if s.OccurrenceID == "" || s.VersionID == "" || s.Format == "" || s.GenerationID == "" {
			return errors.New("every source needs occurrence, version, format and generation")
		}
		key := s.OccurrenceID + "\x00" + s.VersionID + "\x00" + s.GenerationID
		if seen[key] {
			return errors.New("duplicate source selection")
		}
		seen[key] = true
	}
	return nil
}

// ProcessUnitWorkflow extracts then independently verifies context for every source of a registered unit.
// Inputs: LIVE ProcessUnitRequest. Outputs: final ProcessUnitProgress (also served by the `progress`
// query while running). Effects: per source, sequentially, the existing Python Activities
// duckdb_extract_context_activity then duckdb_verify_context_activity (the two steps DuckDBContextWorkflow
// runs), on the request's ActivityTaskQueue or "superindex". Those Activities are called directly,
// not through a child DuckDBContextWorkflow, because the child hides the extracting/verifying boundary
// and fixes the Activity queue. One failing source records its error and the rest continue; the workflow
// itself fails only on invalid input. Choose for the first intake-to-context run; no model extraction,
// admission, custody or evidence promotion happens here.
func ProcessUnitWorkflow(ctx workflow.Context, in ProcessUnitRequest) (ProcessUnitProgress, error) {
	progress := &ProcessUnitProgress{UnitID: in.UnitID, State: ProcessStateRunning, Sources: []ProcessSourceProgress{}}
	if err := workflow.SetQueryHandler(ctx, ProcessProgressQuery, func() (ProcessUnitProgress, error) {
		return progress.snapshot(), nil
	}); err != nil {
		return *progress, err
	}
	if err := in.validate(); err != nil {
		progress.State = ProcessStateFailed
		return progress.snapshot(), temporal.NewNonRetryableApplicationError("Exact LIVE unit processing selection required: "+err.Error(), "ProcessUnitSelection", nil)
	}
	for _, s := range in.Sources {
		progress.Sources = append(progress.Sources, ProcessSourceProgress{OccurrenceID: s.OccurrenceID, VersionID: s.VersionID, Format: s.Format, GenerationID: s.GenerationID, Step: ProcessStepPending})
	}
	queue := in.ActivityTaskQueue
	if queue == "" {
		queue = TaskQueue
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{TaskQueue: queue, StartToCloseTimeout: 5 * time.Minute, ScheduleToCloseTimeout: 12 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 10 * time.Second, MaximumAttempts: 3}})
	for i, s := range in.Sources {
		request := DuckDBContextRequest{Format: s.Format, SynapseRequest: SynapseRequest{Subject: in.Subject, MatterID: in.MatterID, UnitID: in.UnitID,
			OccurrenceID: s.OccurrenceID, VersionID: s.VersionID, GenerationID: s.GenerationID, Mode: "LIVE"}}
		fail := func(err error) {
			progress.Sources[i].Step, progress.Sources[i].Error = ProcessStepFailed, processFailureMessage(err)
		}
		var published, verified DuckDBContextReceipt
		progress.Sources[i].Step = ProcessStepExtracting
		if err := workflow.ExecuteActivity(ctx, "duckdb_extract_context_activity", request).Get(ctx, &published); err != nil {
			fail(err)
			continue
		}
		progress.Sources[i].Step = ProcessStepVerifying
		if err := workflow.ExecuteActivity(ctx, "duckdb_verify_context_activity", request).Get(ctx, &verified); err != nil {
			fail(err)
			continue
		}
		if published != verified || verified.Status != "verified" || verified.DuckDBVersion != "2.0.0" {
			fail(errors.New("dedicated extraction/Surreal readback differs"))
			continue
		}
		count := verified.RecordCount
		progress.Sources[i].Step, progress.Sources[i].RecordCount = ProcessStepVerified, &count
	}
	failed := 0
	for _, s := range progress.Sources {
		if s.Step == ProcessStepFailed {
			failed++
		}
	}
	switch {
	case failed == 0:
		progress.State = ProcessStateCompleted
	case failed == len(progress.Sources):
		progress.State = ProcessStateFailed
	default:
		progress.State = ProcessStateCompletedWithErrors
	}
	return progress.snapshot(), nil
}
