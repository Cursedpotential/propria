package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-24 (ported from the unfinished aichat-p2 checkpoint, domain cases dropped).
// Owner decision (Matt Salem 2026-11-23/24): AI chats have no metadata step; the chunk approval (P2) is their one
// review stop and is also the commit. These tests drive PackageProcessWorkflow past and before the
// aiChatP2OnlyChangeID marker in the Temporal test suite (no live Temporal); the Activities are the e1Env stand-ins.

import (
	"context"
	"encoding/json"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/stretchr/testify/mock"
	"go.temporal.io/sdk/activity"
)

// TestAIChatSkipsP1AndStopsOnlyAtP2: both AI-chat files record their P1 proposal and go straight to a chunk plan with
// no P1 decision; a P1 decision is refused; Matt's P2 approve publishes the file with no commit pause; a test-client
// approve publishes nothing.
func TestAIChatSkipsP1AndStopsOnlyAtP2(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, calls := e1EnvOpts(t, store, e1Options{p2Only: true, sourceType: sourceTypeAIChat})
	const workflowID = "default-test-workflow-id"
	keyA, keyB := FileKey("pkg", "export/chat-a"), FileKey("pkg", "export/chat-b")
	var at1h, at3h PendingReviews
	var progress1h Progress
	var p1, approveA, approveB, lateCommit *outcome

	env.RegisterDelayedCallback(func() {
		at1h, progress1h = pendingNow(t, env), progressNow(t, env)
		body := MetadataDecision{DecisionID: "d-p1", FileKey: keyA, Revision: 1, ApprovedFields: []string{"source_type"}}
		store.put(t, workflowID, "metadata", keyA, 1, "owner", body)
		p1 = sendUpdate(t, env, MetadataDecisionUpdate, "u-p1", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-a-p2", FileKey: keyA, PlanRevision: 1, Approve: true}
		store.put(t, workflowID, "chunks", keyA, 1, "owner", body)
		approveA = sendUpdate(t, env, ChunkDecisionUpdate, "u-a-p2", body)
	}, 2*time.Hour)
	env.RegisterDelayedCallback(func() {
		// A is done; only B still waits, at P2. A commit decision for A finds no commit pause.
		at3h = pendingNow(t, env)
		body := CommitDecision{DecisionID: "d-a-commit", FileKey: keyA, Revision: 1, Commit: true}
		store.put(t, workflowID, "commit", keyA, 1, "owner", body)
		lateCommit = sendUpdate(t, env, CommitDecisionUpdate, "u-a-commit", body)
	}, 3*time.Hour)
	env.RegisterDelayedCallback(func() {
		bodyB := ChunkDecision{DecisionID: "d-b-p2", FileKey: keyB, PlanRevision: 1, Approve: true}
		store.put(t, workflowID, "chunks", keyB, 1, "test_client", bodyB)
		approveB = sendUpdate(t, env, ChunkDecisionUpdate, "u-b-p2", bodyB)
	}, 4*time.Hour)

	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}

	// At 1h both files wait at P2 and nothing waits at P1.
	if len(at1h.Reviews) != 2 {
		t.Fatalf("pending at 1h = %+v", at1h)
	}
	for _, review := range at1h.Reviews {
		if review.Pause != PauseChunks || review.Proposal != nil || review.Revision != 1 {
			t.Fatalf("AI chat waits at %s, want only P2: %+v", review.Pause, review)
		}
	}
	for _, m := range progress1h.Members {
		if !m.P1Skipped || m.MetadataProposal == nil || len(m.MetadataProposal.Fields) == 0 || m.Stage != StageAwaitingChunks ||
			!strings.Contains(m.StageNote, "P1 skipped") {
			t.Fatalf("AI chat at P2 without its recorded metadata: %+v", m)
		}
	}
	// The chunk plan was asked with no P1 decision (chunk:<file>:<metadata decision>:<rechunk decision>).
	if calls.count("chunk:"+keyA+"::") != 1 || calls.count("chunk:"+keyB+"::") != 1 {
		t.Fatalf("chunk plan not asked without a P1 decision: %v", calls.names)
	}
	if p1.rejected == nil || errorType(p1.rejected) != "ReviewNotWaiting" {
		t.Fatalf("a P1 decision on an AI chat: %+v", p1)
	}
	if approveA.err != nil || approveA.result.Outcome != "released" || approveA.result.NextStage != StagePublishing {
		t.Fatalf("P2 approve for A: %+v", approveA)
	}
	if approveB.err != nil || approveB.result.ActorKind != "test_client" {
		t.Fatalf("P2 approve for B: %+v", approveB)
	}
	// No commit pause: after A's P2 approve only B waits (at P2), and a commit decision for A finds nothing to commit.
	if len(at3h.Reviews) != 1 || at3h.Reviews[0].FileKey != keyB || at3h.Reviews[0].Pause != PauseChunks {
		t.Fatalf("pending after A's P2 approve = %+v", at3h)
	}
	if lateCommit.rejected == nil || errorType(lateCommit.rejected) != "ReviewNotWaiting" {
		t.Fatalf("commit after an AI chat's P2 approve: %+v", lateCommit)
	}
	a, b := final.Members[0], final.Members[1]
	if a.OutputState != OutputCurrent || a.CommittedBy != "d-a-p2" || a.Stage != StageBrainStagesOff || len(a.Decisions) != 1 || a.Decisions[0] != "d-a-p2" {
		t.Fatalf("A after Matt's P2 approve = %+v", a)
	}
	if b.OutputState != OutputTestNoPublish {
		t.Fatalf("B after a test-client P2 approve = %+v", b)
	}
	if len(p.enriched) != 1 || p.enriched[0].OccurrenceID != "occ-chat-a" {
		t.Fatalf("published = %+v", p.enriched)
	}
}

