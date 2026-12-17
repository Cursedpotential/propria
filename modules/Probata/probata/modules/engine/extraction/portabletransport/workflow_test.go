package portabletransport

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"os"
	"testing"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/testsuite"
)

type recordingTransportClient struct{ options []client.StartWorkflowOptions }

func (c *recordingTransportClient) ExecuteWorkflow(_ context.Context, o client.StartWorkflowOptions, name interface{}, args ...interface{}) (client.WorkflowRun, error) {
	if name != WorkflowName || len(args) != 1 {
		return nil, errors.New("unexpected start contract")
	}
	c.options = append(c.options, o)
	return nil, nil
}

// TestTransportStartPinsRequestAndJoins verifies running and closed duplicate policies at the real entry point.
// Inputs: repeated and changed requests plus invalid policy; outputs: exact IDs/options and no invalid start.
// Effects: recording client only; choose to cover uncertain-start recovery without a live server.
func TestTransportStartPinsRequestAndJoins(t *testing.T) {
	c := &recordingTransportClient{}
	in := TransportInput{ContractVersion: TransportContract, MaterializeInput: MaterializeInput{Operation: "start", Source: Source{Provider: "linode", Bucket: "synthetic", Key: "package.zip", Version: "v1", Bytes: 22}, OperatingMode: "LIVE"}, ReadPolicy: ReadPolicy{1, 64, 64, 64, 1 << 20}}
	for i := 0; i < 2; i++ {
		if _, e := Start(context.Background(), c, "synthetic-queue", in); e != nil {
			t.Fatal(e)
		}
	}
	in.Source.Version = "v2"
	if _, e := Start(context.Background(), c, "synthetic-queue", in); e != nil {
		t.Fatal(e)
	}
	if c.options[0].ID != c.options[1].ID || c.options[0].ID == c.options[2].ID {
		t.Fatal("start identity is not request pinned")
	}
	for _, o := range c.options {
		if o.TaskQueue != "synthetic-queue" || o.WorkflowIDReusePolicy != enumspb.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE || o.WorkflowIDConflictPolicy != enumspb.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING || o.WorkflowExecutionErrorWhenAlreadyStarted {
			t.Fatal("start does not reuse exact execution")
		}
	}
	in.OperatingMode = "DEV"
	if _, e := Start(context.Background(), c, "synthetic-queue", in); e == nil || len(c.options) != 3 {
		t.Fatal("invalid start dispatched")
	}
}

// TestWorkflowRetainedPagesRetryAndRestart exercises real Activities and a committed-page lost reply.
// Inputs: retained synthetic ZIP; outputs: exact ordinals/bytes, reference-only progress and stable replay.
// Effects: isolated test files only; choose over mocks of the materialization/read implementation.
func TestWorkflowRetainedPagesRetryAndRestart(t *testing.T) {
	s, source, store := fixture(t, zipBytes(t))
	in := TransportInput{ContractVersion: TransportContract, MaterializeInput: MaterializeInput{Operation: "workflow", Source: source, OperatingMode: "LIVE"}, ReadPolicy: ReadPolicy{1, 64, 64, 64, 1 << 20}}
	for run := 0; run < 2; run++ {
		var suite testsuite.WorkflowTestSuite
		env := suite.NewTestWorkflowEnvironment()
		a := &Activities{Spool: s}
		RegisterWorkflow(env)
		env.RegisterActivityWithOptions(a.Materialize, activity.RegisterOptions{Name: MaterializeActivity})
		lost := false
		seen := map[int]string{}
		env.RegisterActivityWithOptions(func(ctx context.Context, input MembersInput) (PageReceipt, error) {
			r, err := a.ReadMembers(ctx, input)
			if err != nil {
				return r, err
			}
			seen[r.Start.Next] = r.Path
			if r.Start.Next == 1 && !lost {
				lost = true
				return PageReceipt{}, errors.New("synthetic committed-page reply lost")
			}
			return r, nil
		}, activity.RegisterOptions{Name: ReadMembersActivity})
		env.ExecuteWorkflow(WorkflowName, in)
		if err := env.GetWorkflowError(); err != nil {
			t.Fatal(err)
		}
		var out TransportResult
		if err := env.GetWorkflowResult(&out); err != nil {
			t.Fatal(err)
		}
		if out.Pages != 3 || out.Members != 3 || !out.EnumerationDone || out.HasIssues || !lost || len(seen) != 3 {
			t.Fatalf("wrong result: %+v", out)
		}
		raw, _ := json.Marshal(out)
		if bytes.Contains(raw, []byte("duplicate.txt")) || bytes.Contains(raw, []byte("first")) {
			t.Fatal("source content in workflow result")
		}
		for i, want := range []string{"first", "second", "last"} {
			raw, err := os.ReadFile(seen[i])
			if err != nil {
				t.Fatal(err)
			}
			var page MemberPage
			if json.Unmarshal(raw, &page) != nil || len(page.Members) != 1 || page.Members[0].Ordinal != i || string(page.Members[0].Data) != want {
				t.Fatal("retained member differs")
			}
		}
	}
	if store.opens != 1 {
		t.Fatalf("restart GET count %d", store.opens)
	}
}

