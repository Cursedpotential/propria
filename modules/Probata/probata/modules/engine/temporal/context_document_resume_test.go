package temporal

import (
	"context"
	"reflect"
	"testing"

	"github.com/Cursedpotential/probata/engine/proffer"
	commonpb "go.temporal.io/api/common/v1"
	enumspb "go.temporal.io/api/enums/v1"
	historypb "go.temporal.io/api/history/v1"
	workflowpb "go.temporal.io/api/workflow/v1"
	workflowservice "go.temporal.io/api/workflowservice/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/converter"
)

// resumeHistoryFixture records real Temporal protobuf contracts for an interrupted document graph.
// Inputs: missing stage. Outputs: original request, terminal result and history. Effects: none; synthetic only.
func resumeHistoryFixture(t *testing.T, missing int) (proffer.DocumentContextRequest, proffer.ContextSummary, []*historypb.HistoryEvent) {
	return resumeHistoryRecipeFixture(t, missing, "")
}

// resumeHistoryRecipeFixture records one exact legacy or v2 stage graph for recovery tests.
// Inputs: missing stage and recipe. Outputs: synthetic recorded inputs/results. Effects: none.
func resumeHistoryRecipeFixture(t *testing.T, missing int, recipe string) (proffer.DocumentContextRequest, proffer.ContextSummary, []*historypb.HistoryEvent) {
	t.Helper()
	r := proffer.DocumentContextRequest{ContractVersion: proffer.DocumentContextContract, RequestID: "context-source:original", WorkflowID: "context-source:original", TemporalRunID: "run-original", SourceRef: "b2://fixture/story", SourceVersionID: "version-original", ProviderVersionID: "native-version", SourceKind: "narrative", SourceFormat: "markdown", Attribution: "owner_account", Title: "Story", ContextResourceBounds: proffer.ContextResourceBounds{MaxSourceBytes: 32 << 20, MaxRecords: 1024, MaxTextBytes: 2 << 20, MaxChunks: 256, MaxModelCalls: 8}}
	stages, descriptors, err := proffer.DocumentContextPipeline(recipe)
	if err != nil {
		t.Fatal(err)
	}
	summary := proffer.ContextSummary{ActorSubjectUID: "owner", SourceVersionRef: r.SourceVersionID, ReceiptRef: "registration", Status: "partial", Reason: "document_" + stages[missing] + "_failed", SearchStatus: "verification_pending"}
	if recipe != "" {
		r.PipelineRecipe, r.SourceWorkflowID = recipe, r.WorkflowID
		summary.PipelineRecipe, summary.SourceWorkflowID = recipe, r.WorkflowID
	}
	base := r
	var events []*historypb.HistoryEvent
	for i := 0; i <= missing; i++ {
		r.TemporalActivityID = string(descriptors[i].ID)
		payloads, err := converter.GetDefaultDataConverter().ToPayloads(r)
		if err != nil {
			t.Fatal(err)
		}
		id := int64(i*2 + 1)
		events = append(events, &historypb.HistoryEvent{EventId: id, Attributes: &historypb.HistoryEvent_ActivityTaskScheduledEventAttributes{ActivityTaskScheduledEventAttributes: &historypb.ActivityTaskScheduledEventAttributes{ActivityType: &commonpb.ActivityType{Name: r.TemporalActivityID}, Input: payloads}}})
		if i == missing {
			break
		}
		receipt := proffer.DocumentContextReceipt{ContractVersion: proffer.DocumentContextContract, Stage: stages[i], Status: "complete", BundleRef: "file:///fixture/" + stages[i] + ".json", BodyRef: "file:///fixture/body.raw", Records: 1, Chunks: 2, Vectors: 2, Dimensions: 2048, ModelID: "recorded-model", ModelCalls: 1, ChunkerID: "recorded-chonkie", ObjectsWritten: 2, ObjectsVerified: 2}
		if recipe != "" {
			receipt.PipelineRecipe, receipt.SourceWorkflowID, receipt.GenerationRef = recipe, r.SourceWorkflowID, "file:///fixture/generation"
		}
		payloads, err = converter.GetDefaultDataConverter().ToPayloads(receipt)
		if err != nil {
			t.Fatal(err)
		}
		events = append(events, &historypb.HistoryEvent{EventId: id + 1, Attributes: &historypb.HistoryEvent_ActivityTaskCompletedEventAttributes{ActivityTaskCompletedEventAttributes: &historypb.ActivityTaskCompletedEventAttributes{ScheduledEventId: id, Result: payloads}}})
		switch stages[i] {
		case "retained":
			r.RetainedRef, summary.RetainedRef, summary.BodyRef = receipt.BundleRef, receipt.BundleRef, receipt.BodyRef
			if recipe != "" {
				r.GenerationRef, r.ChunkerID = receipt.GenerationRef, receipt.ChunkerID
				summary.GenerationRef, summary.ChunkerID = r.GenerationRef, r.ChunkerID
			}
		case "decoded":
			r.DecodedRef, summary.DecodedRef = receipt.BundleRef, receipt.BundleRef
		case "prepared":
			r.PreparedRef, summary.PreparedRef, summary.Chunks = receipt.BundleRef, receipt.BundleRef, receipt.Chunks
		case "embedded":
			r.EmbeddingsRef, summary.EmbeddingsRef = receipt.BundleRef, receipt.BundleRef
		case "published":
			r.PublicationRef, summary.PublicationRef = receipt.BundleRef, receipt.BundleRef
		case "scan_tag":
			r.ScanTagRef, summary.ScanTagRef = receipt.BundleRef, receipt.BundleRef
		case "split":
			r.SplitRef, summary.SplitRef = receipt.BundleRef, receipt.BundleRef
		}
	}
	return base, summary, events
}

