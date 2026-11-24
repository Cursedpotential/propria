package superindex

import (
	"encoding/hex"
	"errors"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/steprunner"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const (
	ContainerPlacementWorkflowName          = "ContainerPlacementWorkflow"
	ContainerPlacementProgressQuery         = "progress"
	prepareContainerPlacementActivity       = "prepare_container_placement"
	copyContainerPlacementActivity          = "copy_container_placement_member"
	verifyContainerPlacementActivity        = "verify_container_placement_member"
	publishContainerPlacementActivity       = "publish_container_placement"
	relocateContainerPlacementActivity      = "relocate_container_placement"
	deleteContainerPlacementSourceActivity  = "delete_container_placement_source"
	placementMembersPerRun            int64 = 100
)

// ContainerPlacementPythonSteps is the six placement steps as Python steps of the Go worker (engine/steprunner). Each is
// one HTTP call to the Platform API's placement routes; the child sees only the Platform origin, which the Python code
// reads as PROPRIA_PLACEMENT_PLATFORM_URL and the Go worker holds as PLATFORM_API_URL. Caps are MiB of RLIMIT_DATA
// (each step is one HTTP call; it imports in about 55 MiB RSS).
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove).
var ContainerPlacementPythonSteps = func() []steprunner.Step {
	env := []steprunner.EnvBinding{{Child: "PROPRIA_PLACEMENT_PLATFORM_URL", Parent: "PLATFORM_API_URL"}}
	steps := []steprunner.Step{}
	for _, name := range []string{prepareContainerPlacementActivity, copyContainerPlacementActivity, verifyContainerPlacementActivity,
		publishContainerPlacementActivity, relocateContainerPlacementActivity, deleteContainerPlacementSourceActivity} {
		steps = append(steps, steprunner.Step{Name: name, MemoryMB: 512, MaxParallel: 2, Env: env})
	}
	return steps
}()

// ContainerPlacementRequest identifies one reviewed immutable plan, never source bodies.
// Inputs: plan ID/digest and optional Python queue. NextMember/ExpectedMemberCount/NextDelete
// are internal continuation fields, rejected on an initial run. Outputs: workflow input.
// Effects: none; independent of the retired legacy Accept.
type ContainerPlacementRequest struct {
	PlanID              string `json:"plan_id"`
	PlanDigest          string `json:"plan_digest"`
	RetainSource       bool   `json:"retain_source,omitempty"`
	ActivityTaskQueue   string `json:"activity_task_queue,omitempty"`
	NextMember          int64  `json:"next_member,omitempty"`
	ExpectedMemberCount int64  `json:"expected_member_count,omitempty"`
	// NextDelete is the delete-source cursor of a run continued after publication (NextMember is then the count).
	NextDelete int64 `json:"next_delete,omitempty"`
	// RemovedSources counts the sources hidden by earlier runs of this move (carried across continuation).
	RemovedSources int64 `json:"removed_sources,omitempty"`
}

// ContainerPlacementActivityInput carries only a plan reference and optional exact member index.
// Effects: none. MemberIndex is a pointer so the first member is encoded as zero, not omitted.
type ContainerPlacementActivityInput struct {
	PlanID      string `json:"plan_id"`
	PlanDigest  string `json:"plan_digest"`
	MemberIndex *int64 `json:"member_index,omitempty"`
}

type placementPrepared struct {
	PlanID       string `json:"plan_id"`
	PlanDigest   string `json:"plan_digest"`
	MemberCount  int64  `json:"member_count"`
	RetainSource bool   `json:"retain_source,omitempty"`
	// State is "published" when the plan was already published (a re-run after a failure): copy and verify are done.
	State string `json:"state,omitempty"`
}

// placementRelocated is the relocate step's answer: the plan's package members point at their verified home.
type placementRelocated struct {
	PlanID              string `json:"plan_id"`
	PlanDigest          string `json:"plan_digest"`
	State               string `json:"state"`
	RelocationReceiptID string `json:"relocation_receipt_id"`
}

// placementSourceRemoval is one delete-source answer: the member's source key is hidden, or it was already home.
type placementSourceRemoval struct {
	PlanID      string `json:"plan_id"`
	PlanDigest  string `json:"plan_digest"`
	MemberIndex *int64 `json:"member_index"`
	State       string `json:"state"`
}

type placementMemberReceipt struct {
	PlanID         string `json:"plan_id"`
	PlanDigest     string `json:"plan_digest"`
	MemberIndex    *int64 `json:"member_index"`
	State          string `json:"state"`
	ReceiptKey     string `json:"receipt_key"`
	ReceiptVersion string `json:"receipt_version"`
}

