package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1: per-file state, the three pauses, pending_reviews).

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"time"
)

// Names of the E1 pipeline (E1-ENGINE-DESIGN.md §2b–§2d). The Update and query names are the contract the review
// API (task S2) calls; the Activity names are the contract with the workers that serve them.
const (
	// PipelineReviewsV1 marks a MemberRequest started by the E1 parent. A child started by a legacy parent carries
	// no pipeline and keeps the legacy detection path, so an in-flight legacy run never changes behaviour.
	PipelineReviewsV1 = "e1-reviews-v1"
	// reviewsChangeID is the workflow.GetVersion change ID that separates the legacy parent from the E1 parent.
	reviewsChangeID = "e1-per-file-reviews"
	// aiChatP2OnlyChangeID marks runs where an AI chat has one review stop (owner decision, Matt Salem 2026-11-23,
	// confirmed 2026-11-24: no metadata step for AI chats; the chunk approval is the one stop and is the commit). On
	// such a run an ai_chat file records its P1 proposal without waiting at P1, every P2 correction or relevance mark
	// is written into the stored plan before release, and Matt's P2 approve publishes the file with no commit pause.
	// Runs started before the marker replay on the old path. Every other source type keeps P1 and the commit pause.
	aiChatP2OnlyChangeID = "package-process-ai-chat-p2-only-v1"
	// sourceTypeAIChat is the registry source_type of AI chats (registry/formats.yaml: the chat_*,
	// chatgpt_official_json and claude_ai_export_json formats); this package reads it from here only.
	sourceTypeAIChat = "ai_chat"

	// MetadataDecisionUpdate is P1: Matt's decision on one file's metadata.
	MetadataDecisionUpdate = "metadata_decision"
	// ChunkDecisionUpdate is P2: Matt's decision on one file's chunk plan, with the speaker and dates on each chunk.
	ChunkDecisionUpdate = "chunk_decision"
	// CandidateDecisionUpdate is P3: Matt's decision on one batch of held Brain candidates.
	CandidateDecisionUpdate = "candidate_decision"
	// CommitDecisionUpdate is the commit pause: Matt's final commit (or reject) of one file's context output. Only
	// after it is the file's generation published to the catalog and its created works recovered (owner 2026-11-16
	// 11:13: "final commit to stores stops at me"). Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
	CommitDecisionUpdate = "commit_decision"
	// RestartStageUpdate re-runs a rejected file's stage and pauses for Matt again. An agent or Matt may send it; it
	// is never a commit (owner 2026-11-16 11:16: "reject should be restartable if its conditions are corrected").
	RestartStageUpdate = "restart_stage"
	// PendingReviewsQuery lists what waits on Matt, per file and pause.
	PendingReviewsQuery = "pending_reviews"
	// CancelRequestSignal is the existing engine cancel signal name (proffer.CancelRequestSignalName).
	CancelRequestSignal = "cancel_request"

	// BindingsActivityName (Go) reports the run's pinned bindings: PLATFORM_STORE, registry version, Brain switch.
	BindingsActivityName = "package_process_bindings_activity"
	// RegistryDetectActivityName (Go) detects a member's format and resolves it through the format registry.
	RegistryDetectActivityName = "detect_member_registry_activity"
	// MetadataProposalActivityName (Go) builds a file's P1 proposal: each value with where it came from.
	MetadataProposalActivityName = "package_file_metadata_proposal_activity"
	// ReviewLookupActivityName (Go) reads Matt's stored decision from the review API by decision ID.
	ReviewLookupActivityName = "review_decision_lookup_activity"
	// ReviewReminderActivityName (Go) records the 24-hour reminder of what is still waiting.
	ReviewReminderActivityName = "package_review_reminder_activity"
	// ChunkPlanActivityName (a Python step on the Go worker) segments and neurally chunks one verified generation (S3a/S3b).
	// Served by server/temporal/package_chunk_plan_activities.py, run by the Go worker as a step (E1 S6, 2026-11-16). It
	// answers ChunkPlan plus applied_corrections and refused_corrections, which this struct does not read yet.
	ChunkPlanActivityName = "package_chunk_plan_activity"
	// BrainDocumentsActivityName, HeldCandidatesActivityName and CommitCandidatesActivityName are S3c, S4 and S5.
	// They run only when the run pinned the Brain stages on (PACKAGE_BRAIN_STAGES). S3c and S4 are Python steps of
	// the Go worker (PythonSteps; server/temporal/package_brain_activities.py; task brainwire, Claude Code · Opus 5.5
	// · 2026-11-22); S3c refuses unless the Brain reports its hold on. S5 is the Analysis write (MVP Phase 5): no
	// worker serves it, and a run parks the file at StageAwaitingAnalysisPublish after P3 instead of calling it.
	BrainDocumentsActivityName   = "package_brain_documents_activity"
	HeldCandidatesActivityName   = "package_extract_held_activity"
	CommitCandidatesActivityName = "package_commit_candidates_activity"

	// defaultReminderInterval is the reminder period while anything waits on Matt (E1 §2c). There is no timeout.
	defaultReminderInterval = 24 * time.Hour
)

