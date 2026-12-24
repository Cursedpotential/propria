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
	"github.com/Cursedpotential/probata/engine/chatshistory"
	"github.com/Cursedpotential/probata/engine/contextgraphflow"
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
	for _, entry := range r.entries {
		key := entry.Kind + ":" + entry.Name
		if seen[key] {
			t.Fatalf("duplicate registration %s", key)
		}
		seen[key] = true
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
		assemblyRegistration{Kind: "activity", Name: packageprocess.SelectedMessengerActivityName},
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
		assemblyRegistration{Kind: "workflow", Name: chatshistory.WorkflowName},
		assemblyRegistration{Kind: "activity", Name: chatshistory.IndexActivityName},
		assemblyRegistration{Kind: "workflow", Name: chatshistory.MessageIndexWorkflowName},
		assemblyRegistration{Kind: "activity", Name: chatshistory.MessageIndexActivityName},
		assemblyRegistration{Kind: "activity", Name: chatshistory.MessageFinalizeActivityName},
		assemblyRegistration{Kind: "workflow", Name: chatshistory.AcceptedMessageRunWorkflowName},
		assemblyRegistration{Kind: "activity", Name: chatshistory.AcceptedMessageScopesActivityName},
		assemblyRegistration{Kind: "workflow", Name: chatshistory.MessageSearchWorkflowName},
		assemblyRegistration{Kind: "activity", Name: chatshistory.MessageSearchActivityName},
		assemblyRegistration{Kind: "workflow", Name: humanMessagePreviewWorkflow},
		assemblyRegistration{Kind: "workflow", Name: chatshistory.ClaimsWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: chatshistory.WholeClaimsWorkflowName},
		assemblyRegistration{Kind: "workflow", Name: chatshistory.WindowSlotWorkflowName},
		assemblyRegistration{Kind: "activity", Name: "process_chat_window"},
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
		assemblyRegistration{Kind: "activity", Name: packageprocess.OlderRunsActivityName},
		assemblyRegistration{Kind: "activity", Name: studioproposal.RunClearedActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.SplitChatExportActivity},
		assemblyRegistration{Kind: "activity", Name: studioproposal.RecoverChatWorksActivity},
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
	// The two Activities that send their Temporal identity to the step behind them (platform_steps.go, Stele TASK-259).
	expected = append(expected, assemblyRegistration{Kind: "activity", Name: humancontext.ChunkActivity},
		assemblyRegistration{Kind: "activity", Name: contextgraphflow.PrepareActivityName})
	// The repair tools as Activities (task steps, Claude Code · Opus 5.5 · 2026-11-16).
	for _, tool := range repairsteps.Tools {
		expected = append(expected, assemblyRegistration{Kind: "activity", Name: tool.ID})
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