// TestNonChatFileStillStopsAtP1AndCommit: on a run past the marker, a file that is not an AI chat keeps P1 and the
// commit pause.
func TestNonChatFileStillStopsAtP1AndCommit(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, _ := e1EnvOpts(t, store, e1Options{p2Only: true, sourceType: "messaging"})
	p.members = p.members[:1]
	p.chunkUnsupported = true
	const workflowID = "default-test-workflow-id"
	key := FileKey("pkg", "export/chat-a")
	var at1h, at3h PendingReviews
	env.RegisterDelayedCallback(func() {
		at1h = pendingNow(t, env)
		body := MetadataDecision{DecisionID: "d-p1", FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}}
		store.put(t, workflowID, "metadata", key, 1, "owner", body)
		sendUpdate(t, env, MetadataDecisionUpdate, "u-p1", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		at3h = pendingNow(t, env)
		body := CommitDecision{DecisionID: "d-commit", FileKey: key, Revision: 1, Commit: true}
		store.put(t, workflowID, "commit", key, 1, "owner", body)
		sendUpdate(t, env, CommitDecisionUpdate, "u-commit", body)
	}, 3*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	if len(at1h.Reviews) != 1 || at1h.Reviews[0].Pause != PauseMetadata || at1h.Reviews[0].Proposal == nil {
		t.Fatalf("a messaging file does not stop at P1: %+v", at1h)
	}
	if len(at3h.Reviews) != 1 || at3h.Reviews[0].Pause != PauseCommit {
		t.Fatalf("a messaging file does not stop at the commit pause: %+v", at3h)
	}
	m := final.Members[0]
	if m.P1Skipped || m.CommittedBy != "d-commit" || m.OutputState != OutputCurrent || m.Stage != StageCommitted {
		t.Fatalf("messaging file = %+v", m)
	}
}

// TestAIChatApproveWithCorrectionsReachesTheBrainPlan: a P2 approve carrying a speaker, a route label and a relevance
// mark is written into a new plan revision first and then released with no second wait, and the Brain stages read
// that rewritten plan, so the leave_behind reaches the Brain step (the rewritesPlan fix).
func TestAIChatApproveWithCorrectionsReachesTheBrainPlan(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, calls := e1EnvOpts(t, store, e1Options{p2Only: true, brainStages: true, sourceType: sourceTypeAIChat})
	p.members = p.members[:1]
	const workflowID = "default-test-workflow-id"
	key := FileKey("pkg", "export/chat-a")
	var mu sync.Mutex
	var documents []BrainStageRequest
	env.RegisterActivityWithOptions(func(_ context.Context, in BrainStageRequest) (BrainDocumentsReceipt, error) {
		mu.Lock()
		defer mu.Unlock()
		documents = append(documents, in)
		return BrainDocumentsReceipt{ChunkCount: 3, SubmittedCount: 2, LeftBehindCount: 1, Documents: [][]string{{"chunk-1", "source_document:1"}}}, nil
	}, activity.RegisterOptions{Name: BrainDocumentsActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in BrainStageRequest) (HeldCandidateBatch, error) {
		return HeldCandidateBatch{BatchKey: "brainbatch:" + in.FileKey, CandidateCount: 2, DocumentCount: 1}, nil
	}, activity.RegisterOptions{Name: HeldCandidatesActivityName})
	var approve *outcome
	var atP3 PendingReviews
	var progressAtP3 Progress
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2", FileKey: key, PlanRevision: 1, Approve: true,
			Corrections: []ChunkCorrection{
				{Kind: "speaker", Target: "turn:3", Value: json.RawMessage(`"Matt Salem"`), Scope: "item"},
				{Kind: "route_label", Target: "conversation:c-3", Value: json.RawMessage(`"leave_behind"`), Scope: "item"},
			},
			Relevance: []TargetRelevance{{Target: "chunk:chk_1", Value: "irrelevant"}}}
		store.put(t, workflowID, "chunks", key, 1, "owner", body)
		approve = sendUpdate(t, env, ChunkDecisionUpdate, "u-p2", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		atP3, progressAtP3 = pendingNow(t, env), progressNow(t, env)
		env.SignalWorkflow(CancelRequestSignal, map[string]any{"reason": "test over"})
	}, 3*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if approve.err != nil || approve.result.Outcome != "rechunk_then_release" || approve.result.NextStage != StageChunking {
		t.Fatalf("approve with corrections: %+v", approve)
	}
	if calls.count("chunk:"+key+"::d-p2") != 1 {
		t.Fatalf("the corrections were not written into a new plan revision: %v", calls.names)
	}
	if len(documents) != 1 || documents[0].PlanRef != "plan:"+key+":d-p2" {
		t.Fatalf("the Brain step did not read the rewritten plan: %+v", documents)
	}
	if len(atP3.Reviews) != 1 || atP3.Reviews[0].Pause != PauseCandidates {
		t.Fatalf("after P2 the file must go straight to the Brain and P3: %+v", atP3)
	}
	m := progressAtP3.Members[0]
	if m.CommittedBy != "d-p2" || m.OutputState != OutputCurrent || m.BrainDocuments == nil || m.BrainDocuments.LeftBehindCount != 1 {
		t.Fatalf("file at P3 = %+v", m)
	}
	if len(p.enriched) != 1 {
		t.Fatalf("published %d time(s), want once", len(p.enriched))
	}
}

