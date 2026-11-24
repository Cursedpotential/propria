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

// Byline: Claude Code · Opus 5.5 · 2026-11-24. Matt 16:13-16:14: "Just move the file." B2 keeps every prior version
// and has no lifecycle rule, so a move is a server-side copy, a same-size check, the old name hidden and the new
// location recorded. The staged copy/verify/publish/relocate/delete-source workflow is gone (no run was in flight).

const (
	ContainerPlacementWorkflowName          = "ContainerPlacementWorkflow"
	ContainerPlacementProgressQuery         = "progress"
	prepareContainerPlacementActivity       = "prepare_container_placement"
	moveContainerPlacementActivity          = "move_container_placement_member"
	recordContainerPlacementActivity        = "record_container_placement"
	placementMembersPerRun            int64 = 100
)

// ContainerPlacementPythonSteps is the three move steps as Python steps of the Go worker (engine/steprunner). Each is
// one HTTP call to the Platform API's placement route; the child sees only the Platform origin, which the Python code
// reads as PROPRIA_PLACEMENT_PLATFORM_URL and the Go worker holds as PLATFORM_API_URL. No step reads file bytes.
var ContainerPlacementPythonSteps = func() []steprunner.Step {
	env := []steprunner.EnvBinding{{Child: "PROPRIA_PLACEMENT_PLATFORM_URL", Parent: "PLATFORM_API_URL"}}
	steps := []steprunner.Step{}
	for _, name := range []string{prepareContainerPlacementActivity, moveContainerPlacementActivity, recordContainerPlacementActivity} {
		steps = append(steps, steprunner.Step{Name: name, MemoryMB: 512, MaxParallel: 2, Env: env})
	}
	return steps
}()

// ContainerPlacementRequest names one saved plan. NextMember and ExpectedMemberCount are the cursor a run carries
// into its continuation after placementMembersPerRun files; an initial run supplies neither.
type ContainerPlacementRequest struct {
	PlanID              string `json:"plan_id"`
	PlanDigest          string `json:"plan_digest"`
	RetainSource        bool   `json:"retain_source,omitempty"`
	NextMember          int64  `json:"next_member,omitempty"`
	ExpectedMemberCount int64  `json:"expected_member_count,omitempty"`
}

// ContainerPlacementActivityInput carries the plan reference and, for a move, the file's index in the plan.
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
}

// ContainerPlacementReceipt is the finished move: how many files and the record that points the packages at them.
type ContainerPlacementReceipt struct {
	PlanID              string `json:"plan_id"`
	PlanDigest          string `json:"plan_digest"`
	State               string `json:"state"`
	MemberCount         int64  `json:"member_count"`
	RelocationReceiptID string `json:"relocation_receipt_id"`
}

// ContainerPlacementProgress is what the "progress" query answers while the move runs.
type ContainerPlacementProgress struct {
	PlanID       string                     `json:"plan_id"`
	State        string                     `json:"state"`
	Step         string                     `json:"step"`
	MemberIndex  int64                      `json:"member_index"`
	MemberCount  int64                      `json:"member_count"`
	MovedMembers int64                      `json:"moved_members"`
	Error        string                     `json:"error,omitempty"`
	Receipt      *ContainerPlacementReceipt `json:"receipt,omitempty"`
}

func (in ContainerPlacementRequest) valid(continued bool) error {
	if in.PlanID == "" || len(in.PlanID) > 128 || strings.ContainsAny(in.PlanID, "/\\ .") {
		return errors.New("plan_id must be a saved placement plan ID")
	}
	if _, err := hex.DecodeString(in.PlanDigest); err != nil || len(in.PlanDigest) != 64 || strings.ToLower(in.PlanDigest) != in.PlanDigest {
		return errors.New("plan_digest must be the plan's lowercase SHA-256 digest")
	}
	if continued != (in.ExpectedMemberCount > 0) || in.NextMember < 0 || in.NextMember > in.ExpectedMemberCount {
		return errors.New("only a continued move carries a file cursor")
	}
	return nil
}

// ContainerPlacementWorkflow moves every file of one saved plan, then records where they now live.
// Steps: prepare (the plan's file count), one move per file (server-side copy, same-size check, old name hidden
// unless the plan retains its source), record (the placement record and the package members' new locations).
// A real failure (source missing, size differs) stops the run at once with the file named; a B2 or network error is
// retried a few times. Running the same plan again finishes an interrupted move.
func ContainerPlacementWorkflow(ctx workflow.Context, in ContainerPlacementRequest) (ContainerPlacementReceipt, error) {
	progress := ContainerPlacementProgress{PlanID: in.PlanID, State: "running", Step: "preparing",
		MemberIndex: in.NextMember, MovedMembers: in.NextMember}
	if err := workflow.SetQueryHandler(ctx, ContainerPlacementProgressQuery, func() (ContainerPlacementProgress, error) {
		return progress, nil
	}); err != nil {
		return ContainerPlacementReceipt{}, err
	}
	fail := func(err error) (ContainerPlacementReceipt, error) {
		progress.State, progress.Error = "failed", containerFailureMessage(err)
		return ContainerPlacementReceipt{}, err
	}
	if err := in.valid(workflow.GetInfo(ctx).ContinuedExecutionRunID != ""); err != nil {
		return fail(temporal.NewNonRetryableApplicationError(err.Error(), "ContainerPlacementContract", nil))
	}
	steps := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 6 * time.Hour, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 5 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 5},
	})
	ref := ContainerPlacementActivityInput{PlanID: in.PlanID, PlanDigest: in.PlanDigest}
	var prepared placementPrepared
	if err := workflow.ExecuteActivity(steps, prepareContainerPlacementActivity, ref).Get(ctx, &prepared); err != nil {
		return fail(err)
	}
	if prepared.PlanID != in.PlanID || prepared.MemberCount <= 0 ||
		(in.ExpectedMemberCount > 0 && prepared.MemberCount != in.ExpectedMemberCount) {
		return fail(temporal.NewNonRetryableApplicationError("prepare answered for a different or empty plan", "ContainerPlacementContract", nil))
	}
	progress.MemberCount = prepared.MemberCount
	for index := in.NextMember; index < prepared.MemberCount; index++ {
		progress.MemberIndex, progress.Step = index, "moving"
		file := ref
		file.MemberIndex = &index
		if err := workflow.ExecuteActivity(steps, moveContainerPlacementActivity, file).Get(ctx, nil); err != nil {
			return fail(err)
		}
		progress.MovedMembers = index + 1
		if index+1 < prepared.MemberCount && (index+1-in.NextMember >= placementMembersPerRun ||
			workflow.GetInfo(ctx).GetContinueAsNewSuggested()) {
			in.NextMember, in.ExpectedMemberCount = index+1, prepared.MemberCount
			progress.State, progress.Step = "continuing", "continuing"
			return ContainerPlacementReceipt{}, workflow.NewContinueAsNewError(ctx, ContainerPlacementWorkflowName, in)
		}
	}
	progress.Step = "recording"
	var recorded ContainerPlacementReceipt
	if err := workflow.ExecuteActivity(steps, recordContainerPlacementActivity, ref).Get(ctx, &recorded); err != nil {
		return fail(err)
	}
	recorded.PlanID, recorded.PlanDigest, recorded.State, recorded.MemberCount = in.PlanID, in.PlanDigest, "moved", prepared.MemberCount
	progress.State, progress.Step, progress.Receipt = "completed", "completed", &recorded
	return recorded, nil
}
