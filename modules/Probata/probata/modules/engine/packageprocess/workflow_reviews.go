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
	// The approved plan's store pins (ChunkPlan.PlanRevision and PlanDigest): what the Brain stages read the plan
	// by. planRevision above is the P2 counter, a different number (task brainwire, 2026-11-22).
	planStoreRevision int
	planDigest        string
	brainReceipt      *BrainDocumentsReceipt
	heldCandidates    int

	inFlight         bool
	released         bool
	metadataDecision string
	pendingRechunk   string
	candidateDecide  string
	relevance        string
	decisions        []string
	stageError       string

	// Commit pause, reject and restart (task gates, Claude Code · Opus 5.5 · 2026-11-16).
	template        string
	route           string
	verifyResult    string
	chunked         bool
	commitRevision  int
	commitDecision  string
	commitActorKind string
	outputState     string
	committedBy     string
	stageNote       string
	rejected        bool
	rejectedPause   string
	rejectDecision  string
	rejectReason    string
	rejectedAt      time.Time
	restartDefault  string
	restartID       string
	restartStage    string
	restarts        []string

	// AI chat on a run past aiChatP2OnlyChangeID: p2Only is set once the file is known to be an ai_chat; p1Skipped once
	// its P1 proposal was recorded without a wait. pendingApprove (and its actor kind) is a P2 approve that came with
	// corrections: the plan is rewritten first and then released. p2Approval is the P2 approve that released the plan:
	// it is the file's commit (no commit pause).
	p2Only              bool
	p1Skipped           bool
	pendingApprove      string
	pendingApproveActor string
	p2Approval          string
	p2ApprovalActor     string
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
	// aiChatP2Only: this run is past the aiChatP2OnlyChangeID marker (read once, at the start).
	aiChatP2Only bool
	// applied holds every decision this run has applied, by decision ID. A repeat (an API resend after a crash
	// between apply and the API recording the result) gets the earlier result back instead of being applied twice.
	// Continue-as-new is not built; when it is, this set must be carried into the new run (S2 request, 2026-11-16).
	applied map[string]DecisionResult
	// restarted holds every restart_stage request applied, by request ID, so a resend gets its earlier answer.
	restarted map[string]RestartResult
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
	m.OutputState, m.CommittedBy, m.StageNote = f.outputState, f.committedBy, f.stageNote
	m.Restarts = append([]string(nil), f.restarts...)
	m.PlanStoreRevision, m.PlanDigest, m.BatchKey, m.HeldCandidates = f.planStoreRevision, f.planDigest, f.batchKey, f.heldCandidates
	m.BrainDocuments = f.brainReceipt
	m.P1Skipped, m.MetadataProposal = f.p1Skipped, nil
	if f.p1Skipped && f.proposal != nil {
		proposal := *f.proposal
		proposal.Fields = append([]ProposedField(nil), f.proposal.Fields...)
		m.MetadataProposal = &proposal
	}
	m.ContentRange = nil
	if f.proposal != nil && f.proposal.ContentRange != nil {
		dates := *f.proposal.ContentRange
		m.ContentRange = &dates
	}
	if f.pause != "" {
		since := f.waitingSince
		m.WaitingSince = &since
	} else {
		m.WaitingSince = nil
	}
}