// TestAIChatApproveWithARefusedCorrectionWaitsAgain: when the plan step refuses one of the corrections an approve
// carried (RefusedCorrections), the plan waits at P2 again with a note, and a plain approve then publishes it.
func TestAIChatApproveWithARefusedCorrectionWaitsAgain(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, _ := e1EnvOpts(t, store, e1Options{p2Only: true, sourceType: sourceTypeAIChat})
	p.members = p.members[:1]
	env.OnActivity(ChunkPlanActivityName, mock.Anything, mock.Anything).Return(func(_ context.Context, in ChunkPlanRequest) (ChunkPlan, error) {
		plan := ChunkPlan{PlanRef: "plan:" + in.RechunkDecisionID, ChunkCount: 2, SegmentCount: 1, PlanRevision: 1, PlanDigest: "digest"}
		if in.RechunkDecisionID != "" {
			plan.RefusedCorrections = 1
		}
		return plan, nil
	})
	const workflowID = "default-test-workflow-id"
	key := FileKey("pkg", "export/chat-a")
	var at2h PendingReviews
	var progress2h Progress
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2", FileKey: key, PlanRevision: 1, Approve: true,
			Corrections: []ChunkCorrection{{Kind: "speaker", Target: "turn:gone", Value: json.RawMessage(`"Matt Salem"`), Scope: "item"}}}
		store.put(t, workflowID, "chunks", key, 1, "owner", body)
		sendUpdate(t, env, ChunkDecisionUpdate, "u-p2", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		at2h, progress2h = pendingNow(t, env), progressNow(t, env)
		body := ChunkDecision{DecisionID: "d-p2-again", FileKey: key, PlanRevision: 2, Approve: true}
		store.put(t, workflowID, "chunks", key, 2, "owner", body)
		sendUpdate(t, env, ChunkDecisionUpdate, "u-p2-again", body)
	}, 2*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	if len(at2h.Reviews) != 1 || at2h.Reviews[0].Pause != PauseChunks || at2h.Reviews[0].Revision != 2 ||
		!strings.Contains(progress2h.Members[0].StageNote, "refused") {
		t.Fatalf("a refused correction must leave the plan at P2: %+v %+v", at2h, progress2h.Members[0])
	}
	if m := final.Members[0]; m.CommittedBy != "d-p2-again" || m.OutputState != OutputCurrent {
		t.Fatalf("final = %+v", m)
	}
}

