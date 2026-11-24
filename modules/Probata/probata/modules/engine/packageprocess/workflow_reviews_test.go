package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1 exit test, E1-ENGINE-DESIGN.md §5 step 3 in the Temporal test
// suite: one package through P1 and P2 with Updates, the 24-hour reminder, pending_reviews and per-file release).
// No live Temporal. The Activities are stand-ins except ProposeFileMetadata and RecordReviewReminder, which run for
// real; the review store is an in-memory map standing in for S2's stored decisions.

import (
	"context"
	"encoding/json"
	"errors"
	"strings"
	"sync"
	"testing"
	"time"

	commonpb "go.temporal.io/api/common/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// reviewStore stands in for the review API's stored decisions (task S2).
type reviewStore struct {
	mu        sync.Mutex
	decisions map[string]StoredDecision
	lookups   []string
}

func (s *reviewStore) put(t *testing.T, workflowID, pause, fileKey string, revision int, actorKind string, payload any) {
	t.Helper()
	raw, err := json.Marshal(payload)
	if err != nil {
		t.Fatal(err)
	}
	var id struct {
		DecisionID string `json:"decision_id"`
	}
	_ = json.Unmarshal(raw, &id)
	key := fileKey
	s.mu.Lock()
	defer s.mu.Unlock()
	s.decisions[id.DecisionID] = StoredDecision{DecisionID: id.DecisionID, WorkflowID: workflowID, Pause: pause, FileKey: &key, Revision: revision,
		ActorSubject: "matt-salem", ActorKind: actorKind, StoredAt: "2026-11-16T05:00:00Z", Payload: raw}
}

// outcome records what one Update came to.
type outcome struct {
	rejected  error
	accepted  bool
	completed bool
	err       error
	result    DecisionResult
}

func decodeResult(t *testing.T, value interface{}) DecisionResult {
	t.Helper()
	switch v := value.(type) {
	case DecisionResult:
		return v
	case *DecisionResult:
		return *v
	case *commonpb.Payloads:
		var out DecisionResult
		if err := converter.GetDefaultDataConverter().FromPayloads(v, &out); err != nil {
			t.Fatal(err)
		}
		return out
	case nil:
		return DecisionResult{}
	}
	raw, err := json.Marshal(value)
	if err != nil {
		t.Fatalf("update result of type %T", value)
	}
	var out DecisionResult
	_ = json.Unmarshal(raw, &out)
	return out
}

func sendUpdate(t *testing.T, env *testsuite.TestWorkflowEnvironment, name, updateID string, arg any) *outcome {
	o := &outcome{}
	env.UpdateWorkflow(name, updateID, &testsuite.TestUpdateCallback{
		OnReject: func(err error) { o.rejected = err },
		OnAccept: func() { o.accepted = true },
		OnComplete: func(value interface{}, err error) {
			o.completed, o.err = true, err
			if err == nil {
				o.result = decodeResult(t, value)
			}
		},
	}, arg)
	return o
}

func errorType(err error) string {
	var app *temporal.ApplicationError
	if err != nil && errors.As(err, &app) {
		return app.Type()
	}
	return ""
}

func pendingNow(t *testing.T, env *testsuite.TestWorkflowEnvironment) PendingReviews {
	t.Helper()
	encoded, err := env.QueryWorkflow(PendingReviewsQuery)
	if err != nil {
		t.Fatal(err)
	}
	var out PendingReviews
	if err := encoded.Get(&out); err != nil {
		t.Fatal(err)
	}
	return out
}

func progressNow(t *testing.T, env *testsuite.TestWorkflowEnvironment) Progress {
	t.Helper()
	encoded, err := env.QueryWorkflow(ProgressQuery)
	if err != nil {
		t.Fatal(err)
	}
	var out Progress
	if err := encoded.Get(&out); err != nil {
		t.Fatal(err)
	}
	return out
}

func reviewFor(p PendingReviews, key string) (PendingReview, bool) {
	for _, review := range p.Reviews {
		if review.FileKey == key {
			return review, true
		}
	}
	return PendingReview{}, false
}

// e1Env builds a test environment for the E1 path of one chatgpt package with two conversation files.
func e1Env(t *testing.T, store *reviewStore) (*testsuite.TestWorkflowEnvironment, *pipeline, *e1Calls) {
	t.Helper()
	return e1EnvWith(t, store, false)
}

// e1EnvWith is e1Env with the run's Brain stages switch pinned as given (task brainwire).
func e1EnvWith(t *testing.T, store *reviewStore, brainStages bool) (*testsuite.TestWorkflowEnvironment, *pipeline, *e1Calls) {
	t.Helper()
	return e1EnvOpts(t, store, e1Options{brainStages: brainStages, sourceType: sourceTypeAIChat})
}

// e1Options picks the run's Brain switch, whether it is past the aiChatP2OnlyChangeID marker, and the registry's
// source_type for its members. A run not past the marker replays from before it, so its AI chats keep P1 and the
// commit pause: the tests written for that path keep proving it unchanged for in-flight runs.
type e1Options struct {
	brainStages bool
	p2Only      bool
	sourceType  string
}

// e1EnvOpts builds the E1 test environment with the given options.
func e1EnvOpts(t *testing.T, store *reviewStore, opts e1Options) (*testsuite.TestWorkflowEnvironment, *pipeline, *e1Calls) {
	t.Helper()
	brainStages := opts.brainStages
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	registerClearStub(env)
	env.RegisterWorkflowWithOptions(MemberExtractWorkflow, workflowOptions(MemberExtractWorkflowName))
	p := &pipeline{members: []Member{member("chat-a"), member("chat-b")}, detect: map[string]Detection{
		"occ-chat-a": {DetectedFormat: "chatgpt_official_json", Route: RouteDuckDB, Template: "chatgpt_json_array"},
		"occ-chat-b": {DetectedFormat: "chatgpt_official_json", Route: RouteDuckDB, Template: "chatgpt_json_array"},
	}}
	p.register(env)
	calls := &e1Calls{}
	real := &Activities{}
	env.RegisterActivityWithOptions(func(_ context.Context, in BindingsRequest) (Bindings, error) {
		return Bindings{PlatformStore: "propria/platform", RegistryVersion: "registry-test", RegistryFormats: 30, BrainStagesEnabled: brainStages}, nil
	}, activity.RegisterOptions{Name: BindingsActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in RegistryDetectRequest) (Detection, error) {
		calls.add("registry_detect:" + in.RegistryVersion)
		d := p.detect[in.OccurrenceID]
		d.SourceType, d.RegistryVersion = opts.sourceType, in.RegistryVersion
		return d, nil
	}, activity.RegisterOptions{Name: RegistryDetectActivityName})
	env.RegisterActivityWithOptions(real.ProposeFileMetadata, activity.RegisterOptions{Name: MetadataProposalActivityName})
	env.RegisterActivityWithOptions(func(ctx context.Context, in ReminderRequest) (ReminderResult, error) {
		calls.add("reminder")
		return real.RecordReviewReminder(ctx, in)
	}, activity.RegisterOptions{Name: ReviewReminderActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in ChunkPlanRequest) (ChunkPlan, error) {
		calls.add("chunk:" + in.FileKey + ":" + in.MetadataDecisionID + ":" + in.RechunkDecisionID)
		// The real step's pairing rule (package_chunk_plan_activities.py): previous plan and re-chunk decision together.
		if (in.RechunkDecisionID == "") != (in.PreviousPlanRef == "") {
			return ChunkPlan{}, temporal.NewNonRetryableApplicationError("a re-chunk names both rechunk_decision_id and previous_plan_ref", "ChunkPlanInvalid", nil)
		}
		if p.chunkUnsupported {
			return ChunkPlan{}, temporal.NewNonRetryableApplicationError("only ai_chat files are chunked", chunkUnsupportedType, nil)
		}
		return ChunkPlan{PlanRef: "plan:" + in.FileKey + ":" + in.RechunkDecisionID, Chunker: "chonkie-neural", ChunkCount: 3, SegmentCount: 1,
			PlanRevision: 1, PlanDigest: "digest:" + in.FileKey}, nil
	}, activity.RegisterOptions{Name: ChunkPlanActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in LookupRequest) (StoredDecision, error) {
		store.mu.Lock()
		defer store.mu.Unlock()
		store.lookups = append(store.lookups, in.DecisionID)
		stored, ok := store.decisions[in.DecisionID]
		if !ok {
			return StoredDecision{}, temporal.NewNonRetryableApplicationError("not stored", "ReviewDecisionNotFound", nil)
		}
		return stored, nil
	}, activity.RegisterOptions{Name: ReviewLookupActivityName})
	// After every workflow registration: the test suite refuses RegisterWorkflow once a mock is set.
	if !opts.p2Only {
		env.OnGetVersion(aiChatP2OnlyChangeID, workflow.DefaultVersion, 1).Return(workflow.DefaultVersion)
	}
	return env, p, calls
}

type e1Calls struct {
	mu    sync.Mutex
	names []string
}

func (c *e1Calls) add(name string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.names = append(c.names, name)
}

func (c *e1Calls) count(prefix string) int {
	c.mu.Lock()
	defer c.mu.Unlock()
	n := 0
	for _, name := range c.names {
		if strings.HasPrefix(name, prefix) {
			n++
		}
	}
	return n
}

// TestE1PackageThroughP1AndP2WithUpdatesRemindersAndPerFileRelease drives one chatgpt package with two files through
// P1 and P2: the reminder fires after 24 hours while both wait; a stale decision and a decision whose stored actor is
// not Matt are refused; file A is released while file B keeps waiting; a boundary correction re-chunks A and P2 waits
// again; a repeated decision gets its earlier result; P3 is refused while the Brain stages are off; the run ends with
// both files held before S3c and one receipt.
func TestE1PackageThroughP1AndP2WithUpdatesRemindersAndPerFileRelease(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, calls := e1Env(t, store)
	const workflowID = "default-test-workflow-id"
	keyA, keyB := FileKey("pkg", "export/chat-a"), FileKey("pkg", "export/chat-b")
	approveAll := []string{"file_created_at", "source_type", "discovered_at"}
	var stale, stranger, firstA, repeatA, rechunkA, approveA, p3, firstB, approveB *outcome
	var at25h, at26h, at27h PendingReviews
	var progress26h Progress

	env.RegisterDelayedCallback(func() {
		at25h = pendingNow(t, env)
		// Stale revision: refused by the validator (the API maps it to 409).
		stale = sendUpdate(t, env, MetadataDecisionUpdate, "u-stale", MetadataDecision{DecisionID: "d-stale", FileKey: keyA, Revision: 2, ApprovedFields: approveAll, Relevance: "relevant"})
		// The body claims Matt, but the stored record's actor is not the owner: the handler refuses it.
		strangerBody := MetadataDecision{DecisionID: "d-stranger", FileKey: keyA, Revision: 1, ApprovedFields: approveAll, Relevance: "relevant", DecidedBy: "matt-salem"}
		store.put(t, workflowID, "metadata", keyA, 1, "someone_else", strangerBody)
		stranger = sendUpdate(t, env, MetadataDecisionUpdate, "u-stranger", strangerBody)
	}, 25*time.Hour)
	env.RegisterDelayedCallback(func() {
		// The real P1 decision for file A only.
		body := MetadataDecision{DecisionID: "d-a-p1", FileKey: keyA, Revision: 1, ApprovedFields: approveAll, Relevance: "relevant",
			Corrections: []FieldCorrection{{Field: "device_timezone", Value: json.RawMessage(`"America/Detroit"`), Note: "Matt's phone"}}}
		store.put(t, workflowID, "metadata", keyA, 1, "owner", body)
		firstA = sendUpdate(t, env, MetadataDecisionUpdate, "u-a-p1", body)
	}, 25*time.Hour+30*time.Minute)
	env.RegisterDelayedCallback(func() {
		at26h = pendingNow(t, env)
		progress26h = progressNow(t, env)
		// The same decision again under another Update ID returns the earlier result and is not applied twice.
		repeatA = sendUpdate(t, env, MetadataDecisionUpdate, "u-a-p1-resend", MetadataDecision{DecisionID: "d-a-p1", FileKey: keyA, Revision: 1})
		body := ChunkDecision{DecisionID: "d-a-p2-boundary", FileKey: keyA, PlanRevision: 1,
			Corrections: []ChunkCorrection{{Kind: "chunk_boundary", Target: "chunk-2", Value: json.RawMessage(`{"split_at_turn":14}`), Scope: "item"}}}
		store.put(t, workflowID, "chunks", keyA, 1, "owner", body)
		rechunkA = sendUpdate(t, env, ChunkDecisionUpdate, "u-a-p2-boundary", body)
	}, 26*time.Hour)
	env.RegisterDelayedCallback(func() {
		at27h = pendingNow(t, env)
		body := ChunkDecision{DecisionID: "d-a-p2-approve", FileKey: keyA, PlanRevision: 2, Approve: true,
			Corrections: []ChunkCorrection{
				{Kind: "speaker", Target: "turn-3", Value: json.RawMessage(`"Matt Salem"`), Scope: "identifier"},
				{Kind: "occurred_at", Target: "chunk-1", Value: json.RawMessage(`{"value":"2025-06-17T18:00:00-04:00","precision":"minute"}`), Scope: "item"},
			},
			Relevance: []TargetRelevance{{Target: "chunk-1", Value: "relevant"}}}
		store.put(t, workflowID, "chunks", keyA, 2, "owner", body)
		approveA = sendUpdate(t, env, ChunkDecisionUpdate, "u-a-p2-approve", body)
		p3 = sendUpdate(t, env, CandidateDecisionUpdate, "u-p3", CandidateDecision{DecisionID: "d-p3", BatchKey: "batch-1", Revision: 1})
	}, 27*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := MetadataDecision{DecisionID: "d-b-p1", FileKey: keyB, Revision: 1, ApprovedFields: []string{"source_type"}, Relevance: "unmarked"}
		store.put(t, workflowID, "metadata", keyB, 1, "test_client", body)
		firstB = sendUpdate(t, env, MetadataDecisionUpdate, "u-b-p1", body)
	}, 49*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-b-p2", FileKey: keyB, PlanRevision: 1, Approve: true}
		store.put(t, workflowID, "chunks", keyB, 1, "owner", body)
		approveB = sendUpdate(t, env, ChunkDecisionUpdate, "u-b-p2", body)
	}, 50*time.Hour)
	// Task gates: after P2 both files wait at the commit pause with draft output; Matt's commit publishes each.
	var at28h PendingReviews
	var progress28h Progress
	var enrichedBeforeCommit int
	var commitA, commitB *outcome
	env.RegisterDelayedCallback(func() {
		at28h, progress28h = pendingNow(t, env), progressNow(t, env)
		p.mu.Lock()
		enrichedBeforeCommit = len(p.enriched)
		p.mu.Unlock()
		body := CommitDecision{DecisionID: "d-a-commit", FileKey: keyA, Revision: 1, Commit: true}
		store.put(t, workflowID, "commit", keyA, 1, "owner", body)
		commitA = sendUpdate(t, env, CommitDecisionUpdate, "u-a-commit", body)
	}, 28*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := CommitDecision{DecisionID: "d-b-commit", FileKey: keyB, Revision: 1, Commit: true}
		store.put(t, workflowID, "commit", keyB, 1, "owner", body)
		commitB = sendUpdate(t, env, CommitDecisionUpdate, "u-b-commit", body)
	}, 51*time.Hour)

	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}

	// pending_reviews after one reminder: both files at P1, revision 1, a full P1 proposal, one reminder each.
	if len(at25h.Reviews) != 2 || at25h.WorkflowID != workflowID || at25h.PackageID != "pkg" {
		t.Fatalf("pending at 25h = %+v", at25h)
	}
	for _, review := range at25h.Reviews {
		if review.Pause != PauseMetadata || review.Revision != 1 || review.RemindersSent != 1 || review.Proposal == nil || len(review.Proposal.Fields) != 13 { // 12 + content_dates (ai_chat, task datesfix)
			t.Fatalf("P1 review at 25h = %+v", review)
		}
	}
	if calls.count("reminder") < 1 {
		t.Fatal("no 24-hour reminder ran while files waited")
	}
	// The validator refuses a stale revision before anything runs.
	if stale.rejected == nil || errorType(stale.rejected) != "ReviewStale" || stale.accepted {
		t.Fatalf("stale decision: %+v", stale)
	}
	// The handler acts only on the stored record: its actor was not the owner, so the decision is refused.
	if !stranger.accepted || stranger.err == nil || errorType(stranger.err) != "ReviewActorRefused" {
		t.Fatalf("stranger decision: %+v", stranger)
	}
	if firstA.err != nil || firstA.result.Outcome != "released" || firstA.result.NextStage != StageChunking || firstA.result.Actor != "matt-salem" || firstA.result.ActorKind != "owner" {
		t.Fatalf("P1 for file A: %+v", firstA)
	}
	// Per-file release: A went on to P2 while B kept waiting at P1.
	a26, okA := reviewFor(at26h, keyA)
	b26, okB := reviewFor(at26h, keyB)
	if !okA || a26.Pause != PauseChunks || a26.Revision != 1 || a26.PlanRef != "plan:"+keyA+":" || !okB || b26.Pause != PauseMetadata {
		t.Fatalf("pending at 26h = %+v", at26h)
	}
	if progress26h.PlatformStore != "propria/platform" || progress26h.RegistryVersion != "registry-test" || progress26h.Members[0].Stage != StageAwaitingChunks ||
		progress26h.Members[1].Stage != StageAwaitingMetadata || progress26h.Members[0].Relevance != "relevant" {
		t.Fatalf("progress at 26h = %+v", progress26h)
	}
	if repeatA.rejected != nil || repeatA.err != nil || repeatA.result.DecisionID != "d-a-p1" || repeatA.result.Outcome != "released" {
		t.Fatalf("repeated decision: %+v", repeatA)
	}
	if rechunkA.err != nil || rechunkA.result.Outcome != "rechunk" {
		t.Fatalf("boundary correction: %+v", rechunkA)
	}
	a27, _ := reviewFor(at27h, keyA)
	if a27.Pause != PauseChunks || a27.Revision != 2 || a27.PlanRef != "plan:"+keyA+":d-a-p2-boundary" {
		t.Fatalf("A after re-chunk at 27h = %+v", a27)
	}
	if calls.count("chunk:"+keyA+":d-a-p1:d-a-p2-boundary") != 1 {
		t.Fatalf("re-chunk did not carry the boundary decision: %v", calls.names)
	}
	if approveA.err != nil || approveA.result.Outcome != "released" || approveA.result.NextStage != StageAwaitingCommit {
		t.Fatalf("P2 approval for A: %+v", approveA)
	}
	// Before Matt's commit nothing is published: A waits at the commit pause, its output a draft.
	if a28, ok := reviewFor(at28h, keyA); !ok || a28.Pause != PauseCommit || a28.Revision != 1 || enrichedBeforeCommit != 0 ||
		progress28h.Members[0].OutputState != OutputDraft || progress28h.Members[0].GenerationID == "" {
		t.Fatalf("A before commit: pending=%+v enriched=%d progress=%+v", at28h, enrichedBeforeCommit, progress28h.Members[0])
	}
	if progress26h.Members[0].OutputState != OutputDraft {
		t.Fatalf("A at P2 is not a draft: %+v", progress26h.Members[0])
	}
	if commitA.err != nil || commitA.result.Outcome != "committing" || commitA.result.NextStage != StagePublishing || commitB.err != nil {
		t.Fatalf("commits: A=%+v B=%+v", commitA, commitB)
	}
	if p3.rejected == nil || errorType(p3.rejected) != "ReviewBrainStagesOff" {
		t.Fatalf("P3 while Brain stages are off: %+v", p3)
	}
	if firstB.err != nil || firstB.result.ActorKind != "test_client" || approveB.err != nil || approveB.result.Outcome != "released" {
		t.Fatalf("file B: %+v %+v", firstB, approveB)
	}
	// The run ends with both files held before S3c: no Brain document, no extraction.
	if final.State != StateCompleted || len(final.Members) != 2 {
		t.Fatalf("final progress = %+v", final)
	}
	for _, m := range final.Members {
		if m.Stage != StageBrainStagesOff || m.Pause != "" || m.Step != StepVerified || m.SourceType != "ai_chat" || m.OutputState != OutputCurrent || m.CommittedBy == "" {
			t.Fatalf("final member = %+v", m)
		}
	}
	if got := final.Members[0].Decisions; len(got) != 4 || got[0] != "d-a-p1" || got[1] != "d-a-p2-boundary" || got[2] != "d-a-p2-approve" || got[3] != "d-a-commit" {
		t.Fatalf("decisions applied to A = %v", got)
	}
	// Each file was published exactly once, after its commit; the children published nothing.
	if len(p.enriched) != 2 || p.enriched[0].OccurrenceID != "occ-chat-a" || p.enriched[1].OccurrenceID != "occ-chat-b" {
		t.Fatalf("published = %+v", p.enriched)
	}
	if calls.count("registry_detect:registry-test") != 2 {
		t.Fatalf("children did not detect through the pinned registry: %v", calls.names)
	}
	if len(p.receipts) != 1 || p.receipts[0].State != StateCompleted {
		t.Fatalf("receipts = %+v", p.receipts)
	}
}