// pending lists every file and batch waiting on Matt, in member order.
func (r *reviewRun) pending() PendingReviews {
	out := PendingReviews{WorkflowID: r.workflowID, PackageID: r.in.PackageID, Reviews: []PendingReview{}, Restartable: []RestartableFile{}}
	for _, f := range r.files {
		if f.stage == StageRejected {
			out.Restartable = append(out.Restartable, RestartableFile{FileKey: f.key, Path: f.member.Path, RejectedPause: f.rejectedPause,
				Reason: f.rejectReason, DecisionID: f.rejectDecision, DefaultStage: f.restartDefault, Since: f.rejectedAt})
		}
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
// and the Brain switch; package_resolve_members_activity (a Python step); per member one
// MemberExtractWorkflow child (parse only, at most memberConcurrency at a time) on the registry route; then per
// verified file package_file_metadata_proposal_activity (Go) and P1; package_chunk_plan_activity (a Python step)
// and P2, re-chunking on a boundary correction; then, only when the Brain stages are switched on,
// package_brain_documents_activity, package_extract_held_activity, P3 and package_commit_candidates_activity.
// Each file goes on as soon as Matt decides it. Pauses never time out: a reminder Activity runs every 24 hours (or
// ReviewReminderSeconds) while anything waits, and the run ends only when every file is done or a cancel_request
// signal arrives. Decisions arrive as the Updates metadata_decision, chunk_decision and candidate_decision; each
// validator refuses stale or out-of-scope decisions, and each handler acts only on the decision the review API stored
// (review_decision_lookup_activity), never on the Update body's actor. One PostgreSQL receipt is written at the end.
// Choose it only through PackageProcessWorkflow's version marker.
//
// Final commit (task gates, owner 2026-11-16 11:13–11:16; Claude Code · Opus 5.5): every child runs with HoldDrafts,
// so parsed generations, P1 proposals and chunk plans stay drafts, readable while the run goes on (`progress` names
// each file's stage, output_state and generation pins; /context/generation and /context/records read the draft rows).
// Every parse-verified file then reaches the commit pause (Update commit_decision) after its last runnable stage (P2
// for a chunked AI chat; straight after P1 for a source type the chunk plan does not chunk). Only Matt's stored
// commit publishes the generation (context_enrich_unit_metadata_activity) and recovers created works; then the Brain
// stages run when switched on, with P3 as the Brain's own commit. A reject at P1, P2 or the commit pause leaves the
// drafts unpublished and parks the file (pending_reviews.restartable) until restart_stage, which an agent or Matt may
// send, re-runs the named stage and pauses again. The run stays open while any file waits on Matt or a restart.
func packageProcessReviews(ctx workflow.Context, in ProcessRequest) (Progress, error) {
	run := &reviewRun{workflowID: workflow.GetInfo(ctx).WorkflowExecution.ID, in: in, byKey: map[string]*fileState{}, byBatch: map[string]*fileState{}, applied: map[string]DecisionResult{},
		restarted: map[string]RestartResult{},
		progress:  &Progress{PackageID: in.PackageID, State: StateRunning, Members: []MemberProgress{}}}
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
	// Read once, before any file coroutine starts: a run that replays from before this marker keeps P1 and the commit
	// pause for its AI chats.
	run.aiChatP2Only = workflow.GetVersion(ctx, aiChatP2OnlyChangeID, workflow.DefaultVersion, 1) == 1
	// A new run replaces the package's older open runs before it reads anything (replace.go).
	if err := replaceOlderRuns(ctx, in.PackageID); err != nil {
		progress.State, progress.Error = StateFailed, "clearing the older run of this package failed: "+failureMessage(err)
		return progress.snapshot(), err
	}
	// Python steps run on this Go worker (pymove); activity_task_queue only passes through to the children.
	queue := in.ActivityTaskQueue
	goShort := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: shortActivityBudget, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	if err := workflow.ExecuteActivity(goShort, BindingsActivityName, BindingsRequest{PackageID: in.PackageID}).Get(ctx, &run.bindings); err != nil {
		progress.State, progress.Error = StateFailed, failureMessage(err)
		recordReceipt(ctx, progress)
		return progress.snapshot(), err
	}
	progress.PlatformStore, progress.RegistryVersion, progress.BrainStagesEnabled = run.bindings.PlatformStore, run.bindings.RegistryVersion, run.bindings.BrainStagesEnabled
	resolveCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat, RetryPolicy: retry(3, time.Second, 10*time.Second)})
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
	// A run that closes in any state but completed starts its own clear (task runclear, Matt 2026-11-21 01:21 "Clear
	// failed runs on each fail"); the clear does nothing while PROPRIA_CLEAR_FAILED_RUNS is off. Versioned, so runs
	// that already passed this point replay unchanged.
	if workflow.GetVersion(finalCtx, clearFailedChangeID, workflow.DefaultVersion, 1) == 1 {
		startAutoClear(finalCtx, progress.State)
	}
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
		ActivityTaskQueue: queue, VaultActivityTaskQueue: in.VaultActivityTaskQueue, ContextProductsVersion: in.ContextProductsVersion, Pipeline: PipelineReviewsV1, RegistryVersion: r.bindings.RegistryVersion,
		HoldDrafts: true}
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
	f.template, f.route, f.verifyResult = result.Template, m.Route, m.VerifyResult
	f.p2Only = r.aiChatP2Only && f.sourceType == sourceTypeAIChat
	f.outputState = OutputDraft
	r.sync(f)
	r.reviewFile(ctx, f)
}

