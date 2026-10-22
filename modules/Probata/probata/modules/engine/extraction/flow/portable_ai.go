package flow

import (
	"context"
	"fmt"
	"net/url"
	"path"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const PortableAIWorkflowName = "portable_ai_context_workflow_v1"
const PortableAIContract = "portable-ai-context/v1"
const portableAIChangeID = "portable-ai-independent-stages-v1"

// PortableMasterRef pins a worker-materialized U03 master, without a source hash gate.
// Inputs/outputs: exact URI, identity and generation. Effects: none. Choose for context enrichment.
type PortableMasterRef struct {
	URI        string `json:"uri"`
	MasterID   string `json:"master_id"`
	Generation int    `json:"generation"`
}

// PortableAISelection identifies one independent enrichment target.
// Inputs/outputs: stable selection and master pin. Effects: none; never resolves normalized runs.
type PortableAISelection struct {
	SelectionID string            `json:"selection_id"`
	MasterRef   PortableMasterRef `json:"master_ref"`
}

// PortableAIInput requests optional enrichment of already available context.
// Inputs: explicit policy and bounded references. Outputs: Progress. Effects: workflow dispatch.
// Choose independently of ingestion, retention, entity extraction or search publication.
type PortableAIInput struct {
	ContractVersion string                `json:"contract_version"`
	RequestID       string                `json:"request_id"`
	OperatingMode   string                `json:"operating_mode"`
	Selections      []PortableAISelection `json:"selections"`
}

// PortableAIRequest is the exact U09 stage wire contract plus worker operating policy.
// Inputs/outputs: refs and identity only. Effects: none as data. Choose for each separate Activity.
type PortableAIRequest struct {
	ContractVersion string            `json:"contract_version"`
	RequestID       string            `json:"request_id"`
	MasterRef       PortableMasterRef `json:"master_ref"`
	OperatingMode   string            `json:"operating_mode"`
	ScanTagRef      string            `json:"scan_tag_ref,omitempty"`
	SplitRef        string            `json:"split_ref,omitempty"`
}

// PortableAICoverage preserves the actual tagging recipe rather than claiming full-body scanning.
// Inputs/outputs: literal excerpt bounds. Effects: none. Choose for scan/tag receipts only.
type PortableAICoverage struct {
	UserExcerptChars      int  `json:"user_excerpt_chars"`
	AssistantExcerptChars int  `json:"assistant_excerpt_chars"`
	WindowExchanges       int  `json:"window_exchanges"`
	FullBodyScan          bool `json:"full_body_scan"`
}

// PortableAIReceipt carries U09's compact retained-stage result without body payloads.
// Inputs: one Activity result. Output: queryable refs/counts. Effects: none; not durable B2 proof.
type PortableAIReceipt struct {
	ContractVersion string              `json:"contract_version"`
	RequestID       string              `json:"request_id"`
	MasterRef       PortableMasterRef   `json:"master_ref"`
	Stage           string              `json:"stage"`
	BundleRef       string              `json:"bundle_ref"`
	Status          string              `json:"status"`
	Counts          map[string]int      `json:"counts"`
	Coverage        *PortableAICoverage `json:"coverage,omitempty"`
}

// portableFileURI accepts a bounded local reference; the worker enforces its configured root.
// Inputs: URI. Output: validity. Effects: none. Choose before internal dispatch, never as public authorization.
func portableFileURI(value string) bool {
	u, err := url.Parse(value)
	return err == nil && len(value) <= 4096 && u.Scheme == "file" && u.Host == "" && u.User == nil && u.RawQuery == "" && u.Fragment == "" && strings.HasPrefix(u.Path, "/") && path.Clean(u.Path) == u.Path && !strings.ContainsAny(u.Path, "\\\x00")
}

// Validate rejects unknown contracts, ambiguous policy and invalid selection before dispatch.
// Inputs: request. Output: safe error. Effects: none; no source reads, custody or case enrollment gate.
func (in PortableAIInput) Validate() error {
	if err := caseidentity.RequireCanonicalWrite(caseidentity.Mode(in.OperatingMode)); err != nil {
		return err
	}
	if in.ContractVersion != PortableAIContract || !retainedIdentity(in.RequestID) || len(in.Selections) < 1 || len(in.Selections) > 20 {
		return fmt.Errorf("unsupported portable contract or selection bounds")
	}
	seen := map[string]bool{}
	for _, s := range in.Selections {
		if !retainedIdentity(s.SelectionID) || seen[s.SelectionID] || !retainedIdentity(s.MasterRef.MasterID) || s.MasterRef.Generation < 1 || !portableFileURI(s.MasterRef.URI) {
			return fmt.Errorf("invalid or duplicate portable selection")
		}
		seen[s.SelectionID] = true
	}
	return nil
}

// validate binds stage identity, exact predecessor directory, literal coverage and bounded counts.
// Inputs: scheduled request and expected stage. Output: safe error. Effects: none; avoids false success.
func (out PortableAIReceipt) validate(req PortableAIRequest, stage string) error {
	if out.ContractVersion != PortableAIContract || out.RequestID != req.RequestID || out.MasterRef != req.MasterRef || out.Stage != stage || !portableFileURI(out.BundleRef) || (out.Status != "complete" && out.Status != "partial") {
		return fmt.Errorf("portable receipt identity, status or reference differs")
	}
	u, _ := url.Parse(out.BundleRef)
	if path.Base(u.Path) != stage+".json" {
		return fmt.Errorf("portable stage filename differs")
	}
	predecessor := req.ScanTagRef
	if stage == "chunk" {
		predecessor = req.SplitRef
	}
	if predecessor != "" {
		p, _ := url.Parse(predecessor)
		if p == nil || path.Dir(p.Path) != path.Dir(u.Path) {
			return fmt.Errorf("portable stage operation directory changed")
		}
	}
	keys := map[string][]string{"scan_tag": {"records", "topic_segments", "untagged_segments", "segment_model_calls", "segment_windows"}, "split": {"segments"}, "chunk": {"chunks", "segments"}}[stage]
	if len(keys) == 0 || len(out.Counts) != len(keys) {
		return fmt.Errorf("portable counters differ")
	}
	for _, key := range keys {
		value, ok := out.Counts[key]
		if !ok || value < 0 || value > 1000000 {
			return fmt.Errorf("portable counters out of bounds")
		}
	}
	if stage == "scan_tag" {
		if out.Coverage == nil || *out.Coverage != (PortableAICoverage{600, 400, 40, false}) {
			return fmt.Errorf("portable excerpt coverage differs")
		}
	} else if out.Coverage != nil {
		return fmt.Errorf("coverage belongs to scan/tag only")
	}
	return nil
}

// PortableAIContextWorkflow schedules scan/tag, split and chunk as independent bounded Activities.
// Inputs: versioned optional master selections. Output: queryable Progress and compact receipts.
// Effects: Python task-queue dispatch; never embedding, publication, PG staging or source placement.
// Choose over historical prepare facades for new portable enrichment. Existing workflow histories are untouched.
func PortableAIContextWorkflow(ctx workflow.Context, in PortableAIInput) (Progress, error) {
	progress := Progress{Outcome: OutcomeRunning, Steps: []StepResult{}}
	if err := workflow.SetQueryHandler(ctx, StatusQuery, func() (Progress, error) { return progress, nil }); err != nil {
		return progress, err
	}
	if workflow.GetVersion(ctx, portableAIChangeID, workflow.DefaultVersion, 1) == workflow.DefaultVersion {
		return progress, temporal.NewNonRetryableApplicationError("portable stage version unavailable", "PortableAIUnsupported", nil)
	}
	if err := in.Validate(); err != nil {
		return progress, temporal.NewNonRetryableApplicationError("invalid portable enrichment request", "PortableAIInvalid", nil)
	}
	failed, completed, flagged := 0, 0, false
	for _, selection := range in.Selections {
		req := PortableAIRequest{ContractVersion: PortableAIContract, RequestID: DeterministicID("portable_ai", in.RequestID, selection.SelectionID), MasterRef: selection.MasterRef, OperatingMode: in.OperatingMode}
		selectionFailed := false
		partial := false
		for _, stage := range []string{"scan_tag", "split", "chunk"} {
			name := "portable_ai_" + stage + "_activity"
			id := DeterministicID(req.RequestID, stage)
			if selectionFailed {
				progress.line(selection.SelectionID, stage, StepSkipped, "predecessor failed; retained earlier stages remain available", nil)
				continue
			}
			progress.line(selection.SelectionID, stage, StepRunning, "", nil)
			options := workflow.ActivityOptions{TaskQueue: PythonTaskQueue, ActivityID: id, StartToCloseTimeout: 10 * time.Minute, ScheduleToCloseTimeout: 35 * time.Minute, HeartbeatTimeout: time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, BackoffCoefficient: 2, MaximumAttempts: 3}}
			var out PortableAIReceipt
			err := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), name, req).Get(ctx, &out)
			if temporal.IsCanceledError(err) {
				return progress, err
			}
			if err == nil {
				err = out.validate(req, stage)
			}
			if err == nil && partial && out.Status != "partial" {
				err = fmt.Errorf("portable downstream receipt lost partial coverage")
			}
			if err != nil {
				selectionFailed = true
				failed++
				progress.line(selection.SelectionID, stage, StepFailed, "portable stage failed; inspect its execution", nil)
			} else {
				partial = partial || out.Status == "partial"
				flagged = flagged || partial
				progress.PortableResults = append(progress.PortableResults, out)
				progress.line(selection.SelectionID, stage, StepCompleted, out.Status, out.Counts)
				if stage == "scan_tag" {
					req.ScanTagRef = out.BundleRef
				}
				if stage == "split" {
					req.SplitRef = out.BundleRef
				}
				if stage == "chunk" {
					completed++
				}
			}
			for i := range progress.Steps {
				if progress.Steps[i].Step == stepKey(selection.SelectionID, stage) {
					progress.Steps[i].ActivityID = id
					progress.Steps[i].ActivityType = name
					if err == nil {
						progress.Steps[i].Ref = out.BundleRef
					}
				}
			}
		}
	}
	progress.Outcome = OutcomeCompleted
	if failed > 0 || flagged {
		progress.Outcome = OutcomeCompletedFlagged
	}
	if failed > 0 && completed == 0 {
		progress.Outcome = OutcomeFailed
		return progress, temporal.NewNonRetryableApplicationError("portable enrichment failed", "AllExtractionChildrenFailed", nil, progress)
	}
	return progress, nil
}

// StartPortableAIContext starts or joins one stable optional enrichment operation.
// Inputs: trusted internal master refs and explicit policy. Output: workflow IDs.
// Effects: Temporal start only. Choose after authorized materialization; no public file-URI route is exposed.
func (s *Starter) StartPortableAIContext(ctx context.Context, in PortableAIInput) (Started, error) {
	if err := in.Validate(); err != nil {
		return Started{}, err
	}
	return s.start(ctx, DeterministicID("portable_ai_context", in.RequestID), 36*time.Hour, PortableAIWorkflowName, in)
}
