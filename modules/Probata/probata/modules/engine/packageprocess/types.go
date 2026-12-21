package packageprocess

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
)

// Workflow, Activity, query and signal names. The progress contract served to the Workbench is documented on
// Progress; the names below are the Temporal-level contract between the workflows and their Go and Python steps
// (the Python steps run on the Go worker as capped child processes, python_steps.go).
const (
	// PackageProcessWorkflowName is the registered name of PackageProcessWorkflow.
	PackageProcessWorkflowName = "PackageProcessWorkflow"
	// MemberExtractWorkflowName is the registered name of MemberExtractWorkflow.
	MemberExtractWorkflowName = "MemberExtractWorkflow"
	// DetectActivityName is the Go Activity that reads a member prefix and decides its route.
	DetectActivityName = "detect_member_format_activity"
	// ResolveMembersActivityName is the Python Activity that reads a package's members from the unit catalog.
	ResolveMembersActivityName = "package_resolve_members_activity"
	// RegisterMemberSourceActivityName is the Python Activity that registers a container member as a context source
	// once its source kind is known. The kind is derived from the detected format (SourceKindFor), so registration
	// follows detection for a member that arrives unregistered.
	RegisterMemberSourceActivityName = "package_register_member_source_activity"
	// EnrichUnitMetadataActivityName is the Python Activity (context_enrich_unit_metadata_activity) that publishes a
	// verified generation to the unit catalog: it adds the member's version entry pinned to that generation, which is
	// what the reader's selection check matches. Registration alone leaves the entry without a generation, so "Open in
	// reader" is refused until this has run.
	EnrichUnitMetadataActivityName = "context_enrich_unit_metadata_activity"
	// ProgressQuery is the Temporal query that returns the live Progress.
	ProgressQuery = "progress"
	// MemberStepSignal is the signal a member child sends its parent whenever its step changes.
	MemberStepSignal = "member_step"

	// SBVVerifyActivityName and the two DuckDB names are the existing Python steps this pipeline reuses.
	SBVVerifyActivityName    = "sbv_verify_context_activity"
	DuckDBExtractActivity    = "duckdb_extract_context_activity"
	DuckDBVerifyActivity     = "duckdb_verify_context_activity"
	generationIdentityMarker = "package-process-v1"
)

// Member steps and package states of the progress contract.
const (
	StepPending     = "pending"
	StepDetecting   = "detecting"
	StepExtracting  = "extracting"
	StepVerifying   = "verifying"
	StepVerified    = "verified"
	StepDeferred    = "deferred"
	StepNeedsParser = "needs_parser"
	StepFailed      = "failed"

	StateRunning             = "running"
	StateCompleted           = "completed"
	StateCompletedWithIssues = "completed_with_issues"
	StateFailed              = "failed"
)

// Liveness and retry settings. Extraction streams files of any size, so no Activity carries a size cap: the
// heartbeat timeout detects a dead worker within ten minutes, and StartToClose is a ceiling far above any real
// run (72 hours) that exists only because Temporal requires one timeout to be set.
const (
	livenessHeartbeat   = 10 * time.Minute
	extractionCeiling   = 72 * time.Hour
	shortActivityBudget = 5 * time.Minute
	// enrichCeiling bounds the catalog enrichment, which scans the generation's records for date bounds. That Activity
	// does not heartbeat, so it carries no heartbeat timeout and this finite ceiling is what detects a dead worker.
	enrichCeiling = time.Hour
	// memberConcurrency matches the two extraction slots of the dedicated duckdb-elt server; a third concurrent
	// extraction would only be answered with HTTP 429 and retried.
	memberConcurrency = 2
)

// ProcessRequest is the complete command that starts PackageProcessWorkflow.
// Inputs: the trusted LIVE actor and matter, the idempotency key, the package (unit) ID and the Python queue.
// Outputs: the workflow payload. Effects: none. It carries no member list and no format or parser choice: the
// workflow resolves members itself and the orchestrator picks every parser.
type ProcessRequest struct {
	Subject                string `json:"subject"`
	MatterID               string `json:"matter_id"`
	RequestKey             string `json:"request_key"`
	PackageID              string `json:"package_id"`
	ActivityTaskQueue      string `json:"activity_task_queue,omitempty"`
	VaultActivityTaskQueue string `json:"vault_activity_task_queue,omitempty"`
	// ContextProductsVersion is server-selected stage metadata; absent in historical starts.
	ContextProductsVersion string `json:"context_products_version,omitempty"`
	// ReviewReminderSeconds overrides the 24-hour reminder period of the E1 pauses. Zero (every production start)
	// means 24 hours; tests set a short period (E1 §5 step 3). It never times a pause out.
	// Byline: Claude Code · Opus 5.5 · 2026-11-16.
	ReviewReminderSeconds int `json:"review_reminder_seconds,omitempty"`
}