// ContainerPlacementReceipt identifies the verified publication and, as the workflow's result, the finished move.
// Input: publication Activity readback (SourceRetained true: publication happens before any source is hidden).
// Output: small final workflow receipt; no member payloads. The final receipt adds the relocation receipt and the
// number of sources hidden; SourceRetained is then false when any source was hidden.
type ContainerPlacementReceipt struct {
	PlanID               string `json:"plan_id"`
	PlanDigest           string `json:"plan_digest"`
	State                string `json:"state"`
	PublicationReceiptID string `json:"publication_receipt_id"`
	ReceiptKey           string `json:"receipt_key"`
	ReceiptVersion       string `json:"receipt_version"`
	SourceRetained       bool   `json:"source_retained"`
	RelocationReceiptID  string `json:"relocation_receipt_id,omitempty"`
	SourcesRemoved       int64  `json:"sources_removed"`
}

// ContainerPlacementProgress exposes bounded progress across continued runs without accumulating members.
// Effects: none. CompletedMembers counts copy-and-verify pairs, never a successful copy alone; DeletedMembers counts
// members whose source step finished (hidden, or already home).
type ContainerPlacementProgress struct {
	PlanID           string                     `json:"plan_id"`
	State            string                     `json:"state"`
	Step             string                     `json:"step"`
	MemberIndex      int64                      `json:"member_index"`
	MemberCount      int64                      `json:"member_count"`
	CompletedMembers int64                      `json:"completed_members"`
	DeletedMembers   int64                      `json:"deleted_members"`
	Error            string                     `json:"error,omitempty"`
	Receipt          *ContainerPlacementReceipt `json:"receipt,omitempty"`
}

func (in ContainerPlacementRequest) normalized(continued bool) (ContainerPlacementRequest, error) {
	if in.PlanID == "" || len(in.PlanID) > 128 {
		return in, errors.New("plan_id must be a bounded opaque identifier")
	}
	for _, char := range in.PlanID {
		if !(char >= 'a' && char <= 'z' || char >= 'A' && char <= 'Z' ||
			char >= '0' && char <= '9' || char == '_' || char == '-') {
			return in, errors.New("plan_id must not contain paths, spaces or control characters")
		}
	}
	if len(in.PlanDigest) != 64 || strings.ToLower(in.PlanDigest) != in.PlanDigest {
		return in, errors.New("plan_digest must be the exact lowercase SHA-256 metadata digest")
	}
	if _, err := hex.DecodeString(in.PlanDigest); err != nil {
		return in, errors.New("plan_digest must be hexadecimal")
	}
	// The four steps run on the Go worker that runs this workflow, as capped Python children (engine/steprunner; task
	// pymove, Claude Code · Opus 5.5 · 2026-11-16). activity_task_queue is accepted empty or as the retired
	// "superindex" (older and continued runs carry it) and is then dropped; any other value is refused.
	if in.ActivityTaskQueue != "" && in.ActivityTaskQueue != TaskQueue {
		return in, errors.New("activity_task_queue is retired: omit it")
	}
	in.ActivityTaskQueue = ""
	if in.NextMember < 0 || in.ExpectedMemberCount < 0 || in.NextMember > in.ExpectedMemberCount ||
		in.NextDelete < 0 || in.NextDelete > in.ExpectedMemberCount ||
		in.RemovedSources < 0 || in.RemovedSources > in.NextDelete ||
		(in.NextDelete > 0 && in.NextMember != in.ExpectedMemberCount) {
		return in, errors.New("invalid placement continuation cursor")
	}
	if !continued && (in.NextMember != 0 || in.ExpectedMemberCount != 0 || in.NextDelete != 0 || in.RemovedSources != 0) {
		return in, errors.New("only a continued workflow may supply a placement cursor")
	}
	if continued && (in.NextMember == 0 || in.ExpectedMemberCount == 0) {
		return in, errors.New("continued placement requires its prior verified cursor and count")
	}
	return in, nil
}

func (in ContainerPlacementRequest) checkPrepared(receipt placementPrepared) error {
	if in.RetainSource && !receipt.RetainSource {
		return errors.New("the placement plan did not confirm that the original source is retained")
	}
	if receipt.PlanID != in.PlanID || receipt.PlanDigest != in.PlanDigest || receipt.MemberCount <= 0 {
		return errors.New("prepare returned a different plan or an empty member count")
	}
	if in.ExpectedMemberCount != 0 && receipt.MemberCount != in.ExpectedMemberCount {
		return errors.New("prepared member count changed across workflow continuation")
	}
	return nil
}

