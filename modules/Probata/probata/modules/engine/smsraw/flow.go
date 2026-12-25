// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C).
//
// The Go-only SMS work as Temporal workflows on the worker; the platform API starts them with its Temporal client. Every read is
// a plain lookup in the API. The names and fixed bounds are in names.json, the one definition the API reads too.
//
//	sms_raw_start_workflow  prepare the run, start sms_raw_copy_workflow under the run id, answer {run_id, status, counts, tables}
//	sms_raw_copy_workflow   the copy itself; its workflow id is the run id
//	sms_raw_process_workflow  Process one backup: SBV reads it once into its SQLite cache and the thread list is written to
//	                          the package's .PACK/threads.json (Matt 2026-12-02 19:01, 2026-12-03 02:36)
package smsraw

import (
	"context"
	_ "embed"
	"encoding/json"
	"errors"
	"github.com/Cursedpotential/probata/engine/chatshistory"
	"time"

	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

//go:embed names.json
var namesJSON []byte

// NameSet is names.json: the workflow and Activity names, the not-found error type and the fixed bounds in seconds.
type NameSet struct {
	BackupPattern    string            `json:"backup_pattern"`
	StartWorkflow    string            `json:"start_workflow"`
	CopyWorkflow     string            `json:"copy_workflow"`
	ProcessWorkflow  string            `json:"process_workflow"`
	RetainedWorkflow string            `json:"retained_workflow"`
	RetainedActivity string            `json:"retained_activity"`
	ProcessActivity  string            `json:"process_activity"`
	ProcessSeconds   int               `json:"process_seconds"`
	PrepareActivity  string            `json:"prepare_activity"`
	CopyActivity     string            `json:"copy_activity"`
	NotFoundType     string            `json:"not_found_type"`
	RawTable         string            `json:"raw_table"`
	HolderRawTables  map[string]string `json:"holder_raw_tables"`
	PrepareSeconds   int               `json:"prepare_seconds"`
	HeartbeatSeconds int               `json:"heartbeat_seconds"`
}

// Names is the one definition, read from names.json at start.
var Names = func() NameSet {
	var n NameSet
	if err := json.Unmarshal(namesJSON, &n); err != nil {
		panic("smsraw: names.json: " + err.Error())
	}
	return n
}()

// SourceStore identifies the store from an exact Studio placement receipt.
type SourceStore struct {
	Scheme string    `json:"scheme"`
	Bucket string    `json:"bucket"`
	Pin    *VaultPin `json:"pin,omitempty"`
}

// StartRequest is the validated workflow input for POST /v1/sms/runs.
type StartRequest struct {
	CleanupActor   string       `json:"cleanup_actor,omitempty"`
	SourceID       string       `json:"source_id"`
	ThreadKeys     []string     `json:"thread_keys"`
	UseKeptThreads bool         `json:"use_kept_threads,omitempty"`
	CellID         string       `json:"cell_id"` // the cell (ctr_...) whose Surreal bucket receives the attachments
	VersionID      string       `json:"source_b2_version_id"`
	SourceSize     int64        `json:"source_size"`
	OwnLines       []string     `json:"own_lines"`
	BackupHolder   string       `json:"backup_holder,omitempty"`
	SourceStore    *SourceStore `json:"source_store,omitempty"`
	ReadKey        string       `json:"read_key,omitempty"`

	MessageIndexQueue string `json:"message_index_queue,omitempty"`
}

// ProcessRequest is POST /v1/sms/sources/{source_id}/process: which backup, and the cell whose package holds it.
type ProcessRequest struct {
	SourceID     string       `json:"source_id"`
	CellID       string       `json:"cell_id"`
	VersionID    string       `json:"source_b2_version_id"`
	SourceSize   int64        `json:"source_size"`
	OwnLines     []string     `json:"own_lines"`
	SourceStore  *SourceStore `json:"source_store,omitempty"`
	ReadKey      string       `json:"read_key,omitempty"`
	BackupHolder string       `json:"backup_holder,omitempty"`
	Native       *NativeInput `json:"native,omitempty"`

	MessageIndexQueue string `json:"message_index_queue,omitempty"`
}

// Activities use the source store recorded by Studio.
type Activities struct {
	ResolveStore func(context.Context, SourceStore) (*Service, error)
}

func (a Activities) service(ctx context.Context, source *SourceStore) (*Service, error) {
	if source == nil || source.Scheme == "" || source.Bucket == "" {
		return nil, temporal.NewNonRetryableApplicationError(
			"SMS source store is missing from the source pin", "SMSSourceStoreMissing", nil)
	}
	if a.ResolveStore == nil {
		return nil, temporal.NewNonRetryableApplicationError(
			"SMS processing requires a completed Cell move and a vault worker", "SMSCellVaultRequired", nil)
	}
	return a.ResolveStore(ctx, *source)
}

func wrap(err error) error {
	if errors.Is(err, ErrNotFound) {
		return temporal.NewNonRetryableApplicationError(err.Error(), Names.NotFoundType, err)
	}
	return err
}

// Prepare mints the run and its copy options.
func (a Activities) Prepare(ctx context.Context, r StartRequest) (*Prepared, error) {
	if archiveSource(r.SourceStore) != nil {
		return nil, errors.New("Archive derivative requires an approved whole-source native template")
	}
	svc, err := a.checked(ctx, r.SourceStore, r.CellID, r.SourceID, r.ReadKey, r.VersionID, r.BackupHolder, r.SourceSize)
	if err != nil {
		return nil, err
	}
	defer svc.closeSource()
	p, err := svc.Prepare(r)
	return p, wrap(err)
}

// Copy runs SBV over the source, heartbeating while it runs so a dead worker is noticed.
func (a Activities) Copy(ctx context.Context, p Prepared) error {
	svc, err := a.checkedCopy(ctx, p)
	if err != nil {
		return err
	}
	done := make(chan struct{})
	defer close(done)
	go func() {
		tick := time.NewTicker(seconds(Names.HeartbeatSeconds) / 4)
		defer tick.Stop()
		for {
			select {
			case <-done:
				return
			case <-tick.C:
				activity.RecordHeartbeat(ctx)
			}
		}
	}()
	defer svc.closeSource()
	return svc.Copy(ctx, p)
}

// Process builds the backup's SMS cache and writes its thread list, heartbeating while SBV reads the file.
func (a Activities) Process(ctx context.Context, r ProcessRequest) (*Processed, error) {
	if !approvedArchiveNative(r) {
		return nil, errors.New("Archive derivative requires its explicit approved native source pin")
	}
	svc, err := a.checked(ctx, r.SourceStore, r.CellID, r.SourceID, r.ReadKey, r.VersionID, r.BackupHolder, r.SourceSize)
	if err != nil {
		return nil, err
	}
	done := make(chan struct{})
	defer close(done)
	go func() {
		tick := time.NewTicker(seconds(Names.HeartbeatSeconds) / 4)
		defer tick.Stop()
		for {
			select {
			case <-done:
				return
			case <-tick.C:
				activity.RecordHeartbeat(ctx)
			}
		}
	}()
	defer svc.closeSource()
	p, err := svc.Process(ctx, r)
	return p, wrap(err)
}

// ProcessFlow runs Process once; a failure is the workflow's failure and nothing is retried into a half-built cache.
func ProcessFlow(ctx workflow.Context, r ProcessRequest) (*Processed, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: seconds(Names.ProcessSeconds), HeartbeatTimeout: seconds(Names.HeartbeatSeconds), RetryPolicy: once,
	})
	var p Processed
	if err := workflow.ExecuteActivity(ctx, Names.ProcessActivity, r).Get(ctx, &p); err != nil {
		return nil, err
	}
	if p.Native != nil && (r.Native == nil || !wholeNativeSource(r.Native.Format)) && workflow.GetVersion(ctx, "human-message-native-post-accept", workflow.DefaultVersion, 1) == 1 {
		chatshistory.StartAcceptedMessageRunOnQueue(ctx, p.Native.RunID, r.MessageIndexQueue)
	}
	return &p, nil
}

