// Byline: Codex · GPT-5 · 2026-10-05 (single-case operating contract)
// Byline: Codex · GPT-5.6 · 2026-08-29 (opaque Proffer preview HTTP surface)
package runtimeapi

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"

	"github.com/google/uuid"
	"go.temporal.io/api/serviceerror"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/contextsearch"
	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/Cursedpotential/probata/engine/runtimeapi/previewmodel"
	"github.com/Cursedpotential/probata/engine/sourcecontext"
	"github.com/Cursedpotential/probata/engine/sourceformat"
)

// operationScanBudget bounds how long one filtered operation listing scans.
// A rare status (failed, awaiting_*) can require reading hundreds of Temporal
// states; past this budget the handler returns the matches found so far with a
// cursor at the last scanned binding, so the caller pages instead of timing out
// (Workbench gives the starter 15s; owner UX test 2026-10-15 saw 502s). 6s leaves
// room for the final page's reads plus Workbench and network overhead: a 10s
// budget measured 11-16s end to end.
var operationScanBudget = 6 * time.Second

const (
	maxPreviewRequestBytes int64 = 16 << 10
	maxPreviewPage               = 250
	maxOperationPage             = 100
	maxOperationScan             = 1000
	// operationReadConcurrency bounds parallel Temporal state queries while a
	// page of operation bindings is resolved.
	operationReadConcurrency = 32
	maxReasonBytes           = 4000
)

var (
	ErrPreviewNotFound = previewmodel.ErrNotFound
	ErrPreviewNotReady = previewmodel.ErrNotReady
	ErrPreviewEventGap = previewmodel.ErrEventGap
)

// PreviewWorkflow is the compact Temporal boundary used by the preview HTTP
// surface. It never transports source or normalized bytes.
type PreviewWorkflow interface {
	Start(context.Context, proffer.WorkflowInput) (workflowID, runID string, err error)
	Decide(context.Context, string, proffer.PreviewDecision) error
	DecideRepair(context.Context, string, proffer.RepairDecision) error
	DecideHandler(context.Context, string, proffer.HandlerSelectionDecision) error
	Preview(context.Context, string) (proffer.PreviewState, error)
	Operation(context.Context, string) (proffer.OperationState, error)
	Cancel(context.Context, string, proffer.CancelRequest) error
}

type RepairDecisionWriter interface {
	PersistRepairDecision(context.Context, proffer.RepairDecisionSpec) (proffer.Ref, error)
}

type HandlerSelectionDecisionWriter interface {
	PersistHandlerSelectionDecision(context.Context, proffer.Ref, proffer.Ref, proffer.Ref, proffer.Ref, string) (proffer.Ref, error)
}

type PreviewBinding = previewmodel.Binding
type PreviewReceipt = previewmodel.Receipt
type PreviewParser = previewmodel.Parser
type PreviewSnapshot = previewmodel.Snapshot
type PreviewParticipant = previewmodel.Participant
type PreviewAttachment = previewmodel.Attachment
type PreviewMessage = previewmodel.Message
type PreviewEvent = previewmodel.Event
type PreviewPage = previewmodel.Page
type PreviewStore = previewmodel.Store
type PreviewContentPage = previewmodel.ContentPage
type PreviewContentStore = previewmodel.ContentStore
type PreviewContentTargetStore = previewmodel.ContentTargetStore

type memoryPreview struct {
	binding     PreviewBinding
	projections []memoryPreviewProjection
	content     *PreviewContentPage
	decisions   map[[sha256.Size]byte]struct{}
	events      []PreviewEvent
}

func (s *MemoryPreviewStore) Content(_ context.Context, handle string, recordOffset, chunkOffset, limit int) (PreviewContentPage, error) {
	if recordOffset < 0 || chunkOffset < 0 || limit < 1 || limit > maxPreviewPage {
		return PreviewContentPage{}, errors.New("preview content page bounds are invalid")
	}
	s.mu.RLock()
	defer s.mu.RUnlock()
	entry := s.entries[handle]
	if entry == nil {
		return PreviewContentPage{}, ErrPreviewNotFound
	}
	if entry.content == nil {
		return PreviewContentPage{}, ErrPreviewNotReady
	}
	page := clonePreviewContent(*entry.content)
	page.Records, page.NextRecordOffset = contentWindow(page.Records, recordOffset, limit)
	page.Chunks, page.NextChunkOffset = contentWindow(page.Chunks, chunkOffset, limit)
	return page, nil
}

func (s *MemoryPreviewStore) ContentTarget(_ context.Context, handle, scope, targetID string) (string, bool, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	entry := s.entries[handle]
	if entry == nil {
		return "", false, ErrPreviewNotFound
	}
	if entry.content == nil {
		return "", false, ErrPreviewNotReady
	}
	attempt := entry.content.Attempt.AttemptRef
	if attempt == "" {
		attempt = entry.content.Attempt.ProjectionRef
	}
	switch scope {
	case "record":
		for _, record := range entry.content.Records {
			if record.RecordID == targetID {
				return attempt, true, nil
			}
		}
	case "chunk":
		for _, chunk := range entry.content.Chunks {
			if chunk.ChunkRef == targetID {
				return attempt, true, nil
			}
		}
	}
	return attempt, false, nil
}

func contentWindow[T any](values []T, offset, limit int) ([]T, *int) {
	if offset > len(values) {
		return []T{}, nil
	}
	end := offset + limit
	if end > len(values) {
		end = len(values)
	}
	window := append([]T(nil), values[offset:end]...)
	if end < len(values) {
		return window, &end
	}
	return window, nil
}

type memoryPreviewProjection struct {
	snapshot     PreviewSnapshot
	participants []PreviewParticipant
	messages     []PreviewMessage
}

type MemoryPreviewStore struct {
	mu      sync.RWMutex
	entries map[string]*memoryPreview
	entropy io.Reader
}

func NewMemoryPreviewStore(entropy io.Reader) *MemoryPreviewStore {
	if entropy == nil {
		entropy = rand.Reader
	}
	return &MemoryPreviewStore{entries: make(map[string]*memoryPreview), entropy: entropy}
}

func (s *MemoryPreviewStore) PersistRepairDecision(_ context.Context, spec proffer.RepairDecisionSpec) (proffer.Ref, error) {
	if spec.SourceVersionRef == "" || spec.AssessmentRef == "" || spec.ActorRef == "" || spec.IdempotencyKey == "" {
		return "", errors.New("memory repair decision is incomplete")
	}
	id := uuid.NewSHA1(uuid.NameSpaceOID, []byte(spec.IdempotencyKey))
	return proffer.Ref(id.String()), nil
}

func (s *MemoryPreviewStore) PersistHandlerSelectionDecision(_ context.Context, sourceRef, recommendationRef, actorRef, compatibilityRef proffer.Ref, idempotencyKey string) (proffer.Ref, error) {
	if sourceRef == "" || recommendationRef == "" || actorRef == "" || compatibilityRef == "" || strings.TrimSpace(idempotencyKey) == "" {
		return "", errors.New("memory handler selection decision is incomplete")
	}
	id := uuid.NewSHA1(uuid.NameSpaceOID, []byte(idempotencyKey))
	return proffer.Ref(id.String()), nil
}

func (s *MemoryPreviewStore) Create(_ context.Context, binding PreviewBinding) (PreviewBinding, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, entry := range s.entries {
		if entry.binding.RequestID == binding.RequestID {
			if entry.binding.WorkflowID == binding.WorkflowID && entry.binding.RunID == binding.RunID {
				return entry.binding, nil
			}
			return PreviewBinding{}, errors.New("preview request is already bound to another workflow execution")
		}
	}
	for attempts := 0; attempts < 4; attempts++ {
		raw := make([]byte, 24)
		if _, err := io.ReadFull(s.entropy, raw); err != nil {
			return PreviewBinding{}, fmt.Errorf("generate preview handle: %w", err)
		}
		binding.Handle = base64.RawURLEncoding.EncodeToString(raw)
		if binding.CreatedAt.IsZero() {
			binding.CreatedAt = time.Now().UTC()
		}
		if _, exists := s.entries[binding.Handle]; exists {
			continue
		}
		s.entries[binding.Handle] = &memoryPreview{binding: binding, decisions: make(map[[sha256.Size]byte]struct{}), events: []PreviewEvent{{
			EventID: 0, EventType: "phase_changed", OccurredAt: time.Unix(0, 0).UTC(),
			PreviewHandle: binding.Handle, Phase: "starting",
		}}}
		return binding, nil
	}
	return PreviewBinding{}, errors.New("generate unique preview handle")
}

func (s *MemoryPreviewStore) ListBindings(_ context.Context, cursor *previewmodel.BindingCursor, limit int) (previewmodel.BindingPage, error) {
	if limit < 1 {
		return previewmodel.BindingPage{}, errors.New("preview binding page limit must be positive")
	}
	s.mu.RLock()
	defer s.mu.RUnlock()
	bindings := make([]PreviewBinding, 0, len(s.entries))
	for _, entry := range s.entries {
		binding := entry.binding
		if cursor != nil && !binding.CreatedAt.Before(cursor.CreatedAt) && !(binding.CreatedAt.Equal(cursor.CreatedAt) && binding.Handle < cursor.Handle) {
			continue
		}
		bindings = append(bindings, binding)
	}
	sort.Slice(bindings, func(i, j int) bool {
		if bindings[i].CreatedAt.Equal(bindings[j].CreatedAt) {
			return bindings[i].Handle > bindings[j].Handle
		}
		return bindings[i].CreatedAt.After(bindings[j].CreatedAt)
	})
	page := previewmodel.BindingPage{Bindings: bindings}
	if len(page.Bindings) > limit {
		page.Bindings = page.Bindings[:limit]
		page.HasMore = true
	}
	return page, nil
}

