package agent

import (
	"context"
	"encoding/json"
	"reflect"
	"testing"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
)

type taskTestRun struct {
	client.WorkflowRun
	id string
}

func (r taskTestRun) GetID() string    { return r.id }
func (r taskTestRun) GetRunID() string { return "run-test" }

type taskTestClient struct {
	TemporalAPI
	calls    int
	options  client.StartWorkflowOptions
	workflow interface{}
	request  packageprocess.ProcessRequest
}

func (c *taskTestClient) ExecuteWorkflow(_ context.Context, options client.StartWorkflowOptions, name interface{}, args ...interface{}) (client.WorkflowRun, error) {
	c.calls++
	c.options, c.workflow, c.request = options, name, args[0].(packageprocess.ProcessRequest)
	return taskTestRun{id: options.ID}, nil
}

func TestValidatedPackageTaskKeepsExactIdentityAndQueues(t *testing.T) {
	c := &taskTestClient{}
	starter := PackageTaskStarter{Temporal: c, WorkflowQueue: "workflow", ActivityQueue: "activity"}
	raw := json.RawMessage(`{"package_id":"pkg_fixture","request_key":"attempt","subject":"verified-owner","matter_id":"scope","vault_activity_task_queue":"vault"}`)
	id, err := PackageWorkflowID("pkg_fixture", "attempt")
	if err != nil {
		t.Fatal(err)
	}
	for i := 0; i < 2; i++ {
		got, err := starter.Start(context.Background(), raw)
		if err != nil || !reflect.DeepEqual(got, map[string]string{"workflow_id": id, "run_id": "run-test"}) {
			t.Fatalf("task result: %v, %v", got, err)
		}
		if c.workflow != packageprocess.PackageProcessWorkflowName || c.options.ID != id ||
			c.options.TaskQueue != "workflow" ||
			c.options.WorkflowIDConflictPolicy != enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING ||
			c.options.WorkflowIDReusePolicy != enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY ||
			c.options.WorkflowExecutionTimeout != 0 {
			t.Fatalf("changed submission options: %+v", c.options)
		}
		want := packageprocess.ProcessRequest{Subject: "verified-owner", MatterID: "scope", PackageID: "pkg_fixture", RequestKey: "attempt",
			ActivityTaskQueue: "activity", VaultActivityTaskQueue: "vault", ContextProductsVersion: ContextProductsVersion}
		if c.request != want {
			t.Fatalf("changed processing request: %+v", c.request)
		}
	}
	if c.calls != 2 {
		t.Fatalf("expected Temporal to receive both idempotent requests; got %d", c.calls)
	}
}

func TestValidatedPackageTaskRefusesInvalidCommandsBeforeTemporal(t *testing.T) {
	c := &taskTestClient{}
	starter := PackageTaskStarter{Temporal: c, WorkflowQueue: "workflow", ActivityQueue: "activity"}
	for _, input := range []string{
		`{"package_id":"pkg","request_key":"k","subject":"s","matter_id":"m","format":"x"}`,
		`{"package_id":"pkg","request_key":"k","subject":"s","matter_id":"m","activity_task_queue":"untrusted"}`,
		`{"package_id":"pkg","request_key":"k","subject":"","matter_id":"m"}`,
		`{"package_id":"pkg","subject":"s","matter_id":"m"}`,
	} {
		if _, err := starter.Start(context.Background(), json.RawMessage(input)); err == nil {
			t.Fatalf("accepted invalid command: %s", input)
		}
	}
	if c.calls != 0 {
		t.Fatalf("invalid commands started %d workflows", c.calls)
	}
	raw := json.RawMessage(`{"package_id":"pkg","request_key":"k","subject":"s","matter_id":"m"}`)
	if _, err := starter.Start(context.Background(), raw); err != nil || c.request.VaultActivityTaskQueue != "" {
		t.Fatalf("ordinary task unexpectedly requires vault queue: %+v, %v", c.request, err)
	}
}
