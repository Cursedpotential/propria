package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1: PackageProcessWorkflow evolved in place; E1-ENGINE-DESIGN.md
// §2b stages, §2c pauses, §2d store binding, §2e versioning).

import (
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// fileState is the E1 per-file state, from resolve to commit. It holds references and revisions only: proposals
// are a dozen small fields, chunk plans and candidate batches stay in their stores and are named by reference.
type fileState struct {
	index        int
	key          string
	member       Member
	stage        string
	pause        string
	revision     int
	waitingSince time.Time
	reminders    int
	sourceType   string
	generationID string
	occurrenceID string
	versionID    string
	detected     string

	proposal     *MetadataProposal
	metaRevision int
	planRef      string
	planRevision int
	batchKey     string
	batchRev     int

	inFlight         bool
	released         bool
	metadataDecision string
	pendingRechunk   string
	candidateDecide  string
	relevance        string
	decisions        []string
	stageError       string
}

// reviewRun is the mutable state of one E1 run; every method runs on the workflow's own coroutines.
type reviewRun struct {
	workflowID string
	in         ProcessRequest
	progress   *Progress
	files      []*fileState
	byKey      map[string]*fileState
	byBatch    map[string]*fileState
	bindings   Bindings
	cancelled  bool
	finished   bool
	// applied holds every decision this run has applied, by decision ID. A repeat (an API resend after a crash
	// between apply and the API recording the result) gets the earlier result back instead of being applied twice.
	// Continue-as-new is not built; when it is, this set must be carried into the new run (S2 request, 2026-11-16).
	applied map[string]DecisionResult
}

// repeat answers a decision that was already applied.
func (r *reviewRun) repeat(decisionID string) (DecisionResult, bool) {
	result, ok := r.applied[decisionID]
	return result, ok
}

// sync copies one file's state into its progress row so the `progress` query is live.
func (r *reviewRun) sync(f *fileState) {
	m := &r.progress.Members[f.index]
	m.FileKey, m.Stage, m.Pause, m.Revision = f.key, f.stage, f.pause, f.revision
	m.SourceType, m.PlanRef, m.Relevance, m.StageError = f.sourceType, f.planRef, f.relevance, f.stageError
	m.Decisions = append([]string(nil), f.decisions...)
	if f.pause != "" {
		since := f.waitingSince
		m.WaitingSince = &since
	} else {
		m.WaitingSince = nil
	}
}

// pending lists every file and batch waiting on Matt, in member order.
func (r *reviewRun) pending() PendingReviews {
	out := PendingReviews{WorkflowID: r.workflowID, PackageID: r.in.PackageID, Reviews: []PendingReview{}}
	for _, f := range r.files {
		if f.pause == "" {
			continue
		}
		review := PendingReview{FileKey: f.key, Path: f.member.Path, Pause: f.pause, Revision: f.revision, WaitingSince: f.waitingSince, RemindersSent: f.reminders}
		switch f.pause {
		case PauseMetadata:
			if f.proposal != nil {
				proposal := *f.proposal
				proposal.Fields = append([]ProposedField(nil), f.proposal.Fields...)
				review.Proposal = &proposal
			}
		case PauseChunks:
			review.PlanRef = f.planRef
		case PauseCandidates:
			review.BatchKey = f.batchKey
		}
		out.Reviews = append(out.Reviews, review)
	}
	return out
}

// applyMember copies a member child's signal or final result into progress, as the legacy parent does.
func (r *reviewRun) applyMember(u MemberUpdate, final bool) {
	if u.Index < 0 || u.Index >= len(r.progress.Members) {
		return
	}
	m := &r.progress.Members[u.Index]
	if terminalStep(m.Step) && !final {
		return
	}
	m.Step = u.Step
	if u.OccurrenceID != "" {
		m.OccurrenceID = u.OccurrenceID
	}
	if u.VersionID != "" {
		m.VersionID = u.VersionID
	}
	if u.DetectedFormat != "" {
		m.DetectedFormat = u.DetectedFormat
	}
	if u.Route != "" {
		m.Route = u.Route
	}
	if u.GenerationID != "" {
		m.GenerationID = u.GenerationID
	}
	if u.SourceType != "" {
		m.SourceType = u.SourceType
	}
	if u.NativeCount != nil {
		n := *u.NativeCount
		m.NativeCount = &n
	}
	if final {
		m.RecordCount, m.Error = u.RecordCount, u.Error
		m.VerifyResult, m.VerifyMessage = u.VerifyResult, u.VerifyMessage
		m.ContextProducts, m.ContextProductsError = u.ContextProducts, u.ContextProductsError
	}
}

// reviewError builds the typed error a validator or handler returns; the review API maps its type to an HTTP status.
func reviewError(kind, format string, args ...any) error {
	return temporal.NewNonRetryableApplicationError(fmt.Sprintf(format, args...), kind, nil)
}

// packageProcessReviews is the E1 body of PackageProcessWorkflow: per-file state from resolve to commit, with the
// three pauses held in the parent so one file waiting on Matt never blocks another.
// Inputs: the ProcessRequest. Outputs: the final Progress (also the `progress` query); `pending_reviews` lists what
// waits on Matt. Effects, in order: package_process_bindings_activity (Go) pins PLATFORM_STORE, the registry version
// and the Brain switch; package_resolve_members_activity (Python, superindex queue); per member one
// MemberExtractWorkflow child (parse only, at most memberConcurrency at a time) on the registry route; then per
// verified file package_file_metadata_proposal_activity (Go) and P1; package_chunk_plan_activity (Python,
// evidence-pipeline) and P2, re-chunking on a boundary correction; then, only when the Brain stages are switched on,
// package_brain_documents_activity, package_extract_held_activity, P3 and package_commit_candidates_activity.
// Each file goes on as soon as Matt decides it. Pauses never time out: a reminder Activity runs every 24 hours (or
// ReviewReminderSeconds) while anything waits, and the run ends only when every file is done or a cancel_request
// signal arrives. Decisions arrive as the Updates metadata_decision, chunk_decision and candidate_decision; each
// validator refuses stale or out-of-scope decisions, and each handler acts only on the decision the review API stored
// (review_decision_lookup_activity), never on the Update body's actor. One PostgreSQL receipt is written at the end.
// Choose it only through PackageProcessWorkflow's version marker.
func packageProcessReviews(ctx workflow.Context, in ProcessRequest) (Progress, error) {
	run := &reviewRun{workflowID: workflow.GetInfo(ctx).WorkflowExecution.ID, in: in, byKey: map[string]*fileState{}, byBatch: map[string]*fileState{}, applied: map[string]DecisionResult{},
		progress: &Progress{PackageID: in.PackageID, State: StateRunning, Members: []MemberProgress{}}}
	progress := run.progress
	if err := workflow.SetQueryHandler(ctx, ProgressQuery, func() (Progress, error) { return progress.snapshot(), nil }); err != nil {
		return *progress, err
	}
	if err := workflow.SetQueryHandler(ctx, PendingReviewsQuery, func() (PendingReviews, error) { return run.pending(), nil }); err != nil {
		return *progress, err
	}
	if err := run.registerDecisionHandlers(ctx); err != nil {
		return *progress, err
	}
	if err := in.Validate(); err != nil {
		progress.State, progress.Error = StateFailed, err.Error()
		return progress.snapshot(), temporal.NewNonRetryableApplicationError("Exact package processing command required: "+err.Error(), "PackageProcessSelection", nil)
	}
	queue := in.ActivityTaskQueue
	if queue == "" {
		queue = pythonTaskQueueDefault
	}
	goShort := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: shortActivityBudget, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	if err := workflow.ExecuteActivity(goShort, BindingsActivityName, BindingsRequest{PackageID: in.PackageID}).Get(ctx, &run.bindings); err != nil {
		progress.State, progress.Error = StateFailed, failureMessage(err)
		recordReceipt(ctx, progress)
		return progress.snapshot(), err
	}
	progress.PlatformStore, progress.RegistryVersion, progress.BrainStagesEnabled = run.bindings.PlatformStore, run.bindings.RegistryVersion, run.bindings.BrainStagesEnabled
	resolveCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{TaskQueue: queue, ScheduleToStartTimeout: superindex.PythonScheduleToStart, StartToCloseTimeout: shortActivityBudget, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	var resolved ResolveResult
	resolveRequest := ResolveRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID}
	if err := workflow.ExecuteActivity(resolveCtx, ResolveMembersActivityName, resolveRequest).Get(ctx, &resolved); err != nil {
		progress.State, progress.Error = StateFailed, failureMessage(err)
		recordReceipt(ctx, progress)
		return progress.snapshot(), err
	}
	if len(resolved.Members) == 0 {
		progress.State, progress.Error = StateFailed, "the package has no received members to process"
		recordReceipt(ctx, progress)
		return progress.snapshot(), temporal.NewNonRetryableApplicationError(progress.Error, "PackageProcessEmpty", nil)
	}
	for i, m := range resolved.Members {
		f := &fileState{index: i, key: FileKey(in.PackageID, m.Path), member: m, stage: StageParsing}
		run.files = append(run.files, f)
		run.byKey[f.key] = f
		progress.Members = append(progress.Members, MemberProgress{Path: m.Path, B2Version: m.B2Version, OccurrenceID: m.OccurrenceID, VersionID: m.VersionID, Step: StepPending, FileKey: f.key, Stage: StageParsing})
	}
	signals := workflow.GetSignalChannel(ctx, MemberStepSignal)
	workflow.Go(ctx, func(gctx workflow.Context) {
		for {
			var update MemberUpdate
			signals.Receive(gctx, &update)
			run.applyMember(update, false)
		}
	})
	cancels := workflow.GetSignalChannel(ctx, CancelRequestSignal)
	workflow.Go(ctx, func(gctx workflow.Context) {
		var request map[string]any
		cancels.Receive(gctx, &request)
		run.cancelled = true
		reason, _ := request["reason"].(string)
		progress.Error = strings.TrimSpace("cancelled by cancel_request: " + reason)
	})
	run.startReminders(ctx)
	semaphore := workflow.NewSemaphore(ctx, memberConcurrency)
	group := workflow.NewWaitGroup(ctx)
	for _, f := range run.files {
		group.Add(1)
		workflow.Go(ctx, func(gctx workflow.Context) {
			defer group.Done()
			run.processFile(gctx, f, semaphore, queue)
		})
	}
	group.Wait(ctx)
	run.finished = true
	// Every accepted decision is applied before the run returns (Temporal's AllHandlersFinished).
	_ = workflow.Await(ctx, func() bool { return workflow.AllHandlersFinished(ctx) })
	progress.State = run.packageState()
	finalCtx := ctx
	if ctx.Err() != nil {
		finalCtx, _ = workflow.NewDisconnectedContext(ctx)
	}
	recordReceipt(finalCtx, progress)
	return progress.snapshot(), nil
}

// packageState summarises the files: cancelled when a cancel_request ended the run, otherwise the legacy member
// summary, with any file that failed after parsing counted as an issue.
func (r *reviewRun) packageState() string {
	if r.cancelled {
		return StateCancelled
	}
	state := packageState(r.progress.Members)
	if state == StateCompleted {
		for _, f := range r.files {
			if f.stage == StageFailed {
				return StateCompletedWithIssues
			}
		}
	}
	return state
}

// fail marks a file failed after parsing, keeping the message visible on its progress row.
func (r *reviewRun) fail(f *fileState, message string) {
	f.stage, f.pause, f.stageError = StageFailed, "", message
	r.sync(f)
}

// waitFor holds one file at a pause until Matt's decision releases it or the run is cancelled.
// Inputs: the pause, its waiting stage and the revision a decision must carry. Outputs: true when released.
// Effects: none beyond state; it never times out (reminders run on their own coroutine).
func (r *reviewRun) waitFor(ctx workflow.Context, f *fileState, pause, stage string, revision int) bool {
	f.stage, f.pause, f.revision, f.released, f.reminders = stage, pause, revision, false, 0
	f.waitingSince = workflow.Now(ctx)
	r.sync(f)
	err := workflow.Await(ctx, func() bool { return f.released || r.cancelled })
	f.pause = ""
	if err != nil || !f.released {
		r.cancelled = r.cancelled || err != nil
		f.stage = StageCancelled
		r.sync(f)
		return false
	}
	r.sync(f)
	return true
}

// processFile carries one member from parse to its last stage in this run.
func (r *reviewRun) processFile(ctx workflow.Context, f *fileState, semaphore workflow.Semaphore, queue string) {
	in := r.in
	if err := semaphore.Acquire(ctx, 1); err != nil {
		r.applyMember(MemberUpdate{Index: f.index, Step: StepFailed, Error: failureMessage(err)}, true)
		r.fail(f, failureMessage(err))
		return
	}
	child := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{WorkflowID: r.workflowID + "/member/" + strconv.Itoa(f.index)})
	request := MemberRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, Index: f.index, Member: f.member, ParentWorkflowID: r.workflowID,
		ActivityTaskQueue: queue, ContextProductsVersion: in.ContextProductsVersion, Pipeline: PipelineReviewsV1, RegistryVersion: r.bindings.RegistryVersion}
	var result MemberUpdate
	err := workflow.ExecuteChildWorkflow(child, MemberExtractWorkflowName, request).Get(ctx, &result)
	semaphore.Release(1)
	if err != nil {
		r.applyMember(MemberUpdate{Index: f.index, Step: StepFailed, Error: failureMessage(err)}, true)
		f.stage = StageParseEnded
		r.sync(f)
		return
	}
	result.Index = f.index
	r.applyMember(result, true)
	m := r.progress.Members[f.index]
	f.sourceType, f.generationID, f.occurrenceID, f.versionID, f.detected = m.SourceType, m.GenerationID, m.OccurrenceID, m.VersionID, m.DetectedFormat
	if m.Step != StepVerified {
		// Deferred, needs_parser and failed members keep their visible parse status; there is nothing to review.
		f.stage = StageParseEnded
		r.sync(f)
		return
	}
	if r.cancelled {
		f.stage = StageCancelled
		r.sync(f)
		return
	}
	goShort := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: shortActivityBudget, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	f.stage = StageProposingMetadata
	r.sync(f)
	var proposal MetadataProposal
	proposalRequest := MetadataProposalRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, FileKey: f.key, Path: f.member.Path, SourceRef: f.member.SourceRef,
		B2Version: f.member.B2Version, ByteLength: f.member.ByteLength, OccurrenceID: f.occurrenceID, VersionID: f.versionID, GenerationID: f.generationID,
		DetectedFormat: f.detected, SourceType: f.sourceType, PlatformStore: r.bindings.PlatformStore, RegistryVersion: r.bindings.RegistryVersion}
	if err := workflow.ExecuteActivity(goShort, MetadataProposalActivityName, proposalRequest).Get(ctx, &proposal); err != nil {
		r.fail(f, "P1 proposal: "+failureMessage(err))
		return
	}
	if proposal.Revision < 1 {
		proposal.Revision = 1
	}
	proposal.FileKey = f.key
	f.proposal, f.metaRevision = &proposal, proposal.Revision
	if !r.waitFor(ctx, f, PauseMetadata, StageAwaitingMetadata, f.metaRevision) {
		return
	}
	chunkCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{TaskQueue: evidencePipelineQueue, ScheduleToStartTimeout: superindex.PythonScheduleToStart,
		StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(3, 10*time.Second, 2*time.Minute)})
	for {
		f.stage = StageChunking
		r.sync(f)
		planRequest := ChunkPlanRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, FileKey: f.key, OccurrenceID: f.occurrenceID, VersionID: f.versionID,
			GenerationID: f.generationID, SourceType: f.sourceType, PlatformStore: r.bindings.PlatformStore, MetadataDecisionID: f.metadataDecision,
			RechunkDecisionID: f.pendingRechunk, PreviousPlanRef: f.planRef}
		var plan ChunkPlan
		if err := workflow.ExecuteActivity(chunkCtx, ChunkPlanActivityName, planRequest).Get(ctx, &plan); err != nil {
			r.fail(f, "S3 chunk plan: "+failureMessageOn(err, evidencePipelineQueue, "server.temporal.worker"))
			return
		}
		f.planRef, f.pendingRechunk = plan.PlanRef, ""
		f.planRevision++
		if !r.waitFor(ctx, f, PauseChunks, StageAwaitingChunks, f.planRevision) {
			return
		}
		if f.pendingRechunk == "" {
			break
		}
	}
	if !r.bindings.BrainStagesEnabled {
		// Brain documents and extraction stay off until B3's hold-for-review is live (owner E4, 2026-11-16).
		f.stage = StageBrainStagesOff
		r.sync(f)
		return
	}
	r.brainStages(ctx, f)
}

