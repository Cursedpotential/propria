package superindex

import (
	"encoding/json"
	"fmt"
	"strings"
	"time"

	"github.com/google/uuid"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// IntakeUnitWorkflowName identifies whole-unit registration independently of extraction.
// Inputs: bounded membership metadata; outputs: durable registration receipt. Effects: Activity dispatch only.
const IntakeUnitWorkflowName = "IntakeUnitWorkflow"

// IntakeUnitCommand preserves the complete explicit declaration without carrying original bytes.
// Inputs: trusted actor/matter, request key and CAS revision. Outputs: workflow payload.
// Effects: none; declaration native fields remain JSON instead of being silently discarded.
type IntakeUnitCommand struct {
	Subject           string          `json:"subject"`
	MatterID          string          `json:"matter_id"`
	RequestKey        string          `json:"request_key"`
	ExpectedRevision  uint64          `json:"expected_revision"`
	Mode              string          `json:"mode"`
	Declaration       json.RawMessage `json:"declaration"`
	ActivityTaskQueue string          `json:"activity_task_queue"`
}

// IntakeUnitSource selects a received original; it never claims a completed generation.
// Inputs: registration Activity receipt. Outputs: exact source projection request. Effects: none.
type IntakeUnitSource struct {
	MatterID     string `json:"matter_id"`
	UnitID       string `json:"unit_id"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	Subject      string `json:"subject,omitempty"`
	Mode         string `json:"mode,omitempty"`
}

// IntakeUnitReceipt carries canonical membership and missing slots without implying parsing.
// Inputs: registration Activity output. Outputs: durable registration state. Effects: none.
type IntakeUnitReceipt struct {
	UnitID                 string             `json:"unit_id"`
	Revision               uint64             `json:"revision"`
	Status                 string             `json:"status"`
	Declaration            json.RawMessage    `json:"declaration"`
	ReceivedSources        []IntakeUnitSource `json:"received_sources"`
	MissingRequiredMembers []string           `json:"missing_required_members"`
}

// AssignedIntakeUnitID derives the unit ID given to a declaration that arrives without one.
// Inputs: trusted actor, matter and request key. Outputs: UUIDv5 string. Effects: none. The JSON
// tuple encoding prevents ambiguity between opaque values; the Intake API mirrors this exactly
// (unit_catalog.go_assigned_unit_id) so it can report the ID before the workflow runs.
func AssignedIntakeUnitID(subject, matterID, requestKey string) string {
	seed, _ := json.Marshal([]string{"intake-probata-rebuild-20261029", subject, matterID, requestKey})
	return uuid.NewSHA1(uuid.NameSpaceOID, seed).String()
}

// IntakeUnitWorkflow registers one complete unit, then exposes each received source before parsing.
// Inputs: explicit LIVE declaration and trusted actor/matter/request key. Outputs: canonical
// receipt. Effects: Python metadata Activities only; no extraction, dataset creation, hashing
// gate or filesystem action. New IDs depend on actor/matter/request key, never source bytes or names.
func IntakeUnitWorkflow(ctx workflow.Context, command IntakeUnitCommand) (IntakeUnitReceipt, error) {
	var result IntakeUnitReceipt
	if command.Mode != "LIVE" || strings.TrimSpace(command.Subject) == "" || strings.TrimSpace(command.MatterID) == "" || strings.TrimSpace(command.RequestKey) == "" {
		return result, temporal.NewNonRetryableApplicationError("LIVE actor/matter/request key and valid CAS required", "IntakeUnitSelection", nil)
	}
	encoded, err := json.Marshal(command)
	if err != nil || len(encoded) > 512*1024 || command.Declaration == nil {
		return result, temporal.NewNonRetryableApplicationError("Whole-unit command exceeds bounded metadata contract", "IntakeUnitSelection", err)
	}
	var declaration map[string]json.RawMessage
	if err := json.Unmarshal(command.Declaration, &declaration); err != nil || declaration == nil {
		return result, temporal.NewNonRetryableApplicationError("Explicit whole-unit object required", "IntakeUnitSelection", err)
	}
	var unitID string
	if value, exists := declaration["unit_id"]; exists && string(value) != "null" {
		if err := json.Unmarshal(value, &unitID); err != nil || strings.TrimSpace(unitID) == "" {
			return result, temporal.NewNonRetryableApplicationError("Existing unit identity must be nonblank", "IntakeUnitSelection", err)
		}
	}
	if unitID == "" {
		if command.ExpectedRevision != 0 {
			return result, temporal.NewNonRetryableApplicationError("Existing revision requires an existing unit identity", "IntakeUnitSelection", nil)
		}
		unitID = AssignedIntakeUnitID(command.Subject, command.MatterID, command.RequestKey)
		declaration["unit_id"], _ = json.Marshal(unitID)
		command.Declaration, _ = json.Marshal(declaration)
	}
	queue := command.ActivityTaskQueue
	if queue == "" {
		queue = TaskQueue
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		TaskQueue: queue, StartToCloseTimeout: 3 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 15 * time.Second, MaximumAttempts: 4},
	})
	if err := workflow.ExecuteActivity(ctx, "intake_register_unit_activity", command).Get(ctx, &result); err != nil {
		return result, err
	}
	if result.UnitID != unitID {
		return result, fmt.Errorf("registration returned a different canonical unit identity")
	}
	for _, source := range result.ReceivedSources {
		if source.UnitID != unitID || source.MatterID != command.MatterID {
			return result, fmt.Errorf("received source differs from canonical unit or matter")
		}
		source.Subject, source.Mode = command.Subject, "LIVE"
		if err := workflow.ExecuteActivity(ctx, "context_register_unit_activity", source).Get(ctx, nil); err != nil {
			return result, err
		}
	}
	return result, nil
}
