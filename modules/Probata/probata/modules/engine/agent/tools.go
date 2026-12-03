package agent

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/converter"
)

// TemporalAPI is the part of the Temporal client the tools use: start a workflow, query it, signal it, and read a
// finished run's result. There is deliberately no Temporal Update method here: Updates are how Matt's decisions reach a run
// (metadata_decision, chunk_decision, candidate_decision, commit_decision, restart_stage), and the agent never sends
// one (E1 §2c, §2f).
type TemporalAPI interface {
	ExecuteWorkflow(ctx context.Context, options client.StartWorkflowOptions, workflow interface{}, args ...interface{}) (client.WorkflowRun, error)
	QueryWorkflow(ctx context.Context, workflowID string, runID string, queryType string, args ...interface{}) (converter.EncodedValue, error)
	SignalWorkflow(ctx context.Context, workflowID string, runID string, signalName string, arg interface{}) error
	GetWorkflow(ctx context.Context, workflowID string, runID string) client.WorkflowRun
}

// toolWait bounds how long a tool waits for a tool workflow's answer before handing back its workflow ID.
const toolWait = 90 * time.Second

// Tool is one agent tool: langchaingo's tools.Tool (Name, Description, Call) over a JSON-object input.
// The OpenAI functions agent gives every tool one string argument; the model is told to put a JSON object in it,
// and Call decodes that object strictly (unknown fields refused) before anything runs.
type Tool struct {
	name        string
	description string
	run         func(ctx context.Context, input json.RawMessage) (any, error)
}

// Name returns the tool's name as the model sees it.
func (t Tool) Name() string { return t.name }

// Description returns the tool's description: one sentence, then input, output, effects and when to pick it.
func (t Tool) Description() string { return t.description }

// Call runs the tool on the model's input and returns JSON text for the model.
// Inputs: the model's argument (a JSON object, possibly empty). Outputs: the tool's answer as JSON, or an
// {"error": ...} object the model can read and act on. Effects: those of the tool. A Go error is returned only for
// a cancelled context, so one failed tool never ends the whole request.
func (t Tool) Call(ctx context.Context, input string) (string, error) {
	raw := strings.TrimSpace(input)
	if raw == "" {
		raw = "{}"
	}
	if !json.Valid([]byte(raw)) || !strings.HasPrefix(raw, "{") {
		return errorAnswer(errors.New("input must be a JSON object")), nil
	}
	answer, err := t.run(ctx, json.RawMessage(raw))
	if ctx.Err() != nil {
		return "", ctx.Err()
	}
	if err != nil {
		return errorAnswer(err), nil
	}
	encoded, err := json.Marshal(answer)
	if err != nil {
		return errorAnswer(err), nil
	}
	return string(encoded), nil
}

// errorAnswer renders an error as JSON for the model.
func errorAnswer(err error) string {
	encoded, _ := json.Marshal(map[string]string{"error": err.Error()})
	return string(encoded)
}

// decodeStrict decodes the tool input into target, refusing unknown fields and trailing data.
func decodeStrict(input json.RawMessage, target any) error {
	decoder := json.NewDecoder(strings.NewReader(string(input)))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(target); err != nil {
		return fmt.Errorf("input refused: %w", err)
	}
	if decoder.More() {
		return errors.New("input refused: trailing data")
	}
	return nil
}

// requirePackageRun checks that a workflow ID names a package run, so a query, signal or read never reaches any
// other workflow.
func requirePackageRun(workflowID string) error {
	if !strings.HasPrefix(workflowID, PackageWorkflowPrefix) || len(workflowID) != len(PackageWorkflowPrefix)+64 {
		return errors.New("workflow_id must be a package run ID (package-process- followed by 64 hex characters)")
	}
	return nil
}

// Tools is the agent's tool set over one Temporal client.
type Tools struct {
	Temporal TemporalAPI
	Settings Settings
	// Schedule reads and triggers the processing queue's schedule (NewQueueSchedule); nil, the queue tools that need
	// it say so.
	Schedule QueueSchedule
}