// TestRunBeforeTheMarkerKeepsTheOldPath: a run that replays from before aiChatP2OnlyChangeID (the in-flight runs)
// keeps P1 and the commit pause for its AI chats, and an approve with a route-label correction is released as
// before, with no re-chunk.
func TestRunBeforeTheMarkerKeepsTheOldPath(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, calls := e1Env(t, store)
	p.members = p.members[:1]
	const workflowID = "default-test-workflow-id"
	key := FileKey("pkg", "export/chat-a")
	var at1h, at3h PendingReviews
	var approve *outcome
	env.RegisterDelayedCallback(func() {
		at1h = pendingNow(t, env)
		body := MetadataDecision{DecisionID: "d-p1", FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}}
		store.put(t, workflowID, "metadata", key, 1, "owner", body)
		sendUpdate(t, env, MetadataDecisionUpdate, "u-p1", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2", FileKey: key, PlanRevision: 1, Approve: true,
			Corrections: []ChunkCorrection{{Kind: "route_label", Target: "conversation:c-3", Value: json.RawMessage(`"leave_behind"`), Scope: "item"}}}
		store.put(t, workflowID, "chunks", key, 1, "owner", body)
		approve = sendUpdate(t, env, ChunkDecisionUpdate, "u-p2", body)
	}, 2*time.Hour)
	env.RegisterDelayedCallback(func() {
		at3h = pendingNow(t, env)
		env.SignalWorkflow(CancelRequestSignal, map[string]any{"reason": "test over"})
	}, 3*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if len(at1h.Reviews) != 1 || at1h.Reviews[0].Pause != PauseMetadata {
		t.Fatalf("an AI chat on an older run must stop at P1: %+v", at1h)
	}
	if approve.err != nil || approve.result.Outcome != "released" || approve.result.NextStage != StageAwaitingCommit {
		t.Fatalf("approve on an older run: %+v", approve)
	}
	if calls.count("chunk:"+key+":d-p1:d-p2") != 0 {
		t.Fatalf("an older run re-chunked: %v", calls.names)
	}
	if len(at3h.Reviews) != 1 || at3h.Reviews[0].Pause != PauseCommit {
		t.Fatalf("an AI chat on an older run must stop at the commit pause: %+v", at3h)
	}
}
