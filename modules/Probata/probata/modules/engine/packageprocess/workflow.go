package packageprocess

import (
	"errors"
	"fmt"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/superindex"
	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// terminalStep reports whether a step can no longer change.
func terminalStep(step string) bool {
	switch step {
	case StepVerified, StepDeferred, StepNeedsParser, StepFailed:
		return true
	}
	return false
}

// failureMessage reduces a (possibly wrapped) Temporal failure to its application message, bounded for the card.
// Inputs: the error. Outputs: the bounded message; a schedule-to-start timeout (a run still waiting on a task the
// retired Python queues held) says that no worker polled it. Effects: none.
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (pymove: every step now runs on the Go worker that runs the workflow).
func failureMessage(err error) string {
	message := err.Error()
	var app *temporal.ApplicationError
	if errors.As(err, &app) && app.Message() != "" {
		message = app.Message()
	}
	var timeout *temporal.TimeoutError
	if errors.As(err, &timeout) && timeout.TimeoutType() == enumspb.TIMEOUT_TYPE_SCHEDULE_TO_START {
		message = "no worker polled this task in time; Python steps now run on the Go worker, so start the run again"
	}
	if len(message) > 500 {
		message = message[:500]
	}
	return message
}

// retry builds a retry policy with the given attempts.
func retry(attempts int32, initial, maximum time.Duration) *temporal.RetryPolicy {
	return &temporal.RetryPolicy{InitialInterval: initial, MaximumInterval: maximum, MaximumAttempts: attempts}
}

// recordReceipt writes the run's single PostgreSQL receipt from the final progress.
// Inputs: the workflow context and final progress. Outputs: none. Effects: one Go Activity (package_process_receipt_activity).
// A failure is never silent: it is appended to Progress.Error so the card and the query show it.
func recordReceipt(ctx workflow.Context, progress *Progress) {
	info := workflow.GetInfo(ctx)
	options := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: shortActivityBudget, RetryPolicy: retry(5, time.Second, time.Minute)})
	request := receiptFrom(info.WorkflowExecution.ID, info.WorkflowExecution.RunID, progress.snapshot())
	if err := workflow.ExecuteActivity(options, ReceiptActivityName, request).Get(ctx, nil); err != nil {
		message := "receipt not recorded: " + failureMessage(err)
		if progress.Error != "" {
			message = progress.Error + "; " + message
		}
		progress.Error = message
	}
}

// PackageProcessWorkflow is the one package workflow: from an adopted package to Matt's reviewed files (E1).
// Inputs: a LIVE ProcessRequest naming the actor, matter, request key and package ID; no format, parser or member
// list is accepted. Outputs: the final Progress, also served live by the `progress` query. Effects: a run started
// before the E1 change (no "e1-per-file-reviews" marker in its history) replays on packageProcessLegacy; every new
// run takes packageProcessReviews (per-file state, the P1/P2/P3 pauses as the Updates metadata_decision,
// chunk_decision and candidate_decision, the pending_reviews query and a 24-hour reminder). Choose it as the only
// entry point of package processing. Byline: Claude Code · Opus 5.5 · 2026-11-16 (evolved in place, E1 §2e).
func PackageProcessWorkflow(ctx workflow.Context, in ProcessRequest) (Progress, error) {
	if workflow.GetVersion(ctx, reviewsChangeID, workflow.DefaultVersion, 1) == workflow.DefaultVersion {
		return packageProcessLegacy(ctx, in)
	}
	return packageProcessReviews(ctx, in)
}

