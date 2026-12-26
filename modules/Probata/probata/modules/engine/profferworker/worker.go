// Byline: Codex · GPT-5 · 2026-10-05 (versioned import admission).
// Byline: Codex · GPT-6 · 2026-10-07 (optional real analytical graph registration).
package profferworker

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/activities"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/agent"
	"github.com/Cursedpotential/probata/engine/atomictool"
	"github.com/Cursedpotential/probata/engine/chatshistory"
	"github.com/Cursedpotential/probata/engine/contacts"
	"github.com/Cursedpotential/probata/engine/contextgraphflow"
	"github.com/Cursedpotential/probata/engine/dedicatedelt"
	"github.com/Cursedpotential/probata/engine/dedupe"
	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/extraction/librarysync"
	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
	"github.com/Cursedpotential/probata/engine/extraction/portabletransport"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/normalize"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/packageprocess/pgreceipt"
	"github.com/Cursedpotential/probata/engine/parser"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/Cursedpotential/probata/engine/repairplan"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"github.com/Cursedpotential/probata/engine/sbvsummary"
	"github.com/Cursedpotential/probata/engine/sourcepreview"
	"github.com/Cursedpotential/probata/engine/stagegraph"
	"github.com/Cursedpotential/probata/engine/steprunner"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"github.com/Cursedpotential/probata/engine/studioread"
	"github.com/Cursedpotential/probata/engine/superindex"
	platformtemporal "github.com/Cursedpotential/probata/engine/temporal"
	"github.com/Cursedpotential/probata/engine/toolgateway"
	"github.com/jackc/pgx/v5/pgxpool"
)

// Registrations contains the bounded Activity groups that collectively
// implement all 26 Proffer stages. Filesystem and embedded observation bodies are
// separate values so extractor provenance cannot cross activity boundaries.
type Registrations struct {
	// AgentBrain serves the engine agent's read-only Brain Activity (engine/agent); nil when BRAIN_BASE_URL or
	// BRAIN_API_KEY_FILE is unset, and the Activity then fails naming them (Claude Code · Opus 5.5 · 2026-11-20).
	AgentBrain *agent.BrainReader
	// PortableTransport holds optional bounded exact-version transport on shared scratch.
	// Inputs: explicit root/limits/native resolver; outputs: receipts; effects only when invoked.
	PortableTransport *portabletransport.Activities
	// PreviewAdmissionRepair appends an explicit source-bound receipt only inside Temporal.
	// Inputs: current owner intent and source pins. Outputs: receipt. Effects: registered Activity writes one event.
	PreviewAdmissionRepair func(context.Context, proffer.PreviewAdmissionRepairInput) (proffer.PreviewAdmissionRepairResult, error)
	// SourcePreview reads one raw page and privately callbacks the ephemeral starter cache.
	// Inputs: configured provider/callback; outputs: opaque receipts. Effects: registration until invoked.
	// Choose independently of ingestion, normalized preview and structured ELT.
	SourcePreview *sourcepreview.Activity
	// SMSSummary streams one SMS Backup & Restore XML through SBV for Container Studio's detection
	// (summarize_sms_backup_activity). Inputs: the worker's object stores. Nil registers a fail-closed Activity that
	// names the missing configuration. Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary).
	SMSSummary *sbvsummary.Activities
	// HumanContext exposes independent native framing and DuckDB extraction.
	// Inputs: configured bundles. Outputs: two named Activities and compact receipts.
	// Effects: registration only; choose for registered human sources without legacy import admission.
	HumanContext *humancontext.Activities
	// PackageProcess serves PackageProcessWorkflow and MemberExtractWorkflow: member format detection through a
	// pinned ranged storage read. Inputs: the Intake context backend and the storage opener. Outputs: detect_member_format_activity.
	// Effects: registration only; nil registers a fail-closed detector. Choose with SBVContext (STEP 2).
	PackageProcess *packageprocess.Activities
	// PackageReceipts writes the one PostgreSQL receipt of a finished package run (package_process_receipt_activity).
	// Inputs: the platform database store. Effects: one idempotent upsert per run; unwired it fails naming PLATFORM_DATABASE_URL_FILE.
	PackageReceipts packageprocess.ReceiptActivities
	// SBVContext streams SMS Backup XML through the SBV parser into hosted Surreal context.
	// Inputs: the Intake context backend, scratch root and storage opener. Outputs: sbv_extract_context_activity.
	// Effects: registration only; nil registers a fail-closed handler that names the missing configuration.
	SBVContext *superindex.SBVContextActivities
	// ContextPackage reuses exact native placement and compact metadata registration.
	// Inputs: sealed refs. Outputs: package pins. Effects: none until its Activity runs.
	ContextPackage activities.AIContextPackageActivities
	// ContextSource records discoverable native source identity before any parser runs.
	// Inputs: the existing platform registration store. Outputs: one named Activity.
	// Effects: registration write only; choose for context-v1, not legacy retention.
	ContextSource         activities.ContextSourceRegistrationActivities
	Lifecycle             activities.SourceLifecycleActivities
	FilesystemObservation activities.SourceObservationActivities
	InventoryObservation  activities.SourceObservationActivities
	EmbeddedObservation   activities.SourceObservationActivities
	N8N                   platformtemporal.N8NActivities
	N8NFlows              platformtemporal.FlowActivities
	Hash                  activities.HashActivities
	// Independent byte-only check; never inserted into the base Proffer sequence.
	// Byline: Codex, 2026-10-06.
	Integrity        activities.SourceIntegrityActivities
	StructuredELT    activities.StructuredELTActivities
	HandlerSelection HandlerSelectionActivities
	Raw              activities.RawPipelineActivities
	Normalized       activities.NormalizedPipelineActivities
	Repair           activities.RepairActivities
	// RepairTools is the in-process gateway over the repair steps (engine/repairsteps), nil when it could not be
	// built; RepairToolsReason then says why, and the source repair Activities fail closed with it. Task steps,
	// Claude Code · Opus 5.5 · 2026-11-16.
	RepairTools       *toolgateway.Gateway
	RepairToolsReason string
	Preview           activities.PreviewProjectionActivity
	// BatchImport serves the batch-by-folder workflow. Its fields are nil in a
	// worker built without a Temporal client (RegisterAll still registers the
	// Activities; they fail closed when called unwired).
	// Byline: Claude Code · Opus 5 · 2026-09-21
	BatchImport activities.BatchImportActivities
	// RepairPlan serves RepairPlanWorkflow (the repair workflow builder).
	// Unwired fields fail closed when called.
	// Byline: Claude Code · Opus 5.5 · 2026-09-25
	RepairPlan activities.RepairPlanActivities
	// Extraction serves the entity/event extraction workflows (extraction.go).
	// Byline: Claude Code · Opus 5.5 · 2026-09-25
	Extraction activities.EntityExtractionActivities
	// AICandidates stages typed occurrences from an exact retained-source bundle.
	// Inputs: derived root and the existing original-aware review store. Outputs: pending proposal IDs.
	// Effects: none at registration; execution verifies source pins and writes pending proposals only.
	// Choose for native AI content after extraction, before the owner's existing review decision.
	AICandidates activities.AICandidateStagingActivities
	// Conversation serves the conversation-level extraction request and the
	// Surreal send (conversation_extraction.go).
	// Byline: Claude Code · Sonnet 5.5 · 2026-10-02
	Conversation activities.ConversationActivities
	// AtomicTool runs one pinned read-only gateway tool for a reviewed source.
	// Input: the existing tool gateway client. Output: a bounded result reference.
	// Effects: none at registration; choose for operator-started atomic actions.
	AtomicTool atomictool.Activities
	// ContextGraph serves independent downstream projection when explicitly configured.
	// Inputs are sealed source refs; outputs are verified checkpoints. Registration
	// alone has no data effects and does not add an intake requirement.
	ContextGraph *activities.ContextGraphActivities
	// FirstPartyContext is the first-party context import (D04): propose,
	// confirm, and the spine and thread commits.
	// Byline: Claude Code · Opus 5.5 · 2026-10-01
	FirstPartyContext activities.FirstPartyContextActivities
	// CallLog commits a generation's call records to working.call_log (owner
	// 2026-10-02). Byline: Claude Code · Opus 5.5 · 2026-10-02
	CallLog activities.CallLogActivities
	// MessageMatch is match_message_occurrences_activity (owner 2026-10-02,
	// message match-up). Byline: Claude Code · Opus 5.5 · 2026-10-02
	MessageMatch activities.MessageMatchActivities
	// MessageDedupe is the step Activities of message_dedupe_workflow (owner
	// 2026-10-02 20:02: Temporal, traceable). Byline: Claude Code · Opus 5.5 · 2026-10-02
	MessageDedupe activities.MessageDedupeActivities
	// AutoApproval is record_auto_approval_activity (owner 2026-10-02,
	// "auto-approve clean runs"). Byline: Claude Code · Opus 5.5 · 2026-10-02
	AutoApproval activities.AutoApprovalActivity
	// Contacts are the six Activities of ContactsImportWorkflow (owner 2026-10-02,
	// "traceable Temporal activities"). Byline: Claude Code · Sonnet · 2026-10-02
	Contacts activities.ContactsActivities
	// ToolkitInventory reads local ZIPs without importing them (Codex, 2026-10-04).
	ToolkitInventory activities.ToolkitPackageInventoryActivities
	// ToolkitPreservation retains whole recovered archives and independently verifies remote bytes.
	// Inputs: configured inventory root and object-store resolver; outputs: bounded copy/readback Activities.
	// Effects: no transfers until invoked. Choose separately from inventory and catalog projection.
	// Byline: Codex, 2026-10-04.
	ToolkitPreservation activities.ToolkitPackagePreservationActivities
	// ToolkitContentPlacement writes reviewed complete units to permanent storage legal homes with pinned readback.
	// Inputs: mounted inventory root and storage resolver. Outputs: tracked placement Activity group.
	// Effects: none until invoked; use after inventory and reviewed final-unit selection, before shared publication.
	// Byline: Codex · GPT-6 · 2026-10-04.
	ToolkitContentPlacement *activities.ToolkitContentPlacementActivities
	// AIWorkproductPlacement preserves reviewed Markdown units under the storage AI-chat knowledge home.
	// Inputs: existing derive-scratch root and object-store resolver. Outputs: three independent Activities.
	// Effects: none until invoked; choose for source inspection, retained copy and pinned readback before ingestion.
	// Byline: Codex · GPT-6 · 2026-10-05.
	AIWorkproductPlacement *activities.AIWorkproductPlacementActivities
	// AIWorkproductCatalog authenticates retained notes and registers their original source occurrences.
	// Inputs: existing placement adapters and separately admitted catalog writer. Outputs: three optional Activities.
	// Effects: none until invoked; choose after placement, independently of content indexing and bucket listing refresh.
	// Byline: Codex · GPT-6 · 2026-10-05.
	AIWorkproductCatalog *activities.AIWorkproductCatalogActivities
	// ToolkitCatalog registers verified recovery metadata only when the separate writer is explicitly configured.
	// Inputs: existing preservation root/store resolver and admitted Case Bible writer. Outputs: optional Activity group.
	// Effects: none until invoked. Choose alongside preservation; the dated catalog client remains read-only.
	// Byline: Codex · GPT-6 · 2026-10-04.
	ToolkitCatalog *activities.ToolkitCatalogRegistrationActivities
	// ToolkitWorkingCatalog registers verified permanent files using its separately admitted writer.
	// Inputs: approved metadata root and scoped catalog connection; outputs: registration/readback Activities.
	// Effects: none until invoked; choose after permanent placement, independently of archive recovery.
	// Byline: Codex · GPT-6 · 2026-10-05.
	ToolkitWorkingCatalog *activities.ToolkitWorkingCatalogActivities
	// ToolkitValidation validates saved library proposals through the existing source/parser/NIM contracts when explicitly enabled.
	// Inputs: admitted validation service. Outputs: optional four-Activity group. Effects: none until invoked.
	// Choose separately from preservation/catalog registration; trusted validation does not publish automatically.
	// Byline: Codex · GPT-6.1 · 2026-10-04.
	ToolkitValidation *activities.ToolkitLibraryValidationActivities
	// ToolkitSync optionally observes storage legal versions and exports guarded saved outbox revisions.
	// Inputs: the existing validator dependencies and explicit sync service configuration; outputs: two workflows/sixteen Activities.
	// Effects: registration only until invoked. Choose alongside validation; parent owns schedule and durable outbox dispatch.
	// Byline: Codex · GPT-6.1 · 2026-10-05.
	ToolkitSync *activities.ToolkitLibrarySyncActivities
	// ToolkitBindings links approved permanent versions after independent placement/catalog verification.
	// Inputs: existing metadata root, storage and private sync backend; outputs: tracked metadata-only import.
	// Effects: none until invoked; choose once before recurring directory observation.
	// Byline: Codex · GPT-6 · 2026-10-05.
	ToolkitBindings *activities.ToolkitLibraryBindingActivities
}

