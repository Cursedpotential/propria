// Byline: Codex · GPT-5 · 2026-10-05 (single-case operating contract)
package proffer

// The Python worker's task queue and the Activity options the workflows use for Python Activities on it.
//
// The conversation-chunk stage that cut, embedded and wrote human conversation chunks and call-log entries into the
// Weaviate collection was removed 2026-11-25 (owner 2026-11-24: Weaviate is dead; vectors live in SurrealDB). Its
// version marker is still read by ProfferWorkflow so histories recorded with it keep replaying their marker.
//
// Byline: Claude Code · Sonnet 5.5 · 2026-10-02; Claude Code · Opus 5.5 · 2026-11-25 (chunk stage removed)

import (
	"time"

	"go.temporal.io/sdk/workflow"
)

const (
	// contextChunksChangeID is the retired conversation-chunk stage's version marker; ProfferWorkflow reads it and
	// runs nothing behind it.
	contextChunksChangeID = "proffer-conversation-chunks-v1"
	contextChunksVersion  = workflow.Version(1)

	// ContextChunksTaskQueue is the Python worker's queue (server/temporal/worker.py, TASK_QUEUE_DEFAULT).
	ContextChunksTaskQueue = "evidence-pipeline"
)

func chunkActivityOptions(startToClose time.Duration) workflow.ActivityOptions {
	return workflow.ActivityOptions{
		TaskQueue: ContextChunksTaskQueue,
		// The Python worker is its own process; a deploy or restart must not fail a run, so a long queue wait.
		ScheduleToStartTimeout: 30 * time.Minute,
		StartToCloseTimeout:    startToClose,
		// The Activities heartbeat while they work; a silent worker is a dead worker.
		HeartbeatTimeout: 5 * time.Minute,
		RetryPolicy:      retryPolicy(30*time.Second, 3),
	}
}