// All returns every tool, in the order the model sees them.
// Inputs: none. Outputs: the tools. Effects: none.
func (t *Tools) All() []Tool {
	return []Tool{
		t.startPackage(), t.runContainer(), t.containerRunProgress(), t.packageProgress(), t.pendingReviews(), t.requestCancel(),
		t.sbvParseMember(), t.toolRunResult(),
		t.chatExportTool("split_chat_export", studioproposal.SplitChatExportActivity,
			"Splits one finalized Studio package containing an official Claude bulk export into conversation JSONL."),
		t.chatExportTool("recover_chat_works", studioproposal.RecoverChatWorksActivity,
			"Recovers native created works from one finalized Studio package containing an official Claude export."),
		t.brainTool("brain_facts", BrainFact, "Reads one Brain fact by its id."),
		t.brainTool("brain_provenance", BrainProvenance, "Reads the support and contradiction links, with provenance, of one Brain fact."),
		t.brainTool("brain_timeline", BrainTimeline, "Reads one Brain entity's timeline, optionally between since and until."),
		t.brainTool("brain_connections", BrainConnections, "Reads one Brain entity's connections in the graph."),
		t.brainTool("brain_search", BrainSearch, "Searches the Brain's facts for a question or phrase."),
		t.proposeContainerStudioSMS(), t.rescanCandidates(), t.studioDetectionStatus(),
		t.listQueue(), t.queueStatus(), t.runQueueNow(), t.clearRun(),
	}
}

func (t *Tools) chatExportTool(name, activity, description string) Tool {
	return Tool{
		name: name,
		description: description + " Use only when Matt explicitly requests this processing. " +
			"Input: {package_id, membership_revision (positive decimal string), placement_plan_id}. Use the exact Studio placement references. " +
			"Output: the publication receipt, or a running workflow ID to check with tool_run_result. " +
			"Effects: writes derived documents to the placed Package and checks their readback.",
		run: func(ctx context.Context, raw json.RawMessage) (any, error) {
			reference, err := studioproposal.SplitChatExportReference(raw)
			if err != nil {
				return nil, err
			}
			return t.runTool(ctx, activity, reference)
		},
	}
}

