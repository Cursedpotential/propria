package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task brainwire, MVP Phase 2). With the Brain stages pinned on, an AI-chat
// file goes P1, P2, commit, S3c, S4, P3 and then parks at awaiting_analysis_publish: S5 (the Analysis write, Phase 5)
// is never scheduled. S3c and S4 get the file's exact source pins and the approved plan's store revision and digest.
// The Activities are stand-ins; the review store is the in-memory map of workflow_reviews_test.go.

import (
	"context"
	"encoding/json"
	"sync"
	"testing"
	"time"

	"github.com/stretchr/testify/mock"
	"go.temporal.io/sdk/activity"
)

func (s *reviewStore) putBatch(t *testing.T, workflowID, batchKey string, revision int, payload CandidateDecision) {
	t.Helper()
	raw, err := json.Marshal(payload)
	if err != nil {
		t.Fatal(err)
	}
	key := batchKey
	s.mu.Lock()
	defer s.mu.Unlock()
	s.decisions[payload.DecisionID] = StoredDecision{DecisionID: payload.DecisionID, WorkflowID: workflowID, Pause: "candidates", BatchKey: &key,
		Revision: revision, ActorSubject: "matt-salem", ActorKind: "owner", StoredAt: "2026-11-22T05:00:00Z", Payload: raw}
}

func TestBrainStagesCarryPinsAndParkBeforeS5(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, _, _ := e1EnvWith(t, store, true)
	const workflowID = "default-test-workflow-id"
	keys := []string{FileKey("pkg", "export/chat-a"), FileKey("pkg", "export/chat-b")}

	var mu sync.Mutex
	var documents, held []BrainStageRequest
	s5Calls := 0
	env.RegisterActivityWithOptions(func(_ context.Context, in BrainStageRequest) (BrainDocumentsReceipt, error) {
		mu.Lock()
		defer mu.Unlock()
		documents = append(documents, in)
		return BrainDocumentsReceipt{ChunkCount: 3, SubmittedCount: 2, UnsentNoSourceTime: 1, HeldCount: 4, SubmissionDigest: "sub:" + in.FileKey,
			Documents: [][]string{{"chunk-1", "source_document:1" + in.FileKey}, {"chunk-2", "source_document:2" + in.FileKey}}}, nil
	}, activity.RegisterOptions{Name: BrainDocumentsActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in BrainStageRequest) (HeldCandidateBatch, error) {
		mu.Lock()
		defer mu.Unlock()
		held = append(held, in)
		return HeldCandidateBatch{BatchKey: "brainbatch:" + in.FileKey, CandidateCount: 4, DocumentCount: 2}, nil
	}, activity.RegisterOptions{Name: HeldCandidatesActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in BrainStageRequest) error {
		mu.Lock()
		defer mu.Unlock()
		s5Calls++
		return nil
	}, activity.RegisterOptions{Name: CommitCandidatesActivityName})

	for i, key := range keys {
		offset := time.Duration(i) * time.Minute
		env.RegisterDelayedCallback(func() {
			body := MetadataDecision{DecisionID: "d-p1-" + key, FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}, Relevance: "relevant"}
			store.put(t, workflowID, "metadata", key, 1, "owner", body)
			sendUpdate(t, env, MetadataDecisionUpdate, "u-p1-"+key, body)
		}, time.Hour+offset)
		env.RegisterDelayedCallback(func() {
			body := ChunkDecision{DecisionID: "d-p2-" + key, FileKey: key, PlanRevision: 1, Approve: true}
			store.put(t, workflowID, "chunks", key, 1, "owner", body)
			sendUpdate(t, env, ChunkDecisionUpdate, "u-p2-"+key, body)
		}, 2*time.Hour+offset)
		env.RegisterDelayedCallback(func() {
			body := CommitDecision{DecisionID: "d-commit-" + key, FileKey: key, Revision: 1, Commit: true}
			store.put(t, workflowID, "commit", key, 1, "owner", body)
			sendUpdate(t, env, CommitDecisionUpdate, "u-commit-"+key, body)
		}, 3*time.Hour+offset)
	}
	var atP3 PendingReviews
	var progressAtP3 Progress
	var partial *outcome
	env.RegisterDelayedCallback(func() {
		atP3, progressAtP3 = pendingNow(t, env), progressNow(t, env)
		for i, key := range keys {
			// A partial decision: one candidate kept, one rejected, the rest stay held in the Brain.
			body := CandidateDecision{DecisionID: "d-p3-" + key, BatchKey: "brainbatch:" + key, Revision: 1, Ticked: []string{"candidate:1"}, Rejected: []string{"candidate:2"}}
			store.putBatch(t, workflowID, "brainbatch:"+key, 1, body)
			result := sendUpdate(t, env, CandidateDecisionUpdate, "u-p3-"+key, body)
			if i == 0 {
				partial = result
			}
		}
	}, 4*time.Hour)

	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}

	if len(documents) != 2 || len(held) != 2 {
		t.Fatalf("S3c calls %d, S4 calls %d", len(documents), len(held))
	}
	for _, in := range append(append([]BrainStageRequest(nil), documents...), held...) {
		if in.WorkflowID != workflowID || in.SourceType != "ai_chat" || in.PlanRevision != 1 || in.PlanDigest != "digest:"+in.FileKey ||
			in.OccurrenceID == "" || in.VersionID == "" || in.GenerationID == "" || in.PlanRef != "plan:"+in.FileKey+":" || in.PlatformStore != "propria/platform" {
			t.Fatalf("Brain stage request without its pins: %+v", in)
		}
	}
	if len(atP3.Reviews) != 2 {
		t.Fatalf("pending at P3 = %+v", atP3)
	}
	for _, review := range atP3.Reviews {
		if review.Pause != PauseCandidates || review.BatchKey != "brainbatch:"+review.FileKey || review.Revision != 1 {
			t.Fatalf("P3 review = %+v", review)
		}
	}
	for _, m := range progressAtP3.Members {
		if m.BatchKey != "brainbatch:"+m.FileKey || m.HeldCandidates != 4 || m.PlanStoreRevision != 1 || m.PlanDigest != "digest:"+m.FileKey ||
			m.BrainDocuments == nil || m.BrainDocuments.UnsentNoSourceTime != 1 || m.StageNote == "" {
			t.Fatalf("progress at P3 = %+v", m)
		}
	}
	if partial == nil || partial.err != nil || partial.result.Pause != PauseCandidates {
		t.Fatalf("partial P3 decision: %+v", partial)
	}
	// The decision's result carries the batch's durable record for the decision store.
	record := partial.result.BrainBatch
	if record == nil || record.BatchKey != "brainbatch:"+keys[0] || record.PlanDigest != "digest:"+keys[0] || record.PackageID != "pkg" ||
		len(record.Documents) != 2 || record.Documents[0][1] != "source_document:1"+keys[0] || record.UnsentNoSourceTime != 1 || record.CandidateCount != 4 {
		t.Fatalf("P3 batch record = %+v", record)
	}
	for _, in := range held {
		if len(in.Documents) != 2 || in.Documents[1][0] != "chunk-2" {
			t.Fatalf("S4 did not get S3c's recorded documents: %+v", in.Documents)
		}
	}
	if s5Calls != 0 {
		t.Fatalf("S5 was scheduled %d time(s); it waits for the Analysis write", s5Calls)
	}
	for _, m := range final.Members {
		if m.Stage != StageAwaitingAnalysisPublish || m.BatchKey == "" || m.Pause != "" {
			t.Fatalf("final member = %+v", m)
		}
		if got := m.Decisions; len(got) != 4 || got[3] != "d-p3-"+m.FileKey {
			t.Fatalf("decisions = %v", got)
		}
	}
}