func (in ContainerPlacementRequest) checkMember(receipt placementMemberReceipt, index int64, state string) error {
	if receipt.PlanID != in.PlanID || receipt.PlanDigest != in.PlanDigest ||
		receipt.MemberIndex == nil || *receipt.MemberIndex != index || receipt.State != state ||
		strings.TrimSpace(receipt.ReceiptKey) == "" || strings.TrimSpace(receipt.ReceiptVersion) == "" {
		return errors.New("member Activity returned an incomplete receipt or a different plan/member")
	}
	return nil
}

func (in ContainerPlacementRequest) checkRelocated(receipt placementRelocated) error {
	if receipt.PlanID != in.PlanID || receipt.PlanDigest != in.PlanDigest || receipt.State != "relocated" ||
		strings.TrimSpace(receipt.RelocationReceiptID) == "" {
		return errors.New("relocate did not confirm the exact plan and its relocation receipt")
	}
	return nil
}

func (in ContainerPlacementRequest) checkSourceRemoval(receipt placementSourceRemoval, index int64) error {
	if receipt.PlanID != in.PlanID || receipt.PlanDigest != in.PlanDigest ||
		receipt.MemberIndex == nil || *receipt.MemberIndex != index ||
		(receipt.State != "source_deleted" && receipt.State != "already_home") {
		return errors.New("delete-source returned a different plan/member or an unknown state")
	}
	return nil
}

func (in ContainerPlacementRequest) checkPublication(receipt ContainerPlacementReceipt) error {
	if receipt.PlanID != in.PlanID || receipt.PlanDigest != in.PlanDigest || receipt.State != "published" ||
		!receipt.SourceRetained || strings.TrimSpace(receipt.PublicationReceiptID) == "" ||
		strings.TrimSpace(receipt.ReceiptKey) == "" || strings.TrimSpace(receipt.ReceiptVersion) == "" {
		return errors.New("publication did not confirm the exact plan, retained source and receipt")
	}
	return nil
}