// TestE1UnknownDecisionAndWrongFieldsAreRefused checks the validator's narrowing rules and a decision that was never
// stored: format and route are never adjustable, a target only belongs to identifier_person, and an unstored
// decision fails in the handler.
func TestE1UnknownDecisionAndWrongFieldsAreRefused(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, _ := e1Env(t, store)
	p.members = p.members[:1]
	key := FileKey("pkg", "export/chat-a")
	var route, target, unknownFile, notStored, party, kind *outcome
	env.RegisterDelayedCallback(func() {
		party = sendUpdate(t, env, MetadataDecisionUpdate, "u5", MetadataDecision{DecisionID: "d5", FileKey: key, Revision: 1,
			Corrections: []FieldCorrection{{Field: "source_party", Value: json.RawMessage(`"unresolved"`)}}})
		kind = sendUpdate(t, env, MetadataDecisionUpdate, "u6", MetadataDecision{DecisionID: "d6", FileKey: key, Revision: 1,
			Corrections: []FieldCorrection{{Field: "source_type", Value: json.RawMessage(`"first_party_messaging"`)}}})
		route = sendUpdate(t, env, MetadataDecisionUpdate, "u1", MetadataDecision{DecisionID: "d1", FileKey: key, Revision: 1, ApprovedFields: []string{"route"}})
		target = sendUpdate(t, env, MetadataDecisionUpdate, "u2", MetadataDecision{DecisionID: "d2", FileKey: key, Revision: 1,
			Corrections: []FieldCorrection{{Field: "device_holder", Value: json.RawMessage(`"Matt Salem"`), Target: "+15551234567"}}})
		unknownFile = sendUpdate(t, env, MetadataDecisionUpdate, "u3", MetadataDecision{DecisionID: "d3", FileKey: "fnope", Revision: 1})
		notStored = sendUpdate(t, env, MetadataDecisionUpdate, "u4", MetadataDecision{DecisionID: "d4", FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}})
	}, time.Hour)
	env.RegisterDelayedCallback(func() { env.SignalWorkflow(CancelRequestSignal, map[string]any{"reason": "test over"}) }, 2*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	if errorType(route.rejected) != "ReviewFieldNotAllowed" || errorType(target.rejected) != "ReviewFieldNotAllowed" || errorType(unknownFile.rejected) != "ReviewUnknownFile" {
		t.Fatalf("validator: route=%v target=%v unknown=%v", route.rejected, target.rejected, unknownFile.rejected)
	}
	if errorType(party.rejected) != "ReviewFieldNotAllowed" || errorType(kind.rejected) != "ReviewFieldNotAllowed" {
		t.Fatalf("value lists: party=%v kind=%v", party.rejected, kind.rejected)
	}
	if !notStored.accepted || errorType(notStored.err) != "ReviewDecisionNotFound" {
		t.Fatalf("unstored decision: %+v", notStored)
	}
	if final.State != StateCancelled || final.Members[0].Stage != StageCancelled {
		t.Fatalf("cancel_request did not end the run: %+v", final)
	}
	// The receipt table only allows the four legacy states, so a cancelled run is journaled as failed, named.
	if len(p.receipts) != 1 || p.receipts[0].State != StateFailed || !strings.HasPrefix(p.receipts[0].Error, "cancelled") {
		t.Fatalf("cancelled receipt = %+v", p.receipts)
	}
}

// TestLegacyRunsKeepTheLegacyPath proves the version marker: a run that replays without the E1 marker never calls
// the E1 Activities and never pauses.
func TestLegacyRunsKeepTheLegacyPath(t *testing.T) {
	p := mixedPipeline()
	out, err, _ := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	for _, m := range out.Members {
		if m.Stage != "" || m.FileKey != "" || m.Pause != "" {
			t.Fatalf("legacy member carries E1 state: %+v", m)
		}
	}
}
