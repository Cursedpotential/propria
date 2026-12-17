package portabletransport

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"path"
	"strings"
	"time"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const WorkflowName = "portable_master_transport_workflow_v1"
const TransportContract = "portable-master-transport/v1"

// TransportInput requests one independently retryable transport of an already available source.
// Inputs: exact provider coordinates, explicit mode and page limits. Output: TransportResult.
// Effects: none as data. Choose before a separate parser; transport is never context admission.
type TransportInput struct {
	ContractVersion string `json:"contract_version"`
	MaterializeInput
	ReadPolicy ReadPolicy `json:"read_policy"`
}

// TransportResult exposes compact progress while full member bytes remain in retained page files.
// Inputs/outputs: lease, latest page reference and coverage totals. Effects: none.
// Every earlier page receipt remains in its individual Activity completion in Temporal history.
type TransportResult struct {
	ContractVersion string       `json:"contract_version"`
	Lease           Lease        `json:"lease"`
	LastPage        *PageReceipt `json:"last_page,omitempty"`
	Pages           int          `json:"pages"`
	Members         int          `json:"members"`
	EnumerationDone bool         `json:"enumeration_done"`
	HasIssues       bool         `json:"has_issues"`
}

// Validate rejects unsupported requests before scheduling storage work.
// Inputs: reference request; output: safe error; effects: none. Source hashes remain optional.
func (in TransportInput) Validate() error {
	if err := mode(in.OperatingMode); err != nil {
		return err
	}
	if in.ContractVersion != TransportContract {
		return errors.New("unsupported portable transport contract")
	}
	if err := validateSource(in.Operation, in.Source, 64<<20); err != nil {
		return err
	}
	return in.ReadPolicy.Validate()
}

// Workflow sequences one materialization and one Activity per physical member page.
// Inputs: trusted internal reference request; output: bounded status and latest receipt.
// Effects: Activity dispatch only; no parsing, source admission, master publication or G12 writes.
// Choose for transport independently of enrichment; retries retain committed pages without re-GET.
func Workflow(ctx workflow.Context, in TransportInput) (TransportResult, error) {
	out := TransportResult{ContractVersion: TransportContract}
	if err := workflow.SetQueryHandler(ctx, "status", func() (TransportResult, error) { return out, nil }); err != nil {
		return out, err
	}
	if err := in.Validate(); err != nil {
		return out, temporal.NewNonRetryableApplicationError("invalid portable transport request", "PortableTransportInvalid", nil)
	}
	options := workflow.ActivityOptions{StartToCloseTimeout: 10 * time.Minute, ScheduleToCloseTimeout: 35 * time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, BackoffCoefficient: 2, MaximumAttempts: 3}}
	options.ActivityID = "materialize"
	if err := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), MaterializeActivity, in.MaterializeInput).Get(ctx, &out.Lease); err != nil {
		return out, err
	}
	l := out.Lease
	if l.Operation != in.Operation || l.Source != in.Source || !digestID.MatchString(l.SHA256) || len(l.Path) > 4096 || !strings.HasPrefix(l.Path, "/") || path.Clean(l.Path) != l.Path || strings.ContainsAny(l.Path, "\\\x00") || path.Base(l.Path) != "body-"+l.SHA256 || path.Base(path.Dir(l.Path)) != sum([]byte(in.Operation)) || (in.Source.SHA256 != "" && in.Source.SHA256 != l.SHA256) {
		return out, temporal.NewNonRetryableApplicationError("portable lease receipt differs", "PortableTransportReceipt", nil)
	}
	raw, _ := json.Marshal(struct {
		Lease  Lease
		Policy ReadPolicy
	}{l, in.ReadPolicy})
	binding := sum(raw)
	cursor := Cursor{}
	for page := 0; page < 1024; page++ {
		options.ActivityID = fmt.Sprintf("members-%d", cursor.Next)
		var receipt PageReceipt
		input := MembersInput{Lease: l, Policy: in.ReadPolicy, Cursor: cursor, OperatingMode: in.OperatingMode}
		if err := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, options), ReadMembersActivity, input).Get(ctx, &receipt); err != nil {
			return out, err
		}
		start := Cursor{Binding: binding, Next: cursor.Next}
		expectedPath := path.Join(path.Dir(l.Path), fmt.Sprintf("page-%s-%d.json", binding, start.Next))
		if receipt.Start != start || receipt.Next.Binding != binding || receipt.Next.Next < start.Next || receipt.Next.Next > 1024 || receipt.Members != receipt.Next.Next-start.Next || receipt.Members > in.ReadPolicy.PageEntries || (receipt.Members == 0 && (!receipt.EnumerationDone || start.Next != 0)) || receipt.Path != expectedPath || !digestID.MatchString(receipt.SHA256) {
			return out, temporal.NewNonRetryableApplicationError("portable page receipt differs", "PortableTransportReceipt", nil)
		}
		out.LastPage = &receipt
		out.Pages++
		out.Members += receipt.Members
		out.HasIssues = out.HasIssues || receipt.HasIssues
		out.EnumerationDone = receipt.EnumerationDone
		if receipt.EnumerationDone {
			return out, nil
		}
		cursor = receipt.Next
	}
	return out, temporal.NewNonRetryableApplicationError("portable enumeration exceeds page bound", "PortableTransportLimit", nil)
}

// WorkflowRegistry is the narrow registration surface used by real and SDK test workers.
// Inputs: function/options; outputs: none; effects: registry mutation only.
type WorkflowRegistry interface {
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
}

// RegisterWorkflow installs this independent transport workflow without scheduling it.
// Inputs: registry; outputs: none; effects: registration. All polling workers must share the root.
func RegisterWorkflow(w WorkflowRegistry) {
	w.RegisterWorkflowWithOptions(Workflow, workflow.RegisterOptions{Name: WorkflowName})
}

// WorkflowClient is the existing Temporal client's start-only surface.
// Inputs: options/name/arguments; output: run handle; effects: Temporal start or existing-run lookup.
type WorkflowClient interface {
	ExecuteWorkflow(context.Context, client.StartWorkflowOptions, interface{}, ...interface{}) (client.WorkflowRun, error)
}

// Start starts or joins the exact transport request on an explicitly configured worker queue.
// Inputs: trusted request/queue/client; output: run handle. Effects: Temporal only, no provider I/O.
// The ID includes all request bytes so changed input cannot silently join an older request.
func Start(ctx context.Context, c WorkflowClient, queue string, in TransportInput) (client.WorkflowRun, error) {
	if err := in.Validate(); err != nil {
		return nil, err
	}
	if in.Source.Provider == "" {
		return nil, errors.New("portable transport source provider required")
	}
	if c == nil || strings.TrimSpace(queue) == "" || len(queue) > 255 {
		return nil, errors.New("portable transport client and queue required")
	}
	raw, _ := json.Marshal(in)
	return c.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: "portable-transport-" + sum(raw), TaskQueue: queue, WorkflowExecutionTimeout: 48 * time.Hour, WorkflowIDReusePolicy: enumspb.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE, WorkflowIDConflictPolicy: enumspb.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING}, WorkflowName, in)
}