// TestDocumentV2HistoryPins preserves the eight-stage graph and rejects changed generation requests.
// Inputs: reference-only recorded v2 history. Outputs: exact original recipe/prefix or error.
// Effects: none; no inferred upgrade of legacy receipts.
func TestDocumentV2HistoryPins(t *testing.T) {
	base, summary, events := resumeHistoryRecipeFixture(t, 7, proffer.DocumentContextV2Recipe)
	in, err := documentResumeFromHistory(base.WorkflowID, base.TemporalRunID, summary, events)
	if err != nil {
		t.Fatal(err)
	}
	if len(in.Completed) != 7 || in.Request.PipelineRecipe != proffer.DocumentContextV2Recipe || in.Request.SourceWorkflowID != base.WorkflowID || in.Request.GenerationRef != "" || in.Completed[2].Stage != "scan_tag" || in.Completed[3].Stage != "split" {
		t.Fatalf("lost immutable v2 prefix: %+v", in)
	}
	var request proffer.DocumentContextRequest
	converter.GetDefaultDataConverter().FromPayloads(events[4].GetActivityTaskScheduledEventAttributes().Input, &request)
	request.GenerationRef = "file:///replacement"
	events[4].GetActivityTaskScheduledEventAttributes().Input, _ = converter.GetDefaultDataConverter().ToPayloads(request)
	if _, err := documentResumeFromHistory(base.WorkflowID, base.TemporalRunID, summary, events); err == nil {
		t.Fatal("changed generation accepted")
	}
}

// TestDocumentResumeHistoryPins rejects source replacement, missing receipts and wrong execution pins.
// Inputs: recorded Temporal event fixtures. Outputs: exact prefix or error. Effects: none.
func TestDocumentResumeHistoryPins(t *testing.T) {
	base, summary, events := resumeHistoryFixture(t, 5)
	in, err := documentResumeFromHistory(base.WorkflowID, base.TemporalRunID, summary, events)
	if err != nil {
		t.Fatal(err)
	}
	if len(in.Completed) != 5 || in.Request.RequestID != base.RequestID || in.Request.ProviderVersionID != base.ProviderVersionID || in.ResumeBlockReason() != "" {
		t.Fatalf("lost exact prefix: %+v", in)
	}
	for _, mutate := range []func(*proffer.ContextSummary, []*historypb.HistoryEvent){
		func(s *proffer.ContextSummary, _ []*historypb.HistoryEvent) { s.SourceVersionRef = "replacement" },
		func(s *proffer.ContextSummary, _ []*historypb.HistoryEvent) { s.PreparedRef = "replacement" },
		func(_ *proffer.ContextSummary, e []*historypb.HistoryEvent) {
			e[3].GetActivityTaskCompletedEventAttributes().ScheduledEventId = 999
		},
		func(_ *proffer.ContextSummary, e []*historypb.HistoryEvent) {
			var r proffer.DocumentContextRequest
			converter.GetDefaultDataConverter().FromPayloads(e[4].GetActivityTaskScheduledEventAttributes().Input, &r)
			r.ProviderVersionID = "replacement"
			e[4].GetActivityTaskScheduledEventAttributes().Input, _ = converter.GetDefaultDataConverter().ToPayloads(r)
		},
	} {
		_, s, e := resumeHistoryFixture(t, 5)
		mutate(&s, e)
		if _, err := documentResumeFromHistory(base.WorkflowID, base.TemporalRunID, s, e); err == nil {
			t.Fatal("accepted altered history")
		}
	}
	if _, err := documentResumeFromHistory(base.WorkflowID, "replacement-run", summary, events); err == nil {
		t.Fatal("accepted replacement run")
	}
}

