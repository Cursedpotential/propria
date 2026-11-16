package packageprocess

import (
	"context"
	"errors"
	"fmt"
	"strings"
)

// ReceiptActivityName is the Go Activity that writes the package processing receipt to PostgreSQL.
const ReceiptActivityName = "package_process_receipt_activity"

// ReceiptMember is one member's line in the receipt.
// Inputs: the member's final progress. Outputs: the JSON stored in the receipt's members column. Effects: none.
type ReceiptMember struct {
	Path          string `json:"path"`
	B2Version     string `json:"b2_version"`
	OccurrenceID  string `json:"occurrence_id,omitempty"`
	VersionID     string `json:"version_id,omitempty"`
	GenerationID  string `json:"generation_id,omitempty"`
	Route         string `json:"route,omitempty"`
	DetectedFmt   string `json:"detected_format,omitempty"`
	RecordCount   *int   `json:"record_count,omitempty"`
	NativeCount   *int   `json:"native_count,omitempty"`
	VerifyResult  string `json:"verify_result,omitempty"`
	VerifyMessage string `json:"verify_message,omitempty"`
	Step          string `json:"step"`
	Error         string `json:"error,omitempty"`
}

// ReceiptRequest is the complete summary of one finished PackageProcessWorkflow run.
// Inputs: the workflow's final progress and identity. Outputs: the Activity payload. Effects: none.
type ReceiptRequest struct {
	WorkflowID string          `json:"workflow_id"`
	RunID      string          `json:"run_id"`
	PackageID  string          `json:"package_id"`
	State      string          `json:"state"`
	Error      string          `json:"error,omitempty"`
	Members    []ReceiptMember `json:"members"`
}

// ReceiptResult acknowledges that the receipt row exists.
// Inputs: the store's answer. Outputs: workflow ID and member count. Effects: none.
type ReceiptResult struct {
	WorkflowID string `json:"workflow_id"`
	Members    int    `json:"members"`
}

// ReceiptStore upserts one receipt keyed by workflow ID.
// Inputs: the receipt. Outputs: error. Effects: one idempotent PostgreSQL upsert.
type ReceiptStore interface {
	UpsertPackageProcessReceipt(ctx context.Context, receipt ReceiptRequest) error
}

// ReceiptActivities holds the receipt Activity and its store.
// Inputs: a PostgreSQL-backed store, or nil when the worker has no platform database. Effects: none until invoked.
type ReceiptActivities struct{ Store ReceiptStore }

// errReceiptStoreMissing names the setting to fix when the worker has no platform database.
var errReceiptStoreMissing = errors.New("package process receipt cannot be recorded: the worker has no platform database; set PLATFORM_DATABASE_URL_FILE")

// Validate checks the receipt has the identities and a known state before it is stored.
// Inputs: none. Outputs: an error naming the problem. Effects: none.
func (r ReceiptRequest) Validate() error {
	if strings.TrimSpace(r.WorkflowID) == "" || strings.TrimSpace(r.RunID) == "" || strings.TrimSpace(r.PackageID) == "" {
		return errors.New("package process receipt requires workflow id, run id and package id")
	}
	switch r.State {
	case StateCompleted, StateCompletedWithIssues, StateFailed:
		return nil
	}
	return fmt.Errorf("package process receipt has an unfinished state %q", r.State)
}

// RecordPackageProcessReceipt writes the single receipt of a finished package run.
// Inputs: the full summary (package, workflow, run, final state, every member). Outputs: an acknowledgement.
// Effects: one PostgreSQL upsert keyed by workflow ID, so a retry rewrites the same row. Without a platform database
// it fails with an error naming PLATFORM_DATABASE_URL_FILE, never silently. Choose it as the last step of
// PackageProcessWorkflow only.
func (a ReceiptActivities) RecordPackageProcessReceipt(ctx context.Context, in ReceiptRequest) (ReceiptResult, error) {
	if a.Store == nil {
		return ReceiptResult{}, errReceiptStoreMissing
	}
	if err := in.Validate(); err != nil {
		return ReceiptResult{}, err
	}
	if in.Members == nil {
		in.Members = []ReceiptMember{}
	}
	if err := a.Store.UpsertPackageProcessReceipt(ctx, in); err != nil {
		return ReceiptResult{}, fmt.Errorf("record package process receipt: %w", err)
	}
	return ReceiptResult{WorkflowID: in.WorkflowID, Members: len(in.Members)}, nil
}

// receiptFrom builds the receipt for a finished run.
// Inputs: workflow identity and the final progress. Outputs: the Activity payload. Effects: none.
func receiptFrom(workflowID, runID string, p Progress) ReceiptRequest {
	members := make([]ReceiptMember, 0, len(p.Members))
	for _, m := range p.Members {
		members = append(members, ReceiptMember{
			Path: m.Path, B2Version: m.B2Version, OccurrenceID: m.OccurrenceID, VersionID: m.VersionID, GenerationID: m.GenerationID,
			Route: m.Route, DetectedFmt: m.DetectedFormat, RecordCount: m.RecordCount, NativeCount: m.NativeCount,
			VerifyResult: m.VerifyResult, VerifyMessage: m.VerifyMessage, Step: m.Step, Error: m.Error,
		})
	}
	state, message := p.State, p.Error
	if state == StateCancelled {
		// The receipt table's CHECK allows running, completed, completed_with_issues and failed only
		// (sql/bootstrap/package_process_receipt_20261031.sql), so a cancelled E1 run is journaled as failed with the
		// cancellation named in its error. Adding 'cancelled' to the CHECK is a DBA follow-up.
		// Byline: Claude Code · Opus 5.5 · 2026-11-16.
		state = StateFailed
		if !strings.HasPrefix(message, "cancelled") {
			message = strings.TrimSpace("cancelled; " + message)
		}
	}
	return ReceiptRequest{WorkflowID: workflowID, RunID: runID, PackageID: p.PackageID, State: state, Error: message, Members: members}
}