// TestWorkflowPolicyAndReceiptFailures stops invalid requests or receipts before dependent dispatch.
// Inputs: Dev/policy drift, bad lease, page cursor/path drift and explicit issues; outputs: bounded errors.
// Effects: synthetic retained files only. Choose to verify workflow decisions rather than mock only success.
func TestWorkflowPolicyAndReceiptFailures(t *testing.T) {
	for _, scenario := range []string{"dev", "policy", "lease", "cursor", "path", "issues"} {
		t.Run(scenario, func(t *testing.T) {
			s, source, _ := fixture(t, zipBytes(t))
			in := TransportInput{ContractVersion: TransportContract, MaterializeInput: MaterializeInput{Operation: "failure", Source: source, OperatingMode: "LIVE"}, ReadPolicy: ReadPolicy{1, 64, 64, 64, 1 << 20}}
			if scenario == "dev" {
				in.OperatingMode = "DEV"
			}
			if scenario == "policy" {
				in.ReadPolicy.PageEntries = 0
			}
			if scenario == "issues" {
				in.ReadPolicy.MemberBytes = 1
			}
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			RegisterWorkflow(env)
			a := &Activities{Spool: s}
			materialized, pages := 0, 0
			env.RegisterActivityWithOptions(func(ctx context.Context, input MaterializeInput) (Lease, error) {
				materialized++
				l, e := a.Materialize(ctx, input)
				if scenario == "lease" {
					l.Source.Version = "other"
				}
				return l, e
			}, activity.RegisterOptions{Name: MaterializeActivity})
			env.RegisterActivityWithOptions(func(ctx context.Context, input MembersInput) (PageReceipt, error) {
				pages++
				r, e := a.ReadMembers(ctx, input)
				if scenario == "cursor" {
					r.Next.Next++
				}
				if scenario == "path" {
					r.Path = "/wrong/page.json"
				}
				return r, e
			}, activity.RegisterOptions{Name: ReadMembersActivity})
			env.ExecuteWorkflow(WorkflowName, in)
			if scenario == "issues" {
				var out TransportResult
				if env.GetWorkflowError() != nil || env.GetWorkflowResult(&out) != nil || !out.HasIssues || !out.EnumerationDone || out.Members != 3 {
					t.Fatal("issue coverage lost")
				}
				return
			}
			if env.GetWorkflowError() == nil {
				t.Fatal("invalid input/receipt accepted")
			}
			if (scenario == "dev" || scenario == "policy") && materialized != 0 {
				t.Fatal("invalid request dispatched")
			}
			if scenario == "lease" && pages != 0 {
				t.Fatal("bad lease advanced")
			}
			if (scenario == "cursor" || scenario == "path") && pages != 1 {
				t.Fatal("bad page advanced")
			}
		})
	}
}