// brainStages runs S3c, S4, P3 and S5 for one file. It is reached only when the Brain stages are switched on.
func (r *reviewRun) brainStages(ctx workflow.Context, f *fileState) {
	in := r.in
	brainCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(3, 10*time.Second, 2*time.Minute)})
	stageRequest := func() BrainStageRequest {
		return BrainStageRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, FileKey: f.key, GenerationID: f.generationID, PlanRef: f.planRef,
			PlatformStore: r.bindings.PlatformStore, DecisionIDs: append([]string(nil), f.decisions...)}
	}
	f.stage = StageBrainDocuments
	r.sync(f)
	if err := workflow.ExecuteActivity(brainCtx, BrainDocumentsActivityName, stageRequest()).Get(ctx, nil); err != nil {
		r.fail(f, "S3c Brain documents: "+failureMessage(err))
		return
	}
	f.stage = StageExtracting
	r.sync(f)
	var batch HeldCandidateBatch
	if err := workflow.ExecuteActivity(brainCtx, HeldCandidatesActivityName, stageRequest()).Get(ctx, &batch); err != nil || batch.BatchKey == "" {
		message := "S4 held extraction returned no batch key"
		if err != nil {
			message = "S4 held extraction: " + failureMessage(err)
		}
		r.fail(f, message)
		return
	}
	f.batchKey, f.batchRev = batch.BatchKey, 1
	r.byBatch[batch.BatchKey] = f
	if !r.waitFor(ctx, f, PauseCandidates, StageAwaitingCandidates, f.batchRev) {
		return
	}
	f.stage = StageCommitting
	r.sync(f)
	if err := workflow.ExecuteActivity(brainCtx, CommitCandidatesActivityName, stageRequest()).Get(ctx, nil); err != nil {
		r.fail(f, "S5 commit: "+failureMessage(err))
		return
	}
	f.stage = StageCommitted
	r.sync(f)
}