// clearRun is the clear_run tool (task runclear, Matt 2026-11-21 01:21: "Clear failed runs on each fail").
func (t *Tools) clearRun() Tool {
	return Tool{
		name: "clear_run",
		description: "Clears what one FAILED or CANCELLED package run left as draft, so the package can be processed again. " +
			`Input: {"workflow_id": "package-process-…", "dry_run": true|false, "reason": "…"}. ` +
			"Output: {outcome (dry_run, cleared or refused), reason, run_status, step: {tables: counts by table, kept: published or shared generations and Matt's decisions}}. " +
			"Effects: one package_run_clear_workflow: with dry_run true it only counts; otherwise it deletes the run's unpublished context records, generation rows, chunk plans and its receipt, " +
			"and writes one cs_audit line. It never touches originals, published data, membership or Matt's decisions. " +
			"It refuses a run that is still open (waiting on Matt or running) or that completed: only Matt's clear route can stop a waiting run. " +
			"Pick it after a run failed or was cancelled, dry run first.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				WorkflowID string `json:"workflow_id"`
				DryRun     *bool  `json:"dry_run"`
				Reason     string `json:"reason"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if err := requirePackageRun(in.WorkflowID); err != nil {
				return nil, err
			}
			reason := strings.TrimSpace(in.Reason)
			if in.DryRun == nil || reason == "" || len(reason) > 1000 {
				return nil, errors.New("dry_run (true or false) and reason (1-1000 characters) are required")
			}
			run, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
				ID:                       packageprocess.RunClearWorkflowID(in.WorkflowID, *in.DryRun),
				TaskQueue:                t.Settings.TaskQueue,
				WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
				WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
			}, packageprocess.PackageRunClearWorkflowName, packageprocess.ClearRequest{
				WorkflowID: in.WorkflowID, DryRun: *in.DryRun, Actor: "agent:" + t.Settings.Subject, Reason: reason})
			if err != nil {
				return nil, fmt.Errorf("start refused: %w", err)
			}
			return t.wait(ctx, run)
		},
	}
}

// startPackage is the start_package tool.
func (t *Tools) startPackage() Tool {
	return Tool{
		name: "start_package",
		description: "Starts (or joins) the package process for one package Matt has adopted into a container he created. " +
			`Input: {"package_id": "pkg_…", "request_key": "…"}. Output: {"workflow_id", "run_id"}. ` +
			"Effects: one Temporal start of PackageProcessWorkflow with the same workflow ID scheme, payload and reuse policy as the Workbench Process button; " +
			"the same package and request key join the existing run instead of starting a second one (a different request key starts a second run of the same package). " +
			"Which members exist is decided by the run's own resolve step, which reads the Platform's committed members. " +
			"Starting commits nothing: the run waits on Matt at each pause. Pick it to process one package; use run_container for a whole container.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				PackageID  string `json:"package_id"`
				RequestKey string `json:"request_key"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if strings.TrimSpace(in.PackageID) == "" || strings.TrimSpace(in.RequestKey) == "" || len(in.PackageID) > 512 || len(in.RequestKey) > 512 {
				return nil, errors.New("package_id and request_key (each 1-512 characters) are required")
			}
			workflowID, err := PackageWorkflowID(in.PackageID, in.RequestKey)
			if err != nil {
				return nil, err
			}
			run, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
				ID:                       workflowID,
				TaskQueue:                t.Settings.TaskQueue,
				WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
				WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY,
			}, packageprocess.PackageProcessWorkflowName, packageRequest(in.PackageID, in.RequestKey, t.Settings.Subject, t.Settings.MatterID, t.Settings.TaskQueue))
			if err != nil {
				return nil, fmt.Errorf("start refused: %w", err)
			}
			return map[string]string{"workflow_id": run.GetID(), "run_id": run.GetRunID()}, nil
		},
	}
}

// runContainer is the run_container tool.
func (t *Tools) runContainer() Tool {
	return Tool{
		name: "run_container",
		description: "Starts every listed package of one container, in the given order, through a durable workflow. " +
			`Input: {"container_id": "…", "package_ids": ["pkg_…", …], "request_key": "…"}; package_ids are packages Matt adopted (read them with list_queue, or ask him). ` +
			`Output: {"workflow_id"} of agent_run_container_workflow; read it with container_run_progress. ` +
			"Effects: one workflow start; it starts each package's PackageProcessWorkflow with the start_package ID scheme and skips any package whose run already exists. " +
			"It does not wait for the runs to finish (they wait on Matt) and never creates a container or changes membership. Pick it to run a container's packages in order.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				ContainerID string   `json:"container_id"`
				PackageIDs  []string `json:"package_ids"`
				RequestKey  string   `json:"request_key"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			request := RunContainerRequest{
				ContainerID: in.ContainerID, PackageIDs: in.PackageIDs, RequestKey: in.RequestKey,
				Subject: t.Settings.Subject, MatterID: t.Settings.MatterID, ActivityTaskQueue: t.Settings.TaskQueue,
			}
			if err := request.Validate(); err != nil {
				return nil, err
			}
			ordered, _ := json.Marshal([]any{in.ContainerID, in.PackageIDs, in.RequestKey})
			run, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
				ID:                       "agent-run-container-" + shortHash(ordered),
				TaskQueue:                t.Settings.TaskQueue,
				WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
			}, RunContainerWorkflowName, request)
			if err != nil {
				return nil, fmt.Errorf("start refused: %w", err)
			}
			return map[string]string{"workflow_id": run.GetID(), "run_id": run.GetRunID()}, nil
		},
	}
}

// containerRunProgress is the container_run_progress tool.
func (t *Tools) containerRunProgress() Tool {
	return Tool{
		name: "container_run_progress",
		description: "Reads which packages a run_container workflow has started or skipped so far. " +
			`Input: {"workflow_id": "agent-run-container-…"}. Output: {"container_id", "packages": [{"package_id", "workflow_id", "outcome", "error"}]}. ` +
			"Effects: one Temporal query (progress); read only. Pick it after run_container, then use package_progress on each package's workflow_id.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				WorkflowID string `json:"workflow_id"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if !strings.HasPrefix(in.WorkflowID, "agent-run-container-") {
				return nil, errors.New("workflow_id must be a run_container workflow ID")
			}
			var answer RunContainerResult
			return answer, t.query(ctx, in.WorkflowID, RunContainerProgressQuery, &answer)
		},
	}
}

