package temporal

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"reflect"

	"github.com/Cursedpotential/probata/engine/proffer"
	enumspb "go.temporal.io/api/enums/v1"
	historypb "go.temporal.io/api/history/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/converter"
)

// ResumeDocument starts one continuation for an exact completed partial execution.
// Inputs: authenticated actor and exact parent workflow/run/source-version pins. Outputs: deterministic execution IDs.
// Effects: bounded Temporal reads and a start; source replacements and client-authored receipts are never accepted.
func (s *ContextStarter) ResumeDocument(ctx context.Context, actor, workflowID, runID, sourceVersion string) (proffer.ContextStarted, error) {
	if actor == "" || workflowID == "" || len(workflowID) > 160 || runID == "" || len(runID) > 128 || sourceVersion == "" {
		return proffer.ContextStarted{}, errors.New("document resume requires exact actor, workflow, run and source pins")
	}
	described, err := s.client.DescribeWorkflowExecution(ctx, workflowID, runID)
	if err != nil {
		return proffer.ContextStarted{}, err
	}
	info := described.GetWorkflowExecutionInfo()
	owner, ownerErr := contextMemoField(info.GetMemo().GetFields(), "actor_subject_uid")
	contract, contractErr := contextMemoField(info.GetMemo().GetFields(), "context_contract")
	if ownerErr != nil || contractErr != nil || owner != actor || contract != proffer.ContextContractVersion ||
		info.GetExecution().GetWorkflowId() != workflowID || info.GetExecution().GetRunId() != runID ||
		info.GetStatus() != enumspb.WORKFLOW_EXECUTION_STATUS_COMPLETED {
		return proffer.ContextStarted{}, errors.New("document resume requires an owned completed execution")
	}
	var result proffer.WorkflowResult
	if err := s.client.GetWorkflow(ctx, workflowID, runID).Get(ctx, &result); err != nil {
		return proffer.ContextStarted{}, err
	}
	if result.Context == nil || result.Context.ActorSubjectUID != actor || result.Context.SourceVersionRef != sourceVersion {
		return proffer.ContextStarted{}, errors.New("document resume source or actor differs from the completed result")
	}
	iterator := s.client.GetWorkflowHistory(ctx, workflowID, runID, false, enumspb.HISTORY_EVENT_FILTER_TYPE_ALL_EVENT)
	var events []*historypb.HistoryEvent
	for iterator.HasNext() {
		if len(events) >= 512 {
			return proffer.ContextStarted{}, errors.New("document resume history exceeds bounded recovery window")
		}
		event, err := iterator.Next()
		if err != nil {
			return proffer.ContextStarted{}, err
		}
		events = append(events, event)
	}
	in, err := documentResumeFromHistory(workflowID, runID, *result.Context, events)
	if err != nil {
		return proffer.ContextStarted{}, err
	}
	if reason := in.ResumeBlockReason(); reason != "" {
		return proffer.ContextStarted{}, fmt.Errorf("document resume blocked: %s", reason)
	}
	encoded, err := json.Marshal(in)
	if err != nil {
		return proffer.ContextStarted{}, err
	}
	digest := sha256.Sum256(encoded)
	pin := hex.EncodeToString(digest[:])
	id := proffer.ContextWorkflowIDPrefix + "document-resume:" + pin
	run, err := s.client.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
		ID: id, TaskQueue: s.taskQueue,
		Memo:                     map[string]interface{}{"actor_subject_uid": actor, "context_contract": proffer.ContextContractVersion, "document_resume_sha256": pin},
		WorkflowIDReusePolicy:    enumspb.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE,
		WorkflowIDConflictPolicy: enumspb.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
	}, proffer.DocumentContextResumeWorkflowName, in)
	if err != nil {
		return proffer.ContextStarted{}, err
	}
	joined, err := s.client.DescribeWorkflowExecution(ctx, run.GetID(), run.GetRunID())
	if err != nil {
		return proffer.ContextStarted{}, err
	}
	joinedPin, err := contextMemoField(joined.GetWorkflowExecutionInfo().GetMemo().GetFields(), "document_resume_sha256")
	if err != nil || joinedPin != pin || run.GetID() != id {
		return proffer.ContextStarted{}, errors.New("document continuation identity mismatch")
	}
	return proffer.ContextStarted{WorkflowID: run.GetID(), RunID: run.GetRunID()}, nil
}