// packageProcessLegacy is the pre-E1 body, kept verbatim so open runs replay without a non-determinism error.
// Inputs: a LIVE ProcessRequest naming the actor, matter, request key and package (unit) ID; no format, parser or
// member list is accepted. Outputs: the final Progress, also served live by the `progress` query. Effects: one
// Python Activity (package_resolve_members_activity) to read the members from the unit catalog, then one
// MemberExtractWorkflow child per member, at most memberConcurrency at a time. A failing member records its error
// and the rest continue; the workflow itself fails only on invalid input or when the package cannot be resolved.
// State is completed when every member is verified, completed_with_issues when any member is failed, needs_parser,
// deferred or partially decoded, and failed when the package could not be resolved or every member failed.
// Choose it only through PackageProcessWorkflow's version marker.
func packageProcessLegacy(ctx workflow.Context, in ProcessRequest) (Progress, error) {
	progress := &Progress{PackageID: in.PackageID, State: StateRunning, Members: []MemberProgress{}}
	if err := workflow.SetQueryHandler(ctx, ProgressQuery, func() (Progress, error) { return progress.snapshot(), nil }); err != nil {
		return *progress, err
	}
	if err := in.Validate(); err != nil {
		progress.State, progress.Error = StateFailed, err.Error()
		return progress.snapshot(), temporal.NewNonRetryableApplicationError("Exact package processing command required: "+err.Error(), "PackageProcessSelection", nil)
	}
	// Python steps run on this Go worker (pymove); the request's activity_task_queue is kept only so older payloads
	// still decode, and is passed to the children unchanged.
	queue := in.ActivityTaskQueue
	resolveCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	var resolved ResolveResult
	if err := workflow.ExecuteActivity(resolveCtx, ResolveMembersActivityName, ResolveRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID}).Get(ctx, &resolved); err != nil {
		progress.State, progress.Error = StateFailed, failureMessage(err)
		recordReceipt(ctx, progress)
		return progress.snapshot(), err
	}
	if len(resolved.Members) == 0 {
		progress.State, progress.Error = StateFailed, "the package has no received members to process"
		recordReceipt(ctx, progress)
		return progress.snapshot(), temporal.NewNonRetryableApplicationError(progress.Error, "PackageProcessEmpty", nil)
	}
	for _, m := range resolved.Members {
		progress.Members = append(progress.Members, MemberProgress{Path: m.Path, B2Version: m.B2Version, OccurrenceID: m.OccurrenceID, VersionID: m.VersionID, Step: StepPending})
	}
	apply := func(u MemberUpdate, final bool) {
		if u.Index < 0 || u.Index >= len(progress.Members) {
			return
		}
		m := &progress.Members[u.Index]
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
	signals := workflow.GetSignalChannel(ctx, MemberStepSignal)
	workflow.Go(ctx, func(gctx workflow.Context) {
		for {
			var update MemberUpdate
			signals.Receive(gctx, &update)
			apply(update, false)
		}
	})
	parentID := workflow.GetInfo(ctx).WorkflowExecution.ID
	semaphore := workflow.NewSemaphore(ctx, memberConcurrency)
	group := workflow.NewWaitGroup(ctx)
	for i, member := range resolved.Members {
		group.Add(1)
		workflow.Go(ctx, func(gctx workflow.Context) {
			defer group.Done()
			if err := semaphore.Acquire(gctx, 1); err != nil {
				apply(MemberUpdate{Index: i, Step: StepFailed, Error: failureMessage(err)}, true)
				return
			}
			defer semaphore.Release(1)
			child := workflow.WithChildOptions(gctx, workflow.ChildWorkflowOptions{WorkflowID: parentID + "/member/" + strconv.Itoa(i)})
			request := MemberRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, Index: i, Member: member, ParentWorkflowID: parentID, ActivityTaskQueue: queue, VaultActivityTaskQueue: in.VaultActivityTaskQueue, ContextProductsVersion: in.ContextProductsVersion}
			var result MemberUpdate
			if err := workflow.ExecuteChildWorkflow(child, MemberExtractWorkflowName, request).Get(gctx, &result); err != nil {
				apply(MemberUpdate{Index: i, Step: StepFailed, Error: failureMessage(err)}, true)
				return
			}
			result.Index = i
			apply(result, true)
		})
	}
	group.Wait(ctx)
	progress.State = packageState(progress.Members)
	// The final Activity: one receipt for the whole run, written after every member has finished.
	recordReceipt(ctx, progress)
	return progress.snapshot(), nil
}