// HandlerSelectionActivities is the production integration seam for the
// content-backed recommendation and actor-bound decision-validation stores.
// Their implementations belong with runtime persistence, not workflow
// orchestration. Both must be supplied together before new-version workflows
// are enabled in a deployed worker.
type HandlerSelectionActivities struct {
	Recover   func(context.Context, proffer.HandlerRecoveryRequest) (proffer.HandlerRecommendationResult, error)
	Recommend func(context.Context, proffer.StageRequest) (proffer.HandlerRecommendationResult, error)
	Validate  func(context.Context, proffer.StageRequest) (proffer.HandlerSelectionValidationResult, error)
}

// RegisterAll installs the Proffer workflows and their complete Activity registry on one worker.
// Inputs: registrar and the configured Activity groups. Outputs: registered workflow and Activity names.
// Side effects: mutates the worker registry, including the Super Index workflow whose Activities use Python.
// Pick this complete registry when polling the Proffer queue; partial registries cannot serve that queue.
func RegisterAll(registrar interface {
	activities.ActivityRegistrar
	RegisterWorkflow(interface{})
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
}, registrations Registrations) {
	RegisterPortableTransport(registrar, registrations.PortableTransport)
	registrar.RegisterWorkflowWithOptions(sourcepreview.Workflow, workflow.RegisterOptions{Name: sourcepreview.WorkflowName})
	if registrations.SourcePreview != nil {
		registrar.RegisterActivityWithOptions(registrations.SourcePreview.Read, activity.RegisterOptions{Name: sourcepreview.ActivityName})
	}
	if registrations.HumanContext != nil {
		registrar.RegisterActivityWithOptions(registrations.HumanContext.Frame, activity.RegisterOptions{Name: humancontext.FrameActivity})
		registrar.RegisterActivityWithOptions(registrations.HumanContext.Extract, activity.RegisterOptions{Name: humancontext.ExtractActivity})
	}
	registrar = operatingRegistrar{registrar}
	registrar.RegisterWorkflowWithOptions(chatshistory.IndexWorkflow, workflow.RegisterOptions{Name: chatshistory.WorkflowName})
	registrar.RegisterActivityWithOptions(chatshistory.IndexActivity, activity.RegisterOptions{Name: chatshistory.IndexActivityName})
	registrar.RegisterWorkflowWithOptions(chatshistory.MessageIndexWorkflow, workflow.RegisterOptions{Name: chatshistory.MessageIndexWorkflowName})
	registrar.RegisterActivityWithOptions(chatshistory.MessageIndexActivity, activity.RegisterOptions{Name: chatshistory.MessageIndexActivityName})
	registrar.RegisterActivityWithOptions(chatshistory.MessageFinalizeActivity, activity.RegisterOptions{Name: chatshistory.MessageFinalizeActivityName})
	registrar.RegisterWorkflowWithOptions(chatshistory.AcceptedMessageRunWorkflow, workflow.RegisterOptions{Name: chatshistory.AcceptedMessageRunWorkflowName})
	registrar.RegisterActivityWithOptions(chatshistory.DiscoverAcceptedMessagePartitions, activity.RegisterOptions{Name: chatshistory.AcceptedMessageScopesActivityName})
	registrar.RegisterWorkflowWithOptions(chatshistory.MessageSearchWorkflow, workflow.RegisterOptions{Name: chatshistory.MessageSearchWorkflowName})
	registrar.RegisterActivityWithOptions(chatshistory.MessageSearchActivity, activity.RegisterOptions{Name: chatshistory.MessageSearchActivityName})
	registrar.RegisterWorkflowWithOptions(analyzeInitialMessageSentiment, workflow.RegisterOptions{Name: initialMessageSentimentWorkflow})
	registrar.RegisterWorkflowWithOptions(previewHumanMessageReadings, workflow.RegisterOptions{Name: humanMessagePreviewWorkflow})
	registerChatWorkflows(registrar)
	registerClaimReview(registrar)
	registrar.RegisterWorkflowWithOptions(proffer.PreviewAdmissionRepairWorkflow, workflow.RegisterOptions{Name: proffer.PreviewAdmissionRepairWorkflowName})
	if registrations.PreviewAdmissionRepair != nil {
		registrar.RegisterActivityWithOptions(registrations.PreviewAdmissionRepair, activity.RegisterOptions{Name: proffer.PreviewAdmissionRepairActivityName})
	}
	// Keep the admission Activity name for existing Proffer histories. New placement runs through Studio.
	RegisterSourcePlacement(registrar, nil)
	registrar.RegisterWorkflow(proffer.ProfferWorkflow)
	registrar.RegisterWorkflowWithOptions(proffer.DocumentContextResumeWorkflow, workflow.RegisterOptions{Name: proffer.DocumentContextResumeWorkflowName})
	// The new context branch uses a separate registration body outside legacy case admission.
	// Inputs: context-v1 source coordinates. Outputs: durable version and receipt refs.
	// Effects: named Activity registration; choose before Python decode or chunk work.
	registrar.RegisterActivityWithOptions(registrations.ContextSource.RegisterContextSourceActivity, activity.RegisterOptions{Name: "context_register_source_activity"})
	// Retain the complete native unit using the existing placement/store and metadata seams.
	// Inputs: sealed context refs. Outputs: package pins. Effects: registry only until invoked.
	registrar.RegisterActivityWithOptions(registrations.ContextPackage.RetainAIContextPackage, activity.RegisterOptions{Name: activities.AIContextPackageActivityName})
	registrar.RegisterActivityWithOptions(registrations.ContextPackage.CatalogAIContextPackage, activity.RegisterOptions{Name: activities.AIContextCatalogActivityName})
	if registrations.ContextGraph != nil {
		registrar.RegisterWorkflowWithOptions(contextgraphflow.ContextGraphWorkflow, workflow.RegisterOptions{Name: contextgraphflow.WorkflowName})
		activities.RegisterContextGraphActivities(registrar, *registrations.ContextGraph)
	}
	registrar.RegisterWorkflowWithOptions(proffer.BatchWorkflow, workflow.RegisterOptions{Name: proffer.BatchWorkflowName})
	// Register the operator-started source tool on the existing Proffer task queue.
	// Inputs: configured gateway Activity. Outputs: named workflow and Activity.
	// Effects: registry only; execution remains actor-bound and read-only.
	registrar.RegisterWorkflowWithOptions(atomictool.Workflow, workflow.RegisterOptions{Name: atomictool.WorkflowName})
	registrar.RegisterActivityWithOptions(registrations.AtomicTool.Run, activity.RegisterOptions{Name: atomictool.ActivityName})
	registrar.RegisterActivityWithOptions(registrations.AICandidates.StageAICandidateBundle, activity.RegisterOptions{Name: "stage_ai_candidate_bundle_activity"})
	// Back-fill of call logs imported before commit_call_log existed.
	// Byline: Claude Code · Opus 5.5 · 2026-10-02
	registrar.RegisterWorkflowWithOptions(proffer.CallLogBackfillWorkflow, workflow.RegisterOptions{Name: proffer.CallLogBackfillWorkflowName})
	// Explicit wrapper and Activity reuse retained originals and existing receipt tables.
	// Byline: Codex, 2026-10-06.
	registrar.RegisterWorkflowWithOptions(proffer.SourceIntegrityWorkflow, workflow.RegisterOptions{Name: proffer.SourceIntegrityWorkflowName})
	activities.RegisterSourceIntegrityActivity(registrar, registrations.Integrity)
	// The removal of same-device duplicates committed before the match-up rule.
	// Byline: Claude Code · Opus 5.5 · 2026-10-02
	registrar.RegisterWorkflowWithOptions(dedupe.MessageDedupeWorkflow, workflow.RegisterOptions{Name: dedupe.WorkflowName})
	// Actor-private workspace preparation uses a Python child Activity registered by registerSteps.
	registrar.RegisterWorkflowWithOptions(superindex.PrepareUnitWorkspaceWorkflow, workflow.RegisterOptions{Name: superindex.WorkspaceWorkflowName})
	registrar.RegisterWorkflowWithOptions(superindex.SynapseContextWorkflow, workflow.RegisterOptions{Name: "SynapseContextWorkflow"})
	registrar.RegisterWorkflowWithOptions(superindex.IntakeUnitWorkflow, workflow.RegisterOptions{Name: superindex.IntakeUnitWorkflowName})
	registrar.RegisterWorkflowWithOptions(superindex.NativeChatGPTExportWorkflow, workflow.RegisterOptions{Name: superindex.NativeChatGPTExportWorkflowName})
	registrar.RegisterWorkflowWithOptions(superindex.ContainerPlacementWorkflow, workflow.RegisterOptions{Name: superindex.ContainerPlacementWorkflowName})
	// Container Studio approvals: wait for Matt (no timeout, 24-hour reminders), then carry out his stored decision
	// through its two Go Activities here, which run Container Studio's own proposal runner as child steps of this
	// worker (S4; moved off the retired Intake worker by task s4move; no HTTP hop since task steps, S4 option B,
	// Claude Code · Opus 5.5 · 2026-11-16).
	registrar.RegisterWorkflowWithOptions(studioproposal.Workflow, workflow.RegisterOptions{Name: studioproposal.WorkflowName})
	// Container Studio's SMS Backup & Restore folder detection, started by the Platform API's SMS sets route; it runs
	// propose_container_studio_sms (registered below) and writes candidates only (Claude Code · Opus 5.5 · 2026-11-20,
	// task smsflow).
	registrar.RegisterWorkflowWithOptions(studioproposal.SmsProposeWorkflow, workflow.RegisterOptions{Name: studioproposal.SmsProposeWorkflowName})
	// The stored-candidate rescan (replaces the CLI command), run by rescan_container_studio_candidates.
	registrar.RegisterWorkflowWithOptions(studioproposal.RescanWorkflow, workflow.RegisterOptions{Name: studioproposal.RescanWorkflowName})
	// Matt's upload button: hash every uploaded file from B2, then place the batch as one package of his chosen type
	// (Claude Code · Opus 5.5 · 2026-11-23, task upload). Its five Activities are registered with the others below.
	registrar.RegisterWorkflowWithOptions(studioproposal.UploadWorkflow, workflow.RegisterOptions{Name: studioproposal.UploadWorkflowName})
	// Its child: Unity's casevault.index.files refreshed for the batch's landing prefix, under one fixed workflow ID so
	// the Delta table keeps one writer (task upload, coordinator 2026-11-23).
	registrar.RegisterWorkflowWithOptions(studioproposal.UnityIndexWorkflow, workflow.RegisterOptions{Name: studioproposal.UnityIndexWorkflowName})
	studioproposal.RegisterActivities(registrar, studioProposalActivities())
	// The SBV summary of each proposed SMS backup, run by ContainerStudioSmsProposeWorkflow (task sbvsummary).
	registrar.RegisterActivityWithOptions(registrations.SMSSummary.Summarize, activity.RegisterOptions{Name: sbvsummary.SummaryActivityName})
	// The engine agent's two workflows (agent_run_container_workflow, agent_tool_workflow) and its Brain read
	// Activity; the agent itself runs in cmd/proffer-worker (E1 §0a/§2f; Claude Code · Opus 5.5 · 2026-11-20).
	agent.RegisterWorkflows(registrar, registrations.AgentBrain)
	// Select and mark (ADR-0101 step 1): pin members, inventory, write the manifest, record the mark.
	registrar.RegisterWorkflowWithOptions(superindex.ContainerWorkflow, workflow.RegisterOptions{Name: superindex.ContainerWorkflowName})
	// The legacy Container Studio Accept (ContainerAcceptWorkflow / V2), whose move deleted the source versions, is no
	// longer registered and its code is removed. Matt's rule for moving a package (docs/OWNER-RULES.md, 2026-11-18
	// 08:54): it is done "by a switch which is pre programmed into the workflow which has to be done with approval".
	// Claude Code · Fable 5.2 · 2026-11-19.
	// STEP 2: package processing (resolve members, detect, route, extract, verify) with a progress query.
	packageprocess.Register(registrar, registrations.PackageProcess, registrations.PackageReceipts)
	// The run clear and the go-live clean slate (task runclear, Matt 2026-11-21 01:21): the worker's own Temporal
	// client, PROPRIA_CLEAR_FAILED_RUNS read at each clear, PLATFORM_STORE for runs whose progress names none.
	clearActivities := &packageprocess.ClearActivities{}
	if registrations.PackageProcess != nil {
		clearActivities.PlatformStore = registrations.PackageProcess.PlatformStore
	}
	packageprocess.RegisterClear(registrar, clearActivities)
	// Their Python steps, and container placement's, run here as capped child processes (pymove, 2026-11-16).
	registerSteps(registrar)
	registrar.RegisterActivityWithOptions(registrations.sbvExtractContext, activity.RegisterOptions{Name: superindex.SBVExtractContextActivityName})
	registrar.RegisterActivityWithOptions(registrations.publishSelectedMessenger, activity.RegisterOptions{Name: packageprocess.SelectedMessengerActivityName})
	activities.RegisterBatchImportActivities(registrar, registrations.BatchImport)
	registrar.RegisterWorkflowWithOptions(repairplan.RepairPlanWorkflow, workflow.RegisterOptions{Name: repairplan.WorkflowName})
	activities.RegisterRepairPlanActivities(registrar, registrations.RepairPlan)
	activities.RegisterSourceLifecycleActivities(registrar, registrations.Lifecycle)
	activities.RegisterFilesystemMetadataActivity(registrar, registrations.FilesystemObservation)
	activities.RegisterHashActivities(registrar, registrations.Hash)
	activities.RegisterInventoryContainerActivity(registrar, registrations.InventoryObservation)
	activities.RegisterEmbeddedMetadataActivity(registrar, registrations.EmbeddedObservation)
	registrar.RegisterActivityWithOptions(registrations.N8N.SelectParser, activity.RegisterOptions{Name: string(stagegraph.SelectParser)})
	registrar.RegisterActivityWithOptions(registrations.N8N.ExecuteParser, activity.RegisterOptions{Name: string(stagegraph.ExecuteParser)})
	activities.RegisterStructuredELTActivities(registrar, registrations.StructuredELT)
	// derive_sms_threads_activity (the old SMS thread cutter, which wrote <xml>.derived/ beside the original) is no
	// longer registered: there is no .derived/ folder (owner 2026-11-17) and nothing on the package-processing path
	// uses it. ProfferWorkflow's derive route still names the stage and is left unserved. Claude Code · Fable 5.2 ·
	// 2026-11-19.
	if (registrations.HandlerSelection.Recommend == nil) != (registrations.HandlerSelection.Validate == nil) {
		slog.Error("handler recommendation and validation must be supplied together; neither is registered")
		registrations.HandlerSelection = HandlerSelectionActivities{}
	}
	if registrations.HandlerSelection.Recommend != nil {
		registrar.RegisterActivityWithOptions(registrations.HandlerSelection.Recommend, activity.RegisterOptions{Name: proffer.RecommendHandlerActivityName})
		registrar.RegisterActivityWithOptions(registrations.HandlerSelection.Validate, activity.RegisterOptions{Name: proffer.ValidateHandlerSelectionActivityName})
		if registrations.HandlerSelection.Recover != nil {
			registrar.RegisterActivityWithOptions(registrations.HandlerSelection.Recover, activity.RegisterOptions{Name: proffer.RecoverHandlerActivityName})
		}
	}
	registrar.RegisterActivityWithOptions(registrations.N8NFlows.RunFlow, activity.RegisterOptions{Name: platformtemporal.RunFlowActivityName})
	activities.RegisterRawPipelineActivities(registrar, registrations.Raw)
	activities.RegisterNormalizedPipelineActivities(registrar, registrations.Normalized)
	activities.RegisterRepairActivities(registrar, registrations.Repair)
	// Every Python repair tool as an Activity named by its tool id, run as a child step (task steps, 2026-11-16).
	registerRepairTools(registrar, registrations.RepairTools, registrations.RepairToolsReason)
	activities.RegisterPreviewProjectionActivity(registrar, registrations.Preview)
	activities.RegisterFirstPartyContextActivities(registrar, registrations.FirstPartyContext)
	activities.RegisterAutoApprovalActivity(registrar, registrations.AutoApproval)
	activities.RegisterCallLogActivities(registrar, registrations.CallLog)
	activities.RegisterMessageMatchActivities(registrar, registrations.MessageMatch)
	// Contacts import: manifest, fetch, parse, people, placeholders, re-link (Claude Code · Sonnet · 2026-10-02).
	registrar.RegisterWorkflowWithOptions(contacts.ContactsImportWorkflow, workflow.RegisterOptions{Name: contacts.WorkflowName})
	activities.RegisterContactsActivities(registrar, registrations.Contacts)
	// Register isolated source inspection on this same worker, not an import flow.
	// Inputs: configured native inventory group; outputs: named workflow and Activity.
	// Effects: worker registration only. Choose when ZIP integrity alone is requested.
	// Byline: Codex, 2026-10-04.
	registrar.RegisterWorkflowWithOptions(activities.ToolkitPackageInventoryWorkflow, workflow.RegisterOptions{Name: activities.ToolkitPackageInventoryWorkflowName})
	registrar.RegisterActivityWithOptions(registrations.ToolkitInventory.RunToolkitPackageInventory, activity.RegisterOptions{Name: activities.ToolkitPackageInventoryActivityName})
	// Register ZIP-only selected-text snapshots as a separate operation on the same worker.
	// Inputs: the configured toolkit group; outputs: named workflow and Activity.
	// Effects: registration only. Choose for pinned audit text rather than whole-package inventory.
	// Byline: Codex, 2026-10-04.
	registrar.RegisterWorkflowWithOptions(activities.ToolkitSelectedTextWorkflow, workflow.RegisterOptions{Name: activities.ToolkitSelectedTextWorkflowName})
	registrar.RegisterActivityWithOptions(registrations.ToolkitInventory.SnapshotSelectedToolkitText, activity.RegisterOptions{Name: activities.ToolkitSelectedTextActivityName})
	// Register mechanistic ledger differences as a separate operation (Codex, 2026-10-04).
	// Inputs: toolkit group; outputs: named workflow and Activity. Effects: registration only.
	// Choose after a pinned text snapshot; this operation never chooses a surviving version.
	registrar.RegisterWorkflowWithOptions(activities.ToolkitLedgerComparisonWorkflow, workflow.RegisterOptions{Name: activities.ToolkitLedgerComparisonWorkflowName})
	registrar.RegisterActivityWithOptions(registrations.ToolkitInventory.CompareToolkitLedgers, activity.RegisterOptions{Name: activities.ToolkitLedgerComparisonActivityName})
	// Register recovered archive copy and independent verification on the existing queue.
	// Inputs: configured preservation group; outputs: named workflow and two Activities.
	// Effects: registration only. Choose for durable original retention without catalog claims.
	// Byline: Codex, 2026-10-04.
	if registrations.ToolkitContentPlacement != nil {
		registrar.RegisterWorkflowWithOptions(activities.ToolkitContentPlacementWorkflow, workflow.RegisterOptions{Name: activities.ToolkitContentPlacementWorkflowName})
		registrar.RegisterActivityWithOptions(registrations.ToolkitContentPlacement.PlaceToolkitContent, activity.RegisterOptions{Name: activities.ToolkitContentPlacementActivityName})
	}
	if registrations.AIWorkproductPlacement != nil {
		registrar.RegisterWorkflowWithOptions(activities.AIWorkproductPlacementWorkflow, workflow.RegisterOptions{Name: activities.AIWorkproductPlacementWorkflowName})
		registrar.RegisterActivityWithOptions(registrations.AIWorkproductPlacement.InspectAIWorkproduct, activity.RegisterOptions{Name: activities.AIWorkproductInspectActivityName})
		registrar.RegisterActivityWithOptions(registrations.AIWorkproductPlacement.CopyAIWorkproduct, activity.RegisterOptions{Name: activities.AIWorkproductCopyActivityName})
		registrar.RegisterActivityWithOptions(registrations.AIWorkproductPlacement.ReadbackAIWorkproduct, activity.RegisterOptions{Name: activities.AIWorkproductReadbackActivityName})
	}
	if registrations.AIWorkproductCatalog != nil {
		registrar.RegisterWorkflowWithOptions(activities.AIWorkproductCatalogWorkflow, workflow.RegisterOptions{Name: activities.AIWorkproductCatalogWorkflowName})
		registrar.RegisterActivityWithOptions(registrations.AIWorkproductCatalog.AuthenticateAIWorkproductCatalog, activity.RegisterOptions{Name: activities.AIWorkproductCatalogAuthenticateActivityName})
		registrar.RegisterActivityWithOptions(registrations.AIWorkproductCatalog.RegisterAIWorkproductCatalog, activity.RegisterOptions{Name: activities.AIWorkproductCatalogRegisterActivityName})
		registrar.RegisterActivityWithOptions(registrations.AIWorkproductCatalog.ReadbackAIWorkproductCatalog, activity.RegisterOptions{Name: activities.AIWorkproductCatalogReadbackActivityName})
	}
	registrar.RegisterWorkflowWithOptions(activities.ToolkitPackagePreservationWorkflow, workflow.RegisterOptions{Name: activities.ToolkitPackagePreservationWorkflowName})
	registrar.RegisterActivityWithOptions(registrations.ToolkitPreservation.CopyToolkitPackagePreservation, activity.RegisterOptions{Name: activities.ToolkitPackagePreservationCopyActivityName})
	registrar.RegisterActivityWithOptions(registrations.ToolkitPreservation.VerifyToolkitPackagePreservation, activity.RegisterOptions{Name: activities.ToolkitPackagePreservationVerifyActivityName})
	// Register metadata verification, separate catalog registration and independent readback only after explicit writer admission.
	// Inputs: optional configured group. Outputs: one workflow and three named Activities. Effects: registry additions only.
	// Choose after preservation; disabled configuration does not add a writable catalog seam.
	// Byline: Codex · GPT-6 · 2026-10-04.
	if registrations.ToolkitCatalog != nil {
		registrar.RegisterWorkflowWithOptions(activities.ToolkitCatalogRegistrationWorkflow, workflow.RegisterOptions{Name: activities.ToolkitCatalogRegistrationWorkflowName})
		registrar.RegisterActivityWithOptions(registrations.ToolkitCatalog.VerifyToolkitCatalogMetadata, activity.RegisterOptions{Name: activities.ToolkitCatalogMetadataActivityName})
		registrar.RegisterActivityWithOptions(registrations.ToolkitCatalog.RegisterToolkitCatalog, activity.RegisterOptions{Name: activities.ToolkitCatalogRegisterActivityName})
		registrar.RegisterActivityWithOptions(registrations.ToolkitCatalog.ReadbackToolkitCatalog, activity.RegisterOptions{Name: activities.ToolkitCatalogReadbackActivityName})
	}
	if err := RegisterToolkitWorkingCatalog(registrar, registrations.ToolkitWorkingCatalog); err != nil {
		slog.Error("toolkit working catalog registry admission failed; its Activities are not registered", "error", err)
	}
	// Register substantive proposal validation only after configured service/runtime preflight succeeds.
	// Inputs: optional validation group. Outputs: one workflow and four Activities. Effects: registry additions only.
	// Choose after a saved proposal exists; inventory, preservation and catalog workflows remain independent.
	// Byline: Codex · GPT-6.1 · 2026-10-04.
	if registrations.ToolkitValidation != nil {
		libraryvalidation.RegisterWorkflow(registrar)
		activities.RegisterToolkitLibraryValidationActivities(registrar, *registrations.ToolkitValidation)
	}
	if registrations.ToolkitSync != nil && (registrations.ToolkitValidation == nil || registrations.ToolkitValidation.Service == nil || registrations.ToolkitSync.Service == nil) {
		slog.Error("toolkit sync requires a configured validator and sync service; sync is not registered")
	} else if registrations.ToolkitSync != nil {
		librarysync.RegisterWorkflows(registrar)
		activities.RegisterToolkitLibrarySyncActivities(registrar, *registrations.ToolkitSync)
	}
	if registrations.ToolkitBindings != nil {
		registrar.RegisterWorkflowWithOptions(activities.ToolkitLibraryBindingWorkflow, workflow.RegisterOptions{Name: activities.ToolkitLibraryBindingWorkflowName})
		registrar.RegisterActivityWithOptions(registrations.ToolkitBindings.ImportToolkitLibraryBindings, activity.RegisterOptions{Name: activities.ToolkitLibraryBindingActivityName})
	}
	// Probe the exact preservation adapter with synthetic bytes before any original transfer.
	// Inputs: the existing preservation group; outputs: separately tracked probe workflow and Activity.
	// Effects: registration only. Choose for provider semantics, never source inspection.
	// Byline: Codex, 2026-10-04.
	registrar.RegisterWorkflowWithOptions(activities.ToolkitPackageConditionalWriteProbeWorkflow, workflow.RegisterOptions{Name: activities.ToolkitPackageConditionalWriteProbeWorkflowName})
	probe := activities.NewToolkitPackageConditionalWriteProbeActivities(registrations.ToolkitPreservation)
	registrar.RegisterActivityWithOptions(probe.RunToolkitPackageConditionalWriteProbe, activity.RegisterOptions{Name: activities.ToolkitPackageConditionalWriteProbeActivityName})
	activities.RegisterMessageDedupeActivities(registrar, registrations.MessageDedupe)
}