func (*MemoryPreviewStore) OperationStages(context.Context, string) ([]previewmodel.OperationStage, error) {
	return []previewmodel.OperationStage{}, nil
}

func (s *MemoryPreviewStore) Binding(_ context.Context, handle string) (PreviewBinding, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	entry := s.entries[handle]
	if entry == nil {
		return PreviewBinding{}, ErrPreviewNotFound
	}
	return entry.binding, nil
}

func (s *MemoryPreviewStore) Snapshot(_ context.Context, handle string) (PreviewSnapshot, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	entry := s.entries[handle]
	if entry == nil {
		return PreviewSnapshot{}, ErrPreviewNotFound
	}
	if len(entry.projections) == 0 {
		return PreviewSnapshot{}, ErrPreviewNotReady
	}
	return clonePreviewSnapshot(entry.projections[len(entry.projections)-1].snapshot), nil
}

func (s *MemoryPreviewStore) Page(_ context.Context, handle string, offset, limit int) (PreviewPage, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	entry := s.entries[handle]
	if entry == nil {
		return PreviewPage{}, ErrPreviewNotFound
	}
	if len(entry.projections) == 0 {
		return PreviewPage{}, ErrPreviewNotReady
	}
	projection := entry.projections[len(entry.projections)-1]
	if offset < 0 || offset > len(projection.messages) {
		return PreviewPage{}, ErrPreviewEventGap
	}
	end := offset + limit
	if end > len(projection.messages) {
		end = len(projection.messages)
	}
	page := PreviewPage{
		Participants: clonePreviewParticipants(projection.participants),
		Messages:     clonePreviewMessages(projection.messages[offset:end]),
	}
	if end < len(projection.messages) {
		page.NextOffset = &end
	}
	return page, nil
}

func (s *MemoryPreviewStore) EventsAfter(_ context.Context, handle string, after int64) ([]PreviewEvent, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	entry := s.entries[handle]
	if entry == nil {
		return nil, ErrPreviewNotFound
	}
	latest := entry.events[len(entry.events)-1].EventID
	if after > latest {
		return nil, ErrPreviewEventGap
	}
	first := entry.events[0].EventID
	if after >= 0 && after+1 < first {
		return nil, ErrPreviewEventGap
	}
	result := make([]PreviewEvent, 0, len(entry.events))
	for _, event := range entry.events {
		if event.EventID > after {
			result = append(result, event)
		}
	}
	return result, nil
}