// packageProgress is the package_progress tool.
func (t *Tools) packageProgress() Tool {
	return Tool{
		name: "package_progress",
		description: "Reads a package run's state: each file's stage, pause, revision, verify result and error. " +
			`Input: {"workflow_id": "package-process-…"}. Output: the run's progress (package_id, state, members[], error). ` +
			"Effects: one Temporal query (progress); read only; works on closed runs too. Pick it to watch a run.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			workflowID, err := packageRunInput(input)
			if err != nil {
				return nil, err
			}
			var answer packageprocess.Progress
			return answer, t.query(ctx, workflowID, packageprocess.ProgressQuery, &answer)
		},
	}
}

// pendingReviews is the pending_reviews tool.
func (t *Tools) pendingReviews() Tool {
	return Tool{
		name: "pending_reviews",
		description: "Lists what in a package run is waiting on Matt: each file's pause (P1, P2, P3 or commit), revision and since when. " +
			`Input: {"workflow_id": "package-process-…"}. Output: {"workflow_id", "package_id", "reviews": [...], "restartable": [...]}. ` +
			"Effects: one Temporal query (pending_reviews); read only. Pick it to tell Matt what waits on him. The agent never answers a pause: only Matt's authenticated call does.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			workflowID, err := packageRunInput(input)
			if err != nil {
				return nil, err
			}
			var answer packageprocess.PendingReviews
			return answer, t.query(ctx, workflowID, packageprocess.PendingReviewsQuery, &answer)
		},
	}
}

// requestCancel is the request_cancel tool.
func (t *Tools) requestCancel() Tool {
	return Tool{
		name: "request_cancel",
		description: "Asks a package run to stop, with the reason recorded in its history. " +
			`Input: {"workflow_id": "package-process-…", "reason": "…"}. Output: {"signalled": true}. ` +
			"Effects: one cancel_request signal (the engine's existing cancel signal); the run ends as cancelled and publishes nothing further. " +
			"Pick it only when Matt asks for a run to be stopped.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				WorkflowID string `json:"workflow_id"`
				Reason     string `json:"reason"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if err := requirePackageRun(in.WorkflowID); err != nil {
				return nil, err
			}
			reason := strings.TrimSpace(in.Reason)
			if reason == "" || len(reason) > 1000 {
				return nil, errors.New("reason (1-1000 characters) is required")
			}
			payload := map[string]any{
				"actor_subject_uid": t.Settings.Subject, "actor_username": "proffer-agent",
				"reason": "agent: " + reason, "requested_at": time.Now().UTC(),
			}
			if err := t.Temporal.SignalWorkflow(ctx, in.WorkflowID, "", packageprocess.CancelRequestSignal, payload); err != nil {
				return nil, fmt.Errorf("signal refused: %w", err)
			}
			return map[string]bool{"signalled": true}, nil
		},
	}
}

// sbvParseMember is the sbv_parse_member tool: SBV called directly, as a Go library, inside a durable Activity.
func (t *Tools) sbvParseMember() Tool {
	return Tool{
		name: "sbv_parse_member",
		description: "Runs the SBV streaming parser (Go library, engine/adapters/sbv through sbv_extract_context_activity) on one SMS Backup XML file of a package run. " +
			`Input: {"workflow_id": "package-process-…", "path": "<member path from package_progress>"}. Output: the extraction receipt (status, generation_key, record_count, sha256) or {"workflow_id"} of the still-running tool workflow. ` +
			"Effects: one agent_tool_workflow running sbv_extract_context_activity for that file's registered pins and the same generation ID the package run uses; streaming B2 read and hosted context rows, held as a draft until Matt's commit. " +
			"It refuses a file the run has not registered (so a candidate, which is never registered, is refused), a file whose route is not sbv, and any file that is not failed or is already committed. Pick it to re-run a failed SBV parse of one file.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				WorkflowID string `json:"workflow_id"`
				Path       string `json:"path"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if err := requirePackageRun(in.WorkflowID); err != nil {
				return nil, err
			}
			var progress packageprocess.Progress
			if err := t.query(ctx, in.WorkflowID, packageprocess.ProgressQuery, &progress); err != nil {
				return nil, err
			}
			selection, err := sbvSelection(progress, in.Path, t.Settings)
			if err != nil {
				return nil, err
			}
			return t.runTool(ctx, superindex.SBVExtractContextActivityName, selection)
		},
	}
}

