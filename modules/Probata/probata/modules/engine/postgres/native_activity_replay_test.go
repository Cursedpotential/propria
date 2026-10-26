package postgres

import (
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativeextraction"
	commonpb "go.temporal.io/api/common/v1"
	enumspb "go.temporal.io/api/enums/v1"
	historypb "go.temporal.io/api/history/v1"
	taskqueuepb "go.temporal.io/api/taskqueue/v1"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
	"google.golang.org/protobuf/encoding/protojson"
	"google.golang.org/protobuf/types/known/durationpb"
	"google.golang.org/protobuf/types/known/timestamppb"
)

// replayNativeHistory constructs explicit SDK history events from the real fixture request and persisted receipt.
// Inputs: actual metadata-only boundaries. Outputs: replay proof and retained synthetic history JSON.
// Effects: SDK replay only; this is not history fetched from a deployed Temporal namespace.
func replayNativeHistory(t *testing.T, in nativeextraction.Request, r nativeextraction.Receipt, root string) {
	t.Helper()
	dc := converter.GetDefaultDataConverter()
	payload := func(v any) *commonpb.Payloads {
		p, e := dc.ToPayloads(v)
		if e != nil {
			t.Fatal(e)
		}
		return p
	}
	history := &historypb.History{}
	event := func(kind enumspb.EventType) *historypb.HistoryEvent {
		e := &historypb.HistoryEvent{EventId: int64(len(history.Events) + 1), EventType: kind, EventTime: timestamppb.New(time.Unix(1700000000+int64(len(history.Events)), 0))}
		history.Events = append(history.Events, e)
		return e
	}
	queue := &taskqueuepb.TaskQueue{Name: "u01-isolated-sdk"}
	e := event(enumspb.EVENT_TYPE_WORKFLOW_EXECUTION_STARTED)
	e.Attributes = &historypb.HistoryEvent_WorkflowExecutionStartedEventAttributes{WorkflowExecutionStartedEventAttributes: &historypb.WorkflowExecutionStartedEventAttributes{WorkflowType: &commonpb.WorkflowType{Name: nativeextraction.WorkflowName}, TaskQueue: queue, Input: payload(in), WorkflowTaskTimeout: durationpb.New(time.Minute)}}
	task := func(complete bool) int64 {
		s := event(enumspb.EVENT_TYPE_WORKFLOW_TASK_SCHEDULED)
		s.Attributes = &historypb.HistoryEvent_WorkflowTaskScheduledEventAttributes{WorkflowTaskScheduledEventAttributes: &historypb.WorkflowTaskScheduledEventAttributes{TaskQueue: queue, StartToCloseTimeout: durationpb.New(time.Minute)}}
		b := event(enumspb.EVENT_TYPE_WORKFLOW_TASK_STARTED)
		b.Attributes = &historypb.HistoryEvent_WorkflowTaskStartedEventAttributes{WorkflowTaskStartedEventAttributes: &historypb.WorkflowTaskStartedEventAttributes{ScheduledEventId: s.EventId, Identity: "u01-sdk"}}
		if !complete {
			return b.EventId
		}
		c := event(enumspb.EVENT_TYPE_WORKFLOW_TASK_COMPLETED)
		c.Attributes = &historypb.HistoryEvent_WorkflowTaskCompletedEventAttributes{WorkflowTaskCompletedEventAttributes: &historypb.WorkflowTaskCompletedEventAttributes{ScheduledEventId: s.EventId, StartedEventId: b.EventId, Identity: "u01-sdk"}}
		return c.EventId
	}
	for _, step := range []struct {
		name, suffix string
		input        any
	}{
		{nativeextraction.AssociateActivityName, "-associate", in},
		{nativeextraction.VerifyActivityName, "-verify", nativeextraction.VerifyRequest{Scope: in.Scope, Selection: collectionreview.ResultSelection{CollectionID: in.CollectionID, CollectionRevision: in.CollectionRevision, ResultRef: r.ResultRef, ResultVersion: r.ResultVersion}}},
	} {
		taskID := task(true)
		s := event(enumspb.EVENT_TYPE_ACTIVITY_TASK_SCHEDULED)
		s.Attributes = &historypb.HistoryEvent_ActivityTaskScheduledEventAttributes{ActivityTaskScheduledEventAttributes: &historypb.ActivityTaskScheduledEventAttributes{ActivityId: nativeextraction.OperationID(in) + step.suffix, ActivityType: &commonpb.ActivityType{Name: step.name}, TaskQueue: queue, Input: payload(step.input), WorkflowTaskCompletedEventId: taskID, StartToCloseTimeout: durationpb.New(6 * time.Minute), ScheduleToCloseTimeout: durationpb.New(20 * time.Minute), RetryPolicy: &commonpb.RetryPolicy{InitialInterval: durationpb.New(time.Second), BackoffCoefficient: 2, MaximumInterval: durationpb.New(10 * time.Second), MaximumAttempts: 3}}}
		b := event(enumspb.EVENT_TYPE_ACTIVITY_TASK_STARTED)
		b.Attributes = &historypb.HistoryEvent_ActivityTaskStartedEventAttributes{ActivityTaskStartedEventAttributes: &historypb.ActivityTaskStartedEventAttributes{ScheduledEventId: s.EventId, Identity: "u01-sdk", Attempt: 1}}
		c := event(enumspb.EVENT_TYPE_ACTIVITY_TASK_COMPLETED)
		c.Attributes = &historypb.HistoryEvent_ActivityTaskCompletedEventAttributes{ActivityTaskCompletedEventAttributes: &historypb.ActivityTaskCompletedEventAttributes{ScheduledEventId: s.EventId, StartedEventId: b.EventId, Identity: "u01-sdk", Result: payload(r)}}
	}
	task(false)
	replayer := worker.NewWorkflowReplayer()
	replayer.RegisterWorkflowWithOptions(nativeextraction.Workflow, workflow.RegisterOptions{Name: nativeextraction.WorkflowName})
	if err := replayer.ReplayWorkflowHistory(nil, history); err != nil {
		t.Fatal(err)
	}
	raw, err := (protojson.MarshalOptions{Indent: "  "}).Marshal(history)
	if err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(filepath.Join(root, "native-workflow-synthetic-replay-history.json"), raw, 0600); err != nil {
		t.Fatal(err)
	}
}