// reviewFile carries one parse-verified file through P1, chunking and P2, and the commit pause, then publishes it on
// Matt's commit (task gates, 2026-11-16). Its output stays a draft until then. A reject at P1, P2 or the commit pause
// parks the file at StageRejected with its drafts unpublished; a restart_stage Update re-runs the named stage, reusing
// everything upstream of it, and the file pauses for Matt again. A restart never commits anything.
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates; P1/P2 bodies moved here from processFile unchanged).
func (r *reviewRun) reviewFile(ctx workflow.Context, f *fileState) {
	step := RestartMetadata
	for {
		switch step {
		case RestartMetadata:
			if !r.proposeMetadata(ctx, f) {
				return
			}
			if f.p2Only {
				// No metadata step for an AI chat (owner decision): the proposal is recorded on the file's progress row
				// (metadata_proposal) and the file goes straight to chunking; the chunk plan runs with no P1 decision.
				f.p1Skipped = true
				f.stageNote = "P1 skipped for an AI chat: metadata recorded, not reviewed; P2 is its one stop"
				r.sync(f)
				step = RestartChunks
				continue
			}
			if !r.waitFor(ctx, f, PauseMetadata, StageAwaitingMetadata, f.metaRevision) {
				return
			}
			if f.rejected {
				if !r.awaitRestart(ctx, f, PauseMetadata, RestartMetadata) {
					return
				}
				step = f.restartStage
				continue
			}
			step = RestartChunks
		case RestartChunks:
			next, ok := r.chunkAndReview(ctx, f)
			if !ok {
				return
			}
			if next == StageRejected {
				if !r.awaitRestart(ctx, f, PauseChunks, RestartChunks) {
					return
				}
				step = f.restartStage
				continue
			}
			step = PauseCommit
		case PauseCommit:
			if f.p2Only && f.chunked && f.p2Approval != "" {
				// Matt's own P2 approve is an AI chat's commit: no commit pause. The publish guard
				// (require_owner_commit) accepts it only as the owner's approve for this run and file.
				f.commitDecision, f.commitActorKind = f.p2Approval, f.p2ApprovalActor
				f.p2Approval, f.p2ApprovalActor = "", ""
			} else {
				f.commitRevision++
				if !r.waitFor(ctx, f, PauseCommit, StageAwaitingCommit, f.commitRevision) {
					return
				}
				if f.rejected {
					last := RestartMetadata
					if f.chunked {
						last = RestartChunks
					}
					if !r.awaitRestart(ctx, f, PauseCommit, last) {
						return
					}
					step = f.restartStage
					continue
				}
			}
			if !r.publishFile(ctx, f) {
				return
			}
			// Keep command history replayable for executions that already passed this boundary.
			brainSourceCheck := workflow.GetVersion(ctx, "package-process-brain-ai-chat-only-v1", workflow.DefaultVersion, 1) == 1
			if brainSourceCheck && f.sourceType != sourceTypeAIChat && f.outputState == OutputCurrent {
				f.stage = StageCommitted
				r.sync(f)
				return
			}
			if !r.bindings.BrainStagesEnabled || (brainSourceCheck && f.outputState != OutputCurrent) {
				// Brain documents and extraction stay off until B3's hold-for-review is live (owner E4, 2026-11-16).
				f.stage = StageBrainStagesOff
				r.sync(f)
				return
			}
			if brainSourceCheck && (!f.chunked || f.planRef == "") {
				r.fail(f, "Brain requires an approved retained chunk plan")
				return
			}
			if f.planStoreRevision < 1 || f.planDigest == "" {
				// A plan answered before the chunk plan returned its store pins (task brainwire): restart chunking.
				r.fail(f, "Brain requires the approved plan's stored revision and digest; restart the file's chunks")
				return
			}
			r.brainStages(ctx, f)
			return
		default:
			r.fail(f, "unknown restart stage "+step)
			return
		}
	}
}

// proposeMetadata builds (or rebuilds, after a restart) the file's P1 proposal. Its revision always rises, so a
// decision stored against an earlier proposal is refused as stale. Effects: one Go Activity. Returns false when the
// file failed.
func (r *reviewRun) proposeMetadata(ctx workflow.Context, f *fileState) bool {
	in := r.in
	// An AI-chat proposal pages through the file's parsed records for the chats' own dates (task datesfix), so it gets
	// the Python steps' ceiling and a heartbeat (one per page) instead of the 5-minute short budget.
	goShort := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat,
		RetryPolicy: retry(3, time.Second, 10*time.Second)})
	f.stage = StageProposingMetadata
	r.sync(f)
	var proposal MetadataProposal
	proposalRequest := MetadataProposalRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, FileKey: f.key, Path: f.member.Path, SourceRef: f.member.SourceRef,
		B2Version: f.member.B2Version, ByteLength: f.member.ByteLength, OccurrenceID: f.occurrenceID, VersionID: f.versionID, GenerationID: f.generationID,
		DetectedFormat: f.detected, SourceType: f.sourceType, PlatformStore: r.bindings.PlatformStore, RegistryVersion: r.bindings.RegistryVersion}
	if err := workflow.ExecuteActivity(goShort, MetadataProposalActivityName, proposalRequest).Get(ctx, &proposal); err != nil {
		r.fail(f, "P1 proposal: "+failureMessage(err))
		return false
	}
	if proposal.Revision <= f.metaRevision {
		proposal.Revision = f.metaRevision + 1
	}
	proposal.FileKey = f.key
	f.proposal, f.metaRevision = &proposal, proposal.Revision
	return true
}