// Validate rejects a command without every identity present.
// Inputs: none. Outputs: an error naming the problem. Effects: none.
func (r ProcessRequest) Validate() error {
	if strings.TrimSpace(r.Subject) == "" || strings.TrimSpace(r.MatterID) == "" || strings.TrimSpace(r.RequestKey) == "" || strings.TrimSpace(r.PackageID) == "" {
		return errors.New("subject, matter, request key and package required")
	}
	return nil
}

// Member is one package member as resolved from the unit catalog.
// Inputs: the Python resolve Activity's output. Outputs: the exact B2 pins of one member. Effects: none.
// A member of a direct unit arrives registered (OccurrenceID, VersionID and SourceKind set). A member of a package
// marked in a container (ADR-0101) arrives unregistered: OccurrenceID, VersionID and SourceKind are empty, and
// SourceRef, B2Version and ByteLength are the pins the package recorded. MemberExtractWorkflow registers it after
// detection, once the source kind is known.
type Member struct {
	Path         string `json:"path"`
	MemberID     string `json:"member_id"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	B2Version    string `json:"b2_version"`
	SourceRef    string `json:"source_ref"`
	SourceKind   string `json:"source_kind"`
	// ByteLength is the pinned size in bytes; only container members carry it.
	ByteLength int64 `json:"byte_length,omitempty"`
	// MembershipRevision pins the Studio snapshot used for companion lookup.
	MembershipRevision int64                    `json:"membership_revision,omitempty"`
	VaultMember        *acquisition.VaultMember `json:"vault_member,omitempty"`
	// PhotoSidecars are potential companions from the same resolved Studio membership.
	PhotoSidecars []PhotoSidecar `json:"photo_sidecars,omitempty"`
}

type PhotoSidecar struct {
	Path          string          `json:"path"`
	MemberID      string          `json:"member_id"`
	SourceRef     string          `json:"source_ref"`
	B2Version     string          `json:"b2_version"`
	ByteLength    int64           `json:"byte_length"`
	RecordPointer json.RawMessage `json:"record_pointer,omitempty"`
}

// RegisterSourceRequest asks the Python Activity to register one container member as a context source.
// Inputs: the trusted identities, the member's pins and the source kind SourceKindFor derived. Outputs: the
// payload. Effects: none.
type RegisterSourceRequest struct {
	Subject            string `json:"subject"`
	MatterID           string `json:"matter_id"`
	PackageID          string `json:"package_id"`
	Path               string `json:"path"`
	B2Version          string `json:"b2_version"`
	SourceRef          string `json:"source_ref"`
	ByteLength         int64  `json:"byte_length"`
	SourceKind         string `json:"source_kind"`
	ArchiveMember      string `json:"archive_member,omitempty"`
	ArchiveMemberBytes int64  `json:"archive_member_bytes,omitempty"`
}

// RegisterSourceResult is the register Activity's answer: the pins the reader and the extractors select by.
// Inputs: the unit catalog. Outputs: the member's occurrence and version IDs. Effects: none.
type RegisterSourceResult struct {
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
}

// ResolveRequest asks the Python Activity for a package's members.
// Inputs: trusted actor, matter and package ID. Outputs: the payload. Effects: none.
type ResolveRequest struct {
	Subject   string `json:"subject"`
	MatterID  string `json:"matter_id"`
	PackageID string `json:"package_id"`
}

// ResolveResult is the resolve Activity's answer.
// Inputs: the unit catalog. Outputs: every member that has a received source. Effects: none.
type ResolveResult struct {
	PackageID string   `json:"package_id"`
	Members   []Member `json:"members"`
}

// MemberProgress is the observable state of one member and one element of the progress contract's members list.
// Inputs: workflow bookkeeping. Outputs: JSON. Effects: none. DetectedFormat and Route are empty strings until
// detection completes. RecordCount is set only after independent readback. Error carries the failure message for
// a failed member and the reason for a needs_parser or deferred member (and a partial-decode note for a verified one).
type MemberProgress struct {
	Path      string `json:"path"`
	B2Version string `json:"b2_version"`
	// OccurrenceID and VersionID are the unit-catalog pins the reader selects by (with the package ID and GenerationID).
	OccurrenceID   string `json:"occurrence_id,omitempty"`
	VersionID      string `json:"version_id,omitempty"`
	DetectedFormat string `json:"detected_format"`
	Route          string `json:"route"`
	Step           string `json:"step"`
	RecordCount    *int   `json:"record_count,omitempty"`
	GenerationID   string `json:"generation_id,omitempty"`
	// NativeCount is the record count the format declares about itself (SMS XML root count), omitted when it declares none.
	NativeCount *int `json:"native_count,omitempty"`
	// VerifyResult is "verified", "partial" or "mismatch" once the independent readback has run; VerifyMessage
	// explains a mismatch or partial result. A mismatch never fails the member: the generation is still published.
	VerifyResult         string                  `json:"verify_result,omitempty"`
	VerifyMessage        string                  `json:"verify_message,omitempty"`
	Error                string                  `json:"error,omitempty"`
	ContextProducts      *ContextProductsReceipt `json:"context_products,omitempty"`
	ContextProductsError string                  `json:"context_products_error,omitempty"`
	// E1 per-file state (empty on legacy runs). FileKey names the file in decisions and pending_reviews; Stage is
	// the file's E1 stage (reviews_types.go); Pause is P1, P2 or P3 while it waits on Matt; Revision is the revision
	// a decision for that pause must carry; Decisions lists the decision IDs applied to the file, in order.
	// Byline: Claude Code · Opus 5.5 · 2026-11-16.
	FileKey      string     `json:"file_key,omitempty"`
	Stage        string     `json:"stage,omitempty"`
	Pause        string     `json:"pause,omitempty"`
	Revision     int        `json:"revision,omitempty"`
	WaitingSince *time.Time `json:"waiting_since,omitempty"`
	SourceType   string     `json:"source_type,omitempty"`
	PlanRef      string     `json:"plan_ref,omitempty"`
	Relevance    string     `json:"relevance,omitempty"`
	Decisions    []string   `json:"decisions,omitempty"`
	StageError   string     `json:"stage_error,omitempty"`
	// OutputState (task gates, 2026-11-16) is draft until Matt's commit decision publishes the file's generation,
	// then current (test_commit_not_published for a parity-run commit by the test client). Draft rows are readable
	// at /context/generation and /context/records with this member's occurrence, version and generation IDs while the
	// run goes on. CommittedBy is the commit decision ID; StageNote says why a stage was skipped (a source type the
	// chunk plan does not chunk); Restarts lists the restart_stage request IDs applied to the file. Byline: Claude
	// Code · Opus 5.5 · 2026-11-16.
	OutputState string   `json:"output_state,omitempty"`
	CommittedBy string   `json:"committed_by,omitempty"`
	StageNote   string   `json:"stage_note,omitempty"`
	Restarts    []string `json:"restarts,omitempty"`
	// ContentRange (AI chats) is the file's "when" in the run summary: the chats' own first and last message times,
	// from the P1 proposal; the file date is never shown as when (task datesfix, Claude Code · Opus 5.5 · 2026-11-16).
	ContentRange *ContentRange `json:"content_range,omitempty"`
	// The Brain stages (task brainwire, Claude Code · Opus 5.5 · 2026-11-22): the approved plan's store pins, S3c's
	// receipt and the held batch P3 decides on. The P3 read (GET /api/review/runs/{id}/held-batch) finds the file by
	// BatchKey here, so the batch stays readable after a partial decision.
	PlanStoreRevision int                    `json:"plan_store_revision,omitempty"`
	PlanDigest        string                 `json:"plan_digest,omitempty"`
	BrainDocuments    *BrainDocumentsReceipt `json:"brain_documents,omitempty"`
	BatchKey          string                 `json:"batch_key,omitempty"`
	HeldCandidates    int                    `json:"held_candidates,omitempty"`
	// AI chats on a run past aiChatP2OnlyChangeID (no metadata step; owner decision 2026-11-23/24): P1Skipped says the
	// file never waited at P1 and MetadataProposal is the metadata the run recorded for it instead.
	P1Skipped        bool              `json:"p1_skipped,omitempty"`
	MetadataProposal *MetadataProposal `json:"metadata_proposal,omitempty"`
}

// Progress is both the `progress` query answer and the workflow result.
// Inputs: workflow bookkeeping. Outputs: {package_id, state, members[]}; the Intake API adds temporal_status.
// Effects: none. Error is set only when the package failed before any member ran. The E1 fields (PlatformStore,
// RegistryVersion, BrainStagesEnabled, ReminderError) are empty on legacy runs.
type Progress struct {
	PackageID          string           `json:"package_id"`
	State              string           `json:"state"`
	Members            []MemberProgress `json:"members"`
	Error              string           `json:"error,omitempty"`
	PlatformStore      string           `json:"platform_store,omitempty"`
	RegistryVersion    string           `json:"registry_version,omitempty"`
	BrainStagesEnabled bool             `json:"brain_stages_enabled,omitempty"`
	ReminderError      string           `json:"reminder_error,omitempty"`
}

// snapshot copies progress so a query never aliases state the workflow goes on mutating.
func (p *Progress) snapshot() Progress {
	out := Progress{PackageID: p.PackageID, State: p.State, Error: p.Error, Members: make([]MemberProgress, len(p.Members)),
		PlatformStore: p.PlatformStore, RegistryVersion: p.RegistryVersion, BrainStagesEnabled: p.BrainStagesEnabled, ReminderError: p.ReminderError}
	for i, m := range p.Members {
		m.Decisions = append([]string(nil), m.Decisions...)
		m.Restarts = append([]string(nil), m.Restarts...)
		if m.WaitingSince != nil {
			since := *m.WaitingSince
			m.WaitingSince = &since
		}
		if m.RecordCount != nil {
			n := *m.RecordCount
			m.RecordCount = &n
		}
		if m.ContentRange != nil {
			dates := *m.ContentRange
			m.ContentRange = &dates
		}
		if m.NativeCount != nil {
			n := *m.NativeCount
			m.NativeCount = &n
		}
		if m.BrainDocuments != nil {
			receipt := *m.BrainDocuments
			receipt.UnsentNoTimeIDs = append([]string(nil), receipt.UnsentNoTimeIDs...)
			receipt.Documents = make([][]string, len(m.BrainDocuments.Documents))
			for i, pair := range m.BrainDocuments.Documents {
				receipt.Documents[i] = append([]string(nil), pair...)
			}
			receipt.RunStatuses = make(map[string]int, len(m.BrainDocuments.RunStatuses))
			for status, count := range m.BrainDocuments.RunStatuses {
				receipt.RunStatuses[status] = count
			}
			m.BrainDocuments = &receipt
		}
		if m.MetadataProposal != nil {
			proposal := *m.MetadataProposal
			proposal.Fields = append([]ProposedField(nil), m.MetadataProposal.Fields...)
			m.MetadataProposal = &proposal
		}
		if m.ContextProducts != nil {
			products := *m.ContextProducts
			products.PublicationIDs = append([]string(nil), products.PublicationIDs...)
			products.Counts = make(map[string]int, len(m.ContextProducts.Counts))
			for kind, count := range m.ContextProducts.Counts {
				products.Counts[kind] = count
			}
			m.ContextProducts = &products
		}
		out.Members[i] = m
	}
	return out
}

// MemberRequest starts one MemberExtractWorkflow child.
// Inputs: the trusted identities, the member, the parent workflow ID and the member's index. Outputs: the payload.
// Effects: none.
type MemberRequest struct {
	Subject                string `json:"subject"`
	MatterID               string `json:"matter_id"`
	PackageID              string `json:"package_id"`
	Index                  int    `json:"index"`
	Member                 Member `json:"member"`
	ParentWorkflowID       string `json:"parent_workflow_id"`
	ActivityTaskQueue      string `json:"activity_task_queue"`
	VaultActivityTaskQueue string `json:"vault_activity_task_queue,omitempty"`
	ContextProductsVersion string `json:"context_products_version,omitempty"`
	// Pipeline is PipelineReviewsV1 when the E1 parent started this child, and empty from a legacy parent. The
	// child branches on it (an input, so replay-safe): only the E1 path detects through the format registry.
	// RegistryVersion is the registry version the E1 parent pinned. Byline: Claude Code · Opus 5.5 · 2026-11-16.
	Pipeline        string `json:"pipeline,omitempty"`
	RegistryVersion string `json:"registry_version,omitempty"`
	// HoldDrafts (task gates, 2026-11-16) keeps the child's output a draft: it skips the catalog publish
	// (context_enrich_unit_metadata_activity) and created-works recovery, which the parent runs only after Matt's
	// commit decision. Only the E1 parent sets it; a legacy child keeps publishing, so its history replays unchanged.
	HoldDrafts bool `json:"hold_drafts,omitempty"`
}

// MemberUpdate is both the child's step signal and its final result.
// Inputs: the child's bookkeeping. Outputs: JSON. Effects: none.
type MemberUpdate struct {
	Index int    `json:"index"`
	Step  string `json:"step"`
	// OccurrenceID and VersionID are set once a container member has been registered as a source; the parent copies
	// them into MemberProgress so the reader link can select the member.
	OccurrenceID         string                  `json:"occurrence_id,omitempty"`
	VersionID            string                  `json:"version_id,omitempty"`
	DetectedFormat       string                  `json:"detected_format,omitempty"`
	Route                string                  `json:"route,omitempty"`
	RecordCount          *int                    `json:"record_count,omitempty"`
	GenerationID         string                  `json:"generation_id,omitempty"`
	NativeCount          *int                    `json:"native_count,omitempty"`
	VerifyResult         string                  `json:"verify_result,omitempty"`
	VerifyMessage        string                  `json:"verify_message,omitempty"`
	Error                string                  `json:"error,omitempty"`
	ContextProducts      *ContextProductsReceipt `json:"context_products,omitempty"`
	ContextProductsError string                  `json:"context_products_error,omitempty"`
	// SourceType is the registry's source type (E1 path only). Byline: Claude Code · Opus 5.5 · 2026-11-16.
	SourceType string `json:"source_type,omitempty"`
	// Template is the DuckDB template the member was parsed with, so the E1 parent can recover created works after
	// Matt's commit exactly when the child would have (task gates, 2026-11-16).
	Template string `json:"template,omitempty"`
}

// ContextProductsRequest selects an already verified generation for deterministic context publication.
// Inputs are existing workflow references; no source text, new parser, model or evidence operation is accepted.
type ContextProductsRequest struct {
	Subject      string `json:"subject"`
	MatterID     string `json:"matter_id"`
	PackageID    string `json:"package_id"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	GenerationID string `json:"generation_id"`
}