// Per-file stages of the E1 pipeline, in order (E1 §2b). Pause is P1, P2 or P3 while a file waits on Matt.
const (
	StageParsing            = "parsing"
	StageParseEnded         = "ended_at_parse"
	StageProposingMetadata  = "proposing_metadata"
	StageAwaitingMetadata   = "awaiting_metadata"
	StageChunking           = "chunking"
	StageAwaitingChunks     = "awaiting_chunks"
	StageBrainStagesOff     = "held_brain_stages_off"
	StageBrainDocuments     = "brain_documents"
	StageExtracting         = "extracting_held"
	StageAwaitingCandidates = "awaiting_candidates"
	StageCommitting         = "committing"
	StageCommitted          = "committed"
	StageFailed             = "failed"
	StageCancelled          = "cancelled"
	// Commit pause and reject (task gates, 2026-11-16). StageAwaitingCommit: the file's output is a draft and waits
	// for Matt's final commit. StagePublishing: his commit is being carried out (catalog publish, created works).
	// StageRejected: Matt rejected the file at a pause; its drafts stay unpublished and it waits for restart_stage.
	StageAwaitingCommit = "awaiting_commit"
	StagePublishing     = "publishing"
	StageRejected       = "rejected"

	PauseMetadata   = "P1"
	PauseChunks     = "P2"
	PauseCandidates = "P3"
	// PauseCommit is the per-file final commit, reached by every parse-verified file after its last runnable stage.
	PauseCommit = "commit"

	// Output states of a file (MemberProgress.OutputState): its parsed generation and plan are drafts until Matt's
	// commit decision publishes them; a commit stored by the test client never publishes (the parity run).
	OutputDraft         = "draft"
	OutputCurrent       = "current"
	OutputTestNoPublish = "test_commit_not_published"

	// Restart targets: the stage a restart_stage Update re-runs, reusing everything upstream of it.
	RestartMetadata = "metadata"
	RestartChunks   = "chunks"

	// chunkUnsupportedType is the chunk plan's non-retryable refusal for a source type it does not chunk (only ai_chat
	// is chunked today); such a file goes straight from P1 to the commit pause.
	chunkUnsupportedType = "ChunkPlanSourceTypeUnsupported"

	// StateCancelled is the package state of a run ended by a cancel_request signal.
	StateCancelled = "cancelled"
)

// StageAwaitingAnalysisPublish: Matt decided the file's P3 batch; what he kept waits for the Analysis write (S5, MVP
// Phase 5), which is not built. Nothing is committed anywhere (task brainwire, Claude Code · Opus 5.5 · 2026-11-22).
const StageAwaitingAnalysisPublish = "awaiting_analysis_publish"

// lookupPause maps the workflow's pause labels to the names the review API stores (S2: metadata, chunks, candidates).
var lookupPause = map[string]string{PauseMetadata: "metadata", PauseChunks: "chunks", PauseCandidates: "candidates", PauseCommit: "commit"}

// FileKey derives the stable key of one package member in decisions and pending_reviews.
// Inputs: the package ID and the member path. Outputs: "f" plus the first 24 hex characters of
// sha256(package_id NUL path). Effects: none. Read it from pending_reviews rather than recomputing it.
func FileKey(packageID, path string) string {
	sum := sha256.Sum256([]byte(packageID + "\x00" + path))
	return "f" + hex.EncodeToString(sum[:])[:24]
}