// chunkAndReview runs the chunk plan and P2 until Matt approves or rejects the plan. A source type the chunk plan does
// not chunk (ChunkPlanSourceTypeUnsupported; only ai_chat today) skips P2 with a visible note and goes on to the
// commit pause. Outputs: PauseCommit or StageRejected, and false when the file failed or the run was cancelled.
func (r *reviewRun) chunkAndReview(ctx workflow.Context, f *fileState) (string, bool) {
	in := r.in
	// The chunk plan runs on this Go worker as a capped Python child (pymove); it was on the evidence-pipeline queue.
	chunkCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(3, 10*time.Second, 2*time.Minute)})
	f.pendingRechunk, f.pendingApprove, f.pendingApproveActor, f.p2Approval, f.p2ApprovalActor = "", "", "", "", ""
	for {
		f.stage = StageChunking
		r.sync(f)
		planRequest := ChunkPlanRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, FileKey: f.key, OccurrenceID: f.occurrenceID, VersionID: f.versionID,
			GenerationID: f.generationID, SourceType: f.sourceType, PlatformStore: r.bindings.PlatformStore, MetadataDecisionID: f.metadataDecision,
			RechunkDecisionID: f.pendingRechunk}
		// The chunk plan refuses a previous plan without the re-chunk decision that applies to it (and the reverse), so
		// the previous plan goes only with a boundary correction. A restart after a reject plans afresh from the
		// generation; with unchanged inputs the plan step finds and returns the same stored plan (its record ID is a
		// hash of its inputs), which then waits at P2 under a new revision.
		if f.pendingRechunk != "" {
			planRequest.PreviousPlanRef = f.planRef
		}
		var plan ChunkPlan
		if err := workflow.ExecuteActivity(chunkCtx, ChunkPlanActivityName, planRequest).Get(ctx, &plan); err != nil {
			if applicationErrorType(err) == chunkUnsupportedType {
				f.chunked = false
				f.stageNote = "not chunked: " + failureMessage(err)
				r.sync(f)
				return PauseCommit, true
			}
			r.fail(f, "S3 chunk plan: "+failureMessage(err))
			return "", false
		}
		f.planRef, f.pendingRechunk = plan.PlanRef, ""
		f.planStoreRevision, f.planDigest = plan.PlanRevision, plan.PlanDigest
		f.planRevision++
		if f.pendingApprove != "" {
			// Matt approved with corrections: they are now written into this plan revision, which is the one he
			// approved, unless a correction was refused; then the plan waits at P2 again with the refusal in it.
			approved, actor := f.pendingApprove, f.pendingApproveActor
			f.pendingApprove, f.pendingApproveActor = "", ""
			if plan.RefusedCorrections == 0 {
				f.chunked, f.p2Approval, f.p2ApprovalActor = true, approved, actor
				r.sync(f)
				return PauseCommit, true
			}
			f.stageNote = fmt.Sprintf("P2 approve %s not applied: %d correction(s) refused (listed in the plan); review the plan again", approved, plan.RefusedCorrections)
		}
		if !r.waitFor(ctx, f, PauseChunks, StageAwaitingChunks, f.planRevision) {
			return "", false
		}
		if f.rejected {
			return StageRejected, true
		}
		if f.pendingRechunk == "" {
			f.chunked = true
			return PauseCommit, true
		}
	}
}