// ContextProductsReceipt keeps small publication references separate from canonical extraction verification.
// A failed later operation never hides already retained context or changes its verification result.
type ContextProductsReceipt struct {
	Contract       string         `json:"contract"`
	Status         string         `json:"status"`
	ContainerID    string         `json:"container_id"`
	PackageID      string         `json:"package_id"`
	GenerationID   string         `json:"generation_id"`
	PublicationIDs []string       `json:"publication_ids"`
	Counts         map[string]int `json:"counts"`
	Planner        string         `json:"planner"`
	PlanCount      int            `json:"plan_count"`
	ModelCalls     int            `json:"model_calls"`
}

// Verify results of the independent readback.
const (
	VerifyVerified = "verified"
	VerifyPartial  = "partial"
	VerifyMismatch = "mismatch"
)

// GenerationID derives the deterministic generation ID for one member and one parser.
// Inputs: package, occurrence, version and a parser identity such as "duckdb:plain_text_document". Outputs: a hex
// SHA-256. Effects: none. A retried Activity and a second request key for the same member and parser therefore
// reuse the same immutable generation.
func GenerationID(packageID, occurrenceID, versionID, parser string) string {
	encoded, _ := json.Marshal([]string{packageID, occurrenceID, versionID, parser, generationIdentityMarker})
	sum := sha256.Sum256(encoded)
	return hex.EncodeToString(sum[:])
}