// packageState summarises the members into the package state.
// Inputs: the final member progress. Outputs: completed, completed_with_issues or failed. Effects: none.
func packageState(members []MemberProgress) string {
	failed, clean := 0, 0
	for _, m := range members {
		if m.Step == StepFailed {
			failed++
		}
		if m.Step == StepVerified && m.Error == "" && m.ContextProductsError == "" {
			clean++
		}
	}
	switch {
	case clean == len(members):
		return StateCompleted
	case failed == len(members):
		return StateFailed
	default:
		return StateCompletedWithIssues
	}
}

// DetectRequest is the detection Activity's input.
// Inputs: the trusted identities and the member's exact pins. Outputs: the payload. Effects: none.
// A registered member is selected by OccurrenceID and VersionID. A container member that is not registered yet leaves
// both empty and carries its pins directly: SourceRef, ProviderVersionID (the B2 version) and ByteLength.
type DetectRequest struct {
	Subject           string                   `json:"subject"`
	MatterID          string                   `json:"matter_id"`
	PackageID         string                   `json:"package_id"`
	OccurrenceID      string                   `json:"occurrence_id"`
	VersionID         string                   `json:"version_id"`
	Path              string                   `json:"path"`
	SourceRef         string                   `json:"source_ref,omitempty"`
	ProviderVersionID string                   `json:"provider_version_id,omitempty"`
	ByteLength        int64                    `json:"byte_length,omitempty"`
	VaultMember       *acquisition.VaultMember `json:"vault_member,omitempty"`
}

// sbvVerifyReceipt is what sbv_verify_context_activity returns.
type sbvVerifyReceipt struct {
	Status             string `json:"status"`
	RecordCount        int64  `json:"record_count"`
	SHA256             string `json:"sha256"`
	Message            string `json:"message"`
	AttachmentFailures int    `json:"attachment_failures"`
	RejectedRecords    int    `json:"rejected_records"`
}

