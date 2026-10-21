package flow

import (
	"fmt"
	"net/url"
	"path"
	"regexp"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const maxRetainedSelections = 20

var retainedDigest = regexp.MustCompile(`^[a-f0-9]{64}$`)
var retainedWhitespace = regexp.MustCompile(`[\x00-\x20]`)

// RetainedSelection names a bounded exact unit set in an already stored AI master.
// Inputs/outputs: stable selector identity, source pin and unit IDs. Effects: none.
// Choose for optional extraction; this contract never gates context storage/search.
type RetainedSelection struct {
	SelectionID string            `json:"selection_id"`
	Source      RetainedSourceRef `json:"source"`
	UnitIDs     []string          `json:"unit_ids"`
}

// retainedIdentity bounds transport identities without treating display text as an ID.
// Inputs: scalar; output: validity; effects: none. Choose before scheduling reference payloads.
func retainedIdentity(value string) bool {
	return len(value) > 0 && len(value) <= 300 && !retainedWhitespace.MatchString(value)
}

// validateRetainedRequest validates the independent source path before any dispatch.
// Inputs: request policy, canonical identity and exact selectors; output: safe error.
// Effects: none. Choose instead of resolving portable AI sources through normalized runs.
func validateRetainedRequest(in RequestInput) error {
	if err := caseidentity.RequireCanonicalWrite(caseidentity.Mode(in.OperatingMode)); err != nil {
		return err
	}
	if !caseidentity.AdmittedIdentity(in.MatterID, in.CourtCaseID) {
		return fmt.Errorf("retained dispatch requires the approved case identity")
	}
	if !retainedIdentity(in.RequestID) || len(in.RetainedSources) == 0 || len(in.RetainedSources) > maxRetainedSelections {
		return fmt.Errorf("retained dispatch requires a bounded request ID and 1-20 selections")
	}
	if len(in.Conversations)+len(in.Runs)+len(in.RequestedConversations) > 0 || in.Auto {
		return fmt.Errorf("retained selections cannot mix with normalized or automatic dispatch")
	}
	if len(in.Extractors) == 0 || len(in.Extractors) > len(Registry) {
		return fmt.Errorf("retained dispatch requires explicit bounded extractor selection")
	}
	if _, err := NormalizeExtractors(in.Extractors); err != nil {
		return fmt.Errorf("retained dispatch contains an unknown extractor")
	}
	seen := map[string]bool{}
	for _, selection := range in.RetainedSources {
		if !retainedIdentity(selection.SelectionID) || seen[selection.SelectionID] {
			return fmt.Errorf("retained selection identities must be bounded and distinct")
		}
		seen[selection.SelectionID] = true
		s := selection.Source
		if !retainedIdentity(s.MasterID) || s.Generation < 1 || !retainedDigest.MatchString(s.ManifestSHA256) || s.ManifestBytes < 1 || s.ManifestBytes > 16*1024*1024 {
			return fmt.Errorf("retained selection requires exact master generation and manifest integrity pins")
		}
		if len(s.Closure) == 0 || len(s.Closure) > 1024 || path.IsAbs(s.Closure) || path.Clean(s.Closure) != s.Closure || strings.ContainsAny(s.Closure, `\:`) || retainedWhitespace.MatchString(s.Closure) {
			return fmt.Errorf("invalid materialized master locator")
		}
		for _, part := range strings.Split(s.Closure, "/") {
			if part == "." || part == ".." || strings.HasSuffix(part, ".") {
				return fmt.Errorf("invalid materialized master component")
			}
		}
		if len(selection.UnitIDs) == 0 || len(selection.UnitIDs) > 200 {
			return fmt.Errorf("retained selection requires 1-200 units")
		}
		units := map[string]bool{}
		for _, id := range selection.UnitIDs {
			if !retainedIdentity(id) || units[id] {
				return fmt.Errorf("retained unit identities must be bounded and distinct")
			}
			units[id] = true
		}
	}
	return nil
}

// validateRetainedReceipt binds a small Activity result to the scheduled operation.
// Inputs: exact request and returned receipt; output: safe error; effects: none.
// Choose before reporting success; reading full result bytes belongs to the Activity.
func validateRetainedReceipt(request RetainedPageRequest, result RetainedPageResult) error {
	if result.RequestID != request.RequestID || result.OperatingMode != request.OperatingMode || result.Source != request.Source || result.Extractor != request.Extractor {
		return fmt.Errorf("retained receipt does not match scheduled operation")
	}
	u, err := url.Parse(result.ResultRef)
	if err != nil || len(result.ResultRef) > 4096 || u.Scheme != "file" || u.Host != "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" || !strings.HasPrefix(u.Path, "/") || result.ReceiptRef != result.ResultRef {
		return fmt.Errorf("retained receipt requires an exact materialized result reference")
	}
	if !retainedDigest.MatchString(result.ResultSHA256) || !retainedDigest.MatchString(result.ToolRevision) || result.ResultBytes < 1 || result.ResultBytes > 32*1024*1024 || len(result.ExtractorVersion) > 300 {
		return fmt.Errorf("retained receipt integrity or attribution is incomplete")
	}
	if result.Selected != len(request.UnitIDs) || result.Processed < 0 || result.Unsupported < 0 || result.Failed < 0 || result.Processed > result.Selected || result.Unsupported > result.Selected || result.Failed > result.Selected || result.Processed+result.Unsupported+result.Failed != result.Selected || result.Entities < 0 || result.Events < 0 {
		return fmt.Errorf("retained receipt coverage does not reconcile")
	}
	valid := false
	switch result.Status {
	case "success":
		valid = result.Processed == result.Selected && result.ExtractorVersion != ""
	case "partial":
		valid = result.Processed > 0 && result.Unsupported > 0 && result.Failed == 0 && result.ExtractorVersion != ""
	case "unsupported":
		valid = result.Unsupported == result.Selected && result.Entities == 0 && result.Events == 0
	case "failed":
		valid = result.Failed > 0 && result.Processed == 0 && result.Entities == 0 && result.Events == 0
	}
	if !valid {
		return fmt.Errorf("retained receipt status contradicts coverage")
	}
	return nil
}

// retainedRequestWorkflow schedules one independent registered Activity per selector/tool.
// Inputs: explicit LIVE request and exact master units; output: queryable progress and
// reference-only receipts. Effects: bounded Temporal Activity dispatch, never PG staging.
// Choose only from ExtractionRequestWorkflow's retained branch; no ingest prerequisites.
func retainedRequestWorkflow(ctx workflow.Context, in RequestInput) (Progress, error) {
	progress := Progress{Outcome: OutcomeRunning, Steps: []StepResult{}}
	if err := workflow.SetQueryHandler(ctx, StatusQuery, func() (Progress, error) { return progress, nil }); err != nil {
		return progress, err
	}
	if err := validateRetainedRequest(in); err != nil {
		progress.Outcome = OutcomeFailed
		progress.set("validate_retained", StepFailed, err.Error(), nil)
		return progress, temporal.NewNonRetryableApplicationError("invalid retained extraction request", "RetainedRequestInvalid", nil, progress)
	}
	specs, _ := NormalizeExtractors(in.Extractors)
	type pending struct {
		label   string
		request RetainedPageRequest
		future  workflow.Future
	}
	var scheduled []pending
	flagged := false
	for _, selection := range in.RetainedSources {
		for _, spec := range specs {
			if spec.RetainedActivity == "" {
				flagged = true
				progress.line(selection.SelectionID, spec.ID, StepSkipped, "retained-source adapter is not implemented for this extractor", nil)
				continue
			}
			request := RetainedPageRequest{RequestID: DeterministicID("retained_extraction", in.RequestID, selection.SelectionID, spec.ID), OperatingMode: in.OperatingMode, Source: selection.Source, UnitIDs: selection.UnitIDs, Extractor: spec.ID}
			options := workflow.ActivityOptions{TaskQueue: spec.TaskQueue, ActivityID: request.RequestID,
				StartToCloseTimeout: 10 * time.Minute, ScheduleToCloseTimeout: 35 * time.Minute,
				RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, BackoffCoefficient: 2, MaximumAttempts: 3}}
			future := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), spec.RetainedActivity, request)
			scheduled = append(scheduled, pending{selection.SelectionID, request, future})
			progress.line(selection.SelectionID, spec.ID, StepRunning, "", nil)
			for i := range progress.Steps {
				if progress.Steps[i].Step == stepKey(selection.SelectionID, spec.ID) {
					progress.Steps[i].ActivityID, progress.Steps[i].ActivityType = request.RequestID, spec.RetainedActivity
				}
			}
		}
	}
	failed, completed := 0, 0
	for _, item := range scheduled {
		var result RetainedPageResult
		if err := item.future.Get(ctx, &result); err != nil {
			if temporal.IsCanceledError(err) {
				return progress, err
			}
			failed++
			progress.line(item.label, item.request.Extractor, StepFailed, "retained extraction Activity failed; inspect its execution", nil)
			continue
		}
		if err := validateRetainedReceipt(item.request, result); err != nil {
			failed++
			progress.line(item.label, item.request.Extractor, StepFailed, err.Error(), nil)
			continue
		}
		progress.RetainedResults = append(progress.RetainedResults, result)
		status, detail := StepCompleted, result.Status
		switch result.Status {
		case "failed":
			failed++
			status = StepFailed
		case "unsupported":
			flagged = true
			status = StepSkipped
		case "partial":
			completed++
			flagged = true
		default:
			completed++
		}
		progress.line(item.label, item.request.Extractor, status, detail, map[string]int{"selected": result.Selected, "processed": result.Processed, "unsupported": result.Unsupported, "failed": result.Failed, "entities": result.Entities, "events": result.Events})
		for i := range progress.Steps {
			if progress.Steps[i].Step == stepKey(item.label, item.request.Extractor) {
				progress.Steps[i].Ref = result.ReceiptRef
				progress.Steps[i].ActivityID = item.request.RequestID
			}
		}
	}
	if failed > 0 && completed == 0 {
		progress.Outcome = OutcomeFailed
		return progress, temporal.NewNonRetryableApplicationError("all scheduled retained extraction activities failed", "AllExtractionChildrenFailed", nil, progress)
	}
	progress.Outcome = OutcomeCompleted
	if failed > 0 || flagged {
		progress.Outcome = OutcomeCompletedFlagged
	}
	return progress, nil
}