// Run constructs concrete production adapters, verifies PostgreSQL and shared
// storage before polling, and serves the dedicated Proffer queue until shutdown.
// Inputs: cancellation context and existing worker configuration; optional CASEBIBLE_RECOVERY_DATABASE_URL_FILE admits a separate writer.
// TOOLKIT_VALIDATION_CASE_MCP_URL additionally opts into bounded parser/service admission before validation registration.
// TOOLKIT_LIBRARY_SYNC_BACKEND_URL opts into sync only after validator admission; its workflows use proffer-v1.
// Outputs: startup/shutdown error or nil. Effects: opens/closes clients, registers and polls existing workflows; no automatic recovery writes or DDL.
// Choose for the existing Proffer worker; recovery registration requires its own explicit workflow invocation.
// Byline: Codex · GPT-6 · 2026-10-04 (optional recovery catalog wiring).
// Validator admission integration: Codex · GPT-6.1 · 2026-10-04.
// Optional sync integration: Codex · GPT-6.1 · 2026-10-05.
func Run(ctx context.Context, cfg Config) error {
	if stringsTrim(cfg.TemporalTaskQueue) == "" {
		return errors.New("proffer worker: TEMPORAL_TASK_QUEUE is required")
	}
	if err := validateSharedPaths(cfg); err != nil {
		return err
	}
	flowRegistry, err := loadConfiguredFlowBindings(cfg.N8NFlowBindingsFile)
	if err != nil {
		return err
	}
	if err := prepareSharedPaths(cfg); err != nil {
		return err
	}

	pool, err := pgxpool.New(ctx, cfg.DatabaseURL)
	if err != nil {
		return errors.New("proffer worker: configure platform database pool: invalid configuration")
	}
	defer pool.Close()
	if err := pool.Ping(ctx); err != nil {
		return errors.New("proffer worker: connect to platform database: unavailable")
	}
	if err := platformpostgres.ProbeProfferSchema(ctx, pool); err != nil {
		slog.Warn("proffer schema probe found a mismatch; the worker starts anyway and affected Activities will fail with their own database error", "error", err)
	}

	// The Temporal client is dialed BEFORE the registrations are built: the
	// batch-by-folder Activities read a run's durable lifecycle through it.
	// Byline: Claude Code · Opus 5 · 2026-09-21
	temporalClient, err := client.Dial(client.Options{HostPort: cfg.TemporalHostPort, Namespace: cfg.TemporalNamespace})
	if err != nil {
		return fmt.Errorf("proffer worker: connect to Temporal: %w", err)
	}
	defer temporalClient.Close()

	// The Case Bible catalog is optional and read-only; only
	// repair.find_other_version reads it. The pool connects on first use, so
	// an unreachable catalog never stops the worker starting.
	// Byline: Claude Code · Opus 5.5 · 2026-09-25
	var catalog activities.CatalogVersionFinder
	if cfg.Catalog.Enabled {
		catalogPool, err := platformpostgres.OpenCatalogPool(ctx, platformpostgres.CatalogConnection{
			Host: cfg.Catalog.Host, Port: cfg.Catalog.Port, Database: cfg.Catalog.Database,
			User: cfg.Catalog.User, Password: cfg.Catalog.Password,
		})
		if err != nil {
			return fmt.Errorf("proffer worker: %w", err)
		}
		defer catalogPool.Close()
		store, err := platformpostgres.NewCatalogVersionStore(catalogPool)
		if err != nil {
			return err
		}
		catalog = store
	}

	registrations, err := buildRegistrations(pool, cfg, flowRegistry, temporalClient, catalog)
	if err != nil {
		return err
	}
	toolkitCatalog, closeToolkitCatalog, err := configureToolkitCatalog(ctx, os.Getenv("CASEBIBLE_RECOVERY_DATABASE_URL_FILE"), registrations.ToolkitPreservation)
	if err != nil {
		skipLane("toolkit recovery catalog (CASEBIBLE_RECOVERY_DATABASE_URL_FILE)", err)
		toolkitCatalog, closeToolkitCatalog = nil, nil
	}
	if closeToolkitCatalog != nil {
		defer closeToolkitCatalog()
	}
	registrations.ToolkitCatalog = toolkitCatalog
	registrations.AIWorkproductCatalog, err = configureAIWorkproductCatalog(ctx, toolkitCatalog, registrations.AIWorkproductPlacement)
	if err != nil {
		skipLane("AI work-product catalog", err)
		registrations.AIWorkproductCatalog = nil
	}
	toolkitWorking, closeToolkitWorking, err := ConfigureToolkitWorkingCatalog(ctx, os.Getenv("CASEBIBLE_WORKING_DATABASE_URL_FILE"), registrations.ToolkitPreservation.AllowedRoot)
	if err != nil {
		skipLane("toolkit working catalog (CASEBIBLE_WORKING_DATABASE_URL_FILE)", err)
		toolkitWorking, closeToolkitWorking = nil, nil
	}
	if closeToolkitWorking != nil {
		defer closeToolkitWorking()
	}
	registrations.ToolkitWorkingCatalog = toolkitWorking
	toolkitValidation, err := configureToolkitValidation(ctx)
	if err != nil {
		skipLane("toolkit library validation", err)
		toolkitValidation = nil
	}
	registrations.ToolkitValidation = toolkitValidation
	// Approved graph is an optional downstream lane using the existing storage store.
	// Inputs: explicit opt-in, shared DB and mounted storage config; output: optional group.
	// Effects: credential reads/client construction only; no graph or object writes at boot.
	approvedGraph, err := configureApprovedGraph(pool, toolkitValidation)
	if err != nil {
		skipLane("approved context graph ("+approvedGraphEnabledEnv+")", err)
		approvedGraph = nil
	}
	// Admit sync only after validator construction so pinned extraction/artifacts/signing are reused.
	// Inputs: explicit sync environment and configured validator; outputs: optional Activity group.
	// Effects: bounded configuration reads; no scheduling, source writes or live worker changes.
	// Byline: Codex · GPT-6.1 · 2026-10-05.
	toolkitSync, err := configureToolkitSyncForQueue(ctx, cfg.TemporalTaskQueue, toolkitValidation)
	if err != nil {
		skipLane("toolkit library sync (TOOLKIT_LIBRARY_SYNC_BACKEND_URL)", err)
		toolkitSync = nil
	}
	// Reuse the configured analysis sink for genuinely approved native AI candidates.
	// Inputs: existing DB and graph group. Output: optional Activity group.
	// Effects: construction only; registration performs no source or graph writes.
	approvedAIGraph, err := BuildApprovedAIGraph(pool, approvedGraph)
	if err != nil {
		skipLane("approved AI context graph", err)
		approvedAIGraph = nil
	}
	registrations.ToolkitSync = toolkitSync
	if toolkitSync != nil {
		if backend, ok := toolkitSync.Service.Backend.(activities.ToolkitLibraryBindingBackend); ok {
			group := activities.NewToolkitLibraryBindingActivities(registrations.ToolkitPreservation.AllowedRoot, registrations.ToolkitPreservation.Stores, backend)
			registrations.ToolkitBindings = &group
		} else {
			skipLane("toolkit library bindings", errors.New("the sync backend does not support library bindings"))
		}
	}

	agentBrain, err := agent.NewBrainReaderFromEnv(os.Getenv)
	if err != nil {
		skipLane("engine agent Brain reads ("+agent.BrainBaseURLEnv+", "+agent.BrainKeyFileEnv+")", err)
		agentBrain = nil
	}
	registrations.AgentBrain = agentBrain
	options := workerOptions(cfg)
	budgetPath := firstEnvironment("PROFFER_ACTIVITY_BUDGET_FILE")
	workspaceQueue := firstEnvironment("PROPRIA_WORKSPACE_WORKFLOW_QUEUE")
	processingQueue := firstEnvironment("PROFFER_PROCESSING_QUEUE")
	interactiveQueue := firstEnvironment("PROFFER_INTERACTIVE_QUEUE")
	for _, queue := range []string{workspaceQueue, processingQueue, interactiveQueue} {
		if queue != "" && queue != cfg.TemporalTaskQueue && (budgetPath == "" || budgetPath == "off") {
			return errors.New("proffer worker: separate queues require an active PROFFER_ACTIVITY_BUDGET_FILE")
		}
	}
	// Copy the options, including the same admission interceptor, to each poller.
	if err := installBudget(&options, budgetPath); err != nil {
		return err
	}
	defer agent.CloseChatTools()
	type queueWorker struct {
		queue string
		worker.Worker
	}
	var workers []queueWorker
	seen := make(map[string]bool)
	addWorker := func(queue string, register func(worker.Worker) error) error {
		if queue == "" || seen[queue] {
			return nil
		}
		w := worker.New(temporalClient, queue, options)
		if err := register(w); err != nil {
			return err
		}
		workers = append(workers, queueWorker{queue, w})
		seen[queue] = true
		return nil
	}
	registerBackground := func(temporalWorker worker.Worker) error {
		RegisterAll(temporalWorker, registrations)
		RegisterExtraction(temporalWorker, registrations.Extraction)
		RegisterConversationExtraction(temporalWorker, registrations.Conversation)
		// SMS raw copy (Stele TASK-299 part C): the platform API starts these workflows directly.
		registerSMSRaw(temporalWorker)
		// Byline: Codex · GPT-6 · 2026-10-11. Independently enabled downstream analysis.
		registerOptionalDiscovery(temporalWorker, pool)
		RegisterApprovedGraph(temporalWorker, approvedGraph)
		RegisterApprovedAIGraph(temporalWorker, approvedAIGraph)
		// The optional fixed-authority publication lane reuses this worker and pool.
		return registerHoldingsPublication(ctx, temporalWorker, pool)
	}
	for _, queue := range []string{cfg.TemporalTaskQueue, workspaceQueue} {
		if err := addWorker(queue, registerBackground); err != nil {
			return err
		}
	}
	// A processing queue also serves legacy child reviews whose histories inherit the parent queue.
	if err := addWorker(processingQueue, func(w worker.Worker) error {
		registerChatWorkflows(w)
		registerClaimReview(w)
		registerClaimReviewSteps(w)
		runner, reason := stepRunner()
		steprunner.Register(w, runner, []string{
			"read_chat_units", "find_chat_omissions", "extract_approved_chat_claims", "drop_chat_extraction_snapshot",
		}, reason)
		return nil
	}); err != nil {
		return err
	}
	if err := addWorker(interactiveQueue, func(w worker.Worker) error {
		registerClaimReview(w)
		registerClaimReviewSteps(w)
		return nil
	}); err != nil {
		return err
	}
	var studioDone <-chan error
	if path := os.Getenv(studioread.SocketPathEnv); path != "" {
		listing, err := studioread.NewListingFromEnvironment()
		if err != nil {
			return fmt.Errorf("proffer worker: configure Studio container listing: %w", err)
		}
		studioCtx, cancelStudio := context.WithCancel(ctx)
		chatTools := agent.Tools{Temporal: temporalClient, Settings: agent.Settings{TaskQueue: cfg.TemporalTaskQueue}}
		packageTasks := agent.PackageTaskStarter{
			Temporal: temporalClient, WorkflowQueue: workspaceQueue, ActivityQueue: cfg.TemporalTaskQueue,
		}
		studioDone, err = studioread.StartSocket(studioCtx, path, listing, chatTools.StartWholeChat, packageTasks.Start)
		if err != nil {
			cancelStudio()
			return fmt.Errorf("proffer worker: start %s: %w", studioread.SocketPathEnv, err)
		}
		defer func() {
			cancelStudio()
			<-studioDone
		}()
		slog.Info("Studio container listing socket started", "path", path)
	}
	started := 0
	defer func() {
		var stopping sync.WaitGroup
		for _, w := range workers[:started] {
			stopping.Add(1)
			go func(w worker.Worker) {
				defer stopping.Done()
				w.Stop()
			}(w.Worker)
		}
		stopping.Wait()
	}()
	for _, w := range workers {
		if err := w.Start(); err != nil {
			return fmt.Errorf("proffer worker: start Temporal worker on %q: %w", w.queue, err)
		}
		started++
		slog.Info("Temporal worker started", "task_queue", w.queue)
	}

	// The platform store's schema setup runs once here, in the background, so no child step runs schema DDL
	// (Matt 2026-11-16 11:15; task steps, Claude Code · Opus 5.5 · 2026-11-16).
	runner, _ := stepRunner()
	prepareStepSetups(ctx, runner)
	slog.Info(
		"universal import worker started",
		"task_queue", cfg.TemporalTaskQueue,
		"max_concurrent_activities", options.MaxConcurrentActivityExecutionSize,
		"namespace", cfg.TemporalNamespace,
		"activity_count", len(stagegraph.Stages),
		"n8n_flow_activity", platformtemporal.RunFlowActivityName,
		"n8n_flow_binding_count", flowRegistry.Count(),
	)
	select {
	case <-ctx.Done():
		return nil
	case err := <-studioDone:
		if err != nil {
			return fmt.Errorf("proffer worker: serve Studio container listing: %w", err)
		}
		return nil
	}
}