// MemberExtractWorkflow detects one member's format, routes it, and extracts then independently verifies it.
// Inputs: a MemberRequest from PackageProcessWorkflow. Outputs: the final MemberUpdate. Effects: one Go Activity
// (detect_member_format_activity), then by route either sbv_extract_context_activity (Go) plus
// sbv_verify_context_activity (Python), or duckdb_extract_context_activity plus duckdb_verify_context_activity
// (Python), then, for either route and only after verification passed, context_enrich_unit_metadata_activity
// (Python) with the verified generation ID so the unit catalog lists that generation for the reader (a failure
// there marks the member failed, never verified), or nothing for deferred_embedded_material and needs_parser, which are recorded as visible statuses.
// Every step change is signalled to the parent so its `progress` query is live. It never fails the parent: errors
// become a failed step with the message. Choose it only as a child of PackageProcessWorkflow.
//
// HoldDrafts (set only by the E1 parent; task gates, 2026-11-16): the child parses and verifies but neither publishes
// the generation nor recovers created works; its output is a draft until Matt's commit decision in the parent.
//
// A member of a package marked in a container arrives unregistered (empty OccurrenceID): the detect Activity reads
// it through its recorded B2 pins, SourceKindFor derives the source kind from the detected format, ApplySourceKind
// re-checks the route with it, and package_register_member_source_activity (Python queue) registers the source
// before any extractor runs. The resulting occurrence and version IDs are signalled to the parent, which copies them
// into the member's progress for the reader link. Deferred and needs_parser members are registered too, so they stay
// in context; they then record their status exactly as before. A direct unit's member skips registration.
func MemberExtractWorkflow(ctx workflow.Context, in MemberRequest) (MemberUpdate, error) {
	update := MemberUpdate{Index: in.Index, Step: StepPending}
	report := func(step string) {
		update.Step = step
		if in.ParentWorkflowID == "" {
			return
		}
		_ = workflow.SignalExternalWorkflow(ctx, in.ParentWorkflowID, "", MemberStepSignal, MemberUpdate{
			Index: in.Index, Step: step, OccurrenceID: update.OccurrenceID, VersionID: update.VersionID, DetectedFormat: update.DetectedFormat, Route: update.Route, GenerationID: update.GenerationID, NativeCount: update.NativeCount}).Get(ctx, nil)
	}
	fail := func(err error) (MemberUpdate, error) {
		update.Error = failureMessage(err)
		report(StepFailed)
		return update, nil
	}
	short := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: shortActivityBudget, RetryPolicy: retry(3, time.Second, 10*time.Second)})
	var vaultQueue string
	if in.Member.VaultMember != nil && in.VaultActivityTaskQueue != "" {
		vaultQueue = in.VaultActivityTaskQueue
		short = workflow.WithTaskQueue(short, vaultQueue)
	}
	report(StepDetecting)
	var detection Detection
	detectRequest := DetectRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, OccurrenceID: in.Member.OccurrenceID, VersionID: in.Member.VersionID, Path: in.Member.Path,
		SourceRef: in.Member.SourceRef, ProviderVersionID: in.Member.B2Version, ByteLength: in.Member.ByteLength}
	if vaultQueue != "" {
		detectRequest.VaultMember = in.Member.VaultMember
	}
	if in.Pipeline == PipelineReviewsV1 {
		// E1 path (Claude Code · Opus 5.5 · 2026-11-16): the Activity detects from bytes, resolves the format through
		// the registry version the parent pinned and derives the source kind; this code only branches on its answer.
		registryRequest := RegistryDetectRequest{DetectRequest: detectRequest, RegistryVersion: in.RegistryVersion}
		if err := workflow.ExecuteActivity(short, RegistryDetectActivityName, registryRequest).Get(ctx, &detection); err != nil {
			return fail(err)
		}
	} else if err := workflow.ExecuteActivity(short, DetectActivityName, detectRequest).Get(ctx, &detection); err != nil {
		return fail(err)
	}
	update.DetectedFormat, update.Route, update.NativeCount = detection.DetectedFormat, detection.Route, detection.NativeCount
	update.SourceType, update.Template = detection.SourceType, detection.Template
	// Native raw formats have their own explicit source-wide owner approval.
	// A generic package detection/extraction request is not that approval,
	// and must not publish this source into the duplicate context pipeline.
	if detection.Route == RouteDuckDBNativeRaw {
		update.Error = "Owner-approved native raw processing required: POST /v1/sms/packages/{package_id}/process with this format and the exact completed source pin, reviewed count and SHA-256"
		report(StepDeferred)
		return update, nil
	}
	if in.Member.OccurrenceID == "" {
		// A container member is not a registered source yet. Its kind comes from what was detected in its bytes,
		// the guards are re-applied with that kind, and only then is the source registered (a deferred or
		// needs_parser member is registered too: it stays in context and keeps a visible status). On the E1 path
		// the registry Activity already derived the kind; SourceKindFor gives the same answer for legacy children.
		kind := detection.SourceKind
		if kind == "" {
			kind = SourceKindFor(detection)
		}
		detection = ApplySourceKind(detection, kind)
		update.Route = detection.Route
		pythonShort := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat, RetryPolicy: retry(3, time.Second, 10*time.Second)})
		var registered RegisterSourceResult
		registerRequest := RegisterSourceRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, Path: in.Member.Path, B2Version: in.Member.B2Version, SourceRef: in.Member.SourceRef, ByteLength: in.Member.ByteLength, SourceKind: kind, ArchiveMember: detection.ArchiveMember, ArchiveMemberBytes: detection.ArchiveMemberBytes}
		if err := workflow.ExecuteActivity(pythonShort, RegisterMemberSourceActivityName, registerRequest).Get(ctx, &registered); err != nil {
			return fail(err)
		}
		in.Member.OccurrenceID, in.Member.VersionID, in.Member.SourceKind = registered.OccurrenceID, registered.VersionID, kind
		update.OccurrenceID, update.VersionID = registered.OccurrenceID, registered.VersionID
	}
	selection := superindex.SynapseRequest{Subject: in.Subject, MatterID: in.MatterID, UnitID: in.PackageID, OccurrenceID: in.Member.OccurrenceID, VersionID: in.Member.VersionID}
	goLong := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(3, 5*time.Second, time.Minute)})
	// The DuckDB server answers 429 "no free slot" when both extraction slots are busy. That must not fail a member, so the
	// Python long Activities retry on a long backoff schedule (30 attempts, up to 2 minutes apart) instead of 5 tries.
	pythonLong := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: extractionCeiling, HeartbeatTimeout: livenessHeartbeat, RetryPolicy: retry(30, 10*time.Second, 2*time.Minute)})
	// publish makes the verified generation readable: it enriches the unit catalog entry for this exact member and
	// generation. A failure here fails the member, so a member is never reported verified while the reader would
	// refuse its generation. On the E1 path (HoldDrafts) it does nothing: the generation stays a draft and the parent
	// publishes it only after Matt's commit decision (task gates, Claude Code · Opus 5.5 · 2026-11-16).
	publish := func() error {
		if in.HoldDrafts {
			return nil
		}
		enrichCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: enrichCeiling, HeartbeatTimeout: pythonStepHeartbeat, RetryPolicy: retry(3, 5*time.Second, time.Minute)})
		return workflow.ExecuteActivity(enrichCtx, EnrichUnitMetadataActivityName, selection).Get(ctx, nil)
	}
	switch detection.Route {
	case RouteSBV:
		// One parser identity per registry format, sbv_streaming:<format>:<version>, from the shared function that
		// superindex/sbv_context.go and agent/tools.go also call; Intake investigation/sbv_context.py validates it.
		// The registry format ID travels in the request because a container member registers no declared format.
		// Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes; replaces the SMS-only sbv_streaming_sms identity).
		selection.GenerationID = GenerationID(in.PackageID, in.Member.OccurrenceID, in.Member.VersionID, sbvadapter.StreamingParserIdentity(detection.DetectedFormat))
		update.GenerationID = selection.GenerationID
		sbvRequest := superindex.NewSBVContextRequest(selection, detection.DetectedFormat)
		if vaultQueue != "" {
			sbvRequest.VaultMember = in.Member.VaultMember
			goLong = workflow.WithTaskQueue(goLong, vaultQueue)
		}
		report(StepExtracting)
		var extracted superindex.SBVContextReceipt
		if err := workflow.ExecuteActivity(goLong, superindex.SBVExtractContextActivityName, sbvRequest).Get(ctx, &extracted); err != nil {
			return fail(err)
		}
		report(StepVerifying)
		sbvRequest.VaultMember = nil
		var verified sbvVerifyReceipt
		if err := workflow.ExecuteActivity(pythonLong, SBVVerifyActivityName, sbvRequest).Get(ctx, &verified); err != nil {
			return fail(err)
		}
		count := int(verified.RecordCount)
		update.RecordCount = &count
		// A readback that differs from the extraction is recorded, never fatal: the records stay readable and
		// the generation is still published. Only count and SHA are compared.
		if message := sbvVerifyMismatch(extracted, verified); message != "" {
			update.VerifyResult, update.VerifyMessage, update.Error = VerifyMismatch, message, message
		} else if verified.Status == "partial" {
			update.VerifyResult = VerifyPartial
			update.VerifyMessage = fmt.Sprintf("partial decode: %d attachment failure(s), %d rejected record(s) remain visible", verified.AttachmentFailures, verified.RejectedRecords)
			update.Error = update.VerifyMessage
		} else {
			update.VerifyResult = VerifyVerified
		}
		if err := publish(); err != nil {
			update.RecordCount = nil
			return fail(err)
		}
		report(StepVerified)
	case RouteDuckDB:
		parserIdentity := "duckdb:" + detection.Template
		if detection.ArchiveMember != "" {
			parserIdentity += ":b2-extracted-v1"
		}
		selection.GenerationID = GenerationID(in.PackageID, in.Member.OccurrenceID, in.Member.VersionID, parserIdentity)
		update.GenerationID = selection.GenerationID
		request := superindex.DuckDBContextRequest{SynapseRequest: selection, Format: detection.Template}
		report(StepExtracting)
		if detection.ArchiveMember != "" {
			var prepared superindex.PreparedArchive
			if err := workflow.ExecuteActivity(pythonLong, MaterializeArchiveActivityName, selection).Get(ctx, &prepared); err != nil {
				return fail(err)
			}
			request.PreparedArchive = &prepared
		}
		var published, verified superindex.DuckDBContextReceipt
		if err := workflow.ExecuteActivity(pythonLong, DuckDBExtractActivity, request).Get(ctx, &published); err != nil {
			return fail(err)
		}
		report(StepVerifying)
		if err := workflow.ExecuteActivity(pythonLong, DuckDBVerifyActivity, request).Get(ctx, &verified); err != nil {
			return fail(err)
		}
		count := verified.RecordCount
		update.RecordCount = &count
		if message := duckdbVerifyMismatch(published, verified); message != "" {
			update.VerifyResult, update.VerifyMessage, update.Error = VerifyMismatch, message, message
		} else {
			update.VerifyResult = VerifyVerified
		}
		if err := publish(); err != nil {
			update.RecordCount = nil
			return fail(err)
		}
		report(StepVerified)
	case RoutePhotoMetadata:
		if in.Member.MembershipRevision < 1 || in.Member.MemberID == "" || detection.ArchiveMember != "" {
			update.Error = "Photo metadata needs a whole member in a committed Studio Package"
			report(StepDeferred)
			return update, nil
		}
		parser := fmt.Sprintf("intake.photo_metadata:1:%d", in.Member.MembershipRevision)
		selection.GenerationID = GenerationID(in.PackageID, in.Member.OccurrenceID, in.Member.VersionID, parser)
		update.GenerationID = selection.GenerationID
		request := photoContextRequest{
			SynapseRequest: selection, Member: in.Member,
			MembershipRevision: in.Member.MembershipRevision,
		}
		step := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
			StartToCloseTimeout: pythonStepBudget, HeartbeatTimeout: pythonStepHeartbeat,
			RetryPolicy: retry(3, 5*time.Second, time.Minute),
		})
		report(StepExtracting)
		if err := workflow.ExecuteActivity(step, PhotoMetadataActivityName, request).Get(ctx, nil); err != nil {
			return fail(err)
		}
		report(StepVerifying)
		var verified photoContextReceipt
		if err := workflow.ExecuteActivity(step, PhotoMetadataVerifyActivityName, request).Get(ctx, &verified); err != nil {
			return fail(err)
		}
		update.RecordCount = &verified.RecordCount
		update.VerifyResult = VerifyVerified
		if verified.Status == "partial" {
			update.VerifyResult, update.VerifyMessage, update.Error = VerifyPartial, verified.Message, verified.Message
		}
		if err := publish(); err != nil {
			update.RecordCount = nil
			return fail(err)
		}
		report(StepVerified)
	case RouteDeferred:
		update.Error = detection.Reason
		report(StepDeferred)
	default:
		update.Route = RouteNeedsParser
		update.Error = detection.Reason
		report(StepNeedsParser)
	}
	// Created works need a published generation and publish themselves, so on the E1 path they wait for Matt's commit.
	if !in.HoldDrafts && in.ContextProductsVersion == "retained-context-products/v1" && detection.Route == RouteDuckDB && detection.Template == "chatgpt_json_array" && update.VerifyResult == VerifyVerified && workflow.GetVersion(ctx, "retained-context-products-v1", workflow.DefaultVersion, 1) != workflow.DefaultVersion {
		var products ContextProductsReceipt
		request := ContextProductsRequest{Subject: in.Subject, MatterID: in.MatterID, PackageID: in.PackageID, OccurrenceID: selection.OccurrenceID, VersionID: selection.VersionID, GenerationID: selection.GenerationID}
		if err := workflow.ExecuteActivity(pythonLong, RecoverContextProductsActivityName, request).Get(ctx, &products); err != nil {
			update.ContextProductsError = failureMessage(err)
		} else {
			update.ContextProducts = &products
		}
	}
	return update, nil
}