// sbvSelection builds the SBV extraction selection for one member of a package run.
// Inputs: the run's progress, the member path and the settings. Outputs: an SBVContextRequest with the run's own package,
// occurrence, version and generation IDs, the member's detected registry format, and the agent's subject (the run's
// starter is not in its progress). The generation ID is hashed from sbvadapter.StreamingParserIdentity, the same
// function the package run calls (Claude Code · Opus 5.5 · 2026-11-21, task sbvroutes).
// Effects: none. It refuses an unknown path, a member not routed to sbv, a member the run has not registered, and
// any member that is not failed or whose output Matt has committed: the agent re-runs a failed parse only, so it
// never rewrites a draft Matt may be reviewing or a generation he published.
func sbvSelection(progress packageprocess.Progress, path string, settings Settings) (superindex.SBVContextRequest, error) {
	for _, member := range progress.Members {
		if member.Path != path {
			continue
		}
		if member.Route != packageprocess.RouteSBV {
			return superindex.SBVContextRequest{}, fmt.Errorf("member route is %q, not sbv", member.Route)
		}
		if member.OccurrenceID == "" || member.VersionID == "" {
			return superindex.SBVContextRequest{}, errors.New("the run has not registered this member yet; wait for package_progress to show its occurrence and version")
		}
		if member.Step != packageprocess.StepFailed || member.OutputState == "current" {
			return superindex.SBVContextRequest{}, fmt.Errorf("only a failed, uncommitted SBV parse is re-run (step %q, output %q)", member.Step, member.OutputState)
		}
		return superindex.NewSBVContextRequest(superindex.SynapseRequest{
			Subject: settings.Subject, MatterID: settings.MatterID, UnitID: progress.PackageID,
			OccurrenceID: member.OccurrenceID, VersionID: member.VersionID,
			GenerationID: packageprocess.GenerationID(progress.PackageID, member.OccurrenceID, member.VersionID, sbvadapter.StreamingParserIdentity(member.DetectedFormat)),
		}, member.DetectedFormat), nil
	}
	return superindex.SBVContextRequest{}, errors.New("no member with that path in this run")
}

// toolRunResult is the tool_run_result tool.
func (t *Tools) toolRunResult() Tool {
	return Tool{
		name: "tool_run_result",
		description: "Waits up to 90 seconds for an agent tool workflow that was still running and returns its answer. " +
			`Input: {"workflow_id": "agent-tool-…"}. Output: the tool's answer, or {"workflow_id", "state": "running"}. ` +
			"Effects: reads the workflow's result; read only. Pick it after a tool answered with state running.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				WorkflowID string `json:"workflow_id"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if !strings.HasPrefix(in.WorkflowID, "agent-tool-") {
				return nil, errors.New("workflow_id must be an agent tool workflow ID")
			}
			return t.wait(ctx, t.Temporal.GetWorkflow(ctx, in.WorkflowID, ""))
		},
	}
}