// startReminders runs the one reminder loop of the run: every interval, while anything waits on Matt, it records a
// reminder through package_review_reminder_activity. A reminder failure is shown on progress, never fatal.
func (r *reviewRun) startReminders(ctx workflow.Context) {
	interval := defaultReminderInterval
	if r.in.ReviewReminderSeconds > 0 {
		interval = time.Duration(r.in.ReviewReminderSeconds) * time.Second
	}
	reminderCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: time.Minute, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	workflow.Go(ctx, func(gctx workflow.Context) {
		for {
			done, err := workflow.AwaitWithTimeout(gctx, interval, func() bool { return r.finished })
			if err != nil || done {
				return
			}
			waiting := r.pending()
			if len(waiting.Reviews) == 0 {
				continue
			}
			for _, f := range r.files {
				if f.pause != "" {
					f.reminders++
				}
			}
			waiting = r.pending()
			request := ReminderRequest{WorkflowID: r.workflowID, PackageID: r.in.PackageID, Reviews: waiting.Reviews}
			if err := workflow.ExecuteActivity(reminderCtx, ReviewReminderActivityName, request).Get(gctx, nil); err != nil {
				r.progress.ReminderError = "reminder not recorded: " + failureMessage(err)
			} else {
				r.progress.ReminderError = ""
			}
		}
	})
}

