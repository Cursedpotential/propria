package superindex

import (
	"net/url"
	"strings"
	"time"

	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	NativeChatGPTExportWorkflowName = "NativeChatGPTExportWorkflow"
	NativeChatGPTProgressQuery      = "progress"

	stageNativeChatGPTActivity    = "stage_native_chatgpt_delta"
	registerNativeChatGPTActivity = "register_native_chatgpt_delta"
	projectNativeChatGPTActivity  = "project_native_chatgpt_delta"
)

// NativeChatGPTSelection pins one native export and its processing scope.
type NativeChatGPTSelection struct {
	SourceOccurrenceID   string `json:"source_occurrence_id"`
	SourceVersionID      string `json:"source_version_id"`
	SourceURI            string `json:"source_uri"`
	UnitID               string `json:"unit_id"`
	MembershipRevision   string `json:"membership_revision"`
	ProcessingGeneration string `json:"processing_generation"`
	AccountScope         string `json:"account_scope"`
}

// NativeChatGPTExportRequest selects the native export and its existing Python worker queue.
type NativeChatGPTExportRequest struct {
	NativeChatGPTSelection
	ActivityTaskQueue string `json:"activity_task_queue"`
}

// NativeChatGPTCounts describes the native rows without passing content through Temporal.
type NativeChatGPTCounts struct {
	Conversations int64 `json:"conversations"`
	MappingNodes  int64 `json:"mapping_nodes"`
	MessageParts  int64 `json:"message_parts"`
}

type nativeChatGPTStageReceipt struct {
	GenerationID         string               `json:"generation_id"`
	StageManifestURI     string               `json:"stage_manifest_uri"`
	StageManifestVersion string               `json:"stage_manifest_version"`
	Counts               *NativeChatGPTCounts `json:"counts"`
}

type nativeChatGPTRegisterReceipt struct {
	GenerationID  string               `json:"generation_id"`
	ManifestTable string               `json:"manifest_table"`
	Counts        *NativeChatGPTCounts `json:"counts"`
}

// NativeChatGPTProjectionReceipt identifies the projected generation and its readback receipt.
type NativeChatGPTProjectionReceipt struct {
	GenerationID        string               `json:"generation_id"`
	ProjectionReceiptID string               `json:"projection_receipt_id"`
	Counts              *NativeChatGPTCounts `json:"counts"`
}

// NativeChatGPTProgress reports the current stage and the final receipt when available.
type NativeChatGPTProgress struct {
	State   string                          `json:"state"`
	Step    string                          `json:"step"`
	Error   string                          `json:"error,omitempty"`
	Receipt *NativeChatGPTProjectionReceipt `json:"receipt,omitempty"`
}

// NativeChatGPTExportWorkflow stages, registers and projects one pinned native ChatGPT export.
// Input: the exact export selection and the superindex Python Activity queue. Output: the projection
// receipt. Effects: three sequential Activities write the staged Delta data, register its manifest,
// and project it. Query "progress" for the current step. Choose this for a native ChatGPT export
// selected for context processing, independently of package format routing and evidence workflows.
func NativeChatGPTExportWorkflow(ctx workflow.Context, in NativeChatGPTExportRequest) (NativeChatGPTProjectionReceipt, error) {
	progress := NativeChatGPTProgress{State: "running", Step: "validating"}
	if err := workflow.SetQueryHandler(ctx, NativeChatGPTProgressQuery, func() (NativeChatGPTProgress, error) {
		return progress, nil
	}); err != nil {
		return NativeChatGPTProjectionReceipt{}, err
	}
	fail := func(message string, err error) (NativeChatGPTProjectionReceipt, error) {
		progress.State, progress.Error = "failed", message
		if err == nil {
			err = temporal.NewNonRetryableApplicationError(message, "NativeChatGPTExportContract", nil)
		}
		return NativeChatGPTProjectionReceipt{}, err
	}
	if in.ActivityTaskQueue != TaskQueue {
		return fail("activity_task_queue must be superindex", nil)
	}
	for _, field := range []struct{ name, value string }{
		{"source_occurrence_id", in.SourceOccurrenceID},
		{"source_version_id", in.SourceVersionID},
		{"unit_id", in.UnitID},
		{"membership_revision", in.MembershipRevision},
		{"processing_generation", in.ProcessingGeneration},
		{"account_scope", in.AccountScope},
	} {
		if strings.TrimSpace(field.value) == "" {
			return fail(field.name+" is required", nil)
		}
	}
	source, err := url.Parse(in.SourceURI)
	if err != nil || !strings.HasPrefix(in.SourceURI, "b2://") || source.Host == "" ||
		strings.Trim(source.Path, "/") == "" || source.User != nil || source.RawQuery != "" || source.Fragment != "" {
		return fail("source_uri must identify an exact b2:// bucket and object key", nil)
	}

	python := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		TaskQueue:              TaskQueue,
		ScheduleToStartTimeout: PythonScheduleToStart,
		StartToCloseTimeout:    20 * time.Minute,
		ScheduleToCloseTimeout: 60 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{
			InitialInterval: 5 * time.Second,
			MaximumInterval: time.Minute,
			MaximumAttempts: 3,
		},
	})
	progress.Step = "staging"
	var staged nativeChatGPTStageReceipt
	if err := workflow.ExecuteActivity(python, stageNativeChatGPTActivity, in.NativeChatGPTSelection).Get(ctx, &staged); err != nil {
		return fail("native ChatGPT staging Activity failed", err)
	}
	if staged.GenerationID != in.ProcessingGeneration || strings.TrimSpace(staged.StageManifestURI) == "" ||
		strings.TrimSpace(staged.StageManifestVersion) == "" || staged.Counts == nil {
		return fail("staging returned an incomplete receipt or a different generation", nil)
	}
	if staged.Counts.Conversations < 0 || staged.Counts.MappingNodes < 0 || staged.Counts.MessageParts < 0 {
		return fail("staging returned negative row counts", nil)
	}

	progress.Step = "registering"
	var registered nativeChatGPTRegisterReceipt
	if err := workflow.ExecuteActivity(python, registerNativeChatGPTActivity, staged).Get(ctx, &registered); err != nil {
		return fail("native ChatGPT registration Activity failed", err)
	}
	if registered.GenerationID != staged.GenerationID || strings.TrimSpace(registered.ManifestTable) == "" || registered.Counts == nil {
		return fail("registration returned an incomplete receipt or a different generation", nil)
	}
	if *registered.Counts != *staged.Counts {
		return fail("registration row counts differ from staging", nil)
	}

	progress.Step = "projecting"
	var projected NativeChatGPTProjectionReceipt
	if err := workflow.ExecuteActivity(python, projectNativeChatGPTActivity, registered).Get(ctx, &projected); err != nil {
		return fail("native ChatGPT projection Activity failed", err)
	}
	if projected.GenerationID != registered.GenerationID || strings.TrimSpace(projected.ProjectionReceiptID) == "" || projected.Counts == nil {
		return fail("projection returned an incomplete receipt or a different generation", nil)
	}
	if *projected.Counts != *registered.Counts {
		return fail("projection row counts differ from registration", nil)
	}
	progress.State, progress.Step, progress.Receipt = "completed", "completed", &projected
	return projected, nil
}