// TestDocumentResumeHistoryChain reuses the inherited prefix after a verification continuation also fails.
// Inputs: original and continuation start/schedule histories. Outputs: unchanged original generation and new parent.
// Effects: protobuf conversion only; no Activity dispatch or providers.
func TestDocumentResumeHistoryChain(t *testing.T) {
	base, summary, events := resumeHistoryFixture(t, 5)
	previous, err := documentResumeFromHistory(base.WorkflowID, base.TemporalRunID, summary, events)
	if err != nil {
		t.Fatal(err)
	}
	payloads, err := converter.GetDefaultDataConverter().ToPayloads(previous)
	if err != nil {
		t.Fatal(err)
	}
	start := &historypb.HistoryEvent{EventId: 1, Attributes: &historypb.HistoryEvent_WorkflowExecutionStartedEventAttributes{WorkflowExecutionStartedEventAttributes: &historypb.WorkflowExecutionStartedEventAttributes{WorkflowType: &commonpb.WorkflowType{Name: proffer.DocumentContextResumeWorkflowName}, Input: payloads}}}
	last := events[len(events)-1]
	var request proffer.DocumentContextRequest
	if err := converter.GetDefaultDataConverter().FromPayloads(last.GetActivityTaskScheduledEventAttributes().Input, &request); err != nil {
		t.Fatal(err)
	}
	request.WorkflowID, request.TemporalRunID = "context-source:document-resume:one", "resume-run-one"
	last.GetActivityTaskScheduledEventAttributes().Input, err = converter.GetDefaultDataConverter().ToPayloads(request)
	if err != nil {
		t.Fatal(err)
	}
	next, err := documentResumeFromHistory(request.WorkflowID, request.TemporalRunID, summary, []*historypb.HistoryEvent{start, last})
	if err != nil {
		t.Fatal(err)
	}
	if next.ParentRunID != request.TemporalRunID || next.Request.RequestID != base.RequestID || !reflect.DeepEqual(next.Completed, previous.Completed) {
		t.Fatal("continuation changed original immutable generation")
	}
	if _, err := documentResumeFromHistory(request.WorkflowID, request.TemporalRunID, summary, []*historypb.HistoryEvent{start}); err == nil {
		t.Fatal("accepted history without failed-stage request")
	}
}

type documentRun struct {
	client.WorkflowRun
	id, run string
	result  proffer.WorkflowResult
}

func (r documentRun) GetID() string    { return r.id }
func (r documentRun) GetRunID() string { return r.run }
func (r documentRun) Get(_ context.Context, out interface{}) error {
	reflect.ValueOf(out).Elem().Set(reflect.ValueOf(r.result))
	return nil
}

type documentEvents struct {
	events []*historypb.HistoryEvent
	at     int
}

func (i *documentEvents) HasNext() bool { return i.at < len(i.events) }
func (i *documentEvents) Next() (*historypb.HistoryEvent, error) {
	e := i.events[i.at]
	i.at++
	return e, nil
}

type documentClient struct {
	client.Client
	summary proffer.ContextSummary
	events  []*historypb.HistoryEvent
	starts  []client.StartWorkflowOptions
	inputs  []proffer.DocumentContextResumeInput
	owner   string
}

func (c *documentClient) DescribeWorkflowExecution(_ context.Context, id, run string) (*workflowservice.DescribeWorkflowExecutionResponse, error) {
	memo := map[string]interface{}{"actor_subject_uid": c.owner, "context_contract": proffer.ContextContractVersion}
	for _, options := range c.starts {
		if options.ID == id {
			memo = options.Memo
		}
	}
	fields := map[string]*commonpb.Payload{}
	for k, v := range memo {
		fields[k], _ = converter.GetDefaultDataConverter().ToPayload(v)
	}
	return &workflowservice.DescribeWorkflowExecutionResponse{WorkflowExecutionInfo: &workflowpb.WorkflowExecutionInfo{Execution: &commonpb.WorkflowExecution{WorkflowId: id, RunId: run}, Status: enumspb.WORKFLOW_EXECUTION_STATUS_COMPLETED, Memo: &commonpb.Memo{Fields: fields}}}, nil
}
func (c *documentClient) GetWorkflow(_ context.Context, id, run string) client.WorkflowRun {
	return documentRun{id: id, run: run, result: proffer.WorkflowResult{Context: &c.summary}}
}
func (c *documentClient) GetWorkflowHistory(_ context.Context, _, _ string, _ bool, _ enumspb.HistoryEventFilterType) client.HistoryEventIterator {
	return &documentEvents{events: c.events}
}
func (c *documentClient) ExecuteWorkflow(_ context.Context, options client.StartWorkflowOptions, _ interface{}, args ...interface{}) (client.WorkflowRun, error) {
	c.starts = append(c.starts, options)
	c.inputs = append(c.inputs, args[0].(proffer.DocumentContextResumeInput))
	return documentRun{id: options.ID, run: "resume-run"}, nil
}