func (s *MemoryPreviewStore) RecordDecision(_ context.Context, handle string, approved bool, reason, actor string, selection, options proffer.Ref) error {
	if strings.TrimSpace(actor) == "" || strings.TrimSpace(string(selection)) == "" || strings.TrimSpace(string(options)) == "" {
		return errors.New("memory preview decision requires actor, selection, and options refs")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	entry := s.entries[handle]
	if entry == nil {
		return ErrPreviewNotFound
	}
	if len(entry.projections) == 0 {
		return ErrPreviewNotReady
	}
	key := memoryDecisionKey(handle, approved, reason, actor, selection, options)
	if _, exists := entry.decisions[key]; exists {
		return nil
	}
	entry.binding.SelectionRef = selection
	entry.binding.ParserOptionsRef = options
	status := "rejected"
	if approved {
		status = "approved"
	}
	current := entry.projections[len(entry.projections)-1]
	successor := memoryPreviewProjection{
		snapshot:     clonePreviewSnapshot(current.snapshot),
		participants: clonePreviewParticipants(current.participants),
		messages:     clonePreviewMessages(current.messages),
	}
	successor.snapshot.Phase, successor.snapshot.Reason = status, strings.TrimSpace(reason)
	entry.projections = append(entry.projections, successor)
	entry.decisions[key] = struct{}{}
	entry.events = append(entry.events, PreviewEvent{
		EventID: int64(len(entry.events)), EventType: "decision_recorded", OccurredAt: time.Now().UTC(),
		PreviewHandle: handle, Phase: status, Detail: strings.TrimSpace(actor + ": " + reason),
	})
	return nil
}

// PutProjection is intentionally test/importer-only scaffolding. A durable
// PostgreSQL store will populate these same projections from receipt refs.
func (s *MemoryPreviewStore) PutProjection(handle string, snapshot PreviewSnapshot, participants []PreviewParticipant, messages []PreviewMessage, events []PreviewEvent) error {
	if err := previewmodel.Validate(handle, snapshot, participants, messages); err != nil {
		return err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	entry := s.entries[handle]
	if entry == nil {
		return ErrPreviewNotFound
	}
	if snapshot.Correlation.RequestID != entry.binding.RequestID {
		return errors.New("preview projection request correlation does not match its server binding")
	}
	sort.SliceStable(messages, func(i, j int) bool { return messages[i].Ordinal < messages[j].Ordinal })
	if len(entry.projections) > 0 {
		current := entry.projections[len(entry.projections)-1].snapshot
		if current.Correlation.NormalizedGenerationID == snapshot.Correlation.NormalizedGenerationID {
			if current.PreviewDigest == snapshot.PreviewDigest {
				return nil
			}
			return errors.New("preview projection retry changed digest for the same normalized generation")
		}
	}
	for _, event := range events {
		if event.PreviewHandle != handle || event.EventID != int64(len(entry.events)) {
			return errors.New("preview events must be contiguous and handle-bound")
		}
	}
	entry.binding.SourceVersionID = snapshot.Correlation.SourceVersionID
	entry.binding.RawGenerationID = snapshot.Correlation.RawGenerationID
	entry.binding.NormalizedGenerationID = snapshot.Correlation.NormalizedGenerationID
	entry.projections = append(entry.projections, memoryPreviewProjection{
		snapshot:     clonePreviewSnapshot(snapshot),
		participants: clonePreviewParticipants(participants),
		messages:     clonePreviewMessages(messages),
	})
	for _, event := range events {
		entry.events = append(entry.events, event)
	}
	return nil
}

// PutContent is importer/test scaffolding parallel to PutProjection. Durable
// deployments resolve this projection from PostgreSQL through Content.
func (s *MemoryPreviewStore) PutContent(handle string, content PreviewContentPage) error {
	if content.Package.SourceVersionRef == "" || content.Attempt.ProjectionRef == "" || content.Attempt.SourceVersionRef != content.Package.SourceVersionRef {
		return errors.New("preview content package and attempt correlation is invalid")
	}
	for _, record := range content.Records {
		if record.RecordID == "" || record.Ordinal < 0 || record.RecordType == "" || record.SourceLocatorRef == "" || len(record.Payload) > 4<<20 || !json.Valid(record.Payload) {
			return errors.New("preview content record is invalid")
		}
	}
	for _, piece := range content.Chunks {
		if piece.ChunkRef == "" || piece.Index < 0 || piece.Content == "" || !previewmodel.ValidDigest(piece.SHA256) || piece.LocatorRef == "" || piece.ByteStart < 0 || piece.ByteEnd <= piece.ByteStart || len(piece.Content) > 4<<20 {
			return errors.New("preview content chunk is invalid")
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	entry := s.entries[handle]
	if entry == nil {
		return ErrPreviewNotFound
	}
	clone := clonePreviewContent(content)
	entry.content = &clone
	return nil
}

func memoryDecisionKey(handle string, approved bool, reason, actor string, selection, options proffer.Ref) [sha256.Size]byte {
	return sha256.Sum256([]byte(fmt.Sprintf("%s\x00%t\x00%s\x00%s\x00%s\x00%s", handle, approved, reason, actor, selection, options)))
}

func clonePreviewSnapshot(snapshot PreviewSnapshot) PreviewSnapshot {
	clone := snapshot
	clone.Receipts = append([]PreviewReceipt(nil), snapshot.Receipts...)
	clone.ActiveStages = append([]proffer.ActivityName(nil), snapshot.ActiveStages...)
	if snapshot.Parser != nil {
		parser := *snapshot.Parser
		clone.Parser = &parser
	}
	return clone
}

func clonePreviewParticipants(participants []PreviewParticipant) []PreviewParticipant {
	clone := append([]PreviewParticipant(nil), participants...)
	for index := range clone {
		if clone[index].CanonicalAddress != nil {
			value := *clone[index].CanonicalAddress
			clone[index].CanonicalAddress = &value
		}
	}
	return clone
}

func clonePreviewMessages(messages []PreviewMessage) []PreviewMessage {
	clone := append([]PreviewMessage(nil), messages...)
	for index := range clone {
		clone[index].ParticipantIDs = append([]string(nil), messages[index].ParticipantIDs...)
		clone[index].Attachments = append([]PreviewAttachment(nil), messages[index].Attachments...)
		for attachmentIndex := range clone[index].Attachments {
			attachment := &clone[index].Attachments[attachmentIndex]
			original := messages[index].Attachments[attachmentIndex]
			if original.Filename != nil {
				value := *original.Filename
				attachment.Filename = &value
			}
			if original.MediaType != nil {
				value := *original.MediaType
				attachment.MediaType = &value
			}
			if original.ByteLength != nil {
				value := *original.ByteLength
				attachment.ByteLength = &value
			}
			if original.SHA256 != nil {
				value := *original.SHA256
				attachment.SHA256 = &value
			}
		}
		if messages[index].SentAt != nil {
			value := *messages[index].SentAt
			clone[index].SentAt = &value
		}
		if messages[index].SenderParticipantID != nil {
			value := *messages[index].SenderParticipantID
			clone[index].SenderParticipantID = &value
		}
	}
	return clone
}

func clonePreviewContent(content PreviewContentPage) PreviewContentPage {
	clone := content
	clone.Attempt.Receipts = append([]previewmodel.Receipt(nil), content.Attempt.Receipts...)
	if content.Attempt.Parser != nil {
		parser := *content.Attempt.Parser
		clone.Attempt.Parser = &parser
	}
	clone.Records = append([]previewmodel.Record(nil), content.Records...)
	for index := range clone.Records {
		clone.Records[index].Payload = append(json.RawMessage(nil), content.Records[index].Payload...)
	}
	clone.Attachments = append([]previewmodel.PackageAttachment(nil), content.Attachments...)
	for index := range clone.Attachments {
		clone.Attachments[index].MemberLocator = append(json.RawMessage(nil), content.Attachments[index].MemberLocator...)
	}
	clone.Chunks = append([]previewmodel.ContentChunk(nil), content.Chunks...)
	if content.ChunkGeneration != nil {
		generation := *content.ChunkGeneration
		clone.ChunkGeneration = &generation
	}
	clone.NextRecordOffset, clone.NextChunkOffset = nil, nil
	return clone
}

var receiptTypes = previewmodel.ReceiptTypes

// ValidatePreviewProjection is the shared fail-closed gate used by durable
// projection writers before any snapshot/message rows become visible.
func ValidatePreviewProjection(handle string, snapshot PreviewSnapshot, participants []PreviewParticipant, messages []PreviewMessage) error {
	return previewmodel.Validate(handle, snapshot, participants, messages)
}

type PreviewHTTPHandler struct {
	placementAdmission interface {
		Admit(context.Context, placement.AdmissionRequest) (placement.Admission, error)
	}
	workflow         PreviewWorkflow
	store            PreviewStore
	repairs          RepairDecisionWriter
	handlerDecisions HandlerSelectionDecisionWriter
	cursorKey        []byte
	serviceTokenPath string
	sourceContext    sourcecontext.Validator
	// batch is nil until UseBatchWorkflow is called; the batch routes then
	// answer 503 instead of 404. Byline: Claude Code · Opus 5 · 2026-09-21
	batch BatchWorkflowClient
	// repair is nil until UseRepairPlans is called; the repair routes then
	// answer 503. Byline: Claude Code · Opus 5.5 · 2026-09-25
	repair RepairPlanService
}

// OperationSummary is the browser-safe identity and lifecycle of one Proffer
// execution. Temporal workflow/run IDs stay behind the service boundary; the
// opaque preview handle is the only external operation key.
type OperationSummary struct {
	MutationEligible    bool                       `json:"mutation_eligible"`
	MutationReason      string                     `json:"mutation_reason,omitempty"`
	OperatingMode       string                     `json:"operating_mode,omitempty"`
	PreviewHandle       string                     `json:"preview_handle"`
	RequestID           string                     `json:"request_id"`
	SourceRef           proffer.Ref                `json:"source_ref"`
	Service             string                     `json:"service"`
	CreatedAt           time.Time                  `json:"created_at"`
	Lifecycle           proffer.OperationLifecycle `json:"lifecycle"`
	CurrentStage        proffer.ActivityName       `json:"current_stage,omitempty"`
	ActiveStages        []proffer.ActivityName     `json:"active_stages"`
	Wait                proffer.OperationWait      `json:"wait,omitempty"`
	Terminal            bool                       `json:"terminal"`
	Reason              string                     `json:"reason,omitempty"`
	SourceVersionRef    proffer.Ref                `json:"source_version_ref,omitempty"`
	CompletedStageCount int                        `json:"completed_stage_count"`
	// MatterID records case scope only; OperatingMode is the durable mode receipt.
	MatterID    *uuid.UUID `json:"matter_id,omitempty"`
	CourtCaseID *uuid.UUID `json:"court_case_id,omitempty"`
}

type OperationDetail struct {
	OperationSummary
	Stages []previewmodel.OperationStage `json:"stages"`
}

type OperationListResponse struct {
	Items      []OperationSummary `json:"items"`
	NextCursor *string            `json:"next_cursor,omitempty"`
}

func NewPreviewHTTPHandler(workflow PreviewWorkflow, store PreviewStore, repairs RepairDecisionWriter, handlerDecisions HandlerSelectionDecisionWriter, cursorKey []byte, serviceTokenPath string, validators ...sourcecontext.Validator) (*PreviewHTTPHandler, error) {
	if workflow == nil || store == nil || repairs == nil || handlerDecisions == nil {
		return nil, errors.New("proffer preview handler requires workflow, preview store, repair decision writer, and handler decision writer")
	}
	if len(cursorKey) < 32 {
		return nil, errors.New("proffer preview cursor key must be at least 32 bytes")
	}
	if _, err := loadServiceToken(serviceTokenPath); err != nil {
		return nil, err
	}
	if len(validators) > 1 {
		return nil, errors.New("proffer preview handler accepts at most one source context validator")
	}
	var validator sourcecontext.Validator
	if len(validators) == 1 {
		validator = validators[0]
	}
	return &PreviewHTTPHandler{workflow: workflow, store: store, repairs: repairs, handlerDecisions: handlerDecisions, cursorKey: append([]byte(nil), cursorKey...), serviceTokenPath: serviceTokenPath, sourceContext: validator}, nil
}

func (h *PreviewHTTPHandler) Routes() http.Handler {
	mux := http.NewServeMux()
	// Explicit repair retains service authentication and validates new authority in its Temporal Activity.
	mux.HandleFunc("POST /reference-import/previews/{preview_handle}/admission-repair", profferServiceAuth(h.serviceTokenPath, "proffer preview service authorization required", h.repairAdmission))
	mux.HandleFunc("GET /reference-import/admission-repairs/{workflow_id}", h.auth(h.admissionRepairStatus))
	mux.HandleFunc("POST /reference-import/start", h.auth(h.start))
	mux.HandleFunc("POST /reference-import/start-batch", h.auth(h.startBatch))
	mux.HandleFunc("GET /reference-import/batches/{batch_id}", h.auth(h.batchStatus))
	mux.HandleFunc("GET /reference-import/operations", h.auth(h.operations))
	mux.HandleFunc("GET /reference-import/operations/{preview_handle}", h.auth(h.operation))
	mux.HandleFunc("GET /reference-import/previews/{preview_handle}", h.auth(h.snapshot))
	mux.HandleFunc("GET /reference-import/previews/{preview_handle}/messages", h.auth(h.messages))
	mux.HandleFunc("GET /reference-import/previews/{preview_handle}/content", h.auth(h.content))
	mux.HandleFunc("GET /reference-import/previews/{preview_handle}/content-target", h.auth(h.contentTarget))
	mux.HandleFunc("GET /reference-import/previews/{preview_handle}/events", h.auth(h.events))
	mux.HandleFunc("GET /reference-import/previews/{preview_handle}/source-context", h.auth(h.readSourceContext))
	mux.HandleFunc("POST /reference-import/previews/{preview_handle}/decision", h.auth(h.decide))
	mux.HandleFunc("POST /reference-import/previews/{preview_handle}/repair-decision", h.auth(h.decideRepair))
	mux.HandleFunc("POST /reference-import/previews/{preview_handle}/handler-selection", h.auth(h.decideHandler))
	mux.HandleFunc("POST /reference-import/previews/{preview_handle}/cancel", h.auth(h.cancel))
	// Repair workflow builder (repair_plan_http.go). Byline: Claude Code · Opus 5.5 · 2026-09-25
	mux.HandleFunc("GET /reference-import/repair/tools", h.auth(h.repairTools))
	mux.HandleFunc("POST /reference-import/repair/propose", h.auth(h.repairPropose))
	mux.HandleFunc("POST /reference-import/repair/validate", h.auth(h.repairValidate))
	mux.HandleFunc("POST /reference-import/repair/run", h.auth(h.repairRun))
	mux.HandleFunc("GET /reference-import/repair/runs/{workflow_id}", h.auth(h.repairRunStatus))
	return mux
}

// auth verifies service identity, explicit mode, source route and lifecycle before operation mutations.
// Inputs: protected route. Outputs: admitted handler or precise refusal. Effects: bounded reads only before next.
// Choose for legacy operation routes; native AI processing has its existing context workflow.
func (h *PreviewHTTPHandler) auth(next http.HandlerFunc) http.HandlerFunc {
	return profferServiceAuth(h.serviceTokenPath, "proffer preview service authorization required", func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodPost && r.PathValue("preview_handle") != "" {
			binding, err := h.store.Binding(r.Context(), r.PathValue("preview_handle"))
			if err != nil {
				h.storeError(w, err)
				return
			}
			if err := caseidentity.RequireCanonicalWrite(caseidentity.Mode(binding.OperatingMode)); err != nil {
				previewError(w, http.StatusConflict, err)
				return
			}
			if resolver, ok := h.store.(interface {
				ResolveOperationResults(context.Context, string) (previewmodel.OperationResults, error)
			}); ok && !strings.HasSuffix(r.URL.Path, "/cancel") {
				result, err := resolver.ResolveOperationResults(r.Context(), binding.Handle)
				if err != nil {
					h.storeError(w, err)
					return
				}
				if result.SourceKind == "ai_chat" {
					previewError(w, http.StatusConflict, errors.New("AI chat processing uses the native Weaviate context workflow; no legacy parser, repair or approval decision was recorded"))
					return
				}
			}
			// Check lifecycle before a handler, repair, approval or cancellation can persist anything.
			state, err := h.workflow.Operation(r.Context(), binding.WorkflowID)
			if err != nil || !validOperationLifecycle(state.Lifecycle) || state.Lifecycle == proffer.OperationUnavailable {
				previewError(w, http.StatusServiceUnavailable, errors.New("durable workflow state is unavailable; no decision was recorded"))
				return
			}
			if operationTerminal(state.Lifecycle, state.Terminal) {
				previewError(w, http.StatusConflict, fmt.Errorf("the run has already finished (%s); no decision was recorded", state.Lifecycle))
				return
			}
		}
		next(w, r)
	})
}

var serviceTokenPattern = regexp.MustCompile(`^[A-Za-z0-9._~+/\-]+={0,}$`)
var previewHandlePattern = regexp.MustCompile(`^[A-Za-z0-9_-]{32,128}$`)

func loadServiceToken(path string) ([]byte, error) {
	if path == "" || path != strings.TrimSpace(path) || !filepath.IsAbs(path) {
		return nil, errors.New("proffer preview service token path must be absolute")
	}
	info, err := os.Lstat(path)
	if err != nil {
		return nil, fmt.Errorf("read proffer preview service token: %w", err)
	}
	if !info.Mode().IsRegular() || info.Mode()&os.ModeSymlink != 0 || info.Size() < 32 || info.Size() > 4098 {
		return nil, errors.New("proffer preview service token must be a safe regular file of 32-4098 bytes")
	}
	file, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer file.Close()
	openedInfo, err := file.Stat()
	if err != nil || !openedInfo.Mode().IsRegular() || !os.SameFile(info, openedInfo) {
		return nil, errors.New("proffer preview service token changed or is not a regular file")
	}
	raw, err := io.ReadAll(io.LimitReader(file, 4099))
	if err != nil {
		return nil, err
	}
	if len(raw) < 32 || len(raw) > 4098 {
		return nil, errors.New("proffer preview service token raw length is invalid")
	}
	raw = bytes.TrimRight(raw, "\r\n")
	if len(raw) < 32 || len(raw) > 4096 || !utf8.Valid(raw) || bytes.IndexByte(raw, 0) >= 0 || !serviceTokenPattern.Match(raw) {
		return nil, errors.New("proffer preview service token is invalid")
	}
	return raw, nil
}

type previewStartRequest struct {
	PlacementProof                                                                                  *placement.AdmissionRequest `json:"placement_proof"`
	OperatingMode                                                                                   string
	RequestID, MatterID, CourtCaseID, SourceRef, DeclaredFormat, ParserOptionsRef, SourceContextRef string
	// Explicit D04 identity. Byline: Claude Code · Opus 5.5 · 2026-10-01
	OwnerPersonID, PerspectivePersonID string
}

func (r *previewStartRequest) UnmarshalJSON(data []byte) error {
	type wire struct {
		PlacementProof      *placement.AdmissionRequest `json:"placement_proof"`
		OperatingMode       string                      `json:"operating_mode"`
		RequestID           string                      `json:"request_id"`
		MatterID            string                      `json:"matter_id"`
		CourtCaseID         string                      `json:"court_case_id"`
		SourceRef           string                      `json:"source_ref"`
		DeclaredFormat      string                      `json:"declared_format"`
		ParserOptionsRef    string                      `json:"parser_options_ref"`
		SourceContextRef    string                      `json:"source_context_ref"`
		OwnerPersonID       string                      `json:"owner_person_id"`
		PerspectivePersonID string                      `json:"perspective_person_id"`
	}
	var value wire
	if err := json.Unmarshal(data, &value); err != nil {
		return err
	}
	*r = previewStartRequest{PlacementProof: value.PlacementProof, OperatingMode: value.OperatingMode, RequestID: value.RequestID, MatterID: value.MatterID, CourtCaseID: value.CourtCaseID, SourceRef: value.SourceRef, DeclaredFormat: value.DeclaredFormat, ParserOptionsRef: value.ParserOptionsRef, SourceContextRef: value.SourceContextRef, OwnerPersonID: value.OwnerPersonID, PerspectivePersonID: value.PerspectivePersonID}
	return nil
}

// nativeAIFormat recognizes existing AI format and provider declarations without inferring generic JSON.
// Inputs: declared format. Outputs: whether the native context workflow owns it. Effects: none.
// Choose before legacy workflow starts; exact byte detection remains a separate source inspection concern.
func nativeAIFormat(format string) bool {
	format = strings.ToLower(strings.TrimSpace(format))
	return contextsearch.IsAIChatFormat(format) || format == "chatgpt" || format == "claude" || format == "gemini_markdown" || format == sourceformat.ChatGPTMarkdown || format == sourceformat.ClaudeMarkdown
}

// start validates a legacy source declaration before starting its workflow and saving the binding.
// Inputs: admitted source/case/mode request. Outputs: handle or refusal. Effects: workflow start and binding on admission only.
// Choose for non-AI legacy processing; recognized AI declarations must use the native context source route.
func (h *PreviewHTTPHandler) start(w http.ResponseWriter, r *http.Request) {
	var req previewStartRequest
	if err := decodePreviewJSON(w, r, &req); err != nil {
		previewError(w, 400, err)
		return
	}
	if strings.TrimSpace(req.RequestID) == "" || strings.TrimSpace(req.SourceRef) == "" || strings.TrimSpace(req.DeclaredFormat) == "" || strings.TrimSpace(req.ParserOptionsRef) == "" {
		previewError(w, 400, errors.New("start request is incomplete"))
		return
	}
	if nativeAIFormat(req.DeclaredFormat) {
		previewError(w, http.StatusConflict, errors.New("AI chat processing uses the native context source route (/reference-import/context/sources); no legacy workflow or binding was created"))
		return
	}
	mode, err := caseidentity.ParseMode(req.OperatingMode)
	if err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	if err := caseidentity.RequireCanonicalWrite(mode); err != nil {
		previewError(w, http.StatusConflict, err)
		return
	}
	if !caseidentity.AdmittedIdentity(req.MatterID, req.CourtCaseID) {
		previewError(w, http.StatusUnprocessableEntity, errors.New("matter and court case must match the approved case identity"))
		return
	}
	if _, err := uuid.Parse(req.MatterID); err != nil {
		previewError(w, 400, errors.New("matter_id must be a UUID"))
		return
	}
	if _, err := uuid.Parse(req.CourtCaseID); err != nil {
		previewError(w, 400, errors.New("court_case_id must be a UUID"))
		return
	}
	if _, _, err := validateAuthorizedSourceRef(req.SourceRef); err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	if err := validateOptionalPersonIDs(req.OwnerPersonID, req.PerspectivePersonID); err != nil {
		previewError(w, 400, err)
		return
	}
	if req.SourceContextRef != "" {
		if _, err := uuid.Parse(req.SourceContextRef); err != nil {
			previewError(w, http.StatusUnprocessableEntity, errors.New("source_context_ref must be a UUID"))
			return
		}
		if h.sourceContext == nil {
			previewError(w, http.StatusServiceUnavailable, errors.New("source context validation is unavailable"))
			return
		}
		if err := h.sourceContext.ValidateSourceContext(r.Context(), req.SourceContextRef, req.RequestID, req.MatterID, req.CourtCaseID, req.SourceRef); err != nil {
			previewError(w, http.StatusUnprocessableEntity, err)
			return
		}
	}
	if !h.guardDuplicateImport(w, r, uuid.MustParse(req.MatterID), req.SourceRef) {
		return
	}
	if req.PlacementProof != nil {
		in := proffer.WorkflowInput{PlacementProof: req.PlacementProof, SourceRef: proffer.Ref(req.SourceRef)}
		if err := proffer.RequirePlacedSource(r.Context(), h.placementAdmission, in); err != nil {
			(&SourcePlacementHTTPHandler{}).respond(w, nil, err)
			return
		}
	}
	in := proffer.WorkflowInput{PlacementProof: req.PlacementProof, OperatingMode: string(mode), RequestID: req.RequestID, MatterID: req.MatterID, CourtCaseID: req.CourtCaseID, SourceRef: proffer.Ref(req.SourceRef), DeclaredFormat: req.DeclaredFormat, ParserOptionsRef: proffer.Ref(req.ParserOptionsRef), SourceContextRef: proffer.Ref(req.SourceContextRef),
		OwnerPersonID: strings.TrimSpace(req.OwnerPersonID), PerspectivePersonID: strings.TrimSpace(req.PerspectivePersonID)}
	workflowID, runID, err := h.workflow.Start(r.Context(), in)
	if err != nil {
		previewError(w, 422, err)
		return
	}
	matterID, courtCaseID := uuid.MustParse(req.MatterID), uuid.MustParse(req.CourtCaseID)
	binding, err := h.store.Create(r.Context(), PreviewBinding{OperatingMode: string(mode), MatterID: &matterID, CourtCaseID: &courtCaseID, RequestID: req.RequestID, SourceRef: in.SourceRef, WorkflowID: workflowID, RunID: runID, ParserOptionsRef: in.ParserOptionsRef})
	if err != nil {
		previewError(w, 503, err)
		return
	}
	previewJSON(w, 201, map[string]string{"preview_handle": binding.Handle})
}

// guardDuplicateImport blocks a start when the same content is already imported
// in this matter, or an import of it is still running (owner spec 2026-10-15:
// "this has already been imported -- view it?"; no second processing run and no
// second copy). Earlier imports whose runs all failed or were cancelled do not
// block: a new attempt is a retry. A run Temporal no longer knows (history
// purged) is over. Any other doubt fails closed. Reports true when the start may
// proceed; otherwise the response has been written.
func (h *PreviewHTTPHandler) guardDuplicateImport(w http.ResponseWriter, r *http.Request, matterID uuid.UUID, sourceRef string) bool {
	finder, ok := h.store.(previewmodel.ImportedContentFinder)
	if !ok {
		return true
	}
	found, err := finder.FindImportedContent(r.Context(), matterID, sourceRef)
	if err != nil {
		previewError(w, http.StatusServiceUnavailable, fmt.Errorf("could not verify whether this content is already imported: %w", err))
		return false
	}
	for _, earlier := range found {
		status := "imported"
		if !earlier.Committed {
			state, err := h.workflow.Operation(r.Context(), earlier.WorkflowID)
			var notFound *serviceerror.NotFound
			switch {
			case errors.As(err, &notFound):
				continue
			case err != nil:
				previewError(w, http.StatusServiceUnavailable, errors.New("could not verify whether an earlier import of this content is still running"))
				return false
			case state.Terminal:
				continue
			}
			status = "in_progress"
		}
		detail := "This content has already been imported."
		if status == "in_progress" {
			detail = "An import of this content is already in progress."
		}
		previewJSON(w, http.StatusConflict, map[string]any{
			"detail": detail,
			"already_imported": map[string]any{
				"status":      status,
				"source_key":  earlier.SourceKey,
				"imported_at": earlier.ImportedAt,
			},
		})
		return false
	}
	return true
}

// snapshot serves source-type-correct artifact availability with authoritative terminal lifecycle.
// Inputs: opaque handle. Outputs: saved result references, exact fingerprint and current control state.
// Effects: read-only store/Temporal calls; choose for Review without equating downstream failure to empty content.
func (h *PreviewHTTPHandler) snapshot(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	binding, bindErr := h.store.Binding(r.Context(), handle)
	if bindErr != nil {
		h.storeError(w, bindErr)
		return
	}
	operation := h.readOperation(r.Context(), binding)
	var results *previewmodel.OperationResults
	var fingerprint *previewmodel.SourceFingerprint
	if store, ok := h.store.(interface {
		ResolveOperationResults(context.Context, string) (previewmodel.OperationResults, error)
		SourceFingerprint(context.Context, previewmodel.Binding) (previewmodel.SourceFingerprint, error)
	}); ok {
		resolved, resolveErr := store.ResolveOperationResults(r.Context(), handle)
		if resolveErr != nil {
			h.storeError(w, resolveErr)
			return
		}
		results = &resolved
		binding.SourceVersionID = resolved.SourceVersionID
		value, fingerprintErr := store.SourceFingerprint(r.Context(), binding)
		if fingerprintErr != nil {
			h.storeError(w, fingerprintErr)
			return
		}
		fingerprint = &value
	}
	snapshot, err := h.store.Snapshot(r.Context(), handle)
	if err != nil {
		if errors.Is(err, ErrPreviewNotReady) {
			state, queryErr := h.workflow.Preview(r.Context(), binding.WorkflowID)
			var assessment *proffer.RepairAssessmentView
			phase := string(operation.Lifecycle)
			if queryErr == nil && !operation.Terminal && operation.Lifecycle != proffer.OperationUnavailable {
				assessment = state.RepairAssessment
				phase = string(state.Phase)
			}
			previewJSON(w, http.StatusOK, struct {
				Results                  *previewmodel.OperationResults  `json:"results,omitempty"`
				Fingerprint              *previewmodel.SourceFingerprint `json:"fingerprint,omitempty"`
				PreviewHandle            string                          `json:"preview_handle"`
				Phase                    string                          `json:"phase"`
				RepairAssessment         *proffer.RepairAssessmentView   `json:"repair_assessment,omitempty"`
				Checkpoints              []proffer.PreviewCheckpoint     `json:"checkpoints,omitempty"`
				HandlerRecommendationRef proffer.Ref                     `json:"handler_recommendation_ref,omitempty"`
				DetectedFormat           string                          `json:"detected_format,omitempty"`
				DetectedFormatRef        proffer.Ref                     `json:"detected_format_ref,omitempty"`
				SignatureRef             proffer.Ref                     `json:"signature_ref,omitempty"`
				RecommendedHandler       *proffer.HandlerCandidate       `json:"recommended_handler,omitempty"`
				AlternativeHandlers      []proffer.HandlerCandidate      `json:"alternative_handlers,omitempty"`
				Lifecycle                proffer.OperationLifecycle      `json:"lifecycle"`
				CurrentStage             proffer.ActivityName            `json:"current_stage,omitempty"`
				ActiveStages             []proffer.ActivityName          `json:"active_stages"`
				Wait                     proffer.OperationWait           `json:"wait,omitempty"`
				Terminal                 bool                            `json:"terminal"`
				CompletedStages          int                             `json:"completed_stage_count"`
			}{results, fingerprint, handle, phase, assessment, state.Checkpoints, state.HandlerRecommendationRef,
				state.DetectedFormat, state.DetectedFormatRef, state.SignatureRef, state.RecommendedHandler, state.AlternativeHandlers,
				operation.Lifecycle,
				operation.CurrentStage, operation.ActiveStages, operation.Wait,
				operation.Terminal, operation.CompletedStageCount})
			return
		}
		h.storeError(w, err)
		return
	}
	if results != nil {
		snapshot.Results = results
	}
	snapshot.Fingerprint = fingerprint
	applyOperationToSnapshot(&snapshot, operation)
	previewJSON(w, 200, snapshot)
}

func (h *PreviewHTTPHandler) operations(w http.ResponseWriter, r *http.Request) {
	limit := 50
	if raw := r.URL.Query().Get("limit"); raw != "" {
		value, err := strconv.Atoi(raw)
		if err != nil || value < 1 || value > maxOperationPage {
			previewError(w, http.StatusUnprocessableEntity, errors.New("limit must be between 1 and 100"))
			return
		}
		limit = value
	}
	status := proffer.OperationLifecycle(strings.TrimSpace(r.URL.Query().Get("status")))
	if status != "" && !validOperationLifecycle(status) {
		previewError(w, http.StatusUnprocessableEntity, errors.New("status is not a recognized operation lifecycle"))
		return
	}
	var cursor *previewmodel.BindingCursor
	if raw := r.URL.Query().Get("cursor"); raw != "" {
		decoded, err := h.decodeOperationCursor(raw)
		if err != nil {
			previewError(w, http.StatusUnprocessableEntity, err)
			return
		}
		cursor = &decoded
	}
	response := OperationListResponse{Items: []OperationSummary{}}
	var lastScanned *previewmodel.BindingCursor
	hasMore := false
	started := time.Now()
	for scanned := 0; len(response.Items) < limit && scanned < maxOperationScan; {
		batchLimit := maxOperationPage
		if status == "" && limit < batchLimit {
			// Unfiltered pages never need more states than they return.
			batchLimit = limit - len(response.Items)
		}
		page, err := h.store.ListBindings(r.Context(), cursor, batchLimit)
		if err != nil {
			previewError(w, http.StatusServiceUnavailable, err)
			return
		}
		if len(page.Bindings) == 0 {
			hasMore = false
			break
		}
		operations := h.readOperations(r.Context(), page.Bindings)
		for index, binding := range page.Bindings {
			scanned++
			coordinate := previewmodel.BindingCursor{CreatedAt: binding.CreatedAt, Handle: binding.Handle}
			lastScanned = &coordinate
			operation := operations[index]
			if status == "" || operation.Lifecycle == status {
				response.Items = append(response.Items, operation)
			}
			if len(response.Items) == limit || scanned == maxOperationScan {
				hasMore = index < len(page.Bindings)-1 || page.HasMore
				break
			}
		}
		if len(response.Items) == limit || scanned == maxOperationScan {
			break
		}
		if !page.HasMore {
			hasMore = false
			break
		}
		last := page.Bindings[len(page.Bindings)-1]
		cursor = &previewmodel.BindingCursor{CreatedAt: last.CreatedAt, Handle: last.Handle}
		hasMore = true
		if time.Since(started) >= operationScanBudget {
			// Partial page: the cursor resumes after the last scanned binding.
			break
		}
	}
	if hasMore && lastScanned != nil {
		encoded := h.encodeOperationCursor(*lastScanned)
		response.NextCursor = &encoded
	}
	previewJSON(w, http.StatusOK, response)
}

func (h *PreviewHTTPHandler) operation(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	binding, err := h.store.Binding(r.Context(), handle)
	if err != nil {
		h.storeError(w, err)
		return
	}
	summary, queriedStages := h.readOperationState(r.Context(), binding)
	stages, err := h.store.OperationStages(r.Context(), handle)
	if err != nil {
		previewError(w, http.StatusServiceUnavailable, err)
		return
	}
	stages = mergeOperationStages(stages, queriedStages)
	previewJSON(w, http.StatusOK, OperationDetail{OperationSummary: summary, Stages: stages})
}

// readOperations resolves a page of bindings concurrently and returns the
// summaries in binding order.
func (h *PreviewHTTPHandler) readOperations(ctx context.Context, bindings []PreviewBinding) []OperationSummary {
	out := make([]OperationSummary, len(bindings))
	slots := make(chan struct{}, operationReadConcurrency)
	var wg sync.WaitGroup
	for index, binding := range bindings {
		wg.Add(1)
		slots <- struct{}{}
		go func(index int, binding PreviewBinding) {
			defer wg.Done()
			defer func() { <-slots }()
			out[index] = h.readOperation(ctx, binding)
		}(index, binding)
	}
	wg.Wait()
	return out
}

func (h *PreviewHTTPHandler) readOperation(ctx context.Context, binding PreviewBinding) OperationSummary {
	summary, _ := h.readOperationState(ctx, binding)
	return summary
}

// readOperationState projects durable lifecycle and explicit mutation eligibility for one binding.
// Inputs: exact operation binding. Outputs: browser-safe identity/status and observed stage receipts.
// Effects: Temporal read; choose for Activity and Review while unavailable state remains unknown.
func (h *PreviewHTTPHandler) readOperationState(ctx context.Context, binding PreviewBinding) (OperationSummary, []proffer.OperationStage) {
	state, err := h.workflow.Operation(ctx, binding.WorkflowID)
	if err != nil || !validOperationLifecycle(state.Lifecycle) {
		state = proffer.OperationState{
			Lifecycle:        proffer.OperationUnavailable,
			ActiveStages:     []proffer.ActivityName{},
			SourceVersionRef: proffer.Ref(binding.SourceVersionID.String()),
			Reason:           "durable workflow state is currently unavailable",
		}
		if binding.SourceVersionID == uuid.Nil {
			state.SourceVersionRef = ""
		}
	}
	if state.ActiveStages == nil {
		state.ActiveStages = []proffer.ActivityName{}
	}
	state.Terminal = operationTerminal(state.Lifecycle, state.Terminal)
	eligible, eligibilityReason := true, ""
	if err := caseidentity.RequireCanonicalWrite(caseidentity.Mode(binding.OperatingMode)); err != nil {
		eligible, eligibilityReason = false, err.Error()
	} else if state.Terminal {
		eligible, eligibilityReason = false, "This operation has finished; its saved artifacts remain inspectable."
	} else if state.Lifecycle == proffer.OperationUnavailable {
		eligible, eligibilityReason = false, "Durable workflow state is unavailable."
	}
	return OperationSummary{
		MutationEligible: eligible, MutationReason: eligibilityReason,
		PreviewHandle: binding.Handle, RequestID: binding.RequestID, SourceRef: binding.SourceRef,
		Service: "proffer", CreatedAt: binding.CreatedAt, Lifecycle: state.Lifecycle,
		CurrentStage: state.CurrentStage, ActiveStages: state.ActiveStages, Wait: state.Wait,
		Terminal: state.Terminal, Reason: state.Reason, SourceVersionRef: state.SourceVersionRef,
		CompletedStageCount: state.CompletedStageCount, MatterID: binding.MatterID, CourtCaseID: binding.CourtCaseID, OperatingMode: binding.OperatingMode,
	}, state.Stages
}

// applyOperationToSnapshot overlays authoritative lifecycle without rewriting a stored preview.
// Inputs: read snapshot and current operation. Outputs: terminal-safe presentation in snapshot.
// Effects: in-memory projection only; choose before rendering stale human decision phases.
func applyOperationToSnapshot(snapshot *PreviewSnapshot, operation OperationSummary) {
	snapshot.Lifecycle = operation.Lifecycle
	snapshot.CurrentStage = operation.CurrentStage
	snapshot.ActiveStages = operation.ActiveStages
	snapshot.Wait = operation.Wait
	snapshot.Terminal = operation.Terminal
	snapshot.CompletedStageCount = operation.CompletedStageCount
	if operation.Terminal || operation.Lifecycle == proffer.OperationUnavailable {
		snapshot.Phase = string(operation.Lifecycle)
		snapshot.Wait = ""
		snapshot.ActiveStages = []proffer.ActivityName{}
		if operation.Reason != "" {
			snapshot.Reason = operation.Reason
		}
	}
}

// operationTerminal treats terminal lifecycle as authoritative even when an old query flag is stale.
// Inputs: lifecycle and durable terminal flag. Outputs: whether further mutations are forbidden.
// Effects: none; use at read and write boundaries before considering a preview phase.
func operationTerminal(lifecycle proffer.OperationLifecycle, terminal bool) bool {
	return terminal || lifecycle == proffer.OperationCompleted || lifecycle == proffer.OperationFailed || lifecycle == proffer.OperationCancelled || lifecycle == proffer.OperationRerunRequired
}

func mergeOperationStages(durable []previewmodel.OperationStage, queried []proffer.OperationStage) []previewmodel.OperationStage {
	seen := make(map[string]bool, len(durable))
	for _, stage := range durable {
		seen[stage.Stage+"\x00"+stage.ReceiptRef] = true
	}
	for _, stage := range queried {
		key := string(stage.Stage) + "\x00" + string(stage.ReceiptRef)
		if seen[key] {
			continue
		}
		durable = append(durable, previewmodel.OperationStage{
			Stage: string(stage.Stage), Status: string(stage.Status), Ref: string(stage.Ref),
			ReceiptRef: string(stage.ReceiptRef), Reason: stage.Reason,
		})
	}
	if durable == nil {
		return []previewmodel.OperationStage{}
	}
	return durable
}

// validOperationLifecycle recognizes existing engine lifecycle values without inventing progress.
// Inputs: queried lifecycle. Outputs: recognition boolean. Effects: none; choose at HTTP boundaries.
func validOperationLifecycle(value proffer.OperationLifecycle) bool {
	switch value {
	case proffer.OperationRunning, proffer.OperationAwaitingRepairDecision,
		proffer.OperationAwaitingPreviewDecision, proffer.OperationCompleted,
		proffer.OperationFailed, proffer.OperationCancelled, proffer.OperationRerunRequired, proffer.OperationUnavailable:
		return true
	default:
		return false
	}
}

func (h *PreviewHTTPHandler) encodeOperationCursor(cursor previewmodel.BindingCursor) string {
	payload := cursor.CreatedAt.UTC().Format(time.RFC3339Nano) + "\n" + cursor.Handle
	mac := hmac.New(sha256.New, h.cursorKey)
	_, _ = mac.Write([]byte("operations\n" + payload))
	return base64.RawURLEncoding.EncodeToString([]byte(payload + "\n" + hex.EncodeToString(mac.Sum(nil))))
}

func (h *PreviewHTTPHandler) decodeOperationCursor(cursor string) (previewmodel.BindingCursor, error) {
	decoded, err := base64.RawURLEncoding.DecodeString(cursor)
	if err != nil || len(decoded) > 1024 {
		return previewmodel.BindingCursor{}, errors.New("operation cursor is malformed")
	}
	parts := strings.Split(string(decoded), "\n")
	if len(parts) != 3 || !previewHandlePattern.MatchString(parts[1]) {
		return previewmodel.BindingCursor{}, errors.New("operation cursor is malformed")
	}
	payload := parts[0] + "\n" + parts[1]
	mac := hmac.New(sha256.New, h.cursorKey)
	_, _ = mac.Write([]byte("operations\n" + payload))
	actual, err := hex.DecodeString(parts[2])
	if err != nil || !hmac.Equal(actual, mac.Sum(nil)) {
		return previewmodel.BindingCursor{}, errors.New("operation cursor signature is invalid")
	}
	createdAt, err := time.Parse(time.RFC3339Nano, parts[0])
	if err != nil {
		return previewmodel.BindingCursor{}, errors.New("operation cursor time is invalid")
	}
	return previewmodel.BindingCursor{CreatedAt: createdAt, Handle: parts[1]}, nil
}

func (h *PreviewHTTPHandler) messages(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	limit := 100
	if raw := r.URL.Query().Get("limit"); raw != "" {
		value, err := strconv.Atoi(raw)
		if err != nil || value < 1 || value > maxPreviewPage {
			previewError(w, 422, errors.New("limit must be between 1 and 250"))
			return
		}
		limit = value
	}
	filter, err := parseMessageFilter(r.URL.Query())
	if err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	// The cursor scope carries a digest of the active filter, so a cursor minted
	// under one filter is rejected under any other instead of silently paging a
	// different result set.
	scope := filter.CursorScope()
	offset := 0
	if raw := r.URL.Query().Get("cursor"); raw != "" {
		value, decodeErr := h.decodeScopedCursor(handle, scope, raw)
		if decodeErr != nil {
			previewError(w, http.StatusUnprocessableEntity, decodeErr)
			return
		}
		offset = value
	}
	var page PreviewPage
	if search, ok := h.store.(previewmodel.MessageSearchStore); ok {
		page, err = search.SearchPage(r.Context(), handle, filter, offset, limit)
	} else if filter.IsZero() {
		// A store without search serves the unfiltered thread and no totals.
		page, err = h.store.Page(r.Context(), handle, offset, limit)
		page.TotalMatches, page.TotalMessages = -1, -1
	} else {
		previewError(w, http.StatusNotImplemented, errors.New("message search is not available from this preview store"))
		return
	}
	if err != nil {
		h.storeError(w, err)
		return
	}
	var next *string
	if page.NextOffset != nil {
		encoded := h.encodeScopedCursor(handle, scope, *page.NextOffset)
		next = &encoded
	}
	// Lists go out as [] never null: the BFF rejects a whole page on a null list.
	if page.Messages == nil {
		page.Messages = []PreviewMessage{}
	}
	if page.Participants == nil {
		page.Participants = []PreviewParticipant{}
	}
	previewJSON(w, 200, struct {
		PreviewHandle string               `json:"preview_handle"`
		Participants  []PreviewParticipant `json:"participants"`
		Messages      []PreviewMessage     `json:"messages"`
		TotalMatches  int64                `json:"total_matches"`
		TotalMessages int64                `json:"total_messages"`
		NextCursor    *string              `json:"next_cursor,omitempty"`
	}{handle, page.Participants, page.Messages, page.TotalMatches, page.TotalMessages, next})
}

func (h *PreviewHTTPHandler) content(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	store, ok := h.store.(PreviewContentStore)
	if !ok {
		previewError(w, http.StatusNotImplemented, errors.New("durable package, record, and chunk preview is not available from this preview store"))
		return
	}
	limit := 100
	if raw := r.URL.Query().Get("limit"); raw != "" {
		value, err := strconv.Atoi(raw)
		if err != nil || value < 1 || value > maxPreviewPage {
			previewError(w, http.StatusUnprocessableEntity, errors.New("limit must be between 1 and 250"))
			return
		}
		limit = value
	}
	recordOffset, chunkOffset := 0, 0
	if raw := r.URL.Query().Get("record_cursor"); raw != "" {
		value, err := h.decodeScopedCursor(handle, "records", raw)
		if err != nil {
			previewError(w, http.StatusUnprocessableEntity, err)
			return
		}
		recordOffset = value
	}
	if raw := r.URL.Query().Get("chunk_cursor"); raw != "" {
		value, err := h.decodeScopedCursor(handle, "chunks", raw)
		if err != nil {
			previewError(w, http.StatusUnprocessableEntity, err)
			return
		}
		chunkOffset = value
	}
	page, err := store.Content(r.Context(), handle, recordOffset, chunkOffset, limit)
	if err != nil {
		h.storeError(w, err)
		return
	}
	var nextRecord, nextChunk *string
	if page.NextRecordOffset != nil {
		encoded := h.encodeScopedCursor(handle, "records", *page.NextRecordOffset)
		nextRecord = &encoded
	}
	if page.NextChunkOffset != nil {
		encoded := h.encodeScopedCursor(handle, "chunks", *page.NextChunkOffset)
		nextChunk = &encoded
	}
	// Lists go out as [] never null: the BFF rejects a whole page on a null list
	// (live 2026-09-20: a source with no attachments and no chunk generation yet
	// made the Review surface show "invalid preview content page" and no data).
	if page.Records == nil {
		page.Records = []previewmodel.Record{}
	}
	if page.Attachments == nil {
		page.Attachments = []previewmodel.PackageAttachment{}
	}
	if page.Chunks == nil {
		page.Chunks = []previewmodel.ContentChunk{}
	}
	if page.Attempt.Receipts == nil {
		page.Attempt.Receipts = []previewmodel.Receipt{}
	}
	previewJSON(w, http.StatusOK, struct {
		PreviewHandle    string                           `json:"preview_handle"`
		Package          previewmodel.Package             `json:"package"`
		Attempt          previewmodel.Attempt             `json:"attempt"`
		AttemptsComplete bool                             `json:"attempts_complete"`
		AttemptsReason   string                           `json:"attempts_reason,omitempty"`
		Records          []previewmodel.Record            `json:"records"`
		Attachments      []previewmodel.PackageAttachment `json:"attachments"`
		ChunkGeneration  *previewmodel.ChunkGeneration    `json:"chunk_generation,omitempty"`
		Chunks           []previewmodel.ContentChunk      `json:"chunks"`
		NextRecordCursor *string                          `json:"next_record_cursor,omitempty"`
		NextChunkCursor  *string                          `json:"next_chunk_cursor,omitempty"`
	}{handle, page.Package, page.Attempt, page.AttemptsComplete, page.AttemptsReason, page.Records,
		page.Attachments, page.ChunkGeneration, page.Chunks, nextRecord, nextChunk})
}

func (h *PreviewHTTPHandler) contentTarget(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	if !previewHandlePattern.MatchString(handle) {
		previewError(w, http.StatusUnprocessableEntity, errors.New("preview handle is invalid"))
		return
	}
	scope, targetID := r.URL.Query().Get("scope"), r.URL.Query().Get("target_id")
	if (scope != "record" && scope != "chunk") || targetID == "" || len(targetID) > 512 {
		previewError(w, http.StatusUnprocessableEntity, errors.New("content target is invalid or unsupported"))
		return
	}
	store, ok := h.store.(PreviewContentTargetStore)
	if !ok {
		previewError(w, http.StatusNotImplemented, errors.New("exact content target lookup is unavailable"))
		return
	}
	attemptID, found, err := store.ContentTarget(r.Context(), handle, scope, targetID)
	if err != nil {
		if errors.Is(err, ErrPreviewNotFound) || errors.Is(err, ErrPreviewNotReady) {
			h.storeError(w, err)
		} else {
			previewError(w, http.StatusServiceUnavailable, errors.New("exact preview content target is unavailable"))
		}
		return
	}
	previewJSON(w, http.StatusOK, struct {
		PreviewHandle string `json:"preview_handle"`
		AttemptID     string `json:"attempt_id"`
		Found         bool   `json:"found"`
	}{handle, attemptID, found})
}

type previewDecisionRequest struct {
	Approved bool   `json:"approved"`
	Reason   string `json:"reason"`
}

// decide records an authenticated decision only for a published, approvable preview at its live gate.
// Inputs: exact handle, bounded decision and actor. Outputs: decision status or prerequisite refusal.
// Effects: decision receipt and Temporal signal after auth/lifecycle checks; upstream artifacts alone never authorize it.
func (h *PreviewHTTPHandler) decide(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	var req previewDecisionRequest
	if err := decodePreviewJSON(w, r, &req); err != nil {
		previewError(w, 400, err)
		return
	}
	actor, _, err := authenticatedActor(r)
	if err != nil {
		previewError(w, http.StatusUnauthorized, err)
		return
	}
	if len(req.Reason) > maxReasonBytes || (!req.Approved && strings.TrimSpace(req.Reason) == "") {
		previewError(w, 422, errors.New("rejection requires a bounded reason"))
		return
	}
	binding, err := h.store.Binding(r.Context(), handle)
	if err != nil {
		h.storeError(w, err)
		return
	}
	if snapshot, err := h.store.Snapshot(r.Context(), handle); err != nil {
		h.storeError(w, err)
		return
	} else if !previewmodel.ValidDigest(snapshot.PreviewDigest) {
		previewError(w, http.StatusConflict, errors.New("persisted artifacts are readable but no approvable preview has been published"))
		return
	}
	state, err := h.workflow.Preview(r.Context(), binding.WorkflowID)
	if err != nil {
		previewError(w, 422, err)
		return
	}
	if state.Phase != proffer.PhaseAwaitingDecision && state.Phase != proffer.PhaseRejected {
		previewError(w, 409, errors.New("workflow is not awaiting a preview decision"))
		return
	}
	selection, options := state.SelectRef, state.ParserOptionsRef
	decision := proffer.PreviewDecision{Approved: req.Approved, Reason: req.Reason, Decider: actor}
	if state.Phase == proffer.PhaseRejected && req.Approved && state.PreviewHandle == "" {
		if selection == binding.SelectionRef && options == binding.ParserOptionsRef {
			previewError(w, http.StatusConflict, errors.New("approval after rejection requires changed repair selection or options refs"))
			return
		}
		decision.RepairedSelectionRef = selection
		decision.RepairedParserOptionsRef = options
	}
	if err := h.store.RecordDecision(r.Context(), handle, req.Approved, req.Reason, actor, selection, options); err != nil {
		previewError(w, 503, err)
		return
	}
	if err := h.workflow.Decide(r.Context(), binding.WorkflowID, decision); err != nil {
		previewError(w, 422, err)
		return
	}
	status := "rejected"
	if req.Approved {
		status = "approved"
	}
	previewJSON(w, 200, map[string]string{"preview_handle": handle, "status": status})
}

type cancelRunRequest struct {
	Reason string `json:"reason"`
}

// cancel ends one run through Temporal's own cancellation (D05-C06). The
// actor and reason ride into the run's history as the cancel_request Signal,
// the append-only control receipt; nothing here edits a stored row.
// Byline: Claude Code · Opus 5.5 · 2026-09-28
func (h *PreviewHTTPHandler) cancel(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	var req cancelRunRequest
	if err := decodePreviewJSON(w, r, &req); err != nil {
		previewError(w, 400, err)
		return
	}
	subjectUID, username, err := authenticatedActor(r)
	if err != nil {
		previewError(w, http.StatusUnauthorized, err)
		return
	}
	reason := strings.TrimSpace(req.Reason)
	if reason == "" || len(req.Reason) > maxReasonBytes {
		previewError(w, 422, errors.New("cancelling a run requires a bounded reason"))
		return
	}
	binding, err := h.store.Binding(r.Context(), handle)
	if err != nil {
		h.storeError(w, err)
		return
	}
	state, err := h.workflow.Operation(r.Context(), binding.WorkflowID)
	if err != nil {
		previewError(w, http.StatusServiceUnavailable, errors.New("durable workflow state is currently unavailable"))
		return
	}
	if state.Terminal {
		previewError(w, http.StatusConflict, fmt.Errorf("the run has already finished (%s)", state.Lifecycle))
		return
	}
	request := proffer.CancelRequest{
		ActorSubjectUID: subjectUID, ActorUsername: username, Reason: reason, RequestedAt: time.Now().UTC(),
	}
	if err := h.workflow.Cancel(r.Context(), binding.WorkflowID, request); err != nil {
		previewError(w, http.StatusBadGateway, err)
		return
	}
	previewJSON(w, http.StatusAccepted, map[string]string{"preview_handle": handle, "status": "cancel_requested"})
}

type repairDecisionRequest struct {
	Approved    bool           `json:"approved"`
	ApplyRepair bool           `json:"apply_repair"`
	ToolID      string         `json:"tool_id"`
	ToolPayload map[string]any `json:"tool_payload"`
}

func (h *PreviewHTTPHandler) decideRepair(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	var req repairDecisionRequest
	if err := decodePreviewJSON(w, r, &req); err != nil {
		previewError(w, http.StatusBadRequest, err)
		return
	}
	actor, _, err := authenticatedActor(r)
	if err != nil {
		previewError(w, http.StatusUnauthorized, err)
		return
	}
	idempotencyKey := strings.TrimSpace(r.Header.Get("Idempotency-Key"))
	if idempotencyKey == "" || len(idempotencyKey) > 256 {
		previewError(w, http.StatusBadRequest, errors.New("bounded Idempotency-Key is required"))
		return
	}
	binding, err := h.store.Binding(r.Context(), handle)
	if err != nil {
		h.storeError(w, err)
		return
	}
	state, err := h.workflow.Preview(r.Context(), binding.WorkflowID)
	if err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	if state.Phase != proffer.PhaseAwaitingRepairDecision || state.SourceVersionRef == "" || state.RepairAssessmentRef == "" {
		previewError(w, http.StatusConflict, errors.New("workflow is not awaiting an identified repair decision"))
		return
	}
	decisionRef, err := h.repairs.PersistRepairDecision(r.Context(), proffer.RepairDecisionSpec{
		SourceVersionRef: state.SourceVersionRef, AssessmentRef: state.RepairAssessmentRef,
		ActorRef: proffer.Ref(actor), Approved: req.Approved, ApplyRepair: req.ApplyRepair,
		ToolID: strings.TrimSpace(req.ToolID), ToolPayload: nonNilPayload(req.ToolPayload),
		IdempotencyKey: "proffer:" + handle + ":" + idempotencyKey,
	})
	if err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	if err := h.workflow.DecideRepair(r.Context(), binding.WorkflowID, proffer.RepairDecision{DecisionRef: decisionRef}); err != nil {
		previewError(w, http.StatusServiceUnavailable, err)
		return
	}
	previewJSON(w, http.StatusOK, map[string]string{"preview_handle": handle, "decision_ref": string(decisionRef), "status": "signaled"})
}

type handlerSelectionRequest struct {
	CompatibilityRef proffer.Ref `json:"compatibility_ref"`
}

func (h *PreviewHTTPHandler) decideHandler(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	var req handlerSelectionRequest
	if err := decodePreviewJSON(w, r, &req); err != nil {
		previewError(w, http.StatusBadRequest, err)
		return
	}
	actor, _, err := authenticatedActor(r)
	if err != nil {
		previewError(w, http.StatusUnauthorized, err)
		return
	}
	if _, err := uuid.Parse(string(req.CompatibilityRef)); err != nil {
		previewError(w, http.StatusUnprocessableEntity, errors.New("compatibility_ref must be a UUID"))
		return
	}
	idempotencyKey := strings.TrimSpace(r.Header.Get("Idempotency-Key"))
	if idempotencyKey == "" || len(idempotencyKey) > 256 {
		previewError(w, http.StatusBadRequest, errors.New("bounded Idempotency-Key is required"))
		return
	}
	binding, err := h.store.Binding(r.Context(), handle)
	if err != nil {
		h.storeError(w, err)
		return
	}
	state, err := h.workflow.Preview(r.Context(), binding.WorkflowID)
	if err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	if state.Phase != proffer.PhaseAwaitingHandlerSelection || state.SourceVersionRef == "" || state.HandlerRecommendationRef == "" || state.RecommendedHandler == nil {
		previewError(w, http.StatusConflict, errors.New("workflow is not awaiting an identified handler selection"))
		return
	}
	candidates := append([]proffer.HandlerCandidate{*state.RecommendedHandler}, state.AlternativeHandlers...)
	matched := false
	for _, candidate := range candidates {
		if candidate.CompatibilityRef == req.CompatibilityRef {
			matched = true
			break
		}
	}
	if !matched {
		previewError(w, http.StatusConflict, errors.New("compatibility_ref is not in the preview recommendation"))
		return
	}
	decisionRef, err := h.handlerDecisions.PersistHandlerSelectionDecision(
		r.Context(), state.SourceVersionRef, state.HandlerRecommendationRef, proffer.Ref(actor), req.CompatibilityRef,
		"proffer:"+handle+":"+idempotencyKey,
	)
	if err != nil {
		previewError(w, http.StatusUnprocessableEntity, err)
		return
	}
	if err := h.workflow.DecideHandler(r.Context(), binding.WorkflowID, proffer.HandlerSelectionDecision{DecisionRef: decisionRef}); err != nil {
		previewError(w, http.StatusServiceUnavailable, err)
		return
	}
	previewJSON(w, http.StatusOK, map[string]string{"preview_handle": handle, "decision_ref": string(decisionRef), "status": "signaled"})
}

func authenticatedActor(r *http.Request) (subjectUID, username string, err error) {
	subjectUID = strings.TrimSpace(r.Header.Get("X-authentik-uid"))
	username = strings.TrimSpace(r.Header.Get("X-authentik-username"))
	if subjectUID == "" || username == "" || len(subjectUID) > 512 || len(username) > 512 || strings.ContainsAny(subjectUID+username, "\x00\r\n") {
		return "", "", errors.New("Authentik actor headers are required")
	}
	return subjectUID, username, nil
}

func (h *PreviewHTTPHandler) events(w http.ResponseWriter, r *http.Request) {
	handle := r.PathValue("preview_handle")
	after := int64(-1)
	if raw := r.Header.Get("Last-Event-ID"); raw != "" {
		value, err := strconv.ParseInt(raw, 10, 64)
		if err != nil || value < 0 {
			previewError(w, 422, errors.New("Last-Event-ID must be a non-negative integer"))
			return
		}
		after = value
	}
	events, err := h.store.EventsAfter(r.Context(), handle, after)
	if err != nil {
		h.storeError(w, err)
		return
	}
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-store")
	for _, event := range events {
		payload, _ := json.Marshal(event)
		_, _ = fmt.Fprintf(w, "id: %d\nevent: proffer.preview\ndata: %s\n\n", event.EventID, payload)
	}
}

func (h *PreviewHTTPHandler) encodeCursor(handle string, offset int) string {
	payload := fmt.Sprintf("%s:%d", handle, offset)
	mac := hmac.New(sha256.New, h.cursorKey)
	_, _ = mac.Write([]byte(payload))
	return base64.RawURLEncoding.EncodeToString([]byte(payload + ":" + hex.EncodeToString(mac.Sum(nil))))
}

func (h *PreviewHTTPHandler) decodeCursor(handle, cursor string) (int, error) {
	decoded, err := base64.RawURLEncoding.DecodeString(cursor)
	if err != nil || len(decoded) > 512 {
		return 0, errors.New("cursor is malformed")
	}
	parts := strings.Split(string(decoded), ":")
	if len(parts) != 3 || parts[0] != handle {
		return 0, errors.New("cursor does not belong to this preview")
	}
	payload := parts[0] + ":" + parts[1]
	mac := hmac.New(sha256.New, h.cursorKey)
	_, _ = mac.Write([]byte(payload))
	actual, err := hex.DecodeString(parts[2])
	if err != nil || !hmac.Equal(actual, mac.Sum(nil)) {
		return 0, errors.New("cursor signature is invalid")
	}
	offset, err := strconv.Atoi(parts[1])
	if err != nil || offset < 0 {
		return 0, errors.New("cursor offset is invalid")
	}
	return offset, nil
}

func (h *PreviewHTTPHandler) encodeScopedCursor(handle, scope string, offset int) string {
	payload := fmt.Sprintf("%s:%s:%d", handle, scope, offset)
	mac := hmac.New(sha256.New, h.cursorKey)
	_, _ = mac.Write([]byte(payload))
	return base64.RawURLEncoding.EncodeToString([]byte(payload + ":" + hex.EncodeToString(mac.Sum(nil))))
}

func (h *PreviewHTTPHandler) decodeScopedCursor(handle, scope, cursor string) (int, error) {
	decoded, err := base64.RawURLEncoding.DecodeString(cursor)
	if err != nil || len(decoded) > 512 {
		return 0, errors.New("cursor is malformed")
	}
	parts := strings.Split(string(decoded), ":")
	if len(parts) != 4 || parts[0] != handle || parts[1] != scope {
		return 0, errors.New("cursor does not belong to this preview surface")
	}
	payload := strings.Join(parts[:3], ":")
	mac := hmac.New(sha256.New, h.cursorKey)
	_, _ = mac.Write([]byte(payload))
	actual, err := hex.DecodeString(parts[3])
	if err != nil || !hmac.Equal(actual, mac.Sum(nil)) {
		return 0, errors.New("cursor signature is invalid")
	}
	offset, err := strconv.Atoi(parts[2])
	if err != nil || offset < 0 {
		return 0, errors.New("cursor offset is invalid")
	}
	return offset, nil
}

func (h *PreviewHTTPHandler) storeError(w http.ResponseWriter, err error) {
	switch {
	case errors.Is(err, ErrPreviewNotFound):
		previewError(w, 404, err)
	case errors.Is(err, ErrPreviewNotReady):
		previewError(w, 409, err)
	case errors.Is(err, ErrPreviewEventGap):
		previewError(w, 409, err)
	default:
		previewError(w, 503, err)
	}
}

func decodePreviewJSON(w http.ResponseWriter, r *http.Request, dest any) error {
	decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxPreviewRequestBytes))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(dest); err != nil {
		return err
	}
	var trailing any
	if err := decoder.Decode(&trailing); !errors.Is(err, io.EOF) {
		if err == nil {
			return errors.New("request must contain exactly one JSON object")
		}
		return err
	}
	return nil
}

// nonNilPayload guarantees a use-original decision persists `{}` rather than
// `null`: encoding/json renders a nil map as null, which violates
// context.repair_decision_check (live 2026-09-05, first decision on
// rehearsal-20260905-r2e-1788612588 returned 422 until tool_payload was sent
// explicitly as {}).
func nonNilPayload(payload map[string]any) map[string]any {
	if payload == nil {
		return map[string]any{}
	}
	return payload
}

func previewJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(value)
}
func previewError(w http.ResponseWriter, status int, err error) {
	previewJSON(w, status, map[string]string{"detail": err.Error()})
}
