// Package superindex holds the Go workflows that run Activities on the Intake Python queue ("superindex"): unit
// workspaces, container and placement workflows, SBV and DuckDB context, Synapse context and the native ChatGPT export.
//
// The Super Index cycle (SuperIndexCycleWorkflow, its Temporal Schedule and the superindex-schedule command) was
// removed 2026-11-25: the Superindex is dead (owner 2026-11-17), its Python worker was removed from Intake, and its
// publish and image-publish stages wrote the dead vector store (owner 2026-11-24; see docs/DEAD-PIVOTED.md).
//
// Byline: Claude Code · Sonnet 5.5 · 2026-10-02; Claude Code · Opus 5.5 · 2026-11-25 (cycle removed)
package superindex

import "time"

const (
	// TaskQueue is the Intake Python worker's queue.
	TaskQueue = "superindex"

	// PythonScheduleToStart is how long an Activity may wait for a Python worker before it fails. With no worker
	// polling the queue the failure reads "no worker polling superindex" instead of hanging.
	PythonScheduleToStart = 10 * time.Minute
)