func TestBrainStagesFailAPlanWithoutStorePins(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, _, _ := e1EnvWith(t, store, true)
	// A plan answered without its store pins (a chunk step older than this change): the run must not guess them.
	env.OnActivity(ChunkPlanActivityName, mock.Anything, mock.Anything).Return(ChunkPlan{PlanRef: "plan:x", ChunkCount: 1, SegmentCount: 1}, nil)
	const workflowID = "default-test-workflow-id"
	keys := []string{FileKey("pkg", "export/chat-a"), FileKey("pkg", "export/chat-b")}
	for _, key := range keys {
		env.RegisterDelayedCallback(func() {
			body := MetadataDecision{DecisionID: "d-p1-" + key, FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}}
			store.put(t, workflowID, "metadata", key, 1, "owner", body)
			sendUpdate(t, env, MetadataDecisionUpdate, "u-p1-"+key, body)
		}, time.Hour)
		env.RegisterDelayedCallback(func() {
			body := ChunkDecision{DecisionID: "d-p2-" + key, FileKey: key, PlanRevision: 1, Approve: true}
			store.put(t, workflowID, "chunks", key, 1, "owner", body)
			sendUpdate(t, env, ChunkDecisionUpdate, "u-p2-"+key, body)
		}, 2*time.Hour)
		env.RegisterDelayedCallback(func() {
			body := CommitDecision{DecisionID: "d-commit-" + key, FileKey: key, Revision: 1, Commit: true}
			store.put(t, workflowID, "commit", key, 1, "owner", body)
			sendUpdate(t, env, CommitDecisionUpdate, "u-commit-"+key, body)
		}, 3*time.Hour)
	}
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	for _, m := range final.Members {
		if m.Stage != StageFailed || m.StageError == "" {
			t.Fatalf("member without plan pins = %+v", m)
		}
	}
}
