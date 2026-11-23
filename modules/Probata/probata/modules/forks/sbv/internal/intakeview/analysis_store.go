package intakeview

// STUB: the Analysis side of the viewer. Owner 18:59 (Matt, 2026-11-22): "Gonna be able to
// switch between cops. Text and. Analysis or intake and analysis. For the message as well for
// any of it really and be able to select it and send it over to analysis."
//
// The store this module talks to does not exist yet: analysis/main has no tables (Codex is
// writing the Phase 4 DDL; Phase 5 copies the selected raw rows). Until then every call answers
// explicitly that the store is not created and nothing is written anywhere else: no SQLite,
// no browser storage, no other table, no direct database access. Tracked in
// modules/Probata/probata/docs/URGENT-TODO.md ("SBV viewer Analysis store").
//
// Every table and field name the viewer will use is in the one block below, taken from
// Codex's Phase 4 draft contract (relayed by the coordinator 2026-11-22) and 07 B4/C2, so it
// can be matched to the applied DDL in one place.
// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).

import (
	"context"
	"errors"
	"strings"
)

// Analysis names (analysis/main). Keep every name here; nothing else in the viewer spells them.
const (
	AnalysisNamespace = "analysis"
	AnalysisDatabase  = "main"

	// review_decision: Matt's selection of one whole conversation (07 B4).
	TableReviewDecision      = "review_decision"
	FieldTarget              = "target"
	FieldTargetField         = "target_field"
	TargetFieldSelection     = "selection"
	FieldVerdict             = "verdict"
	VerdictSelect            = "select"
	VerdictNoise             = "noise"
	FieldDecidedValue        = "decided_value"
	FieldAnchorPackageID     = "anchor.package_id"
	FieldAnchorGeneration    = "anchor.generation"
	FieldAnchorConversation  = "anchor.conversation"
	FieldAnchorGenerationKey = "anchor.generation_key"
	FieldAnchorB2VersionID   = "anchor.b2_version_id"
	FieldBasis               = "basis"
	FieldReason              = "reason"
	FieldSurface             = "surface"
	SurfaceSBVPreview        = "sbv_preview"
	FieldRequestKey          = "request_key"
	FieldDecidedBy           = "decided_by"
	FieldDecidedAt           = "decided_at"
	DecidedByMatt            = "matt"

	// thread: id = [device, platform, native_thread_id]; 07 B2 fields.
	TableThread           = "thread"
	FieldThreadDevice     = "device"
	FieldThreadPlatform   = "platform"
	FieldNativeThreadID   = "native_thread_id"
	FieldConversationKey  = "conversation_key"
	FieldParticipantsRaw  = "participants_raw"
	FieldSelected         = "selected"
	FieldSelection        = "selection"
	FieldCounterparts     = "counterparts"
	FieldCounterpartLabel = "counterpart_label"
	FieldIsGroup          = "is_group"
	ThreadPlatformSMS     = "sms"

	// Selected raw rows (copied by Phase 5, never by the viewer). The final kept_in group
	// pins package_id and b2_version_id, with occurrences.{source_pos, context_ordinal,
	// context_record_id}: the Intake copy and the Analysis copy match on these.
	TableSMSRaw                  = "sms_backup_sms"
	TableMMSRaw                  = "sms_backup_mms"
	FieldRecordSHA256            = "record_sha256"
	FieldKeptIn                  = "kept_in"
	FieldKeptInFile              = "kept_in.*.file"
	FieldKeptInGen               = "kept_in.*.generation"
	FieldKeptInGenKey            = "kept_in.*.generation_key"
	FieldKeptInPackageID         = "kept_in.*.package_id"
	FieldKeptInB2VersionID       = "kept_in.*.b2_version_id"
	FieldKeptInOccurrences       = "kept_in.*.occurrences"
	FieldOccurrenceSourcePos     = "source_pos"
	FieldOccurrenceContextOrd    = "context_ordinal"
	FieldOccurrenceContextRecord = "context_record_id"
	TableSourceFile              = "source_file"
	FieldSourcePackageID         = "package_id"
	FieldSourceB2Version         = "b2_version_id"

	// Normalized messages (07 B3 names), linked to their native rows.
	TableMessage = "message"
)

// Anchor is the selection's exact Intake pins (07 B4 plus Codex's generation_key and
// b2_version_id). Switching between the Intake and Analysis copies matches these exactly.
type Anchor struct {
	PackageID     string  `json:"package_id"`
	Generation    string  `json:"generation"`
	Conversation  string  `json:"conversation"`
	GenerationKey string  `json:"generation_key"`
	B2VersionID   *string `json:"b2_version_id"`
}