// P1FieldNames are the fields Matt can adjust at P1 (WORK-PRODUCTS.md "What Matt can adjust at each pause"), spelled
// as the review API (S2) validates them. Format, parser and route are never adjustable: the registry picks them.
var P1FieldNames = []string{
	"file_created_at", "device_timezone", "tz_source", "discovered_at", "source_type", "source_party",
	"device_holder", "backup_holder", "device_id", "platform", "export_tool", "acquired_at", "acquisition_method",
	"identifier_person", "document_author", "document_date", "document_court", "document_type",
	// content_dates (AI chats only): the dates inside the chats, per conversation, from the parsed records; the file
	// date is never used for them (Matt 2026-11-16 22:15; task datesfix, Claude Code · Opus 5.5 · 2026-11-16).
	"content_dates",
}

// p2Scopes lists, per P2 correction kind, the scopes it may use (WORK-PRODUCTS.md P2 list).
var p2Scopes = map[string]map[string]bool{
	"segment_boundary": {"item": true},
	"chunk_boundary":   {"item": true},
	"speaker":          {"item": true, "identifier": true},
	"occurred_at":      {"item": true, "file": true},
	"route_label":      {"item": true},
	"created_work":     {"item": true},
}

// p3Fields are the candidate fields Matt can correct at P3 (WORK-PRODUCTS.md P3 list).
var p3Fields = map[string]bool{
	"kind": true, "said_by": true, "span": true, "stance": true, "hedge": true, "knowledge_basis": true,
	"certainty": true, "occurred_at": true, "told_at": true, "refers_to_time": true, "entity": true,
	"event_link": true, "ep_parties": true, "scope": true, "order_term": true, "corroborates": true,
}

// relevanceValues is the three-state relevance checkbox of every pause.
var relevanceValues = map[string]bool{"relevant": true, "irrelevant": true, "unmarked": true}

// FieldCorrection is one P1 correction: a field, the value Matt set, (only for identifier_person) the raw
// identifier the person stands behind as Target, and (only for source_party "unresolved") the raw identifier it
// could not be resolved from as RawID (ADR-0101 "unresolved: <raw id>").
type FieldCorrection struct {
	Field  string          `json:"field"`
	Value  json.RawMessage `json:"value"`
	Target string          `json:"target,omitempty"`
	RawID  string          `json:"raw_id,omitempty"`
	Note   string          `json:"note,omitempty"`
}

// p1SourceTypes and p1SourceParties are the values the review API (S2) accepts for source_type and source_party.
// source_type is the kind only, spelled as the registry spells it; first or second party is source_party.
var (
	p1SourceTypes   = map[string]bool{"messaging": true, sourceTypeAIChat: true, "document": true, "media": true, "other": true}
	p1SourceParties = map[string]bool{"first": true, "second": true, "third": true, "unresolved": true}
)

// MetadataDecision is the metadata_decision Update argument (P1).
// Inputs: the review API's stored decision. Outputs: none. Effects: none. DecidedBy, DecidedAt and TestMode are
// carried for the record and ignored: the actor is taken from the stored decision, never from this body.
type MetadataDecision struct {
	DecisionID     string            `json:"decision_id"`
	FileKey        string            `json:"file_key"`
	Revision       int               `json:"revision"`
	ApprovedFields []string          `json:"approved_fields"`
	Corrections    []FieldCorrection `json:"corrections"`
	Relevance      string            `json:"relevance"`
	// Reject (task gates, 2026-11-16) rejects the proposal instead: the file's drafts stay unpublished and it waits
	// for restart_stage, which re-runs the proposal. A reject carries no approved fields and no corrections.
	Reject    bool   `json:"reject,omitempty"`
	Reason    string `json:"reason,omitempty"`
	DecidedBy string `json:"decided_by,omitempty"`
	DecidedAt string `json:"decided_at,omitempty"`
	TestMode  bool   `json:"test_mode,omitempty"`
}

// ChunkCorrection is one P2 correction of a segment or chunk boundary, a speaker, a date, a route label or a
// created work. Scope is item, identifier or file, as the kind allows.
type ChunkCorrection struct {
	Kind   string          `json:"kind"`
	Target string          `json:"target"`
	Value  json.RawMessage `json:"value"`
	Scope  string          `json:"scope"`
	Note   string          `json:"note,omitempty"`
}

// TargetRelevance is one relevance mark on a chunk or conversation.
type TargetRelevance struct {
	Target string `json:"target"`
	Value  string `json:"value"`
}