// TestDocumentResumeStarterDeduplicatesParent binds repeat clicks to one exact original generation and actor.
// Inputs: fake Temporal service containing recorded history. Outputs: deterministic ID and reject-duplicate policy.
// Effects: recorded client calls only, never live workflow execution.
func TestDocumentResumeStarterDeduplicatesParent(t *testing.T) {
	base, summary, events := resumeHistoryFixture(t, 5)
	c := &documentClient{summary: summary, events: events, owner: "owner"}
	s, _ := NewContextStarter(c, "proffer-v1")
	a, err := s.ResumeDocument(context.Background(), "owner", base.WorkflowID, base.TemporalRunID, base.SourceVersionID)
	if err != nil {
		t.Fatal(err)
	}
	b, err := s.ResumeDocument(context.Background(), "owner", base.WorkflowID, base.TemporalRunID, base.SourceVersionID)
	if err != nil {
		t.Fatal(err)
	}
	if a != b || len(c.starts) != 2 || c.starts[0].ID != c.starts[1].ID || c.starts[0].WorkflowIDReusePolicy != enumspb.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE || c.starts[0].WorkflowIDConflictPolicy != enumspb.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING || c.inputs[0].Request.RequestID != base.RequestID {
		t.Fatal("continuation identity or policy drift")
	}
	if _, err = s.ResumeDocument(context.Background(), "other", base.WorkflowID, base.TemporalRunID, base.SourceVersionID); err == nil || len(c.starts) != 2 {
		t.Fatal("cross actor started")
	}
	if _, err = s.ResumeDocument(context.Background(), "owner", base.WorkflowID, base.TemporalRunID, "replacement"); err == nil || len(c.starts) != 2 {
		t.Fatal("replacement source started")
	}
	for _, missing := range []int{2, 3, 4} {
		_, c.summary, c.events = resumeHistoryFixture(t, missing)
		if _, err = s.ResumeDocument(context.Background(), "owner", base.WorkflowID, base.TemporalRunID, base.SourceVersionID); err == nil || len(c.starts) != 2 {
			t.Fatal("uncertain provider/publication repeated")
		}
	}
}

// TestDocumentColdMetadataUsesOriginalStart recovers metadata without guessing a retained generation.
// Inputs: exact legacy document start and continuation start. Outputs: original provenance, not attempt identity.
// Effects: fake one-event Temporal reads only.
func TestDocumentColdMetadataUsesOriginalStart(t *testing.T) {
	in := proffer.WorkflowInput{ActorSubjectUID: "owner", SourceRef: "b2://fixture/story", DeclaredFormat: "markdown", DocumentTitle: "My account", DocumentAttribution: "owner_account"}
	payloads, _ := converter.GetDefaultDataConverter().ToPayloads(in)
	start := &historypb.HistoryEvent{Attributes: &historypb.HistoryEvent_WorkflowExecutionStartedEventAttributes{WorkflowExecutionStartedEventAttributes: &historypb.WorkflowExecutionStartedEventAttributes{WorkflowType: &commonpb.WorkflowType{Name: "ProfferWorkflow"}, Input: payloads}}}
	c := &documentClient{events: []*historypb.HistoryEvent{start}}
	s, _ := NewContextStarter(c, "proffer-v1")
	summary := proffer.ContextSummary{ActorSubjectUID: "owner"}
	s.populateDocumentMetadata(context.Background(), "context-source:original", "run-original", &summary)
	if summary.SourceWorkflowID != "context-source:original" || summary.Title != in.DocumentTitle || summary.SourceRef != string(in.SourceRef) || summary.GenerationRef != "" {
		t.Fatalf("metadata drift: %+v", summary)
	}
	base, prior, events := resumeHistoryFixture(t, 5)
	resume, err := documentResumeFromHistory(base.WorkflowID, base.TemporalRunID, prior, events)
	if err != nil {
		t.Fatal(err)
	}
	start.GetWorkflowExecutionStartedEventAttributes().WorkflowType.Name = proffer.DocumentContextResumeWorkflowName
	start.GetWorkflowExecutionStartedEventAttributes().Input, _ = converter.GetDefaultDataConverter().ToPayloads(resume)
	summary = proffer.ContextSummary{ActorSubjectUID: "owner"}
	s.populateDocumentMetadata(context.Background(), "context-source:new-attempt", "new-run", &summary)
	if summary.SourceWorkflowID != base.WorkflowID || summary.Title != base.Title || summary.GenerationRef != "" {
		t.Fatalf("attempt replaced source metadata: %+v", summary)
	}
	summary = proffer.ContextSummary{ActorSubjectUID: "other"}
	s.populateDocumentMetadata(context.Background(), "context-source:new-attempt", "new-run", &summary)
	if summary.SourceRef != "" {
		t.Fatal("mismatched start actor supplied metadata")
	}
}