// ContainerPlacementWorkflow moves one immutable container placement: copy, verify, publish, relocate, delete source.
// Inputs: exact saved plan ID/digest. Output: the final receipt (publication, relocation, sources hidden). Effects:
// separate Python prepare, copy, verify, publish, relocate and delete-source steps, run on this Go worker as capped
// child processes (ContainerPlacementPythonSteps). Delete-source runs per member only after the whole plan is
// verified, published and relocated; it hides the exact source key (B2 keeps the version) after re-checking the
// destination, and a failed check fails the workflow with the file named and the source kept (Matt 2026-11-23:
// "ITS A MOVE"; Claude Code · Opus 5.5). A re-run of a published plan skips copy and verify.
// Progress is queryable and history continues as new after at most 100 members per run
// (copy/verify, then delete-source). Choose this only after the owner starts a reviewed placement.
func ContainerPlacementWorkflow(ctx workflow.Context, request ContainerPlacementRequest) (ContainerPlacementReceipt, error) {
	progress := ContainerPlacementProgress{PlanID: request.PlanID, State: "running", Step: "validating",
		CompletedMembers: request.NextMember, MemberIndex: request.NextMember}
	if err := workflow.SetQueryHandler(ctx, ContainerPlacementProgressQuery, func() (ContainerPlacementProgress, error) {
		return progress, nil
	}); err != nil {
		return ContainerPlacementReceipt{}, err
	}
	fail := func(err error, contract bool) (ContainerPlacementReceipt, error) {
		progress.State, progress.Error = "failed", containerFailureMessage(err)
		if contract {
			err = temporal.NewNonRetryableApplicationError(progress.Error, "ContainerPlacementContract", nil)
		}
		return ContainerPlacementReceipt{}, err
	}
	in, err := request.normalized(workflow.GetInfo(ctx).ContinuedExecutionRunID != "")
	if err != nil {
		return fail(err, true)
	}
	options := workflow.ActivityOptions{
		StartToCloseTimeout: 6 * time.Hour, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute,
			MaximumAttempts: 5, NonRetryableErrorTypes: []string{"ContainerPlacementRefused", "ContainerPlacementContract"}},
	}
	metadata := workflow.WithActivityOptions(ctx, options)
	options.StartToCloseTimeout = 24 * time.Hour
	transfer := workflow.WithActivityOptions(ctx, options)
	ref := ContainerPlacementActivityInput{PlanID: in.PlanID, PlanDigest: in.PlanDigest}
	progress.Step = "preparing"
	var prepared placementPrepared
	if err := workflow.ExecuteActivity(metadata, prepareContainerPlacementActivity, ref).Get(ctx, &prepared); err != nil {
		return fail(err, false)
	}
	if err := in.checkPrepared(prepared); err != nil {
		return fail(err, true)
	}
	progress.MemberCount = prepared.MemberCount
	if prepared.State == "published" && in.NextMember == 0 {
		// Copy and verify finished in an earlier run; the publication already proves both copies match.
		in.NextMember, progress.CompletedMembers = prepared.MemberCount, prepared.MemberCount
	}
	for index := in.NextMember; index < prepared.MemberCount; index++ {
		progress.MemberIndex, progress.Step = index, "copying"
		memberRef := ref
		memberRef.MemberIndex = &index
		var copied placementMemberReceipt
		if err := workflow.ExecuteActivity(transfer, copyContainerPlacementActivity, memberRef).Get(ctx, &copied); err != nil {
			return fail(err, false)
		}
		if err := in.checkMember(copied, index, "copied_unverified"); err != nil {
			return fail(err, true)
		}
		progress.Step = "verifying"
		var verified placementMemberReceipt
		if err := workflow.ExecuteActivity(transfer, verifyContainerPlacementActivity, memberRef).Get(ctx, &verified); err != nil {
			return fail(err, false)
		}
		if err := in.checkMember(verified, index, "verified"); err != nil {
			return fail(err, true)
		}
		progress.CompletedMembers = index + 1
		if index+1 < prepared.MemberCount && (index+1-in.NextMember >= placementMembersPerRun ||
			workflow.GetInfo(ctx).GetContinueAsNewSuggested()) {
			in.NextMember, in.ExpectedMemberCount = index+1, prepared.MemberCount
			progress.State, progress.Step = "continuing", "continuing"
			return ContainerPlacementReceipt{}, workflow.NewContinueAsNewError(ctx, ContainerPlacementWorkflowName, in)
		}
	}
	progress.Step = "publishing"
	var published ContainerPlacementReceipt
	if err := workflow.ExecuteActivity(metadata, publishContainerPlacementActivity, ref).Get(ctx, &published); err != nil {
		return fail(err, false)
	}
	if err := in.checkPublication(published); err != nil {
		return fail(err, true)
	}
	progress.CompletedMembers = prepared.MemberCount
	progress.Step = "relocating"
	var relocated placementRelocated
	if err := workflow.ExecuteActivity(metadata, relocateContainerPlacementActivity, ref).Get(ctx, &relocated); err != nil {
		return fail(err, false)
	}
	if err := in.checkRelocated(relocated); err != nil {
		return fail(err, true)
	}
	published.RelocationReceiptID = relocated.RelocationReceiptID
	if prepared.RetainSource {
		progress.State, progress.Step, progress.Receipt = "completed", "completed", &published
		return published, nil
	}
	published.SourcesRemoved = in.RemovedSources
	progress.DeletedMembers = in.NextDelete
	for index := in.NextDelete; index < prepared.MemberCount; index++ {
		progress.MemberIndex, progress.Step = index, "deleting_source"
		memberRef := ref
		memberRef.MemberIndex = &index
		var removed placementSourceRemoval
		if err := workflow.ExecuteActivity(metadata, deleteContainerPlacementSourceActivity, memberRef).Get(ctx, &removed); err != nil {
			return fail(err, false)
		}
		if err := in.checkSourceRemoval(removed, index); err != nil {
			return fail(err, true)
		}
		progress.DeletedMembers = index + 1
		if removed.State == "source_deleted" {
			published.SourcesRemoved++
		}
		if index+1 < prepared.MemberCount && (index+1-in.NextDelete >= placementMembersPerRun ||
			workflow.GetInfo(ctx).GetContinueAsNewSuggested()) {
			in.NextMember, in.ExpectedMemberCount, in.NextDelete = prepared.MemberCount, prepared.MemberCount, index+1
			in.RemovedSources = published.SourcesRemoved
			progress.State, progress.Step = "continuing", "continuing"
			return ContainerPlacementReceipt{}, workflow.NewContinueAsNewError(ctx, ContainerPlacementWorkflowName, in)
		}
	}
	published.SourceRetained = published.SourcesRemoved == 0
	progress.State, progress.Step, progress.Receipt = "completed", "completed", &published
	return published, nil
}