// ChunkDecision is the chunk_decision Update argument (P2).
// Inputs: the review API's stored decision. Outputs: none. Effects: none. Approve releases the file; a boundary
// correction re-runs segmentation and chunking and waits again; speaker or date corrections with scope identifier or
// file also update the file's P1 labels.
type ChunkDecision struct {
	DecisionID   string            `json:"decision_id"`
	FileKey      string            `json:"file_key"`
	PlanRevision int               `json:"plan_revision"`
	Approve      bool              `json:"approve"`
	Corrections  []ChunkCorrection `json:"corrections"`
	Relevance    []TargetRelevance `json:"relevance"`
	// Reject (task gates) rejects the plan: it stays an unpublished draft and restart_stage re-runs chunking. A
	// reject carries no approve and no corrections.
	Reject    bool   `json:"reject,omitempty"`
	Reason    string `json:"reason,omitempty"`
	DecidedBy string `json:"decided_by,omitempty"`
	DecidedAt string `json:"decided_at,omitempty"`
	TestMode  bool   `json:"test_mode,omitempty"`
}

// CommitDecision is the commit_decision Update argument: Matt's final commit of one file's context output, or its
// rejection. Exactly one of Commit and Reject is true. Commit publishes the file's verified generation to the catalog
// (context_enrich_unit_metadata_activity, given this decision ID) and recovers its created works; nothing about the
// file is current for search, analysis or the Brain before it. Reject leaves every draft in place, unpublished, and
// the file waits for restart_stage. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
type CommitDecision struct {
	DecisionID string `json:"decision_id"`
	FileKey    string `json:"file_key"`
	Revision   int    `json:"revision"`
	Commit     bool   `json:"commit,omitempty"`
	Reject     bool   `json:"reject,omitempty"`
	Reason     string `json:"reason,omitempty"`
	Relevance  string `json:"relevance,omitempty"`
	DecidedBy  string `json:"decided_by,omitempty"`
	DecidedAt  string `json:"decided_at,omitempty"`
	TestMode   bool   `json:"test_mode,omitempty"`
}

// RestartRequest is the restart_stage Update argument. An agent or Matt sends it for a rejected file once the cause
// is corrected. Stage is the stage to re-run (metadata or chunks); empty means the stage that was rejected, or for a
// rejected commit the file's last stage before it. It is not a decision and not a commit: the re-run output is a
// draft again and the file pauses for Matt again. RequestID makes a resend idempotent. RequestedBy is recorded as
// given (the review API sets it from the caller's verified identity).
type RestartRequest struct {
	RequestID   string `json:"request_id"`
	FileKey     string `json:"file_key"`
	Stage       string `json:"stage,omitempty"`
	Reason      string `json:"reason,omitempty"`
	RequestedBy string `json:"requested_by,omitempty"`
}

// RestartResult is what restart_stage returns: the stage that re-runs and who asked.
type RestartResult struct {
	RequestID   string `json:"request_id"`
	FileKey     string `json:"file_key"`
	Outcome     string `json:"outcome"`
	Stage       string `json:"stage"`
	RequestedBy string `json:"requested_by,omitempty"`
}

// RestartableFile is one rejected file in pending_reviews: it waits for restart_stage, not for Matt's decision.
type RestartableFile struct {
	FileKey       string    `json:"file_key"`
	Path          string    `json:"path"`
	RejectedPause string    `json:"rejected_pause"`
	Reason        string    `json:"reason,omitempty"`
	DecisionID    string    `json:"decision_id"`
	DefaultStage  string    `json:"default_stage"`
	Since         time.Time `json:"since"`
}

// CandidateCorrection is one P3 correction of one held candidate's field.
type CandidateCorrection struct {
	Candidate string          `json:"candidate"`
	Field     string          `json:"field"`
	Value     json.RawMessage `json:"value"`
}

// CandidateFlags are the per-candidate flags of P3. evidence_candidate is refused on any AI-chat item.
type CandidateFlags struct {
	KnownOriginal     *bool  `json:"known_original,omitempty"`
	EvidenceCandidate *bool  `json:"evidence_candidate,omitempty"`
	Hindsight         *bool  `json:"hindsight,omitempty"`
	Note              string `json:"note,omitempty"`
}

// ConflictAction is one Conflicts-queue action: keep_unresolved, split or resolve (reversible).
type ConflictAction struct {
	Conflict string          `json:"conflict"`
	Action   string          `json:"action"`
	Value    json.RawMessage `json:"value,omitempty"`
	Note     string          `json:"note,omitempty"`
}