func registerChatWorkflows(registrar agent.Registrar) {
	registrar.RegisterWorkflowWithOptions(agent.ExtractClaims, workflow.RegisterOptions{Name: chatshistory.ClaimsWorkflowName})
	registrar.RegisterWorkflowWithOptions(chatshistory.ExtractWholeClaims, workflow.RegisterOptions{Name: chatshistory.WholeClaimsWorkflowName})
	registrar.RegisterWorkflowWithOptions(chatshistory.ProcessChatWindowSlot, workflow.RegisterOptions{Name: chatshistory.WindowSlotWorkflowName})
	registrar.RegisterActivityWithOptions(agent.ProcessChatWindow, activity.RegisterOptions{Name: "process_chat_window"})
}

func registerClaimReview(registrar agent.Registrar) {
	registrar.RegisterWorkflowWithOptions(chatshistory.PreviewClaimContext, workflow.RegisterOptions{Name: chatshistory.PreviewClaimName})
	registrar.RegisterWorkflowWithOptions(chatshistory.ReviewClaim, workflow.RegisterOptions{Name: chatshistory.ClaimReviewName})
	registrar.RegisterActivityWithOptions(agent.RetrieveClaim, activity.RegisterOptions{Name: chatshistory.RetrieveActivity})
}

func registerClaimReviewSteps(registrar steprunner.Registrar) {
	runner, reason := stepRunner()
	steprunner.Register(registrar, runner, []string{"resolve_claim_review", "verify_claim_source", "save_claim_assessment"}, reason)
}

