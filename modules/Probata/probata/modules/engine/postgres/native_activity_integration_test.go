package postgres

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"sync"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativeextraction"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/testsuite"
)

// associateNativeActivity executes the production Activity through SDK conversion against real injected authorities.
// Inputs: existing real SQL/producer fixture. Outputs: decoded compact receipt/error. Effects: actual optional association.
func associateNativeActivity(ctx context.Context, w *nativeextraction.Worker, in nativeextraction.Request, i nativeextraction.ResultInspector) (nativeextraction.Receipt, error) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	a := &nativeextraction.Activities{Worker: w, Inspector: i}
	env.RegisterActivity(a.Associate)
	value, err := env.ExecuteActivity(a.Associate, in)
	var r nativeextraction.Receipt
	if err == nil {
		err = value.Get(&r)
	}
	return r, err
}

// verifyNativeActivity executes the production read Activity through SDK conversion with no extraction fallback.
// Inputs: real scoped SQL/result selector. Outputs: decoded receipt/error. Effects: actual cold metadata/file reads only.
func verifyNativeActivity(ctx context.Context, w *nativeextraction.Worker, s collectionreview.Scope, in collectionreview.ResultSelection, i nativeextraction.ResultInspector) (nativeextraction.Receipt, error) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	a := &nativeextraction.Activities{Worker: w, Inspector: i}
	env.RegisterActivity(a.Verify)
	value, err := env.ExecuteActivity(a.Verify, nativeextraction.VerifyRequest{Scope: s, Selection: in})
	var r nativeextraction.Receipt
	if err == nil {
		err = value.Get(&r)
	}
	return r, err
}

// verifyNativeWorkflow runs actual Activities/producer/inspector/SQL in the deterministic SDK workflow environment.
// Inputs: registered exact historical request. Outputs: serialized boundary transcript and independently verified receipt.
// Effects: identical operation replay plus cold reads; no Temporal service or namespace is contacted.
func verifyNativeWorkflow(t *testing.T, w *nativeextraction.Worker, in nativeextraction.Request, i nativeextraction.ResultInspector, root string, want nativeextraction.Receipt) {
	t.Helper()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.SetTestTimeout(2 * time.Minute)
	a := &nativeextraction.Activities{Worker: w, Inspector: i}
	nativeextraction.RegisterActivities(env, a)
	var mu sync.Mutex
	transcript := []any{in}
	env.SetOnActivityStartedListener(func(info *activity.Info, _ context.Context, args converter.EncodedValues) {
		var payload any
		if info.ActivityType.Name == nativeextraction.AssociateActivityName {
			var p nativeextraction.Request
			if err := args.Get(&p); err != nil {
				t.Fatal(err)
			}
			payload = p
		} else {
			var p nativeextraction.VerifyRequest
			if err := args.Get(&p); err != nil {
				t.Fatal(err)
			}
			payload = p
		}
		mu.Lock()
		defer mu.Unlock()
		transcript = append(transcript, map[string]any{"activity": info.ActivityType.Name, "activity_id": info.ActivityID, "attempt": info.Attempt, "input": payload})
	})
	env.ExecuteWorkflow(nativeextraction.Workflow, in)
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var out nativeextraction.Progress
	if err := env.GetWorkflowResult(&out); err != nil {
		t.Fatal(err)
	}
	if out.Association != "acknowledged" || out.Verification != "verified" || out.Receipt == nil || !reflect.DeepEqual(*out.Receipt, want) {
		t.Fatalf("workflow result: %+v", out)
	}
	query, err := env.QueryWorkflow(nativeextraction.StatusQuery)
	if err != nil {
		t.Fatal(err)
	}
	var progress nativeextraction.Progress
	if query.Get(&progress) != nil || !reflect.DeepEqual(progress, out) {
		t.Fatal("query differs")
	}
	transcript = append(transcript, out)
	raw, err := json.MarshalIndent(transcript, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	var data any
	if json.Unmarshal(raw, &data) != nil {
		t.Fatal("invalid transcript")
	}
	var inspect func(any)
	inspect = func(v any) {
		switch x := v.(type) {
		case map[string]any:
			for k, y := range x {
				switch k {
				case "units", "observations", "entities", "content", "evidence_quote", "source_support":
					t.Fatal("private payload escaped", k)
				}
				inspect(y)
			}
		case []any:
			for _, y := range x {
				inspect(y)
			}
		}
	}
	inspect(data)
	replayNativeHistory(t, in, want, root)
	if err = os.WriteFile(filepath.Join(root, "native-workflow-sdk-transcript.json"), raw, 0600); err != nil {
		t.Fatal(err)
	}
}