// CandidateDecision is the candidate_decision Update argument (P3). Unticked items stay held.
type CandidateDecision struct {
	DecisionID  string                    `json:"decision_id"`
	BatchKey    string                    `json:"batch_key"`
	Revision    int                       `json:"revision"`
	Ticked      []string                  `json:"ticked"`
	Rejected    []string                  `json:"rejected"`
	Corrections []CandidateCorrection     `json:"corrections"`
	Flags       map[string]CandidateFlags `json:"flags"`
	Relevance   map[string]string         `json:"relevance"`
	Conflicts   []ConflictAction          `json:"conflicts"`
	DecidedBy   string                    `json:"decided_by,omitempty"`
	DecidedAt   string                    `json:"decided_at,omitempty"`
	TestMode    bool                      `json:"test_mode,omitempty"`
}

// DecisionResult is what every decision Update returns once the decision is applied.
// Outcome is "released" (the file goes on to NextStage), "rechunk" (P2 boundary corrections: chunking re-runs and
// P2 waits again) or "committing" (P3). Actor and ActorKind come from the stored decision.
type DecisionResult struct {
	DecisionID string `json:"decision_id"`
	Pause      string `json:"pause"`
	FileKey    string `json:"file_key,omitempty"`
	BatchKey   string `json:"batch_key,omitempty"`
	Revision   int    `json:"revision"`
	Outcome    string `json:"outcome"`
	NextStage  string `json:"next_stage"`
	Actor      string `json:"actor"`
	ActorKind  string `json:"actor_kind"`
	// BrainBatch (P3 only) records the decided batch's pins and exact documents with the stored decision.
	BrainBatch *BrainBatchRecord `json:"brain_batch,omitempty"`
}

// StoredDecision is the review API's stored record (GET /v1/reviews/decisions/{decision_id}, task S2).
// Pause uses the API's names: metadata, chunks or candidates. Payload is the Update payload as the API stored it.
type StoredDecision struct {
	DecisionID   string          `json:"decision_id"`
	WorkflowID   string          `json:"workflow_id"`
	Pause        string          `json:"pause"`
	FileKey      *string         `json:"file_key"`
	BatchKey     *string         `json:"batch_key"`
	Revision     int             `json:"revision"`
	ActorSubject string          `json:"actor_subject"`
	ActorKind    string          `json:"actor_kind"`
	StoredAt     string          `json:"stored_at"`
	Payload      json.RawMessage `json:"payload"`
}

// LookupRequest asks review_decision_lookup_activity for one stored decision.
type LookupRequest struct {
	DecisionID string `json:"decision_id"`
}

// ProposedField is one P1 value: what is proposed, where it came from, and whether it is proposed at all yet.
type ProposedField struct {
	Field  string          `json:"field"`
	Value  json.RawMessage `json:"value"`
	Source string          `json:"source"`
	// Targets lists the raw identifiers for identifier_person; empty for every other field.
	Targets []string `json:"targets,omitempty"`
}

// MetadataProposal is one file's P1 proposal. Revision starts at 1 and rises when a P2 correction with scope
// identifier or file changes the file's labels. ContentRange (AI chats only) is the file's "when" as the chats
// themselves give it: first and last message times and counts; the file date never stands in for it (task datesfix,
// Claude Code · Opus 5.5 · 2026-11-16).
type MetadataProposal struct {
	FileKey      string          `json:"file_key"`
	Revision     int             `json:"revision"`
	Fields       []ProposedField `json:"fields"`
	ContentRange *ContentRange   `json:"content_range,omitempty"`
	SMS          *SMSMetadata    `json:"sms,omitempty"`
}

// MetadataProposalRequest is the input of package_file_metadata_proposal_activity.
// Inputs: the member's pins, its detection and generation, and the run's pinned store binding.
type MetadataProposalRequest struct {
	Subject         string `json:"subject"`
	MatterID        string `json:"matter_id"`
	PackageID       string `json:"package_id"`
	FileKey         string `json:"file_key"`
	Path            string `json:"path"`
	SourceRef       string `json:"source_ref,omitempty"`
	B2Version       string `json:"b2_version"`
	ByteLength      int64  `json:"byte_length,omitempty"`
	OccurrenceID    string `json:"occurrence_id"`
	VersionID       string `json:"version_id"`
	GenerationID    string `json:"generation_id"`
	DetectedFormat  string `json:"detected_format"`
	SourceType      string `json:"source_type"`
	PlatformStore   string `json:"platform_store"`
	RegistryVersion string `json:"registry_version"`
}