// awaitRestart parks a rejected file until a restart_stage Update names the stage to re-run, or the run is cancelled.
// Inputs: the pause that was rejected and the stage a restart re-runs by default. Outputs: true when restarted (the
// stage is in f.restartStage). Effects: none beyond state; the drafts stay as they are, unpublished.
func (r *reviewRun) awaitRestart(ctx workflow.Context, f *fileState, pause, defaultStage string) bool {
	f.stage, f.pause = StageRejected, ""
	f.rejectedPause, f.restartDefault, f.rejectedAt, f.restartID = pause, defaultStage, workflow.Now(ctx), ""
	r.sync(f)
	err := workflow.Await(ctx, func() bool { return f.restartID != "" || r.cancelled })
	if err != nil || f.restartID == "" {
		r.cancelled = r.cancelled || err != nil
		f.stage = StageCancelled
		r.sync(f)
		return false
	}
	f.rejected = false
	return true
}

// publishFile carries out Matt's commit: it publishes the file's verified generation to the catalog (the one step
// that makes it current for the reader, search, analysis and the Brain) and then recovers its created works, exactly
// as the pre-gate child did after verification. A commit stored by the test client (the parity run) publishes
// nothing. Effects: context_enrich_unit_metadata_activity with the commit decision ID (the Python step refuses a
// publish without Matt's stored commit) and, for a verified ChatGPT JSON generation,
// package_recover_context_products_activity. Returns false when the publish failed (the file is failed, its
// generation still unpublished).
func (r *reviewRun) publishFile(ctx workflow.Context, f *fileState) bool {
	in := r.in
	f.stage = StagePublishing
	r.sync(f)
	if f.commitActorKind != "owner" {
		f.outputState = OutputTestNoPublish
		f.stageNote = "committed by the test client: nothing published (parity run)"
		r.sync(f)
		return true
	}
	request := PublishRequest{Subject: in.Subject, MatterID: in.MatterID, UnitID: in.PackageID, OccurrenceID: f.occurrenceID, VersionID: f.versionID,
		GenerationID: f.generationID, WorkflowID: r.workflowID, FileKey: f.key, CommitDecisionID: f.commitDecision}
	enrichCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: enrichCeiling, HeartbeatTimeout: pythonStepHeartbeat, RetryPolicy: retry(3, 5*time.Second, time.Minute)})
	if err := workflow.ExecuteActivity(enrichCtx, EnrichUnitMetadataActivityName, request).Get(ctx, nil); err != nil {
		r.fail(f, "publish after commit: "+failureMessage(err))
		return false
	}
	f.outputState, f.committedBy = OutputCurrent, f.commitDecision
	r.sync(f)
	if in.ContextProductsVersion == "retained-context-products/v1" && f.route == RouteDuckDB && f.template == "chatgpt_json_array" && f.verifyResult == VerifyVerified {
		pythonLong := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(30, 10*time.Second, 2*time.Minute)})
		products := ContextProductsRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, OccurrenceID: f.occurrenceID, VersionID: f.versionID, GenerationID: f.generationID}
		m := &r.progress.Members[f.index]
		var receipt ContextProductsReceipt
		if err := workflow.ExecuteActivity(pythonLong, RecoverContextProductsActivityName, products).Get(ctx, &receipt); err != nil {
			m.ContextProductsError = failureMessage(err)
		} else {
			m.ContextProducts = &receipt
		}
	}
	return true
}

// applicationErrorType returns the type of the ApplicationError inside err, or "".
func applicationErrorType(err error) string {
	var app *temporal.ApplicationError
	if err != nil && errors.As(err, &app) {
		return app.Type()
	}
	return ""
}