// brainTool builds one read-only Brain tool of the given kind.
func (t *Tools) brainTool(name, kind, sentence string) Tool {
	input := `{"id": "…"}`
	switch kind {
	case BrainTimeline:
		input = `{"id": "<entity id>", "since": "<optional ISO time>", "until": "<optional ISO time>"}`
	case BrainSearch:
		input = `{"query": "…", "limit": <optional 1-100>}`
	}
	return Tool{
		name: name,
		description: sentence + " Input: " + input + ". Output: the Brain's JSON answer (at most 64 KiB). " +
			"Effects: one agent_tool_workflow running agent_brain_read_activity, a read-only Brain HTTP read. Pick it to answer what the Brain says about something.",
		run: func(ctx context.Context, raw json.RawMessage) (any, error) {
			var request BrainReadRequest
			if err := decodeStrict(raw, &request); err != nil {
				return nil, err
			}
			if request.Kind != "" && request.Kind != kind {
				return nil, errors.New("kind is fixed by the tool")
			}
			request.Kind = kind
			if err := request.Validate(); err != nil {
				return nil, err
			}
			return t.runTool(ctx, BrainReadActivityName, request)
		},
	}
}

// packageRunInput decodes {"workflow_id"} and checks it names a package run.
func packageRunInput(input json.RawMessage) (string, error) {
	var in struct {
		WorkflowID string `json:"workflow_id"`
	}
	if err := decodeStrict(input, &in); err != nil {
		return "", err
	}
	return in.WorkflowID, requirePackageRun(in.WorkflowID)
}

// query runs one Temporal query into target.
func (t *Tools) query(ctx context.Context, workflowID, queryType string, target any) error {
	value, err := t.Temporal.QueryWorkflow(ctx, workflowID, "", queryType)
	if err != nil {
		return fmt.Errorf("query %s refused: %w", queryType, err)
	}
	if err := value.Get(target); err != nil {
		return fmt.Errorf("query %s answer unreadable: %w", queryType, err)
	}
	return nil
}

// runTool starts (or joins) agent_tool_workflow for one Activity and waits up to toolWait for its answer.
// Inputs: the Activity name and its argument. Outputs: the Activity's JSON answer, or {"workflow_id", "state":
// "running"}. Effects: one workflow start on the worker's queue.
func (t *Tools) runTool(ctx context.Context, activityName string, argument any) (any, error) {
	encoded, err := json.Marshal(argument)
	if err != nil {
		return nil, err
	}
	run, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
		ID:                       toolWorkflowID(activityName, encoded),
		TaskQueue:                t.Settings.TaskQueue,
		WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
		WorkflowExecutionTimeout: toolExecutionTimeout(activityName),
	}, ToolWorkflowName, ToolRequest{Activity: activityName, Input: encoded})
	if err != nil {
		return nil, fmt.Errorf("tool workflow refused: %w", err)
	}
	return t.wait(ctx, run)
}

// toolExecutionTimeout bounds a tool workflow's whole life, so a call made while no worker runs it (for example before
// RegisterWorkflows is wired) expires instead of running days later. Brain reads: 10 minutes; the SBV parse: its
// Activity ceiling plus an hour.
func toolExecutionTimeout(activityName string) time.Duration {
	if options, ok := toolActivities[activityName]; ok && activityName != BrainReadActivityName {
		return options.StartToCloseTimeout + time.Hour
	}
	return 10 * time.Minute
}

// wait reads a tool workflow's answer, giving up after toolWait with its ID so the model can come back for it.
func (t *Tools) wait(ctx context.Context, run client.WorkflowRun) (any, error) {
	waitCtx, cancel := context.WithTimeout(ctx, toolWait)
	defer cancel()
	var answer json.RawMessage
	if err := run.Get(waitCtx, &answer); err != nil {
		if waitCtx.Err() != nil && ctx.Err() == nil {
			return map[string]string{"workflow_id": run.GetID(), "state": "running"}, nil
		}
		return nil, err
	}
	return answer, nil
}