// ChunkPlanRequest is the input of package_chunk_plan_activity (a Python step on the Go worker; S3a segment and S3b
// Chonkie NeuralChunker). It carries references only: the verified generation, the P1 decision that released the
// file, and on a re-run the P2 decision whose boundary corrections must be applied.
type ChunkPlanRequest struct {
	Subject            string `json:"subject"`
	MatterID           string `json:"matter_id"`
	PackageID          string `json:"package_id"`
	FileKey            string `json:"file_key"`
	OccurrenceID       string `json:"occurrence_id"`
	VersionID          string `json:"version_id"`
	GenerationID       string `json:"generation_id"`
	SourceType         string `json:"source_type"`
	PlatformStore      string `json:"platform_store"`
	MetadataDecisionID string `json:"metadata_decision_id"`
	RechunkDecisionID  string `json:"rechunk_decision_id,omitempty"`
	PreviousPlanRef    string `json:"previous_plan_ref,omitempty"`
}

// ChunkPlan is package_chunk_plan_activity's answer: a reference to the stored plan, never the chunks themselves.
//
// PlanRevision is the store's revision of the plan (first plan = 1) and PlanDigest its payload digest: the pins the
// Brain stages read the plan by. They are not the P2 counter the workflow shows (fileState.planRevision).
type ChunkPlan struct {
	PlanRef       string `json:"plan_ref"`
	PlanRevision  int    `json:"plan_revision,omitempty"`
	PlanDigest    string `json:"plan_digest,omitempty"`
	Chunker       string `json:"chunker"`
	SegmentCount  int    `json:"segment_count"`
	ChunkCount    int    `json:"chunk_count"`
	MaxChunkChars int    `json:"max_chunk_chars,omitempty"`
	// RefusedCorrections counts this round's P2 corrections the plan step could not apply (an approve that came with
	// them waits at P2 again so Matt sees why; the refusals are listed in the plan).
	RefusedCorrections int `json:"refused_corrections,omitempty"`
}

// BrainStageRequest is the input of the S3c, S4 and S5 Activities (server/temporal/package_brain_activities.py
// BrainStageParams). It carries the file's exact source pins (occurrence, version, generation), the approved plan's
// reference with the store's revision and digest (never the P2 counter), and the run and source type, so a step
// reads exactly what Matt approved and refuses anything but an AI chat (task brainwire, 2026-11-22).
type BrainStageRequest struct {
	Subject       string   `json:"subject"`
	MatterID      string   `json:"matter_id"`
	PackageID     string   `json:"package_id"`
	FileKey       string   `json:"file_key"`
	WorkflowID    string   `json:"workflow_id"`
	SourceType    string   `json:"source_type"`
	OccurrenceID  string   `json:"occurrence_id"`
	VersionID     string   `json:"version_id"`
	GenerationID  string   `json:"generation_id"`
	PlanRef       string   `json:"plan_ref"`
	PlanRevision  int      `json:"plan_revision"`
	PlanDigest    string   `json:"plan_digest"`
	PlatformStore string   `json:"platform_store"`
	DecisionIDs   []string `json:"decision_ids"`
	// Documents are S3c's recorded (chunk ID, Brain document ID) pairs, which S4 reads exactly (never a discovery
	// listing). One pair per chunk sent, so bounded by the plan.
	Documents [][]string `json:"documents,omitempty"`
}

// BrainDocumentsReceipt is S3c's answer: counts and a digest of the submitted (chunk, document) pairs, never text.
// A chunk Matt left behind at P2 and a chunk with no source time are not sent and are counted here.
type BrainDocumentsReceipt struct {
	ChunkCount         int            `json:"chunk_count"`
	SubmittedCount     int            `json:"submitted_count"`
	DeduplicatedCount  int            `json:"deduplicated_count"`
	HeldCount          int            `json:"held_count"`
	RunStatuses        map[string]int `json:"run_statuses,omitempty"`
	LeftBehindCount    int            `json:"left_behind_count"`
	UnsentNoSourceTime int            `json:"unsent_no_source_time_count"`
	UnsentNoTimeIDs    []string       `json:"unsent_no_source_time,omitempty"`
	SubmissionDigest   string         `json:"submission_digest"`
	// Documents are the (chunk ID, Brain document ID) pairs this run's posts created or found: the exact run's
	// documents, one per chunk sent.
	Documents [][]string `json:"documents,omitempty"`
}

