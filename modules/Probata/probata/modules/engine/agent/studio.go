package agent

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strings"

	"github.com/Cursedpotential/probata/engine/studioproposal"
	"go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
)

// Workflow ID prefixes of Container Studio's detection runs, the same as the Platform API's starter
// (server/studio/detection.py SMS_PREFIX, RESCAN_PREFIX), so the agent and the page join each other's runs.
const (
	smsProposePrefix = "container-studio-sms-propose-"
	rescanPrefix     = "container-studio-candidates-rescan-"
	// takeoutLockedMarker is the row status Container Studio gives a candidate left alone because a file of it lies
	// inside a provisional Takeout (Matt 2026-11-18 08:52). The agent reports it and never works around it.
	takeoutLockedMarker = "skipped_takeout_locked"
)

// smsProposeWorkflowID mirrors detection.py sms_workflow_id: sha256("root_id\0folder")[:32].
func smsProposeWorkflowID(rootID, folder string) string {
	sum := sha256.Sum256([]byte(rootID + "\x00" + folder))
	return smsProposePrefix + hex.EncodeToString(sum[:])[:32]
}

// rescanWorkflowID mirrors detection.py rescan_workflow_id: sha256("False\0<unity>\0<sorted ids…>")[:32]. The agent
// only ever runs a dry run, so apply is always "False".
func rescanWorkflowID(containerIDs []string, unity bool) string {
	sorted := append([]string{}, containerIDs...)
	sort.Strings(sorted)
	parts := append([]string{"False", pythonBool(unity)}, sorted...)
	sum := sha256.Sum256([]byte(strings.Join(parts, "\x00")))
	return rescanPrefix + hex.EncodeToString(sum[:])[:32]
}

// pythonBool renders a bool as Python's str(bool) does.
func pythonBool(value bool) string {
	if value {
		return "True"
	}
	return "False"
}

// startDetection starts (or joins) one Container Studio detection workflow the way the Platform API does
// (USE_EXISTING, ALLOW_DUPLICATE) and waits up to toolWait for its summary.
func (t *Tools) startDetection(ctx context.Context, workflowID, workflowName string, request any) (any, error) {
	run, err := t.Temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
		ID:                       workflowID,
		TaskQueue:                t.Settings.TaskQueue,
		WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
		WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
	}, workflowName, request)
	if err != nil {
		return nil, fmt.Errorf("start refused: %w", err)
	}
	return t.detectionAnswer(t.wait(ctx, run))
}

// detectionAnswer flags a result that holds a provisional-Takeout lock, so the model reports it to Matt.
func (t *Tools) detectionAnswer(answer any, err error) (any, error) {
	if err != nil {
		return nil, err
	}
	raw, ok := answer.(json.RawMessage)
	if !ok || !strings.Contains(string(raw), takeoutLockedMarker) {
		return answer, nil
	}
	return map[string]any{
		"result": raw,
		"takeout_locked": "One or more candidates were left alone because a file of theirs lies inside a provisional Takeout (" +
			takeoutLockedMarker + "). Tell Matt which; do not try to work around the lock.",
	}, nil
}

// proposeContainerStudioSMS is the propose_container_studio_sms tool.
func (t *Tools) proposeContainerStudioSMS() Tool {
	return Tool{
		name: "propose_container_studio_sms",
		description: "Suggests one folder of SMS Backup & Restore backups as one candidate container for Matt. " +
			`Input: {"root_id": "<scan root ID>", "folder": "<folder under the root, \"\" for the root>"}. ` +
			`Output: the detection summary {candidate_container_id, packages, files, attachments, saved, backups, summaries}, or {"workflow_id", "state": "running"}. ` +
			"Effects: one start of ContainerStudioSmsProposeWorkflow (same workflow ID as the Platform API's start, so the two join): file names and root elements, candidate rows, then one SBV streaming summary per backup (counts, people, dates; no message stored) saved on its candidate package; " +
			"no container, adoption, move, copy or rename, and files of a provisional Takeout are skipped. Pick it to detect SMS backups; Matt adopts on /proposals.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in studioproposal.SmsProposeRequest
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if strings.TrimSpace(in.RootID) == "" {
				return nil, errors.New("root_id is required")
			}
			return t.startDetection(ctx, smsProposeWorkflowID(in.RootID, in.Folder), studioproposal.SmsProposeWorkflowName, in)
		},
	}
}

// rescanCandidates is the rescan_candidates tool: the dry run only.
func (t *Tools) rescanCandidates() Tool {
	return Tool{
		name: "rescan_candidates",
		description: "Dry-runs today's detectors on stored candidate containers and reports what would change; it never writes. " +
			`Input: {"container_ids": ["…"] (optional; empty means every candidate), "unity": <optional bool>}. ` +
			`Output: the rescan's totals and one row per container (status and counts), or {"workflow_id", "state": "running"}. ` +
			"Effects: one start of ContainerStudioCandidatesRescanWorkflow with apply forced to false (applying is Matt's go, never the agent's). " +
			"A row with status skipped_takeout_locked is a candidate locked by a provisional Takeout: report it, never work around it. Pick it to show Matt what a rescan would do.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				ContainerIDs []string `json:"container_ids"`
				Unity        *bool    `json:"unity"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			dryRun := false
			request := studioproposal.RescanRequest{Apply: &dryRun, ContainerIDs: in.ContainerIDs, Unity: in.Unity}
			unity := in.Unity != nil && *in.Unity
			return t.startDetection(ctx, rescanWorkflowID(in.ContainerIDs, unity), studioproposal.RescanWorkflowName, request)
		},
	}
}

// studioDetectionStatus is the studio_detection_status tool.
func (t *Tools) studioDetectionStatus() Tool {
	return Tool{
		name: "studio_detection_status",
		description: "Waits up to 90 seconds for a Container Studio detection run (SMS propose or rescan dry run) and returns its summary. " +
			`Input: {"workflow_id": "container-studio-sms-propose-…" or "container-studio-candidates-rescan-…"}. Output: the summary, or {"workflow_id", "state": "running"}. ` +
			"Effects: reads the run's result; read only. Pick it after propose_container_studio_sms or rescan_candidates answered with state running.",
		run: func(ctx context.Context, input json.RawMessage) (any, error) {
			var in struct {
				WorkflowID string `json:"workflow_id"`
			}
			if err := decodeStrict(input, &in); err != nil {
				return nil, err
			}
			if (!strings.HasPrefix(in.WorkflowID, smsProposePrefix) && !strings.HasPrefix(in.WorkflowID, rescanPrefix)) || len(in.WorkflowID) > 200 {
				return nil, errors.New("workflow_id must be a Container Studio detection run")
			}
			return t.detectionAnswer(t.wait(ctx, t.Temporal.GetWorkflow(ctx, in.WorkflowID, "")))
		},
	}
}