// DERIVE_SCRATCH_DIR is read by LoadConfig (config.go) into
// Config.DeriveScratchDir, validated as an absolute path there and created by
// prepareSharedPaths, so the worker no longer reads the variable here.

// derivationStores opens one S3 client per configured object-store scheme, on
// first use, from the same OBJECT_STORES_JSON the acquisition resolvers read.
func derivationStores(stores objectstores.Stores) func(string) (smsthreads.ObjectStore, error) {
	var mu sync.Mutex
	opened := map[string]smsthreads.ObjectStore{}
	return func(scheme string) (smsthreads.ObjectStore, error) {
		mu.Lock()
		defer mu.Unlock()
		if store, ok := opened[scheme]; ok {
			return store, nil
		}
		client, err := acquisition.RegisteredStore(stores, scheme)
		if err != nil {
			return nil, err
		}
		opened[scheme] = client
		return client, nil
	}
}

// workerOptions bounds how much of the queue one worker takes at once.
func workerOptions(cfg Config) worker.Options {
	return worker.Options{MaxConcurrentActivityExecutionSize: cfg.MaxConcurrentActivities, WorkerStopTimeout: 5 * time.Second}
}

// batchFolderLister adapts one configured object store per scheme into the
// narrow listing seam the batch Activity takes.
func batchFolderLister(stores objectstores.Stores) activities.BatchFolderLister {
	var mu sync.Mutex
	opened := map[string]acquisition.ObjectLister{}
	return func(ctx context.Context, scheme, bucket, prefix, cursor string, limit int32) ([]string, string, error) {
		mu.Lock()
		lister, ok := opened[scheme]
		if !ok {
			credentialFile, configured := stores[scheme]
			if !configured {
				mu.Unlock()
				return nil, "", fmt.Errorf("scheme %q is not a configured object store (configured: %v)", scheme, stores.Schemes())
			}
			storeCfg, err := acquisition.LoadObjectStorageConfigFile(credentialFile)
			if err != nil {
				mu.Unlock()
				return nil, "", err
			}
			s3client, err := acquisition.NewS3Client(storeCfg)
			if err != nil {
				mu.Unlock()
				return nil, "", err
			}
			lister = acquisition.S3Lister{Client: s3client}
			opened[scheme] = lister
		}
		mu.Unlock()
		page, err := lister.ListObjectsPage(ctx, bucket, prefix, cursor, limit)
		if err != nil {
			return nil, "", err
		}
		return page.Keys, page.NextCursor, nil
	}
}