// BrainBatchRecord is what the P3 decision's result carries for the decision store (intake.package_review_decision
// outcome): the batch's file, its source and plan pins and the exact Brain documents, so the P3 read and Phase 5 work
// from the stored decision after Temporal forgets the run (parent ruling 2026-11-22, task brainwire).
type BrainBatchRecord struct {
	BatchKey           string     `json:"batch_key"`
	PackageID          string     `json:"package_id"`
	FileKey            string     `json:"file_key"`
	SourceType         string     `json:"source_type"`
	OccurrenceID       string     `json:"occurrence_id"`
	VersionID          string     `json:"version_id"`
	GenerationID       string     `json:"generation_id"`
	PlanRef            string     `json:"plan_ref"`
	PlanStoreRevision  int        `json:"plan_store_revision"`
	PlanDigest         string     `json:"plan_digest"`
	CandidateCount     int        `json:"candidate_count"`
	LeftBehindCount    int        `json:"left_behind_count"`
	UnsentNoSourceTime int        `json:"unsent_no_source_time_count"`
	Documents          [][]string `json:"documents"`
}

// HeldCandidateBatch is S4's answer: one batch of held Brain candidates awaiting P3. A batch with no held candidate
// still has a key, so Matt sees the empty result at P3.
type HeldCandidateBatch struct {
	BatchKey       string `json:"batch_key"`
	CandidateCount int    `json:"candidate_count"`
	DocumentCount  int    `json:"document_count,omitempty"`
}

// BindingsRequest is the (empty) input of package_process_bindings_activity.
type BindingsRequest struct {
	PackageID string `json:"package_id"`
}

// Bindings are the values a run pins at its start so replay never reads changed configuration (E1 §2d, §2e).
type Bindings struct {
	PlatformStore      string `json:"platform_store"`
	RegistryVersion    string `json:"registry_version"`
	RegistryFormats    int    `json:"registry_formats"`
	BrainStagesEnabled bool   `json:"brain_stages_enabled"`
}

// RegistryDetectRequest is the input of detect_member_registry_activity: the legacy detection request plus the
// registry version the run pinned.
type RegistryDetectRequest struct {
	DetectRequest
	RegistryVersion string `json:"registry_version"`
}

// PendingReview is one file (or candidate batch) waiting on Matt.
type PendingReview struct {
	FileKey       string            `json:"file_key"`
	BatchKey      string            `json:"batch_key,omitempty"`
	Path          string            `json:"path"`
	Pause         string            `json:"pause"`
	Revision      int               `json:"revision"`
	WaitingSince  time.Time         `json:"waiting_since"`
	RemindersSent int               `json:"reminders_sent"`
	Proposal      *MetadataProposal `json:"proposal,omitempty"`
	PlanRef       string            `json:"plan_ref,omitempty"`
}

// PendingReviews is the pending_reviews query answer. Restartable lists the files Matt rejected, which wait for
// restart_stage (task gates, 2026-11-16).
type PendingReviews struct {
	WorkflowID  string            `json:"workflow_id"`
	PackageID   string            `json:"package_id"`
	Reviews     []PendingReview   `json:"reviews"`
	Restartable []RestartableFile `json:"restartable"`
}

// PublishRequest is the input of context_enrich_unit_metadata_activity on the E1 path: the exact source and
// generation (superindex.SynapseRequest's fields) plus Matt's commit decision that authorises the publish. The Python
// step refuses a publish whose decision is not Matt's stored commit for this run and file (task gates).
type PublishRequest struct {
	Subject          string `json:"subject"`
	MatterID         string `json:"matter_id"`
	UnitID           string `json:"unit_id"`
	OccurrenceID     string `json:"occurrence_id"`
	VersionID        string `json:"version_id"`
	GenerationID     string `json:"generation_id"`
	WorkflowID       string `json:"workflow_id"`
	FileKey          string `json:"file_key"`
	CommitDecisionID string `json:"commit_decision_id"`
}

// ReminderRequest is the input of package_review_reminder_activity.
type ReminderRequest struct {
	WorkflowID string          `json:"workflow_id"`
	PackageID  string          `json:"package_id"`
	Reviews    []PendingReview `json:"reviews"`
}

// ReminderResult records what the reminder did.
type ReminderResult struct {
	Channel string `json:"channel"`
	Waiting int    `json:"waiting"`
}
