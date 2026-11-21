package agent

// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild). The agent's three queue tools: list_queue and
// queue_status read; run_queue_now triggers the queue's schedule once (Matt 16:43, "on demand or 15 min"). Queueing,
// unqueueing and the on/off switch are Matt's actions only (Platform API, server/studio/queue.py): QueueSchedule has
// no pause, unpause, create, update or delete, so no tool can reach them.

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/Cursedpotential/probata/engine/studioproposal"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/api/serviceerror"
	"go.temporal.io/sdk/client"
)

// QueueSchedule is everything the agent may do with the queue's schedule: read it and trigger one run.
type QueueSchedule interface {
	// Describe reads the schedule (its switch, next and recent runs, the run going now).
	Describe(ctx context.Context) (*client.ScheduleDescription, error)
	// Trigger starts one run now, overlap SKIP, whether the switch is on or off.
	Trigger(ctx context.Context) error
}

// scheduleControl is QueueSchedule over a Temporal client's schedule handle for QueueScheduleID.
type scheduleControl struct {
	schedules client.ScheduleClient
}

// NewQueueSchedule returns the agent's QueueSchedule over the worker's Temporal client.
// Inputs: the client. Outputs: describe and trigger for QueueScheduleID only. Effects: none until called.
func NewQueueSchedule(temporalClient client.Client) QueueSchedule {
	return scheduleControl{schedules: temporalClient.ScheduleClient()}
}

// Describe reads the schedule. Effects: one DescribeSchedule.
func (s scheduleControl) Describe(ctx context.Context) (*client.ScheduleDescription, error) {
	return s.schedules.GetHandle(ctx, QueueScheduleID).Describe(ctx)
}

// Trigger starts one run of the schedule now with overlap SKIP. Effects: one PatchSchedule trigger.
func (s scheduleControl) Trigger(ctx context.Context) error {
	return s.schedules.GetHandle(ctx, QueueScheduleID).Trigger(ctx, client.ScheduleTriggerOptions{
		Overlap: enums.SCHEDULE_OVERLAP_POLICY_SKIP,
	})
}

// SwitchState is the queue switch as the agent reports it.
type SwitchState struct {
	Exists     bool        `json:"exists"`
	Enabled    bool        `json:"enabled"`
	Note       string      `json:"note,omitempty"`
	NextRuns   []time.Time `json:"next_runs,omitempty"`
	RecentRuns []string    `json:"recent_runs,omitempty"`
	Running    []string    `json:"running,omitempty"`
}

// switchState reads the schedule into a SwitchState; a schedule that does not exist yet is switched off.
func (t *Tools) switchState(ctx context.Context) (SwitchState, error) {
	if t.Schedule == nil {
		return SwitchState{}, errors.New("the queue schedule is not wired into this agent")
	}
	description, err := t.Schedule.Describe(ctx)
	if err != nil {
		var notFound *serviceerror.NotFound
		if errors.As(err, &notFound) {
			return SwitchState{}, nil
		}
		return SwitchState{}, fmt.Errorf("schedule read refused: %w", err)
	}
	state := SwitchState{Exists: true}
	if description.Schedule.State != nil {
		state.Enabled, state.Note = !description.Schedule.State.Paused, description.Schedule.State.Note
	}
	state.NextRuns = description.Info.NextActionTimes
	if len(state.NextRuns) > 3 {
		state.NextRuns = state.NextRuns[:3]
	}
	for _, action := range description.Info.RecentActions {
		if action.StartWorkflowResult != nil {
			state.RecentRuns = append(state.RecentRuns, action.StartWorkflowResult.WorkflowID)
		}
	}
	for _, running := range description.Info.RunningWorkflows {
		state.Running = append(state.Running, running.WorkflowID)
	}
	return state, nil
}

// listQueue is the list_queue tool.
func (t *Tools) listQueue() Tool {
	return Tool{
		name: "list_queue",
		description: "Lists the packages Matt adopted and queued for processing, in queue order. " +
			`Input: {}. Output: {"defined", "packages": [{"package_id", "container_id", "group_key", "kind", "processing_queued_by", "processing_queue_order", "processing_queued_at"}], "truncated", "step_budget_mb"}. ` +
			"Effects: one agent_tool_workflow running read_container_studio_membership (read only). Queueing and unqueueing are Matt's actions, never the agent's. " +
			"Pick it to say what is queued; use queue_status for what is running and what waits on Matt.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct{}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			return t.runTool(ctx, studioproposal.MembershipReadActivity, studioproposal.MembershipReadRequest{Read: studioproposal.MembershipReadQueue})
		},
	}
}