type photoContextRequest struct {
	superindex.SynapseRequest
	Member             Member `json:"member"`
	MembershipRevision int64  `json:"membership_revision"`
}

type photoContextReceipt struct {
	RecordCount int    `json:"record_count"`
	Status      string `json:"status"`
	Message     string `json:"message"`
}

// groupDigits formats a count with thousands separators for a readable verify message.
// Inputs: a count. Outputs: for example 48,209. Effects: none.
func groupDigits(n int64) string {
	text := strconv.FormatInt(n, 10)
	negative := strings.HasPrefix(text, "-")
	text = strings.TrimPrefix(text, "-")
	var out []byte
	for i := range text {
		if i > 0 && (len(text)-i)%3 == 0 {
			out = append(out, ',')
		}
		out = append(out, text[i])
	}
	if negative {
		return "-" + string(out)
	}
	return string(out)
}

// verifyMismatchMessage words a count difference the way the card shows it.
// Inputs: the stored (readback) and extracted counts. Outputs: "verify mismatch: stored 48,209 vs extracted 48,211". Effects: none.
func verifyMismatchMessage(stored, extracted int64) string {
	return fmt.Sprintf("verify mismatch: stored %s vs extracted %s", groupDigits(stored), groupDigits(extracted))
}

// sbvVerifyMismatch compares the SBV readback with the extraction by count and SHA only.
// Inputs: both receipts. Outputs: an empty string when they agree, otherwise the visible message. Effects: none.
func sbvVerifyMismatch(extracted superindex.SBVContextReceipt, verified sbvVerifyReceipt) string {
	switch {
	case verified.Status == "mismatch":
		return mismatchText(verified.Message)
	case verified.Status != "verified" && verified.Status != "partial":
		return fmt.Sprintf("verify mismatch: readback status %q", verified.Status)
	case verified.RecordCount != extracted.RecordCount:
		return verifyMismatchMessage(verified.RecordCount, extracted.RecordCount)
	case verified.SHA256 != extracted.SHA256:
		return "verify mismatch: stored and extracted SHA-256 differ (counts agree)"
	}
	return ""
}