// brainStages runs S3c, S4, P3 and S5 for one file. It is reached only when the Brain stages are switched on.
func (r *reviewRun) brainStages(ctx workflow.Context, f *fileState) {
	in := r.in
	brainCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(3, 10*time.Second, 2*time.Minute)})
	stageRequest := func() BrainStageRequest {
		return BrainStageRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, FileKey: f.key, WorkflowID: r.workflowID,
			SourceType: f.sourceType, OccurrenceID: f.occurrenceID, VersionID: f.versionID, GenerationID: f.generationID, PlanRef: f.planRef,
			PlanRevision: f.planStoreRevision, PlanDigest: f.planDigest, PlatformStore: r.bindings.PlatformStore,
			DecisionIDs: append([]string(nil), f.decisions...), Documents: f.brainDocuments()}
	}
	f.stage = StageBrainDocuments
	r.sync(f)
	var receipt BrainDocumentsReceipt
	if err := workflow.ExecuteActivity(brainCtx, BrainDocumentsActivityName, stageRequest()).Get(ctx, &receipt); err != nil {
		r.fail(f, "S3c Brain documents: "+failureMessage(err))
		return
	}
	f.brainReceipt = &receipt
	if receipt.UnsentNoSourceTime > 0 {
		f.stageNote = fmt.Sprintf("%d chunk(s) not sent to the Brain: no source time (the file date is never used)", receipt.UnsentNoSourceTime)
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
	f.batchKey, f.batchRev, f.heldCandidates = batch.BatchKey, 1, batch.CandidateCount
	r.byBatch[batch.BatchKey] = f
	if !r.waitFor(ctx, f, PauseCandidates, StageAwaitingCandidates, f.batchRev) {
		return
	}
	// S5 is the Analysis write (MVP Phase 5), not built yet: the file parks after Matt's P3 decision instead of
	// scheduling an Activity no worker serves. Unticked items stay held in the Brain; the batch stays readable
	// (task brainwire, parent ruling 2026-11-22).
	if workflow.GetVersion(ctx, "package-process-park-before-s5-v1", workflow.DefaultVersion, 1) == 1 {
		f.stage = StageAwaitingAnalysisPublish
		r.sync(f)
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
	if err := workflow.SetUpdateHandlerWithOptions(ctx, CandidateDecisionUpdate, r.handleCandidates,
		workflow.UpdateHandlerOptions{Validator: r.validateCandidates, Description: "P3: Matt's decision on one batch of held Brain candidates"}); err != nil {
		return err
	}
	if err := workflow.SetUpdateHandlerWithOptions(ctx, CommitDecisionUpdate, r.handleCommit,
		workflow.UpdateHandlerOptions{Validator: r.validateCommit, Description: "Commit: Matt's final commit or reject of one file's context output"}); err != nil {
		return err
	}
	return workflow.SetUpdateHandlerWithOptions(ctx, RestartStageUpdate, r.handleRestart,
		workflow.UpdateHandlerOptions{Validator: r.validateRestart, Description: "Restart: re-run a rejected file's stage and pause for Matt again (not a commit)"})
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
	if d.Reject {
		if len(d.ApprovedFields) > 0 || len(d.Corrections) > 0 {
			return reviewError("ReviewDecisionInvalid", "a reject carries no approved fields and no corrections")
		}
		return checkRelevance(d.Relevance)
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
		// A held messaging proposal can predate the separate backup-holder field.
		if !ok && !(c.Field == "backup_holder" && f.proposal != nil &&
			(f.sourceType == "messaging" || f.proposal.SMS != nil)) {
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
	case "backup_holder":
		if strings.TrimSpace(text) == "" {
			return reviewError("ReviewFieldNotAllowed", "backup_holder needs a name")
		}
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

// rewritesPlan says whether a P2 decision must be written into a new plan revision on an ai-chat-p2-only file: any
// correction or relevance mark that is not a reject. Older runs released speaker, date, route-label and relevance
// corrections that came with an approve without writing them into the plan, so the Brain never saw them; on these
// runs every one of them reaches the stored plan the Brain reads (package_plan.apply_chunk_decision applies them).
func rewritesPlan(f *fileState, d ChunkDecision) bool {
	return f.p2Only && !d.Reject && (len(d.Corrections) > 0 || len(d.Relevance) > 0)
}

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
	if d.Reject && (d.Approve || len(d.Corrections) > 0) {
		return reviewError("ReviewDecisionInvalid", "a reject carries no approval and no corrections")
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
	rerun = rerun || rewritesPlan(f, d)
	if !d.Approve && !rerun && !d.Reject {
		return reviewError("ReviewDecisionInvalid", "the decision neither approves the plan, corrects a boundary nor rejects it")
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
		if flags := d.Flags[candidate]; flags.EvidenceCandidate != nil && *flags.EvidenceCandidate && f.sourceType == sourceTypeAIChat {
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
	f.decisions = append(f.decisions, applied.DecisionID)
	if applied.Reject {
		result := r.reject(f, applied.DecisionID, applied.Reason, PauseMetadata, f.metaRevision, stored)
		r.applied[applied.DecisionID] = result
		return result, nil
	}
	f.metadataDecision, f.relevance = applied.DecisionID, applied.Relevance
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
	if applied.Reject {
		f.decisions = append(f.decisions, applied.DecisionID)
		result := r.reject(f, applied.DecisionID, applied.Reason, PauseChunks, f.planRevision, stored)
		r.applied[applied.DecisionID] = result
		return result, nil
	}
	rerun := rewritesPlan(f, applied)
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
	switch {
	case rerun && f.p2Only && applied.Approve:
		// Approve with corrections (speaker, dates, route labels, relevance, boundaries): the plan step writes them into
		// a new plan revision, which is then released as approved, with no second wait.
		f.pendingRechunk = applied.DecisionID
		f.pendingApprove, f.pendingApproveActor = applied.DecisionID, stored.ActorKind
		result.Outcome, result.NextStage = "rechunk_then_release", StageChunking
	case rerun:
		f.pendingRechunk = applied.DecisionID
		result.Outcome, result.NextStage = "rechunk", StageChunking
	case f.p2Only:
		// An AI chat's P2 approve is its commit: the file is published next.
		f.p2Approval, f.p2ApprovalActor = applied.DecisionID, stored.ActorKind
		result.Outcome, result.NextStage = "released", StagePublishing
	default:
		// The approved plan is still a draft: the file goes on to the commit pause (task gates, 2026-11-16).
		result.Outcome, result.NextStage = "released", StageAwaitingCommit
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
		NextStage: StageCommitting, Actor: stored.ActorSubject, ActorKind: stored.ActorKind, BrainBatch: r.batchRecord(f)}
	r.applied[applied.DecisionID] = result
	return result, nil
}

// brainDocuments returns a copy of S3c's recorded (chunk, document) pairs, or nil before S3c answered.
func (f *fileState) brainDocuments() [][]string {
	if f.brainReceipt == nil {
		return nil
	}
	out := make([][]string, len(f.brainReceipt.Documents))
	for i, pair := range f.brainReceipt.Documents {
		out[i] = append([]string(nil), pair...)
	}
	return out
}

// batchRecord is the P3 batch's durable record for the decision store (BrainBatchRecord). Effects: none.
func (r *reviewRun) batchRecord(f *fileState) *BrainBatchRecord {
	record := &BrainBatchRecord{BatchKey: f.batchKey, PackageID: r.in.PackageID, FileKey: f.key, SourceType: f.sourceType, OccurrenceID: f.occurrenceID,
		VersionID: f.versionID, GenerationID: f.generationID, PlanRef: f.planRef, PlanStoreRevision: f.planStoreRevision, PlanDigest: f.planDigest,
		CandidateCount: f.heldCandidates, Documents: f.brainDocuments()}
	if f.brainReceipt != nil {
		record.LeftBehindCount, record.UnsentNoSourceTime = f.brainReceipt.LeftBehindCount, f.brainReceipt.UnsentNoSourceTime
	}
	if record.Documents == nil {
		record.Documents = [][]string{}
	}
	return record
}

// reject records Matt's rejection of a file at a pause and releases the file's coroutine, which parks it at
// StageRejected until restart_stage. Nothing is deleted and nothing is published. Byline: Claude Code · Opus 5.5 ·
// 2026-11-16 (task gates).
func (r *reviewRun) reject(f *fileState, decisionID, reason, pause string, revision int, stored StoredDecision) DecisionResult {
	f.rejected, f.rejectDecision, f.rejectReason = true, decisionID, reason
	f.released = true
	r.sync(f)
	return DecisionResult{DecisionID: decisionID, Pause: pause, FileKey: f.key, Revision: revision, Outcome: "rejected", NextStage: StageRejected,
		Actor: stored.ActorSubject, ActorKind: stored.ActorKind}
}

// validateCommit is the commit pause's validator. It reads state only. Refuses: a bad decision ID; an unknown file;
// a file not at the commit pause; a decision in flight; a stale revision; a decision that is not exactly one of
// commit and reject; a bad relevance.
func (r *reviewRun) validateCommit(d CommitDecision) error {
	if err := validDecisionID(d.DecisionID); err != nil {
		return err
	}
	if _, done := r.repeat(d.DecisionID); done {
		return nil
	}
	f, err := r.waitingFile(d.FileKey, StageAwaitingCommit)
	if err != nil {
		return err
	}
	return checkCommit(f, d)
}

// checkCommit applies the commit pause's revision and shape rules to one decision (body or stored payload).
func checkCommit(f *fileState, d CommitDecision) error {
	if d.Revision != f.commitRevision {
		return reviewError("ReviewStale", "file %q is at commit revision %d, the decision carries %d", f.key, f.commitRevision, d.Revision)
	}
	if d.Commit == d.Reject {
		return reviewError("ReviewDecisionInvalid", "a commit decision either commits or rejects the file, exactly one")
	}
	return checkRelevance(d.Relevance)
}

// handleCommit applies Matt's commit decision from the stored record: commit sends the file on to publishing (the
// final commit to the stores); reject parks it, drafts unpublished, until restart_stage. Effects: one lookup Activity.
// The actor is the stored decision's; a decision the test client stored commits without publishing (parity run).
func (r *reviewRun) handleCommit(ctx workflow.Context, d CommitDecision) (DecisionResult, error) {
	if result, done := r.repeat(d.DecisionID); done {
		return result, nil
	}
	f, err := r.waitingFile(d.FileKey, StageAwaitingCommit)
	if err != nil {
		return DecisionResult{}, err
	}
	if err := begin(f); err != nil {
		return DecisionResult{}, err
	}
	defer func() { f.inFlight = false }()
	stored, err := r.lookupStored(ctx, d.DecisionID, PauseCommit, f.key, "", f.commitRevision)
	if err != nil {
		return DecisionResult{}, err
	}
	var applied CommitDecision
	if err := decodeStored(stored, &applied, func() string { return applied.DecisionID }); err != nil {
		return DecisionResult{}, err
	}
	if applied.FileKey != f.key {
		return DecisionResult{}, reviewError("ReviewDecisionMismatch", "stored payload names file %q", applied.FileKey)
	}
	if err := checkCommit(f, applied); err != nil {
		return DecisionResult{}, err
	}
	f.decisions = append(f.decisions, applied.DecisionID)
	if applied.Relevance != "" {
		f.relevance = applied.Relevance
	}
	if applied.Reject {
		result := r.reject(f, applied.DecisionID, applied.Reason, PauseCommit, f.commitRevision, stored)
		r.applied[applied.DecisionID] = result
		return result, nil
	}
	f.commitDecision, f.commitActorKind = applied.DecisionID, stored.ActorKind
	f.released = true
	r.sync(f)
	result := DecisionResult{DecisionID: applied.DecisionID, Pause: PauseCommit, FileKey: f.key, Revision: f.commitRevision, Outcome: "committing",
		NextStage: StagePublishing, Actor: stored.ActorSubject, ActorKind: stored.ActorKind}
	r.applied[applied.DecisionID] = result
	return result, nil
}

// restartTarget resolves the stage a restart re-runs: the requested one, or the file's default. A P1 reject can only
// re-run the metadata proposal; a P2 reject the proposal or the chunk plan; a commit reject the proposal, or the chunk
// plan when the file was chunked.
func restartTarget(f *fileState, stage string) (string, error) {
	switch {
	case stage == "":
		return f.restartDefault, nil
	case stage == RestartMetadata:
		return stage, nil
	case stage == RestartChunks && (f.rejectedPause == PauseChunks || (f.rejectedPause == PauseCommit && f.chunked)):
		return stage, nil
	}
	return "", reviewError("ReviewRestartStageNotAllowed", "file %q rejected at %s cannot restart at %q", f.key, f.rejectedPause, stage)
}

// validateRestart is restart_stage's validator. It reads state only. Refuses: a bad request ID; an unknown file; a
// file that is not rejected; a restart already being applied; a stage the rejection does not allow.
func (r *reviewRun) validateRestart(q RestartRequest) error {
	if q.RequestID == "" || len(q.RequestID) > 200 || strings.ContainsAny(q.RequestID, " \t\r\n/") {
		return reviewError("ReviewDecisionInvalid", "request_id is required and must be a single token")
	}
	if _, done := r.restarted[q.RequestID]; done {
		return nil
	}
	f := r.byKey[q.FileKey]
	if f == nil {
		return reviewError("ReviewUnknownFile", "no file %q in this run", q.FileKey)
	}
	if f.stage != StageRejected {
		return reviewError("ReviewNotRejected", "file %q is at stage %q; only a rejected file restarts", f.key, f.stage)
	}
	if f.restartID != "" {
		return reviewError("ReviewBusy", "a restart for file %q is being applied", f.key)
	}
	_, err := restartTarget(f, q.Stage)
	return err
}

// handleRestart applies restart_stage: the rejected file re-runs the named stage, reusing everything upstream of it,
// and then pauses for Matt again. It is not a decision and never commits; RequestedBy is recorded as sent.
func (r *reviewRun) handleRestart(ctx workflow.Context, q RestartRequest) (RestartResult, error) {
	if result, done := r.restarted[q.RequestID]; done {
		return result, nil
	}
	if err := r.validateRestart(q); err != nil {
		return RestartResult{}, err
	}
	f := r.byKey[q.FileKey]
	stage, _ := restartTarget(f, q.Stage)
	f.restartStage, f.restartID = stage, q.RequestID
	f.restarts = append(f.restarts, q.RequestID)
	r.sync(f)
	result := RestartResult{RequestID: q.RequestID, FileKey: f.key, Outcome: "restarting", Stage: stage, RequestedBy: q.RequestedBy}
	r.restarted[q.RequestID] = result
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