// queueStatus is the queue_status tool.
func (t *Tools) queueStatus() Tool {
	return Tool{
		name: "queue_status",
		description: "Reports the processing queue: the switch, the current batch, and each queued package's run (not started, running, waiting on Matt, failed, cancelled, or completed and about to leave the queue). " +
			`Input: {}. Output: {"switch": {"exists", "enabled", "note", "next_runs", "recent_runs", "running"}, "current_batch": {"workflow_id", "state", "batch"} or null, "waiting_on_matt": ["pkg_…"], "queue": {capacity, busy, entries: [{package_id, …, workflow_id, run_state, waiting, outcome}]}}. ` +
			"Effects: one schedule read, one progress query of the latest queue run, and one agent_processing_queue_status_workflow (read only; it starts no package). " +
			"The agent can read the switch but never flips it: switching on or off is Matt's action. Pick it to tell Matt what is running and what waits on him.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct{}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			state, err := t.switchState(ctx)
			if err != nil {
				return nil, err
			}
			answer := map[string]any{"switch": state, "current_batch": nil}
			if latest := latestRun(state); latest != "" {
				var progress QueueRunResult
				if err := t.query(ctx, latest, QueueProgressQuery, &progress); err == nil {
					answer["current_batch"] = map[string]any{"workflow_id": latest, "state": progress.State, "batch": progress.Batch}
				} else {
					answer["current_batch"] = map[string]any{"workflow_id": latest, "error": err.Error()}
				}
			}
			run, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
				ID:                       "agent-processing-queue-status",
				TaskQueue:                t.Settings.TaskQueue,
				WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
				WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
				WorkflowExecutionTimeout: 30 * time.Minute,
			}, QueueStatusWorkflowName, QueueRequest{})
			if err != nil {
				return nil, fmt.Errorf("status read refused: %w", err)
			}
			read, err := t.wait(ctx, run)
			if err != nil {
				return nil, err
			}
			answer["queue"] = read
			if raw, ok := read.(json.RawMessage); ok {
				var decoded QueueRunResult
				if json.Unmarshal(raw, &decoded) == nil {
					waiting := []string{}
					for _, entry := range decoded.Entries {
						if entry.RunState == RunWaitingOnMatt {
							waiting = append(waiting, entry.PackageID)
						}
					}
					answer["waiting_on_matt"] = waiting
				}
			}
			return answer, nil
		},
	}
}

// latestRun is the newest queue run the schedule started: the one running now, else the last recent one.
func latestRun(state SwitchState) string {
	if len(state.Running) > 0 {
		return state.Running[len(state.Running)-1]
	}
	if len(state.RecentRuns) > 0 {
		return state.RecentRuns[len(state.RecentRuns)-1]
	}
	return ""
}

// runQueueNow is the run_queue_now tool.
func (t *Tools) runQueueNow() Tool {
	return Tool{
		name: "run_queue_now",
		description: "Runs the processing queue once, now, whether Matt's 15-minute switch is on or off. " +
			`Input: {}. Output: {"triggered": true, "switch": {...}}. ` +
			"Effects: one trigger of the schedule agent-processing-queue with overlap SKIP, so a queue run already going is not doubled; that run starts the next batch of queued packages " +
			"(packages with no run, in queue order, as many as the worker's memory budget allows) up to their next pause. It queues nothing and never flips the switch. " +
			"Pick it when Matt asks for the queue to run now; the schedule must exist (Matt's queue or switch call creates it).",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct{}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if t.Schedule == nil {
				return nil, errors.New("the queue schedule is not wired into this agent")
			}
			if err := t.Schedule.Trigger(ctx); err != nil {
				var notFound *serviceerror.NotFound
				if errors.As(err, &notFound) {
					return nil, errors.New("the queue schedule does not exist yet: Matt's queue or switch call creates it")
				}
				return nil, fmt.Errorf("trigger refused: %w", err)
			}
			state, err := t.switchState(ctx)
			if err != nil {
				return map[string]any{"triggered": true, "switch_error": err.Error()}, nil
			}
			return map[string]any{"triggered": true, "switch": state}, nil
		},
	}
}