// buildRegistrations composes the existing canonical worker Activities and their bounded storage adapters.
// Inputs: configured database, worker settings and runtime clients. Outputs: Activity implementations or configuration error.
// Effects: constructs clients and loads supported configuration; choose at worker startup rather than in workflow orchestration.
func buildRegistrations(pool *pgxpool.Pool, cfg Config, flowRegistry *platformtemporal.FlowRegistry, temporalClient client.Client, catalog activities.CatalogVersionFinder) (Registrations, error) {
	openObject, err := runtimeapi.NewRetainedObjectOpener(pool)
	if err != nil {
		return Registrations{}, err
	}
	aiReviewStore, err := platformpostgres.NewEntityExtractionStoreWithAIOriginal(pool, openObject)
	if err != nil {
		return Registrations{}, err
	}
	// The API boundary (runtimeapi/source_ref.go) admits only upload:// and
	// r2:// source refs, so a worker wired with the file:// resolver alone can
	// never resolve anything a caller is allowed to send: every run died in
	// retain_original_activity with "acquisition reference must be a file://
	// URI" (live rehearsal 2026-09-02, docs/reviews/2026-09-02-proffer-rehearsal-
	// acquisition-seam.md). acquisition.NewSchemeRouter is the seam that closes
	// this, and its own doc comment names exactly this wiring.
	//
	// file:// stays registered for internal callers that mint sealed refs
	// (acquisition/seal.go returns file:// URIs); it is not reachable from the
	// HTTP boundary.
	//

	filesystemResolver, err := runtimeapi.NewFilesystemImmutableAcquisitionResolver(cfg.SourceObjectDir)
	if err != nil {
		return Registrations{}, err
	}
	uploadResolver, err := acquisition.NewUploadIngressResolver(cfg.SourceObjectDir)
	if err != nil {
		return Registrations{}, err
	}
	resolvers := map[string]platformpostgres.ImmutableAcquisitionResolver{
		"file":   filesystemResolver,
		"upload": uploadResolver,
	}
	// Object stores are configuration (OBJECT_STORES_JSON), not code: every
	// S3-compatible store is registered under the scheme it is configured with.
	stores, err := objectstores.StoresFromEnv()
	if err != nil {
		return Registrations{}, err
	}
	smsSummary, err := newSMSSummaryActivities(stores, cfg)
	if err != nil {
		return Registrations{}, err
	}
	sourcePreview, err := newSourcePreviewActivity(stores)
	if err != nil {
		skipLane("raw source preview (SOURCE_PREVIEW_CALLBACK_URL)", err)
		sourcePreview = nil
	}
	storeResolvers, err := acquisition.ObjectStoreResolvers(cfg.SourceObjectDir, stores)

	if err != nil {
		return Registrations{}, fmt.Errorf("object store acquisition config: %w", err)
	}
	for scheme, resolver := range storeResolvers {
		resolvers[scheme] = resolver
	}
	acquisitionResolver, err := acquisition.NewSchemeRouter(resolvers)
	if err != nil {
		return Registrations{}, err
	}
	lifecycleRepo, err := platformpostgres.NewSourceLifecycleRepository(pool, acquisitionResolver)
	if err != nil {
		return Registrations{}, err
	}
	lifecycleRepo.UseBatchUnitManifestRoot(cfg.DeriveScratchDir)
	manifestFactory, err := runtimeapi.NewFilesystemInventoryManifestFactory(cfg.InventoryManifestDir)
	if err != nil {
		return Registrations{}, err
	}
	observationRepo, err := platformpostgres.NewSourceObservationRepository(pool, manifestFactory)
	if err != nil {
		return Registrations{}, err
	}
	filesystemExtractor, err := runtimeapi.NewFilesystemMetadataExtractor(pool)
	if err != nil {
		return Registrations{}, err
	}
	embeddedExtractor, err := runtimeapi.NewEmbeddedMetadataExtractor(pool)
	if err != nil {
		return Registrations{}, err
	}
	memberEnumerator, err := runtimeapi.NewZIPMemberEnumerator(pool)
	if err != nil {
		return Registrations{}, err
	}
	hashRepo, err := platformpostgres.NewRepository(pool, openObject)
	if err != nil {
		return Registrations{}, err
	}
	dedicatedClient, err := dedicatedelt.FromEnv()
	if err != nil {
		return Registrations{}, err
	}
	structuredELTRepo, err := platformpostgres.NewDedicatedStructuredELTRepository(pool, dedicatedClient, openObject)
	if err != nil {
		return Registrations{}, err
	}
	decoderAdapters, err := sbvadapter.NewAll(openObject)
	if err != nil {
		return Registrations{}, fmt.Errorf("build handler recommendation decoder capabilities: %w", err)
	}
	decoderRegistry, err := parser.NewRegistry(decoderAdapters...)
	if err != nil {
		return Registrations{}, fmt.Errorf("build handler recommendation decoder registry: %w", err)
	}
	handlerSelectionStore, err := platformpostgres.NewHandlerSelectionStoreWithRegistry(pool, openObject, decoderRegistry)
	if err != nil {
		return Registrations{}, err
	}
	parserBundleFactory, err := runtimeapi.NewFilesystemBundleFactory(pool, cfg.ParserBundleDir)
	if err != nil {
		return Registrations{}, err
	}
	parserStore, err := platformpostgres.NewParserStore(pool, parserBundleFactory)
	if err != nil {
		return Registrations{}, err
	}
	rawRepo, err := platformpostgres.NewRawPipelineRepository(pool, openObject)
	if err != nil {
		return Registrations{}, err
	}
	normalizedWriter, err := runtimeapi.NewFilesystemNormalizedBundleFactory(pool, cfg.NormalizedBundleDir)
	if err != nil {
		return Registrations{}, err
	}
	normalizedReader, err := runtimeapi.NewFilesystemNormalizedBundleReaderFactory(pool, openObject)
	if err != nil {
		return Registrations{}, err
	}
	normalizedRepo, err := platformpostgres.NewNormalizedPipelineRepository(pool, normalizedWriter, normalizedReader)
	if err != nil {
		return Registrations{}, err
	}
	repairStore, err := platformpostgres.NewRepairActivityStore(pool, []string{cfg.SourceObjectDir, cfg.ParserBundleDir, cfg.NormalizedBundleDir})
	if err != nil {
		return Registrations{}, err
	}
	// D-132: Activities reach tools ONLY through the gateway, addressing the
	// source by locator and authenticating with the mounted service token.
	var toolsClient *runtimeapi.ToolGatewayClient
	if client, toolsErr := runtimeapi.NewToolGatewayClient(cfg.PlatformToolsBaseURL, cfg.ToolGatewayServiceToken); toolsErr != nil {
		skipLane("tool gateway (PLATFORM_TOOLS_BASE_URL)", toolsErr)
	} else {
		toolsClient = client
	}
	previewStore, err := platformpostgres.NewProfferPreviewStore(pool, nil)
	if err != nil {
		return Registrations{}, err
	}
	contextSourceStore, err := platformpostgres.NewContextSourceRegistrationStore(pool)
	if err != nil {
		return Registrations{}, err
	}
	var n8nClient *platformtemporal.N8NClient
	if client, n8nErr := platformtemporal.NewN8NClient(cfg.temporalConfig()); n8nErr != nil {
		skipLane("n8n parser and flow Activities (N8N_PROFFER_BASE_URL, N8N_PROFFER_AUTH_HEADER)", n8nErr)
	} else {
		n8nClient = client
	}
	// The batch workflow reads each item's lifecycle through the same
	// Temporal query the HTTP surface uses.
	batchOperations, err := platformtemporal.NewWorkflowStarter(temporalClient, cfg.TemporalTaskQueue)
	if err != nil {
		return Registrations{}, err
	}
	// Bind only the already-retained source version through the existing original opener.
	// Byline: Codex, 2026-10-06.
	integrityStore, err := platformpostgres.NewSourceIntegrityStore(pool, hashRepo)
	if err != nil {
		return Registrations{}, err
	}
	// Where derived output lands is configuration (DERIVED_ROOTS_JSON), never
	// code. Unset means every source falls back to beside-the-original; a
	// malformed or unreachable value is a loud boot failure, never a silent
	// fallback (owner, 2026-09-21).
	// Byline: Claude Code · Opus 5 · 2026-09-21
	derivedRoots, err := smsthreads.DerivedRootsFromEnv()
	if err != nil {
		return Registrations{}, err
	}
	if err := derivedRoots.RequireConfiguredSchemes(stores.Schemes()); err != nil {
		return Registrations{}, err
	}
	// One store resolver serves the derive route and the repair tools, so
	// both publish through the same configured clients.
	objectStores := derivationStores(stores)
	nativeClients, err := humanObjectClients(stores)
	if err != nil {
		return Registrations{}, err
	}
	nativeSource := &acquisition.HumanObjectSource{Clients: nativeClients}
	portableTransport, err := configurePortableTransport(cfg.DeriveScratchDir, os.Getenv, nativeSource)
	if err != nil {
		return Registrations{}, err
	}
	repairPlan, err := buildRepairPlanActivities(pool, cfg, stores, derivedRoots, objectStores, catalog)
	if err != nil {
		return Registrations{}, err
	}
	if err := flowRegistry.AdmitCaseConnected(repairPlan.Validate.Environment.Registry.CaseFlowNames()); err != nil {
		return Registrations{}, fmt.Errorf("repair flow scope classification: %w", err)
	}
	extraction, err := buildExtraction(pool)
	if err != nil {
		return Registrations{}, err
	}
	conversation, err := buildConversationActivities(pool, nil)
	if err != nil {
		return Registrations{}, err
	}
	var contextGraph *activities.ContextGraphActivities
	if strings.TrimSpace(os.Getenv("ANALYSIS_GRAPH_ROOT")) != "" {
		if group, graphErr := activities.ContextGraphActivitiesFromEnv(); graphErr != nil {
			skipLane("analytical context graph (ANALYSIS_GRAPH_ROOT, ANALYSIS_SURREAL_*)", graphErr)
		} else {
			contextGraph = &group
		}
	}
	firstPartyStore, err := platformpostgres.NewFirstPartyContextStore(pool)
	if err != nil {
		return Registrations{}, err
	}
	messageMatchStore, err := platformpostgres.NewMessageMatchStore(pool)
	if err != nil {
		return Registrations{}, err
	}
	messageDedupeStore, err := platformpostgres.NewMessageDedupeStore(pool)
	if err != nil {
		return Registrations{}, err
	}
	callLogStore, err := platformpostgres.NewCallLogStore(pool)
	if err != nil {
		return Registrations{}, err
	}
	contactsActivities, err := buildContacts(context.Background(), pool, stores.Schemes(), nativeSource, cfg)
	if err != nil {
		return Registrations{}, err
	}
	humanContext, err := buildHumanContext(pool, cfg, stores)
	if err != nil {
		return Registrations{}, err
	}
	packageReceiptStore, err := pgreceipt.NewStore(pool)
	if err != nil {
		return Registrations{}, err
	}
	packageProcess, sbvContext, err := buildPackageProcess(stores, cfg)
	if err != nil {
		skipLane("package processing (INTAKE_CONTEXT_BACKEND_URL)", err)
		packageProcess, sbvContext = nil, nil
	}
	aiWorkproductPlacement := activities.NewAIWorkproductPlacementActivities(cfg.DeriveScratchDir, objectStores)
	unitHead, unitRead, unitAuthorize := batchUnitProvider(stores)
	// The repair tools run as child steps of this worker (REPAIR-TOOLS-INVENTORY.md; task steps, Claude Code ·
	// Opus 5.5 · 2026-11-16): assess_source_repair_activity's detect and preview go through this in-process gateway
	// instead of the HTTP tool gateway; approved derived writes (ResolveSourceRepair) stay on the HTTP gateway.
	repair := activities.NewRepairActivities(toolsClient, repairStore)
	repairTools, repairToolsReason := buildRepairTools()
	if repairTools != nil {
		repair.Inspect = repairTools
	}
	return Registrations{
		PreviewAdmissionRepair: previewStore.RepairBindingAdmission,
		SourcePreview:          sourcePreview,
		SMSSummary:             smsSummary,
		HumanContext:           humanContext,
		PackageProcess:         packageProcess,
		PackageReceipts:        packageprocess.ReceiptActivities{Store: packageReceiptStore},
		SBVContext:             sbvContext,
		ContextPackage:         activities.AIContextPackageActivities{Placement: aiWorkproductPlacement, Metadata: contextSourceStore, Catalog: nativeContextCatalog(os.Getenv("AI_CONTEXT_CATALOG_DATABASE_URL_FILE"))},
		ContextSource:          activities.ContextSourceRegistrationActivities{Store: contextSourceStore},
		// Optional worker-owned root: unset fails visibly when invoked; no source or DB writes.
		// Byline: Codex, 2026-10-04.
		ToolkitInventory:        activities.NewToolkitPackageInventoryActivities(strings.TrimSpace(os.Getenv("TOOLKIT_INVENTORY_ROOT"))),
		ToolkitPreservation:     activities.NewToolkitPackagePreservationActivities(strings.TrimSpace(os.Getenv("TOOLKIT_INVENTORY_ROOT")), objectStores),
		ToolkitContentPlacement: activities.NewToolkitContentPlacementActivities(strings.TrimSpace(os.Getenv("TOOLKIT_INVENTORY_ROOT")), objectStores),
		AIWorkproductPlacement:  aiWorkproductPlacement,
		Contacts:                contactsActivities,
		FirstPartyContext:       activities.NewFirstPartyContextActivities(firstPartyStore),
		CallLog:                 activities.NewCallLogActivities(callLogStore),
		MessageMatch:            activities.NewMessageMatchActivities(firstPartyStore, messageMatchStore),
		MessageDedupe:           activities.NewMessageDedupeActivities(messageDedupeStore),
		RepairPlan:              repairPlan,
		Extraction:              extraction,
		PortableTransport:       portableTransport,
		AICandidates:            activities.AICandidateStagingActivities{DerivedRoot: filepath.Join(cfg.DeriveScratchDir, "ai-content"), Store: aiReviewStore},
		Conversation:            conversation,
		AtomicTool:              atomictool.Activities{Client: toolsClient},
		ContextGraph:            contextGraph,
		Lifecycle:               activities.NewSourceLifecycleActivities(lifecycleRepo),
		FilesystemObservation:   activities.NewSourceObservationActivities(filesystemExtractor, nil, observationRepo),
		InventoryObservation:    activities.NewSourceObservationActivities(nil, memberEnumerator, observationRepo),
		EmbeddedObservation:     activities.NewSourceObservationActivities(embeddedExtractor, nil, observationRepo),
		N8N:                     platformtemporal.N8NActivities{Client: n8nClient},
		N8NFlows:                platformtemporal.FlowActivities{Client: n8nClient, Registry: flowRegistry},
		Hash:                    activities.NewHashActivities(hashRepo),
		Integrity:               activities.NewSourceIntegrityActivities(integrityStore),
		StructuredELT:           activities.NewStructuredELTActivities(structuredELTRepo, parserStore, handlerSelectionStore),
		HandlerSelection: HandlerSelectionActivities{
			Recover: handlerSelectionStore.RecoverHandler,
			Recommend: func(ctx context.Context, req proffer.StageRequest) (proffer.HandlerRecommendationResult, error) {
				attempt := activity.GetInfo(ctx).Attempt
				if attempt < 1 {
					attempt = 1
				}
				return handlerSelectionStore.RecommendHandler(ctx, req, attempt)
			},
			Validate: func(ctx context.Context, req proffer.StageRequest) (proffer.HandlerSelectionValidationResult, error) {
				attempt := activity.GetInfo(ctx).Attempt
				if attempt < 1 {
					attempt = 1
				}
				return handlerSelectionStore.ValidateHandlerSelection(ctx, req, attempt)
			},
		},
		BatchImport: activities.BatchImportActivities{
			Lister: batchFolderLister(stores), Bindings: previewStore, Operations: batchOperations,
			UnitHead: unitHead, UnitRead: unitRead, UnitAuthorize: unitAuthorize, UnitManifestRoot: cfg.DeriveScratchDir,
		},
		Raw:               activities.NewRawPipelineActivities(rawRepo),
		Normalized:        activities.NewNormalizedPipelineActivities(normalizedRepo, normalize.GenericMessageNormalizer{}),
		Repair:            repair,
		RepairTools:       repairTools,
		RepairToolsReason: repairToolsReason,
		Preview:           activities.PreviewProjectionActivity{Store: previewStore},
		// The automatic approval writes the same decision record Review does.
		// Byline: Claude Code · Opus 5.5 · 2026-10-02
		AutoApproval: activities.AutoApprovalActivity{Store: previewStore},
	}, nil
}

