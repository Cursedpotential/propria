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
	placementMembersPerRun            int64 = 100
)

// ContainerPlacementPythonSteps is the four placement steps as Python steps of the Go worker (engine/steprunner). Each is
// one HTTP call to the Platform API's placement routes; the child sees only the Platform origin, which the Python code
// reads as PROPRIA_PLACEMENT_PLATFORM_URL and the Go worker holds as PLATFORM_API_URL. Caps are MiB of RLIMIT_DATA
// (each step is one HTTP call; it imports in about 55 MiB RSS).
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove).
var ContainerPlacementPythonSteps = func() []steprunner.Step {
	env := []steprunner.EnvBinding{{Child: "PROPRIA_PLACEMENT_PLATFORM_URL", Parent: "PLATFORM_API_URL"}}
	steps := []steprunner.Step{}
	for _, name := range []string{prepareContainerPlacementActivity, copyContainerPlacementActivity, verifyContainerPlacementActivity, publishContainerPlacementActivity} {
		steps = append(steps, steprunner.Step{Name: name, MemoryMB: 512, MaxParallel: 2, Env: env})
	}
	return steps
}()

// ContainerPlacementRequest identifies one reviewed immutable plan, never source bodies.
// Inputs: plan ID/digest and optional Python queue. NextMember/ExpectedMemberCount are
// internal continuation fields, rejected on an initial run. Outputs: workflow input.
// Effects: none; use this independently of legacy Accept and its source-removal behavior.
type ContainerPlacementRequest struct {
	PlanID              string `json:"plan_id"`
	PlanDigest          string `json:"plan_digest"`
	ActivityTaskQueue   string `json:"activity_task_queue,omitempty"`
	NextMember          int64  `json:"next_member,omitempty"`
	ExpectedMemberCount int64  `json:"expected_member_count,omitempty"`
}

// ContainerPlacementActivityInput carries only a plan reference and optional exact member index.
// Effects: none. MemberIndex is a pointer so the first member is encoded as zero, not omitted.
type ContainerPlacementActivityInput struct {
	PlanID      string `json:"plan_id"`
	PlanDigest  string `json:"plan_digest"`
	MemberIndex *int64 `json:"member_index,omitempty"`
}

type placementPrepared struct {
	PlanID      string `json:"plan_id"`
	PlanDigest  string `json:"plan_digest"`
	MemberCount int64  `json:"member_count"`
}

type placementMemberReceipt struct {
	PlanID         string `json:"plan_id"`
	PlanDigest     string `json:"plan_digest"`
	MemberIndex    *int64 `json:"member_index"`
	State          string `json:"state"`
	ReceiptKey     string `json:"receipt_key"`
	ReceiptVersion string `json:"receipt_version"`
}

// ContainerPlacementReceipt identifies the complete, verified publication with originals retained.
// Input: publication Activity readback. Output: small final workflow receipt; no member payloads.
type ContainerPlacementReceipt struct {
	PlanID               string `json:"plan_id"`
	PlanDigest           string `json:"plan_digest"`
	State                string `json:"state"`
	PublicationReceiptID string `json:"publication_receipt_id"`
	ReceiptKey           string `json:"receipt_key"`
	ReceiptVersion       string `json:"receipt_version"`
	SourceRetained       bool   `json:"source_retained"`
}

// ContainerPlacementProgress exposes bounded progress across continued runs without accumulating members.
// Effects: none. CompletedMembers counts copy-and-verify pairs, never a successful copy alone.
type ContainerPlacementProgress struct {
	PlanID           string                     `json:"plan_id"`
	State            string                     `json:"state"`
	Step             string                     `json:"step"`
	MemberIndex      int64                      `json:"member_index"`
	MemberCount      int64                      `json:"member_count"`
	CompletedMembers int64                      `json:"completed_members"`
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
	if in.NextMember < 0 || in.ExpectedMemberCount < 0 || in.NextMember > in.ExpectedMemberCount {
		return in, errors.New("invalid placement continuation cursor")
	}
	if !continued && (in.NextMember != 0 || in.ExpectedMemberCount != 0) {
		return in, errors.New("only a continued workflow may supply a placement cursor")
	}
	if continued && (in.NextMember == 0 || in.ExpectedMemberCount == 0) {
		return in, errors.New("continued placement requires its prior verified cursor and count")
	}
	return in, nil
}

func (in ContainerPlacementRequest) checkPrepared(receipt placementPrepared) error {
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

func (in ContainerPlacementRequest) checkPublication(receipt ContainerPlacementReceipt) error {
	if receipt.PlanID != in.PlanID || receipt.PlanDigest != in.PlanDigest || receipt.State != "published" ||
		!receipt.SourceRetained || strings.TrimSpace(receipt.PublicationReceiptID) == "" ||
		strings.TrimSpace(receipt.ReceiptKey) == "" || strings.TrimSpace(receipt.ReceiptVersion) == "" {
		return errors.New("publication did not confirm the exact plan, retained source and receipt")
	}
	return nil
}

// ContainerPlacementWorkflow copies, verifies and publishes one immutable container placement.
// Inputs: exact saved plan ID/digest. Output: complete publication receipt. Effects:
// separate Python prepare, copy, verify and publish steps, run on this Go worker as capped
// child processes (ContainerPlacementPythonSteps); originals are retained and no legacy
// Accept/removal runs.
// Progress is queryable and history continues as new after at most 100 verified
// members per run. Choose this only after the owner starts a reviewed placement.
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
	progress.State, progress.Step, progress.Receipt = "completed", "completed", &published
	return published, nil
}
