package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates). Owner 2026-11-16 11:13–11:16: "final commit to stores
// stops at me"; "Everything is viewable as it processes"; "reject should be restartable if its conditions are
// corrected". These tests drive the commit pause, reject and restart_stage in the Temporal test suite (no live
// Temporal); the Activities are the e1Env stand-ins.

import (
	"testing"
	"time"
)

// TestGatesRejectAndRestartEveryPause rejects one AI-chat file at P1, P2 and the commit pause in turn, restarts it
// each time, and ends with a commit by the test client, which publishes nothing. Along the way: a restart that names
// a stage the rejection does not allow is refused; a decision against the pre-restart revision is stale; nothing is
// published before a commit; a restart is listed as restartable, not as a review.
func TestGatesRejectAndRestartEveryPause(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, calls := e1Env(t, store)
	p.members = p.members[:1]
	const workflowID = "default-test-workflow-id"
	key := FileKey("pkg", "export/chat-a")
	approve := []string{"source_type"}
	var p1Reject, badStage, restart1, staleP1, p1Approve, p2Reject, restart2, p2Approve, commitReject, restart3, p2Again, commitTest *outcome
	var notRejected *outcome
	var afterP1Reject, afterRestart1, afterCommitReject PendingReviews
	var progressRejected Progress

	put := func(pause string, revision int, kind string, body any) {
		store.put(t, workflowID, pause, key, revision, kind, body)
	}
	env.RegisterDelayedCallback(func() {
		notRejected = sendUpdate(t, env, RestartStageUpdate, "r-early", RestartRequest{RequestID: "r-early", FileKey: key, RequestedBy: "keycloak-sa:agent"})
		body := MetadataDecision{DecisionID: "d-p1-reject", FileKey: key, Revision: 1, Reject: true, Reason: "wrong device holder source"}
		put("metadata", 1, "owner", body)
		p1Reject = sendUpdate(t, env, MetadataDecisionUpdate, "u-p1-reject", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		afterP1Reject, progressRejected = pendingNow(t, env), progressNow(t, env)
		badStage = sendUpdate(t, env, RestartStageUpdate, "r-bad", RestartRequest{RequestID: "r-bad", FileKey: key, Stage: RestartChunks})
		restart1 = sendUpdate(t, env, RestartStageUpdate, "r-1", RestartRequest{RequestID: "r-1", FileKey: key, RequestedBy: "keycloak-sa:agent", Reason: "fixed"})
	}, 2*time.Hour)
	env.RegisterDelayedCallback(func() {
		afterRestart1 = pendingNow(t, env)
		staleP1 = sendUpdate(t, env, MetadataDecisionUpdate, "u-stale", MetadataDecision{DecisionID: "d-stale", FileKey: key, Revision: 1, ApprovedFields: approve})
		body := MetadataDecision{DecisionID: "d-p1-approve", FileKey: key, Revision: 2, ApprovedFields: approve}
		put("metadata", 2, "owner", body)
		p1Approve = sendUpdate(t, env, MetadataDecisionUpdate, "u-p1-approve", body)
	}, 3*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2-reject", FileKey: key, PlanRevision: 1, Reject: true, Reason: "chunks split mid-thought"}
		put("chunks", 1, "owner", body)
		p2Reject = sendUpdate(t, env, ChunkDecisionUpdate, "u-p2-reject", body)
	}, 4*time.Hour)
	env.RegisterDelayedCallback(func() {
		restart2 = sendUpdate(t, env, RestartStageUpdate, "r-2", RestartRequest{RequestID: "r-2", FileKey: key, RequestedBy: "matt"})
	}, 5*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2-approve", FileKey: key, PlanRevision: 2, Approve: true}
		put("chunks", 2, "owner", body)
		p2Approve = sendUpdate(t, env, ChunkDecisionUpdate, "u-p2-approve", body)
	}, 6*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := CommitDecision{DecisionID: "d-commit-reject", FileKey: key, Revision: 1, Reject: true, Reason: "dates look off"}
		put("commit", 1, "owner", body)
		commitReject = sendUpdate(t, env, CommitDecisionUpdate, "u-commit-reject", body)
	}, 7*time.Hour)
	env.RegisterDelayedCallback(func() {
		afterCommitReject = pendingNow(t, env)
		restart3 = sendUpdate(t, env, RestartStageUpdate, "r-3", RestartRequest{RequestID: "r-3", FileKey: key, RequestedBy: "keycloak-sa:agent"})
	}, 8*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2-again", FileKey: key, PlanRevision: 3, Approve: true}
		put("chunks", 3, "owner", body)
		p2Again = sendUpdate(t, env, ChunkDecisionUpdate, "u-p2-again", body)
	}, 9*time.Hour)
	env.RegisterDelayedCallback(func() {
		body := CommitDecision{DecisionID: "d-commit-test", FileKey: key, Revision: 2, Commit: true}
		put("commit", 2, "test_client", body)
		commitTest = sendUpdate(t, env, CommitDecisionUpdate, "u-commit-test", body)
	}, 10*time.Hour)

	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	if errorType(notRejected.rejected) != "ReviewNotRejected" {
		t.Fatalf("restart of a file that is not rejected: %+v", notRejected)
	}
	if p1Reject.err != nil || p1Reject.result.Outcome != "rejected" || p1Reject.result.NextStage != StageRejected {
		t.Fatalf("P1 reject: %+v", p1Reject)
	}
	if len(afterP1Reject.Reviews) != 0 || len(afterP1Reject.Restartable) != 1 || afterP1Reject.Restartable[0].RejectedPause != PauseMetadata ||
		afterP1Reject.Restartable[0].DefaultStage != RestartMetadata || afterP1Reject.Restartable[0].DecisionID != "d-p1-reject" {
		t.Fatalf("pending after P1 reject = %+v", afterP1Reject)
	}
	if m := progressRejected.Members[0]; m.Stage != StageRejected || m.OutputState != OutputDraft || m.GenerationID == "" {
		t.Fatalf("rejected file's drafts: %+v", m)
	}
	if errorType(badStage.rejected) != "ReviewRestartStageNotAllowed" {
		t.Fatalf("restart at chunks after a P1 reject: %+v", badStage)
	}
	if restart1.err != nil || restart1.result.Outcome != "restarting" {
		t.Fatalf("restart 1: %+v", restart1)
	}
	if review, ok := reviewFor(afterRestart1, key); !ok || review.Pause != PauseMetadata || review.Revision != 2 {
		t.Fatalf("after restart 1 = %+v", afterRestart1)
	}
	if errorType(staleP1.rejected) != "ReviewStale" || p1Approve.err != nil {
		t.Fatalf("stale=%+v approve=%+v", staleP1, p1Approve)
	}
	if p2Reject.err != nil || p2Reject.result.Outcome != "rejected" || restart2.err != nil || p2Approve.err != nil || p2Approve.result.NextStage != StageAwaitingCommit {
		t.Fatalf("P2 reject/restart/approve: %+v %+v %+v", p2Reject, restart2, p2Approve)
	}
	if commitReject.err != nil || commitReject.result.Outcome != "rejected" {
		t.Fatalf("commit reject: %+v", commitReject)
	}
	if len(afterCommitReject.Restartable) != 1 || afterCommitReject.Restartable[0].DefaultStage != RestartChunks {
		t.Fatalf("a chunked file rejected at commit restarts at chunks by default: %+v", afterCommitReject)
	}
	if restart3.err != nil || restart3.result.Outcome != "restarting" || p2Again.err != nil || commitTest.err != nil || commitTest.result.ActorKind != "test_client" {
		t.Fatalf("restart 3 / P2 / test commit: %+v %+v %+v", restart3, p2Again, commitTest)
	}
	m := final.Members[0]
	if m.Stage != StageBrainStagesOff || m.OutputState != OutputTestNoPublish || m.CommittedBy != "" || len(m.Restarts) != 3 {
		t.Fatalf("final member = %+v", m)
	}
	if len(p.enriched) != 0 {
		t.Fatalf("a test-client commit published: %+v", p.enriched)
	}
	// Three chunk plans: after the P1 restart, after restart 2 (P2) and after restart 3 (commit, default chunks).
	if calls.count("chunk:") != 3 {
		t.Fatalf("chunk plans = %v", calls.names)
	}
}