// documentResumeFromHistory rebuilds the completed prefix using recorded Activity inputs and results.
// Inputs: one exact completed history and its terminal result. Outputs: validated continuation input.
// Effects: none; use for legacy runs too, without trusting client-provided files or synthesizing receipts.
func documentResumeFromHistory(workflowID, runID string, prior proffer.ContextSummary, events []*historypb.HistoryEvent) (proffer.DocumentContextResumeInput, error) {
	in := proffer.DocumentContextResumeInput{ParentWorkflowID: workflowID, ParentRunID: runID, Prior: prior}
	stages, descriptors, err := proffer.DocumentContextPipeline(prior.PipelineRecipe)
	if err != nil {
		return in, err
	}
	want := -1
	for i, stage := range stages {
		if prior.Reason == "document_"+stage+"_failed" {
			want = i
		}
	}
	if want < 0 || prior.Status != "partial" || len(events) == 0 || len(events) > 512 {
		return in, errors.New("document history is not a bounded terminal partial")
	}
	dc := converter.GetDefaultDataConverter()
	var pending int64
	sawRequest := false
	for _, event := range events {
		if start := event.GetWorkflowExecutionStartedEventAttributes(); start != nil {
			if start.GetWorkflowType().GetName() == proffer.DocumentContextResumeWorkflowName {
				var previous proffer.DocumentContextResumeInput
				if err := dc.FromPayloads(start.Input, &previous); err != nil {
					return in, err
				}
				if err := previous.Validate(); err != nil {
					return in, err
				}
				if previous.Prior.ActorSubjectUID != prior.ActorSubjectUID || len(previous.Completed) > want {
					return in, errors.New("document continuation lineage differs")
				}
				in.Request, in.Completed = previous.Request, previous.Completed
			}
		}
		if scheduled := event.GetActivityTaskScheduledEventAttributes(); scheduled != nil {
			index := -1
			for i, descriptor := range descriptors {
				if scheduled.GetActivityType().GetName() == string(descriptor.ID) {
					index = i
				}
			}
			if index < 0 {
				continue
			}
			if index != len(in.Completed) || index > want || pending != 0 {
				return in, errors.New("document history has a noncontiguous stage graph")
			}
			var request proffer.DocumentContextRequest
			if err := dc.FromPayloads(scheduled.Input, &request); err != nil {
				return in, err
			}
			if request.WorkflowID != workflowID || request.TemporalRunID != runID || request.TemporalActivityID != string(descriptors[index].ID) {
				return in, errors.New("document Activity execution pins differ")
			}
			if in.Request.RequestID == "" {
				in.Request = request
			}
			expected := in.Request
			expected.WorkflowID, expected.TemporalRunID, expected.TemporalActivityID = request.WorkflowID, request.TemporalRunID, request.TemporalActivityID
			for _, receipt := range in.Completed {
				switch receipt.Stage {
				case "retained":
					expected.RetainedRef = receipt.BundleRef
					if expected.PipelineRecipe != "" {
						expected.GenerationRef, expected.ChunkerID = receipt.GenerationRef, receipt.ChunkerID
					}
				case "decoded":
					expected.DecodedRef = receipt.BundleRef
				case "prepared":
					expected.PreparedRef = receipt.BundleRef
				case "embedded":
					expected.EmbeddingsRef = receipt.BundleRef
				case "published":
					expected.PublicationRef = receipt.BundleRef
				case "scan_tag":
					expected.ScanTagRef = receipt.BundleRef
				case "split":
					expected.SplitRef = receipt.BundleRef
				}
			}
			if !reflect.DeepEqual(request, expected) {
				return in, errors.New("document Activity changed original request or predecessor pins")
			}
			pending, sawRequest = event.EventId, true
		}
		if completed := event.GetActivityTaskCompletedEventAttributes(); completed != nil && completed.ScheduledEventId == pending && pending != 0 {
			if len(in.Completed) < want {
				var receipt proffer.DocumentContextReceipt
				if err := dc.FromPayloads(completed.Result, &receipt); err != nil {
					return in, err
				}
				in.Completed = append(in.Completed, receipt)
				pending = 0
			}
		}
	}
	if !sawRequest || pending == 0 || len(in.Completed) != want {
		return in, errors.New("document history is missing its settled prefix or failed-stage request")
	}
	return in, in.Validate()
}