// registerDecisionHandlers installs the three decision Updates with their validators.
func (r *reviewRun) registerDecisionHandlers(ctx workflow.Context) error {
	if err := workflow.SetUpdateHandlerWithOptions(ctx, MetadataDecisionUpdate, r.handleMetadata,
		workflow.UpdateHandlerOptions{Validator: r.validateMetadata, Description: "P1: Matt's decision on one file's metadata"}); err != nil {
		return err
	}
	if err := workflow.SetUpdateHandlerWithOptions(ctx, ChunkDecisionUpdate, r.handleChunks,
		workflow.UpdateHandlerOptions{Validator: r.validateChunks, Description: "P2: Matt's decision on one file's chunk plan"}); err != nil {
		return err
	}
	return workflow.SetUpdateHandlerWithOptions(ctx, CandidateDecisionUpdate, r.handleCandidates,
		workflow.UpdateHandlerOptions{Validator: r.validateCandidates, Description: "P3: Matt's decision on one batch of held Brain candidates"})
}

// validDecisionID refuses an empty, overlong or whitespace-bearing decision ID.
func validDecisionID(id string) error {
	if id == "" || len(id) > 200 || strings.ContainsAny(id, " \t\r\n/") {
		return reviewError("ReviewDecisionInvalid", "decision_id is required and must be a single token")
	}
	return nil
}