// TestGatesUnchunkedFileGoesFromP1ToCommit runs a file whose source type the chunk plan refuses (SMS today): it skips
// P2 with a visible note, waits at the commit pause, and Matt's commit publishes it with his decision ID.
func TestGatesUnchunkedFileGoesFromP1ToCommit(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, _ := e1Env(t, store)
	p.members = p.members[:1]
	p.chunkUnsupported = true
	const workflowID = "default-test-workflow-id"
	key := FileKey("pkg", "export/chat-a")
	var atCommit PendingReviews
	var commit *outcome
	env.RegisterDelayedCallback(func() {
		body := MetadataDecision{DecisionID: "d-p1", FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}}
		store.put(t, workflowID, "metadata", key, 1, "owner", body)
		sendUpdate(t, env, MetadataDecisionUpdate, "u-p1", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		atCommit = pendingNow(t, env)
		body := CommitDecision{DecisionID: "d-commit", FileKey: key, Revision: 1, Commit: true, Relevance: "relevant"}
		store.put(t, workflowID, "commit", key, 1, "owner", body)
		commit = sendUpdate(t, env, CommitDecisionUpdate, "u-commit", body)
	}, 2*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final Progress
	if err := env.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	if review, ok := reviewFor(atCommit, key); !ok || review.Pause != PauseCommit {
		t.Fatalf("unchunked file did not reach the commit pause: %+v", atCommit)
	}
	if commit.err != nil {
		t.Fatal(commit.err)
	}
	m := final.Members[0]
	if m.OutputState != OutputCurrent || m.CommittedBy != "d-commit" || m.StageNote == "" || m.Relevance != "relevant" || len(p.enriched) != 1 {
		t.Fatalf("final = %+v enriched=%+v", m, p.enriched)
	}
}

// TestGatesCommitValidatorRefusesBadShapes checks the commit validator: neither or both of commit and reject, a stale
// revision, and a commit for a file that is not at the commit pause.
func TestGatesCommitValidatorRefusesBadShapes(t *testing.T) {
	store := &reviewStore{decisions: map[string]StoredDecision{}}
	env, p, _ := e1Env(t, store)
	p.members = p.members[:1]
	key := FileKey("pkg", "export/chat-a")
	var early, neither, both, stale *outcome
	env.RegisterDelayedCallback(func() {
		early = sendUpdate(t, env, CommitDecisionUpdate, "c0", CommitDecision{DecisionID: "c0", FileKey: key, Revision: 0, Commit: true})
		body := MetadataDecision{DecisionID: "d-p1", FileKey: key, Revision: 1, ApprovedFields: []string{"source_type"}}
		store.put(t, "default-test-workflow-id", "metadata", key, 1, "owner", body)
		sendUpdate(t, env, MetadataDecisionUpdate, "u-p1", body)
	}, time.Hour)
	env.RegisterDelayedCallback(func() {
		body := ChunkDecision{DecisionID: "d-p2", FileKey: key, PlanRevision: 1, Approve: true}
		store.put(t, "default-test-workflow-id", "chunks", key, 1, "owner", body)
		sendUpdate(t, env, ChunkDecisionUpdate, "u-p2", body)
	}, 2*time.Hour)
	env.RegisterDelayedCallback(func() {
		neither = sendUpdate(t, env, CommitDecisionUpdate, "c1", CommitDecision{DecisionID: "c1", FileKey: key, Revision: 1})
		both = sendUpdate(t, env, CommitDecisionUpdate, "c2", CommitDecision{DecisionID: "c2", FileKey: key, Revision: 1, Commit: true, Reject: true})
		stale = sendUpdate(t, env, CommitDecisionUpdate, "c3", CommitDecision{DecisionID: "c3", FileKey: key, Revision: 7, Commit: true})
	}, 3*time.Hour)
	env.RegisterDelayedCallback(func() { env.SignalWorkflow(CancelRequestSignal, map[string]any{"reason": "test over"}) }, 4*time.Hour)
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if errorType(early.rejected) != "ReviewNotWaiting" || errorType(neither.rejected) != "ReviewDecisionInvalid" ||
		errorType(both.rejected) != "ReviewDecisionInvalid" || errorType(stale.rejected) != "ReviewStale" {
		t.Fatalf("early=%v neither=%v both=%v stale=%v", early.rejected, neither.rejected, both.rejected, stale.rejected)
	}
	if len(p.enriched) != 0 {
		t.Fatalf("published without a commit: %+v", p.enriched)
	}
}