// mismatchText returns the verify Activity's own mismatch message, or a generic one when it sent none.
// Inputs: the Activity's message. Outputs: text starting "verify mismatch". Effects: none.
func mismatchText(message string) string {
	message = strings.TrimSpace(message)
	if message == "" {
		return "verify mismatch: the readback reported a mismatch without a message"
	}
	if !strings.HasPrefix(message, "verify mismatch") {
		message = "verify mismatch: " + message
	}
	return message
}

// duckdbMajorTwo reports whether a DuckDB version string is any 2.x release.
// Inputs: a version such as 2.0.1. Outputs: true for major version 2. Effects: none.
func duckdbMajorTwo(version string) bool {
	version = strings.TrimPrefix(strings.TrimSpace(version), "v")
	return version == "2" || strings.HasPrefix(version, "2.")
}

// duckdbVerifyMismatch compares the DuckDB readback with the extraction by count and SHA only.
// Inputs: the extract and verify receipts. Outputs: an empty string when they agree, otherwise the visible message. Effects: none.
func duckdbVerifyMismatch(published, verified superindex.DuckDBContextReceipt) string {
	switch {
	case verified.Status == "mismatch":
		return mismatchText(verified.Message)
	case verified.Status != "verified":
		return fmt.Sprintf("verify mismatch: readback status %q", verified.Status)
	case !duckdbMajorTwo(verified.DuckDBVersion):
		return fmt.Sprintf("verify mismatch: DuckDB version %q is not 2.x", verified.DuckDBVersion)
	case verified.RecordCount != published.RecordCount:
		return verifyMismatchMessage(int64(verified.RecordCount), int64(published.RecordCount))
	case verified.SHA256 != published.SHA256:
		return "verify mismatch: stored and extracted SHA-256 differ (counts agree)"
	}
	return ""
}