var once = &temporal.RetryPolicy{MaximumAttempts: 1}

func seconds(n int) time.Duration { return time.Duration(n) * time.Second }

// StartFlow prepares the run and starts its copy as its own workflow (id = run id) that outlives this one. copySeconds is the
// copy's bound, the shared variable SMSRAW_COPY_SECONDS passed in by the API.
func StartFlow(ctx workflow.Context, r StartRequest, copySeconds int) (*Started, error) {
	actx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: seconds(Names.PrepareSeconds), RetryPolicy: once})
	var p Prepared
	if err := workflow.ExecuteActivity(actx, Names.PrepareActivity, r).Get(actx, &p); err != nil {
		return nil, err
	}
	p.MessageIndexQueue = r.MessageIndexQueue
	cctx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
		WorkflowID: p.Started.RunID, ParentClosePolicy: enums.PARENT_CLOSE_POLICY_ABANDON,
	})
	child := workflow.ExecuteChildWorkflow(cctx, Names.CopyWorkflow, p, copySeconds)
	if err := child.GetChildWorkflowExecution().Get(ctx, nil); err != nil {
		return nil, err
	}
	return &p.Started, nil
}

// CopyFlow copies once; a failed copy is recorded on the run row and is never retried into the same tables.
func CopyFlow(ctx workflow.Context, p Prepared, copySeconds int) error {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: seconds(copySeconds), HeartbeatTimeout: seconds(Names.HeartbeatSeconds), RetryPolicy: once,
	})
	if err := workflow.ExecuteActivity(ctx, Names.CopyActivity, p).Get(ctx, nil); err != nil {
		return err
	}
	if workflow.GetVersion(ctx, "human-message-sms-post-accept", workflow.DefaultVersion, 1) == 1 {
		chatshistory.StartAcceptedMessageRunOnQueue(ctx, p.Started.RunID, p.MessageIndexQueue)
	}
	return nil
}

// Registrar is what the worker registers on.
type Registrar interface {
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register installs the two workflows and two Activities under their names.
func Register(r Registrar, a Activities) {
	r.RegisterWorkflowWithOptions(StartFlow, workflow.RegisterOptions{Name: Names.StartWorkflow})
	r.RegisterWorkflowWithOptions(CopyFlow, workflow.RegisterOptions{Name: Names.CopyWorkflow})
	r.RegisterActivityWithOptions(a.Prepare, activity.RegisterOptions{Name: Names.PrepareActivity})
	r.RegisterActivityWithOptions(a.Copy, activity.RegisterOptions{Name: Names.CopyActivity})
	r.RegisterWorkflowWithOptions(ProcessFlow, workflow.RegisterOptions{Name: Names.ProcessWorkflow})
	r.RegisterActivityWithOptions(a.Process, activity.RegisterOptions{Name: Names.ProcessActivity})
}