// waitingFile returns the file a decision names, refusing it unless it waits at stage and nothing is in flight.
func (r *reviewRun) waitingFile(key, stage string) (*fileState, error) {
	f := r.byKey[key]
	if f == nil {
		return nil, reviewError("ReviewUnknownFile", "no file %q in this run", key)
	}
	if f.stage != stage {
		return nil, reviewError("ReviewNotWaiting", "file %q is at stage %q, not %q", key, f.stage, stage)
	}
	if f.inFlight || f.released {
		// released: a decision was applied and the file's own coroutine has not yet moved it to its next stage.
		return nil, reviewError("ReviewBusy", "another decision for file %q is being applied", key)
	}
	return f, nil
}

// checkRelevance refuses a relevance value outside relevant, irrelevant and unmarked ("" means unmarked).
func checkRelevance(value string) error {
	if value != "" && !relevanceValues[value] {
		return reviewError("ReviewDecisionInvalid", "relevance %q is not relevant, irrelevant or unmarked", value)
	}
	return nil
}

// validateMetadata is the P1 validator: it narrows, never widens (owner 2026-11-13 02:17). It reads state only.
// Refuses: a bad decision ID; an unknown file; a file not at P1; a decision already in flight; a stale revision; an
// approved or corrected field that is not in the file's proposal (format, parser and route never are); a target on
// any field but identifier_person, or an identifier_person correction without a proposed target; a bad relevance.
func (r *reviewRun) validateMetadata(d MetadataDecision) error {
	if err := validDecisionID(d.DecisionID); err != nil {
		return err
	}
	if _, done := r.repeat(d.DecisionID); done {
		return nil
	}
	f, err := r.waitingFile(d.FileKey, StageAwaitingMetadata)
	if err != nil {
		return err
	}
	return checkMetadata(f, d)
}

// checkMetadata applies P1's revision and field rules to one decision (body or stored payload).
func checkMetadata(f *fileState, d MetadataDecision) error {
	if d.Revision != f.metaRevision {
		return reviewError("ReviewStale", "file %q is at metadata revision %d, the decision carries %d", f.key, f.metaRevision, d.Revision)
	}
	proposed := map[string]ProposedField{}
	if f.proposal != nil {
		for _, field := range f.proposal.Fields {
			proposed[field.Field] = field
		}
	}
	for _, name := range d.ApprovedFields {
		if _, ok := proposed[name]; !ok {
			return reviewError("ReviewFieldNotAllowed", "field %q is not in file %q's proposal", name, f.key)
		}
	}
	for _, c := range d.Corrections {
		field, ok := proposed[c.Field]
		if !ok {
			return reviewError("ReviewFieldNotAllowed", "field %q is not in file %q's proposal", c.Field, f.key)
		}
		if c.Field == "identifier_person" {
			if !containsString(field.Targets, c.Target) {
				return reviewError("ReviewFieldNotAllowed", "identifier_person needs a target among the proposed raw identifiers")
			}
		} else if c.Target != "" {
			return reviewError("ReviewFieldNotAllowed", "target is allowed only on identifier_person, not on %q", c.Field)
		}
		if err := checkP1Value(c); err != nil {
			return err
		}
	}
	return checkRelevance(d.Relevance)
}

// checkP1Value applies the review API's value lists: source_type is messaging, ai_chat, document, media or other;
// source_party is first, second, third or unresolved, and only unresolved carries (and needs) raw_id.
func checkP1Value(c FieldCorrection) error {
	var text string
	_ = json.Unmarshal(c.Value, &text)
	switch c.Field {
	case "source_type":
		if !p1SourceTypes[text] {
			return reviewError("ReviewFieldNotAllowed", "source_type %q is not messaging, ai_chat, document, media or other", text)
		}
	case "source_party":
		if !p1SourceParties[text] {
			return reviewError("ReviewFieldNotAllowed", "source_party %q is not first, second, third or unresolved", text)
		}
		if (text == "unresolved") != (strings.TrimSpace(c.RawID) != "") {
			return reviewError("ReviewFieldNotAllowed", "raw_id is required with source_party unresolved and refused otherwise")
		}
		return nil
	}
	if c.RawID != "" {
		return reviewError("ReviewFieldNotAllowed", "raw_id is allowed only on source_party unresolved, not on %q", c.Field)
	}
	return nil
}