// loadConfiguredFlowBindings preserves the legitimate no-extra-flows mode,
// while making an explicitly configured file a startup contract. A typo or a
// missing Coolify mount must not silently become an empty registry.
func loadConfiguredFlowBindings(path string) (*platformtemporal.FlowRegistry, error) {
	if strings.TrimSpace(path) == "" {
		return platformtemporal.LoadFlowBindings("")
	}
	if _, err := os.Stat(path); err != nil {
		return nil, fmt.Errorf("proffer worker: N8N_FLOW_BINDINGS_FILE is configured but unavailable: %w", err)
	}
	registry, err := platformtemporal.LoadFlowBindings(path)
	if err != nil {
		return nil, fmt.Errorf("proffer worker: invalid N8N_FLOW_BINDINGS_FILE: %w", err)
	}
	return registry, nil
}

func prepareSharedPaths(cfg Config) error {
	for name, path := range map[string]string{
		"SOURCE_OBJECT_DIR":      cfg.SourceObjectDir,
		"PARSER_BUNDLE_DIR":      cfg.ParserBundleDir,
		"NORMALIZED_BUNDLE_DIR":  cfg.NormalizedBundleDir,
		"INVENTORY_MANIFEST_DIR": cfg.InventoryManifestDir,
		"DERIVE_SCRATCH_DIR":     cfg.DeriveScratchDir,
	} {
		if err := os.MkdirAll(path, 0o750); err != nil {
			return fmt.Errorf("proffer worker: create %s: %w", name, err)
		}
		info, err := os.Stat(path)
		if err != nil {
			return fmt.Errorf("proffer worker: inspect %s: %w", name, err)
		}
		if !info.IsDir() {
			return fmt.Errorf("proffer worker: %s (%s) must be a directory", name, path)
		}
	}
	return nil
}