// Occurrence is how one Intake message record appears in a raw row's kept_in.*.occurrences;
// the Intake/Analysis switch matches a message by these values, never by text.
type Occurrence struct {
	SourcePos       string `json:"source_pos"`
	ContextOrdinal  int64  `json:"context_ordinal"`
	ContextRecordID string `json:"context_record_id"`
}

// OccurrenceOf returns the kept_in occurrence values of one Intake record.
func OccurrenceOf(g *Generation, r *Record) Occurrence {
	return Occurrence{SourcePos: r.NativeID, ContextOrdinal: r.Ordinal, ContextRecordID: ContextRecordID(g.GenerationKey, r.Ordinal)}
}

// SelectionDecision is one whole-conversation decision as the send would record it.
// The send records decisions only; it never copies rows (that is Phase 5).
type SelectionDecision struct {
	TargetField string `json:"target_field"`
	Verdict     string `json:"verdict"`
	Anchor      Anchor `json:"anchor"`
	Surface     string `json:"surface"`
	RequestKey  string `json:"request_key"`
	Reason      string `json:"reason,omitempty"`
	DecidedBy   string `json:"decided_by"`
	// OccurrenceID and VersionID are the Intake source pins the anchor's generation belongs to.
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	// KeyRule and OwnLines say how anchor.conversation was computed.
	KeyRule  string   `json:"conversation_key_rule"`
	OwnLines []string `json:"own_lines"`
}

// AnalysisThread is the Analysis copy of one conversation, when it exists.
type AnalysisThread struct {
	State  string `json:"state"`
	Reason string `json:"reason"`
}

// ErrSelectionStoreNotCreated is the answer to every selection read or write until the
// analysis/main tables exist.
var ErrSelectionStoreNotCreated = errors.New("selection store not created yet: the analysis/main review_decision and thread tables are Phase 4 DDL waiting for Matt; nothing was recorded")

// AnalysisStore is the one seam between the viewer and analysis/main.
type AnalysisStore interface {
	// Submit records Matt's decisions; it copies no rows.
	Submit(ctx context.Context, decisions []SelectionDecision) error
	// Selections returns the latest decisions for one generation's conversations.
	Selections(ctx context.Context, pins Pins) ([]SelectionDecision, error)
	// Thread returns the Analysis copy of one conversation of one generation.
	Thread(ctx context.Context, pins Pins, conversationKey string) (AnalysisThread, error)
}

// STUB: notCreatedStore is the only AnalysisStore until analysis/main exists. Replace it with
// the Platform API route Phase 4/5 provide; do not give the viewer database credentials.
type notCreatedStore struct{}

// NotCreatedStore returns the STUB store.
func NotCreatedStore() AnalysisStore { return notCreatedStore{} }

func (notCreatedStore) Submit(context.Context, []SelectionDecision) error {
	return ErrSelectionStoreNotCreated
}

func (notCreatedStore) Selections(context.Context, Pins) ([]SelectionDecision, error) {
	return nil, ErrSelectionStoreNotCreated
}

func (notCreatedStore) Thread(context.Context, Pins, string) (AnalysisThread, error) {
	return AnalysisThread{
		State:  "not_in_analysis",
		Reason: "Not in Analysis yet: analysis/main has no thread, message or sms_backup_* tables (Phase 4) and no selected copy (Phase 5).",
	}, nil
}

// decisionFor builds the whole-conversation decision the send records for one key.
func decisionFor(g *Generation, key, verdict, submission, reason string, own []string) SelectionDecision {
	return SelectionDecision{
		TargetField: TargetFieldSelection,
		Verdict:     verdict,
		Anchor: Anchor{
			PackageID:     g.Pins.UnitID,
			Generation:    g.Pins.GenerationID,
			Conversation:  key,
			GenerationKey: g.GenerationKey,
			B2VersionID:   g.B2VersionID,
		},
		Surface:      SurfaceSBVPreview,
		RequestKey:   strings.Join([]string{SurfaceSBVPreview, submission, key}, ":"),
		Reason:       reason,
		DecidedBy:    DecidedByMatt,
		OccurrenceID: g.Pins.OccurrenceID,
		VersionID:    g.Pins.VersionID,
		KeyRule:      ConversationKeyRule,
		OwnLines:     append([]string{}, own...),
	}
}