func containsString(values []string, want string) bool {
	if want == "" {
		return false
	}
	for _, value := range values {
		if value == want {
			return true
		}
	}
	return false
}

// rerunKinds are the P2 corrections that change the plan itself and so re-run segmentation and chunking.
var rerunKinds = map[string]bool{"segment_boundary": true, "chunk_boundary": true, "created_work": true}

// validateChunks is the P2 validator. It reads state only. Refuses: a bad decision ID; an unknown file; a file not
// at P2; a decision in flight; a stale plan revision; an unknown correction kind, a scope the kind does not allow or
// an empty target; a bad relevance; and a decision that neither approves nor corrects a boundary (nothing to do).
// Whether each target exists in the stored plan is checked by package_chunk_plan_activity on a re-run.
func (r *reviewRun) validateChunks(d ChunkDecision) error {
	if err := validDecisionID(d.DecisionID); err != nil {
		return err
	}
	if _, done := r.repeat(d.DecisionID); done {
		return nil
	}
	f, err := r.waitingFile(d.FileKey, StageAwaitingChunks)
	if err != nil {
		return err
	}
	return checkChunks(f, d)
}

// checkChunks applies P2's revision, kind and scope rules to one decision (body or stored payload).
func checkChunks(f *fileState, d ChunkDecision) error {
	if d.PlanRevision != f.planRevision {
		return reviewError("ReviewStale", "file %q is at plan revision %d, the decision carries %d", f.key, f.planRevision, d.PlanRevision)
	}
	rerun := false
	for _, c := range d.Corrections {
		scopes, ok := p2Scopes[c.Kind]
		if !ok {
			return reviewError("ReviewFieldNotAllowed", "correction kind %q is not a P2 kind", c.Kind)
		}
		if !scopes[c.Scope] {
			return reviewError("ReviewFieldNotAllowed", "scope %q is not allowed for %q", c.Scope, c.Kind)
		}
		if strings.TrimSpace(c.Target) == "" {
			return reviewError("ReviewDecisionInvalid", "every P2 correction needs a target")
		}
		rerun = rerun || rerunKinds[c.Kind]
	}
	for _, mark := range d.Relevance {
		if strings.TrimSpace(mark.Target) == "" || !relevanceValues[mark.Value] {
			return reviewError("ReviewDecisionInvalid", "relevance marks need a target and relevant, irrelevant or unmarked")
		}
	}
	if !d.Approve && !rerun {
		return reviewError("ReviewDecisionInvalid", "the decision neither approves the plan nor corrects a boundary")
	}
	return nil
}

// validateCandidates is the P3 validator. It reads state only. Refuses everything while the Brain stages are off;
// otherwise a bad decision ID, an unknown batch, a batch not at P3, a decision in flight, a stale revision, an item
// both ticked and rejected, a field outside the P3 list, evidence_candidate on an AI-chat item, or a bad conflict
// action or relevance. Exact-span checks belong to the commit Activity, which reads the source.
func (r *reviewRun) validateCandidates(d CandidateDecision) error {
	if !r.bindings.BrainStagesEnabled {
		return reviewError("ReviewBrainStagesOff", "P3 waits for B3: the Brain stages are switched off, so no candidate batch exists")
	}
	if err := validDecisionID(d.DecisionID); err != nil {
		return err
	}
	if _, done := r.repeat(d.DecisionID); done {
		return nil
	}
	f := r.byBatch[d.BatchKey]
	if f == nil {
		return reviewError("ReviewUnknownFile", "no candidate batch %q in this run", d.BatchKey)
	}
	if _, err := r.waitingFile(f.key, StageAwaitingCandidates); err != nil {
		return err
	}
	return checkCandidates(f, d)
}

// checkCandidates applies P3's revision and field rules to one decision (body or stored payload).
func checkCandidates(f *fileState, d CandidateDecision) error {
	if d.Revision != f.batchRev {
		return reviewError("ReviewStale", "batch %q is at revision %d, the decision carries %d", f.batchKey, f.batchRev, d.Revision)
	}
	ticked := map[string]bool{}
	for _, id := range d.Ticked {
		ticked[id] = true
	}
	for _, id := range d.Rejected {
		if ticked[id] {
			return reviewError("ReviewDecisionInvalid", "candidate %q is both ticked and rejected", id)
		}
	}
	for _, c := range d.Corrections {
		if !p3Fields[c.Field] {
			return reviewError("ReviewFieldNotAllowed", "field %q is not a P3 field", c.Field)
		}
	}
	for _, candidate := range sortedKeys(d.Flags) {
		if flags := d.Flags[candidate]; flags.EvidenceCandidate != nil && *flags.EvidenceCandidate && f.sourceType == "ai_chat" {
			return reviewError("ReviewFieldNotAllowed", "candidate %q comes from an AI chat, which is never evidence", candidate)
		}
	}
	for _, conflict := range d.Conflicts {
		switch conflict.Action {
		case "keep_unresolved", "split", "resolve":
		default:
			return reviewError("ReviewDecisionInvalid", "conflict action %q is not keep_unresolved, split or resolve", conflict.Action)
		}
	}
	for _, id := range sortedKeys(d.Relevance) {
		if err := checkRelevance(d.Relevance[id]); err != nil {
			return err
		}
	}
	return nil
}

