package profferworker

import (
	"context"
	"encoding/json"
	"os"
	"reflect"
	"runtime"
	"sort"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/activities"
	"github.com/Cursedpotential/probata/engine/agent"
	"github.com/Cursedpotential/probata/engine/extraction/librarysync"
	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/Cursedpotential/probata/engine/repairsteps"
	"github.com/Cursedpotential/probata/engine/sourcepreview"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

type assemblyRegistration struct {
	Kind      string `json:"kind"`
	Name      string `json:"name"`
	Signature string `json:"signature"`
}

// assemblyRegistrar records exact executable signatures and validates them with the real SDK registry.
// Inputs: actual registration calls. Outputs: typed inventory. Effects: memory only.
// Choose for the prospective assembly, without starting a worker or opening a connection.
type assemblyRegistrar struct {
	env     *testsuite.TestWorkflowEnvironment
	entries []assemblyRegistration
}

func (r *assemblyRegistrar) RegisterWorkflow(fn interface{}) {
	name := runtime.FuncForPC(reflect.ValueOf(fn).Pointer()).Name()
	name = name[strings.LastIndex(name, ".")+1:]
	r.entries = append(r.entries, assemblyRegistration{"workflow", name, reflect.TypeOf(fn).String()})
	r.env.RegisterWorkflow(fn)
}

func (r *assemblyRegistrar) RegisterWorkflowWithOptions(fn interface{}, options workflow.RegisterOptions) {
	r.entries = append(r.entries, assemblyRegistration{"workflow", options.Name, reflect.TypeOf(fn).String()})
	r.env.RegisterWorkflowWithOptions(fn, options)
}

func (r *assemblyRegistrar) RegisterActivityWithOptions(fn interface{}, options activity.RegisterOptions) {
	r.entries = append(r.entries, assemblyRegistration{"activity", options.Name, reflect.TypeOf(fn).String()})
	r.env.RegisterActivityWithOptions(fn, options)
}

// assemblyGroups configures all runtime-preserved groups without invoking their I/O bodies.
// Inputs: test root. Outputs: real typed activity groups. Effects: memory only.
// Choose for registry coverage; every transport is deliberately uncalled.
func assemblyGroups(t *testing.T) Registrations {
	working := activities.NewToolkitWorkingCatalogActivities(workingWorkerRoot(t), &workerWorkingFixture{})
	return Registrations{
		SourcePreview: &sourcepreview.Activity{}, HumanContext: &humancontext.Activities{},
		PreviewAdmissionRepair: func(context.Context, proffer.PreviewAdmissionRepairInput) (proffer.PreviewAdmissionRepairResult, error) {
			panic("registration executed repair")
		},
		HandlerSelection: HandlerSelectionActivities{
			Recommend: func(context.Context, proffer.StageRequest) (proffer.HandlerRecommendationResult, error) {
				panic("registration executed handler")
			},
			Validate: func(context.Context, proffer.StageRequest) (proffer.HandlerSelectionValidationResult, error) {
				panic("registration executed handler")
			},
			Recover: func(context.Context, proffer.HandlerRecoveryRequest) (proffer.HandlerRecommendationResult, error) {
				panic("registration executed handler")
			},
		},
		ContextGraph:            &activities.ContextGraphActivities{},
		ToolkitContentPlacement: &activities.ToolkitContentPlacementActivities{},
		AIWorkproductPlacement:  &activities.AIWorkproductPlacementActivities{},
		AIWorkproductCatalog:    &activities.AIWorkproductCatalogActivities{},
		ToolkitCatalog:          &activities.ToolkitCatalogRegistrationActivities{},
		ToolkitWorkingCatalog:   &working,
		ToolkitValidation:       &activities.ToolkitLibraryValidationActivities{Service: &libraryvalidation.Service{}},
		ToolkitSync:             &activities.ToolkitLibrarySyncActivities{Service: &librarysync.Service{}},
		ToolkitBindings:         &activities.ToolkitLibraryBindingActivities{},
	}
}

// TestAssemblyCompleteRegistry executes every real registrar with all preserved configured groups.
// Inputs: typed non-I/O groups and independently pinned name inventory. Outputs: names/signatures/duplicates.
// Effects: SDK in-memory registration; no Run, worker poll, provider, DB or transport calls.
func TestAssemblyCompleteRegistry(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	r := &assemblyRegistrar{env: suite.NewTestWorkflowEnvironment()}
	groups := assemblyGroups(t)
	RegisterAll(r, groups)
	RegisterExtraction(r, groups.Extraction)
	RegisterConversationExtraction(r, groups.Conversation)
	RegisterApprovedGraph(r, &ApprovedGraphGroup{})
	RegisterApprovedAIGraph(r, &activities.ApprovedAIContextGraphActivities{})
	seen := map[string]bool{}
	counts := map[string]int{}
	for _, entry := range r.entries {
		key := entry.Kind + ":" + entry.Name
		if seen[key] {
			t.Fatalf("duplicate registration %s", key)
		}
		seen[key] = true
		counts[entry.Kind]++
	}
	// +3 workflows over the 2026-10-30 main baseline: unit workspace preparation,
	// Synapse projection and whole-unit registration (DuckDBContextWorkflow and ProcessUnitWorkflow were removed
	// 2026-10-31, superseded by PackageProcessWorkflow);
	// +1 select and mark containers and packages (ContainerWorkflow, ADR-0101).
	// +2 workflows and +2 Activities for STEP 2 package processing (2026-10-31): PackageProcessWorkflow,
	// MemberExtractWorkflow, detect_member_format_activity and sbv_extract_context_activity.
	// +2 Accept workflows: keep legacy histories replayable and register V2 for Case Vault moves.
	// +1 native ChatGPT export workflow; its three Python Activities use superindex.
	// +1 copy-only placement workflow; its four Python steps run on this Go worker (pymove).
	// +5 Go Activities for E1 (2026-11-16, Claude Code · Opus 5.5): detect_member_registry_activity,
	// package_process_bindings_activity, package_file_metadata_proposal_activity, review_decision_lookup_activity
	// and package_review_reminder_activity. PackageProcessWorkflow was evolved in place, so no workflow is added.
	// +1 Container Studio approval workflow (S4, 2026-11-16) and +2 Go Activities for it
	// (execute_container_studio_proposal, remind_container_studio_proposal), moved off the retired Intake worker
	// (task s4move, Claude Code · Opus 5.5 · 2026-11-16).
	// -1 workflow and -2 Activities: the retired approved context walk (owner 2026-11-15, no walks; removed 2026-11-16).
	// +13 Python steps run on this Go worker as capped child processes (task pymove, Claude Code · Opus 5.5 ·
	// 2026-11-16): the eight Intake steps of package processing, the chunk plan and the four placement steps.
	// +1 Python step: platform_schema_setup_activity, the platform store's schema setup run once per worker (task
	// steps, Claude Code · Opus 5.5 · 2026-11-16; Matt 11:15 "Stop." to per-call DDL).
	// +11 Activities: every Python repair tool under its tool id, run as a child step (engine/repairsteps; task steps,
	// Claude Code · Opus 5.5 · 2026-11-16; REPAIR-TOOLS-INVENTORY.md).
	// +1 Activity: propose_container_studio_sms, SMS detection for one folder run as a child step (Claude Code · Opus ·
	// 2026-11-17).
	// -2 workflows: the legacy Accept (ContainerAcceptWorkflow and V2), whose move deleted source versions, is
	// unregistered and removed (Claude Code · Fable 5.2 · 2026-11-19).
	// -1 Activity: derive_sms_threads_activity, the old SMS thread cutter that wrote <xml>.derived/, is unregistered
	// (no .derived/ folder, owner 2026-11-17; Claude Code · Fable 5.2 · 2026-11-19).
	// +1 workflow: ContainerStudioSmsProposeWorkflow, which runs propose_container_studio_sms (Claude Code · Opus 5.5 ·
	// 2026-11-20, task smsflow).
	// +1 workflow and +1 Activity: ContainerStudioCandidatesRescanWorkflow and rescan_container_studio_candidates, the
	// rescan that replaces the CLI command (same task). Its Python step is internal (no own registration).
	// +2 workflows and +1 Activity: the engine agent's agent_run_container_workflow, agent_tool_workflow and
	// agent_brain_read_activity (Claude Code · Opus 5.5 · 2026-11-20, task goagent).
	// +2 workflows and +2 Activities: the processing queue, agent_processing_queue_workflow and
	// agent_processing_queue_status_workflow, agent_queue_run_states_activity and read_container_studio_membership
	// (its Python step is internal) (Claude Code · Opus 5.5 · 2026-11-20, task queuebuild).
	// +1 Activity: record_container_studio_queue_run, the queue loop's record of a closed run; a completed one
	// clears the mark (Matt 23:40).
	// +2 workflows and +5 Activities: package_run_clear_workflow, package_clean_slate_workflow, their inspect, stop and
	// list Activities, the package_run_clear_step Python step and record_container_studio_run_cleared (Claude Code ·
	// Opus 5.5 · 2026-11-21, task runclear).
	// +2 Python steps: package_brain_documents_activity and package_extract_held_activity, S3c and S4 (task brainwire,
	// Claude Code · Opus 5.5 · 2026-11-22). S5 (package_commit_candidates_activity) stays unregistered until Phase 5.
	// +2 workflows and +3 Activities: S5 Analysis publication (a675f306d): package_commit_candidates_activity,
	// package_store_sbv_selection_activity and package_selected_messages_activity, with their workflows (counted
	// by Claude Code · Opus 5.5 · 2026-11-23 after the worker image build failed on the stale count).
	// +2 Python steps: relocate_container_placement and delete_container_placement_source, the move's last two
	// placement steps (Matt 2026-11-23 "ITS A MOVE"; Claude Code · Opus 5.5 · 2026-11-23).
	// +2 Activities: summarize_sms_backup_activity (the SBV summary of one SMS backup) and
	// save_container_studio_sms_summary (its save on the candidate package), run by ContainerStudioSmsProposeWorkflow
	// (Claude Code · Opus 5.5 · 2026-11-23, task sbvsummary).
	// +2 workflows and +6 Activities: ContainerStudioUploadPlaceWorkflow and its child UnityFilesIndexRefreshWorkflow,
	// hash_upload_object, its four step Activities and refresh_unity_files_for_upload (Claude Code · Opus 5.5 ·
	// 2026-11-23, task upload).
	if counts["workflow"] != 60 || counts["activity"] != 202 {
		t.Fatalf("actual configured registry: %v", counts)
	}
	for _, name := range []string{"document_context_retain_activity", "document_context_decode_activity", "document_context_scan_tag_activity", "document_context_split_activity", "document_context_chunk_activity", "document_context_embed_activity", "document_context_publish_activity", "document_context_verify_activity"} {
		if seen["activity:"+name] {
			t.Fatalf("Python activity registered on Go queue: %s", name)
		}
	}
	var expected []assemblyRegistration
	data, err := os.ReadFile("testdata/assembly_registry_names.json")
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(data, &expected); err != nil {
		t.Fatal(err)
	}
	// Preserve the release inventory and name each unconditional U01 addition.
	// Optional transport, native extraction and placement groups remain nil in
	// assemblyGroups; their conditional registrations are not expected here.
	expected = append(expected,
		assemblyRegistration{Kind: "activity", Name: "freeze_batch_unit_activity"},
		assemblyRegistration{Kind: "activity", Name: "source_placement_admission_activity"},
		assemblyRegistration{Kind: "workflow", Name: "portable_ai_context_workflow_v1"},
		// Consolidation 2026-10-30: unit workspace, Synapse, whole-unit registration.
		assemblyRegistration{Kind: "workflow", Name: superindex.WorkspaceWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: "SynapseContextWorkflow"},
		assemblyRegistration{Kind: "workflow", Name: superindex.IntakeUnitWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: superindex.ContainerWorkflowName},
		// ContainerAcceptWorkflow / V2 unregistered and removed (Claude Code · Fable 5.2 · 2026-11-19).
		// STEP 2 package processing, 2026-10-31.
		assemblyRegistration{Kind: "workflow", Name: packageprocess.PackageProcessWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: packageprocess.MemberExtractWorkflowName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.DetectActivityName},
		assemblyRegistration{Kind: "activity", Name: superindex.SBVExtractContextActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.ReceiptActivityName},
		// E1 package workflow Activities, 2026-11-16 (Claude Code · Opus 5.5).
		assemblyRegistration{Kind: "activity", Name: packageprocess.RegistryDetectActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.BindingsActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.MetadataProposalActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.ReviewLookupActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.ReviewReminderActivityName},
		assemblyRegistration{Kind: "workflow", Name: superindex.NativeChatGPTExportWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: superindex.ContainerPlacementWorkflowName},
		// Container Studio approvals as a Temporal workflow (S4, Claude Code · Opus 5.5 · 2026-11-16).
		assemblyRegistration{Kind: "workflow", Name: studioproposal.WorkflowName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.ExecuteActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.RemindActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.SmsProposeActivity},
		// The SMS folder detection as a workflow (Claude Code · Opus 5.5 · 2026-11-20, task smsflow).
		assemblyRegistration{Kind: "workflow", Name: studioproposal.SmsProposeWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: studioproposal.RescanWorkflowName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.RescanActivity},
		// The engine agent (Claude Code · Opus 5.5 · 2026-11-20, task goagent).
		assemblyRegistration{Kind: "workflow", Name: agent.RunContainerWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: agent.ToolWorkflowName},
		assemblyRegistration{Kind: "activity", Name: agent.BrainReadActivityName},
		// The processing queue (Claude Code · Opus 5.5 · 2026-11-20, task queuebuild).
		assemblyRegistration{Kind: "workflow", Name: agent.QueueWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: agent.QueueStatusWorkflowName},
		assemblyRegistration{Kind: "activity", Name: agent.QueueRunStatesActivityName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.MembershipReadActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.QueueRunActivity},
		// The run clear and the go-live clean slate (Claude Code · Opus 5.5 · 2026-11-21, task runclear).
		assemblyRegistration{Kind: "workflow", Name: packageprocess.PackageRunClearWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: packageprocess.PackageCleanSlateWorkflowName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.RunClearInspectActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.RunClearStopActivityName},
		assemblyRegistration{Kind: "activity", Name: packageprocess.CleanSlateListActivityName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.RunClearedActivity},
		// Matt's upload button (Claude Code · Opus 5.5 · 2026-11-23, task upload).
		assemblyRegistration{Kind: "workflow", Name: studioproposal.UploadWorkflowName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.UploadHashActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.UploadFilesActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.UploadHashesActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.UploadPlaceActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.UploadFailedActivity},
		assemblyRegistration{Kind: "workflow", Name: studioproposal.UnityIndexWorkflowName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.UploadIndexActivity},
	)
	// Python steps run here as capped child processes (pymove, Claude Code · Opus 5.5 · 2026-11-16).
	for _, step := range allSteps() {
		expected = append(expected, assemblyRegistration{Kind: "activity", Name: step.Name})
	}
	// The repair tools as Activities (task steps, Claude Code · Opus 5.5 · 2026-11-16).
	for _, tool := range repairsteps.Tools {
		expected = append(expected, assemblyRegistration{Kind: "activity", Name: tool.ID})
	}
	if len(expected) != len(r.entries) {
		t.Fatalf("expected %d names, observed %d", len(expected), len(r.entries))
	}
	expectedNames := make(map[string]bool, len(expected))
	for _, entry := range expected {
		key := entry.Kind + ":" + entry.Name
		if expectedNames[key] {
			t.Fatalf("duplicate expected registration %s", key)
		}
		expectedNames[key] = true
		if !seen[key] {
			t.Errorf("missing %s:%s", entry.Kind, entry.Name)
		}
	}
	for key := range seen {
		if !expectedNames[key] {
			t.Errorf("unexpected registration %s", key)
		}
	}
	sort.Slice(r.entries, func(i, j int) bool {
		return r.entries[i].Kind+":"+r.entries[i].Name < r.entries[j].Kind+":"+r.entries[j].Name
	})
	data, err = json.MarshalIndent(r.entries, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("EXECUTED_REGISTRY %s", data)
}