func stringsTrim(value string) string {
	return strings.TrimSpace(value)
}

// skipLane logs one clear line for an optional lane that could not be configured and lets the worker start without it.
// Inputs: the lane name with its setting names, and the configuration error. Outputs: none. Effects: one warning log.
// Choose it for every lane that is not required to poll the queue; Temporal and the database stay required.
func skipLane(lane string, err error) {
	slog.Warn("optional lane skipped; the worker starts without it and its Activities return this error when called", "lane", lane, "error", err)
}

// configureApprovedGraph builds the approved context graph group when APPROVED_GRAPH is enabled.
// Inputs: the platform pool and the optional toolkit validation group. Outputs: the group, or nil when not enabled.
// Effects: credential reads and client construction only; no graph or object writes. A returned error disables only this lane.
func configureApprovedGraph(pool *pgxpool.Pool, toolkitValidation *activities.ToolkitLibraryValidationActivities) (*ApprovedGraphGroup, error) {
	enabled := strings.TrimSpace(os.Getenv(approvedGraphEnabledEnv))
	if enabled == "" {
		return nil, nil
	}
	if enabled != "true" {
		return nil, fmt.Errorf("%s must be true or unset", approvedGraphEnabledEnv)
	}
	var versionStore libraryvalidation.VersionStore
	if toolkitValidation != nil {
		if toolkitValidation.Service == nil {
			return nil, errors.New("approved graph toolkit artifact service unavailable")
		}
		artifacts, ok := toolkitValidation.Service.Artifacts.(libraryvalidation.VersionedArtifacts)
		if !ok || artifacts.Store == nil {
			return nil, errors.New("approved graph requires the existing versioned storage artifact store")
		}
		versionStore = artifacts.Store
	} else {
		store, err := acquisition.PrimaryStore()
		if err != nil {
			return nil, fmt.Errorf("approved graph primary store: %w", err)
		}
		versionStore = store
	}
	return BuildApprovedGraph(pool, versionStore)
}