// lookupStored reads the stored decision and checks it is the one this Update names, for this run, file and
// revision, and that its actor is the owner (or the test client the API admitted for a parity run).
func (r *reviewRun) lookupStored(ctx workflow.Context, decisionID, pause, fileKey, batchKey string, revision int) (StoredDecision, error) {
	lookupCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 8 * time.Second, RetryPolicy: retry(2, time.Second, 2*time.Second)})
	var stored StoredDecision
	if err := workflow.ExecuteActivity(lookupCtx, ReviewLookupActivityName, LookupRequest{DecisionID: decisionID}).Get(ctx, &stored); err != nil {
		var app *temporal.ApplicationError
		if errors.As(err, &app) && strings.HasPrefix(app.Type(), "Review") {
			return stored, reviewError(app.Type(), "%s", app.Message())
		}
		return stored, reviewError("ReviewDecisionNotFound", "stored decision %q could not be read: %s", decisionID, failureMessage(err))
	}
	switch {
	case stored.DecisionID != decisionID:
		return stored, reviewError("ReviewDecisionMismatch", "the store answered decision %q for %q", stored.DecisionID, decisionID)
	case stored.WorkflowID != r.workflowID:
		return stored, reviewError("ReviewDecisionMismatch", "decision %q was stored for workflow %q", decisionID, stored.WorkflowID)
	case stored.Pause != lookupPause[pause]:
		return stored, reviewError("ReviewDecisionMismatch", "decision %q was stored for pause %q", decisionID, stored.Pause)
	case fileKey != "" && (stored.FileKey == nil || *stored.FileKey != fileKey):
		return stored, reviewError("ReviewDecisionMismatch", "decision %q was stored for another file", decisionID)
	case batchKey != "" && (stored.BatchKey == nil || *stored.BatchKey != batchKey):
		return stored, reviewError("ReviewDecisionMismatch", "decision %q was stored for another batch", decisionID)
	case stored.Revision != revision:
		return stored, reviewError("ReviewStale", "decision %q was stored at revision %d, the file is at %d", decisionID, stored.Revision, revision)
	case strings.TrimSpace(stored.ActorSubject) == "" || (stored.ActorKind != "owner" && stored.ActorKind != "test_client"):
		return stored, reviewError("ReviewActorRefused", "decision %q was not stored by the owner or the admitted test client", decisionID)
	}
	return stored, nil
}

// decodeStored decodes the stored payload and requires it to name the same decision.
func decodeStored(stored StoredDecision, out any, decisionID func() string) error {
	if err := json.Unmarshal(stored.Payload, out); err != nil {
		return reviewError("ReviewDecisionMismatch", "stored decision %q has an unreadable payload", stored.DecisionID)
	}
	if decisionID() != stored.DecisionID {
		return reviewError("ReviewDecisionMismatch", "stored payload names decision %q", decisionID())
	}
	return nil
}

// begin claims a file for one decision, so a second decision is refused until this one is applied.
func begin(f *fileState) error {
	if f.inFlight {
		return reviewError("ReviewBusy", "another decision for file %q is being applied", f.key)
	}
	f.inFlight = true
	return nil
}

// handleMetadata applies a P1 decision: it acts on the decision the review API stored, never on the Update body's
// actor, then releases the file to chunking. Inputs: the Update body. Outputs: the DecisionResult. Effects: one
// review_decision_lookup_activity; the file leaves P1.
func (r *reviewRun) handleMetadata(ctx workflow.Context, d MetadataDecision) (DecisionResult, error) {
	if result, done := r.repeat(d.DecisionID); done {
		return result, nil
	}
	f, err := r.waitingFile(d.FileKey, StageAwaitingMetadata)
	if err != nil {
		return DecisionResult{}, err
	}
	if err := begin(f); err != nil {
		return DecisionResult{}, err
	}
	defer func() { f.inFlight = false }()
	stored, err := r.lookupStored(ctx, d.DecisionID, PauseMetadata, f.key, "", f.metaRevision)
	if err != nil {
		return DecisionResult{}, err
	}
	var applied MetadataDecision
	if err := decodeStored(stored, &applied, func() string { return applied.DecisionID }); err != nil {
		return DecisionResult{}, err
	}
	if applied.FileKey != f.key {
		return DecisionResult{}, reviewError("ReviewDecisionMismatch", "stored payload names file %q", applied.FileKey)
	}
	if err := checkMetadata(f, applied); err != nil {
		return DecisionResult{}, err
	}
	f.metadataDecision, f.relevance = applied.DecisionID, applied.Relevance
	f.decisions = append(f.decisions, applied.DecisionID)
	f.released = true
	r.sync(f)
	result := DecisionResult{DecisionID: applied.DecisionID, Pause: PauseMetadata, FileKey: f.key, Revision: f.metaRevision, Outcome: "released",
		NextStage: StageChunking, Actor: stored.ActorSubject, ActorKind: stored.ActorKind}
	r.applied[applied.DecisionID] = result
	return result, nil
}

