// Byline: Codex, GPT-6, 2026-10-06. One-shot source-bound zero replacement runner, sibling of CaseBibleLakePublication.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

// audit sequences source binding, full integrity validation, repair selection, copy and independent readback.
// Input: dedicated server receipt path. Output: terminal receipt reference.
// Effects: separately tracked Activities, including authorized absent-key B2 replacements.
// Choose for source-bound zero-filled member repair; canonical survivor selection remains separate.
func audit(ctx workflow.Context, work string) (string, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: 30 * time.Minute, HeartbeatTimeout: time.Minute, RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1}})
	for _, name := range []string{"scope", "validate", "select", "copy", "readback"} {
		if err := workflow.ExecuteActivity(ctx, "RestorationZeroRepairStage", name, work).Get(ctx, nil); err != nil {
			return "", err
		}
	}
	return work + "/readback.json", nil
}

// stage runs one allowlisted repair operation and retains Activity identity and failure logs.
// Inputs: stage and dedicated path. Output: success/error. Effects: reads scoped metadata and bounded bodies, writes derived receipts; copy adds exact B2 versions at absent damaged placements.
// Choose only within RestorationZeroRepair; arbitrary shell text and corpus writes are unavailable.
func stage(ctx context.Context, name, work string) error {
	switch name {
	case "scope", "validate", "select", "copy", "readback":
	default:
		return fmt.Errorf("unknown stage")
	}
	if !strings.HasPrefix(filepath.Clean(work), "/data/consignatio/restoration-audit-20261005/") {
		return fmt.Errorf("invalid receipt path")
	}
	log, err := os.OpenFile(filepath.Join(work, name+".activity.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	defer log.Close()
	info := activity.GetInfo(ctx)
	fmt.Fprintf(log, "workflow=%s run=%s activity=%s attempt=%d stage=%s\n", info.WorkflowExecution.ID, info.WorkflowExecution.RunID, info.ActivityID, info.Attempt, name)
	cmd := exec.CommandContext(ctx, "python3", "-B", "/data/consignatio/restoration-audit-20261005/restoration_zero_repair_20261006.py", name, "--work", work)
	cmd.Env = append(os.Environ(), "PYTHONDONTWRITEBYTECODE=1")
	cmd.Stdout = log
	cmd.Stderr = log
	done := make(chan struct{})
	defer close(done)
	activity.RecordHeartbeat(ctx, name)
	go func() {
		t := time.NewTicker(15 * time.Second)
		defer t.Stop()
		for {
			select {
			case <-done:
				return
			case <-t.C:
				activity.RecordHeartbeat(ctx, name)
			}
		}
	}()
	return cmd.Run()
}

// main hosts the approved one-shot zero replacement workflow on its own queue and records terminal Temporal history.
// Inputs: existing Temporal endpoint and new server directory via environment.
// Outputs: run, result and completion-event counts. Effects: temporary worker, bounded B2 replacement copies and derived receipts.
// Choose instead of untracked repair commands; never deploys or changes existing workers.
func main() {
	work := os.Getenv("RESTORATION_AUDIT_WORK")
	if !strings.HasPrefix(filepath.Clean(work), "/data/consignatio/restoration-audit-20261005/") {
		panic("invalid work path")
	}
	c, err := client.Dial(client.Options{HostPort: os.Getenv("TEMPORAL_HOST_PORT")})
	if err != nil {
		panic(err)
	}
	defer c.Close()
	queue := "restoration-zero-repair-20261006"
	w := worker.New(c, queue, worker.Options{MaxConcurrentActivityExecutionSize: 1})
	w.RegisterWorkflowWithOptions(audit, workflow.RegisterOptions{Name: "RestorationZeroRepair"})
	w.RegisterActivityWithOptions(stage, activity.RegisterOptions{Name: "RestorationZeroRepairStage"})
	if err = w.Start(); err != nil {
		panic(err)
	}
	defer w.Stop()
	id := "restoration-audit-" + filepath.Base(work)
	run, err := c.ExecuteWorkflow(context.Background(), client.StartWorkflowOptions{ID: id, TaskQueue: queue}, "RestorationZeroRepair", work)
	if err != nil {
		panic(err)
	}
	fmt.Println("workflow", run.GetID(), "run", run.GetRunID())
	var result string
	getErr := run.Get(context.Background(), &result)
	events := map[string]int{}
	history := c.GetWorkflowHistory(context.Background(), run.GetID(), run.GetRunID(), false, 0)
	for history.HasNext() {
		event, e := history.Next()
		if e != nil {
			panic(e)
		}
		events[event.EventType.String()]++
	}
	receipt := map[string]any{"workflow_id": run.GetID(), "run_id": run.GetRunID(), "result_ref": result, "events": events, "completed": getErr == nil}
	data, err := json.MarshalIndent(receipt, "", "  ")
	if err != nil {
		panic(err)
	}
	f, err := os.OpenFile(filepath.Join(work, "temporal_receipt.json"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		panic(err)
	}
	_, err = f.Write(data)
	f.Close()
	if err != nil {
		panic(err)
	}
	if getErr != nil {
		panic(getErr)
	}
	fmt.Println("verified replacements", result)
}