// handleChunks applies a P2 decision from the stored record. A boundary correction re-runs chunking and P2 waits
// again; otherwise the file is released. A speaker or date correction with scope identifier or file also raises the
// file's metadata revision, because it changes the file's P1 labels. Effects: one lookup Activity.
func (r *reviewRun) handleChunks(ctx workflow.Context, d ChunkDecision) (DecisionResult, error) {
	if result, done := r.repeat(d.DecisionID); done {
		return result, nil
	}
	f, err := r.waitingFile(d.FileKey, StageAwaitingChunks)
	if err != nil {
		return DecisionResult{}, err
	}
	if err := begin(f); err != nil {
		return DecisionResult{}, err
	}
	defer func() { f.inFlight = false }()
	stored, err := r.lookupStored(ctx, d.DecisionID, PauseChunks, f.key, "", f.planRevision)
	if err != nil {
		return DecisionResult{}, err
	}
	var applied ChunkDecision
	if err := decodeStored(stored, &applied, func() string { return applied.DecisionID }); err != nil {
		return DecisionResult{}, err
	}
	if applied.FileKey != f.key {
		return DecisionResult{}, reviewError("ReviewDecisionMismatch", "stored payload names file %q", applied.FileKey)
	}
	if err := checkChunks(f, applied); err != nil {
		return DecisionResult{}, err
	}
	rerun := false
	for _, c := range applied.Corrections {
		rerun = rerun || rerunKinds[c.Kind]
		if (c.Kind == "speaker" || c.Kind == "occurred_at") && c.Scope != "item" {
			f.metaRevision++
			if f.proposal != nil {
				f.proposal.Revision = f.metaRevision
			}
		}
	}
	f.decisions = append(f.decisions, applied.DecisionID)
	result := DecisionResult{DecisionID: applied.DecisionID, Pause: PauseChunks, FileKey: f.key, Revision: f.planRevision, Actor: stored.ActorSubject, ActorKind: stored.ActorKind}
	if rerun {
		f.pendingRechunk = applied.DecisionID
		result.Outcome, result.NextStage = "rechunk", StageChunking
	} else {
		result.Outcome, result.NextStage = "released", StageBrainStagesOff
		if r.bindings.BrainStagesEnabled {
			result.NextStage = StageBrainDocuments
		}
	}
	f.released = true
	r.sync(f)
	r.applied[applied.DecisionID] = result
	return result, nil
}

// handleCandidates applies a P3 decision from the stored record and releases the batch to commit (S5).
// Unticked items stay held. Effects: one lookup Activity.
func (r *reviewRun) handleCandidates(ctx workflow.Context, d CandidateDecision) (DecisionResult, error) {
	if result, done := r.repeat(d.DecisionID); done {
		return result, nil
	}
	if !r.bindings.BrainStagesEnabled {
		return DecisionResult{}, reviewError("ReviewBrainStagesOff", "P3 waits for B3: the Brain stages are switched off")
	}
	f := r.byBatch[d.BatchKey]
	if f == nil {
		return DecisionResult{}, reviewError("ReviewUnknownFile", "no candidate batch %q in this run", d.BatchKey)
	}
	if _, err := r.waitingFile(f.key, StageAwaitingCandidates); err != nil {
		return DecisionResult{}, err
	}
	if err := begin(f); err != nil {
		return DecisionResult{}, err
	}
	defer func() { f.inFlight = false }()
	stored, err := r.lookupStored(ctx, d.DecisionID, PauseCandidates, "", f.batchKey, f.batchRev)
	if err != nil {
		return DecisionResult{}, err
	}
	var applied CandidateDecision
	if err := decodeStored(stored, &applied, func() string { return applied.DecisionID }); err != nil {
		return DecisionResult{}, err
	}
	if applied.BatchKey != f.batchKey {
		return DecisionResult{}, reviewError("ReviewDecisionMismatch", "stored payload names batch %q", applied.BatchKey)
	}
	if err := checkCandidates(f, applied); err != nil {
		return DecisionResult{}, err
	}
	f.candidateDecide = applied.DecisionID
	f.decisions = append(f.decisions, applied.DecisionID)
	f.released = true
	r.sync(f)
	result := DecisionResult{DecisionID: applied.DecisionID, Pause: PauseCandidates, FileKey: f.key, BatchKey: f.batchKey, Revision: f.batchRev, Outcome: "committing",
		NextStage: StageCommitting, Actor: stored.ActorSubject, ActorKind: stored.ActorKind}
	r.applied[applied.DecisionID] = result
	return result, nil
}

// sortedKeys returns a map's keys in order (deterministic iteration in workflow code).
func sortedKeys[V any](m map[string]V) []string {
	keys := make([]string, 0, len(m))
	for key := range m {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
