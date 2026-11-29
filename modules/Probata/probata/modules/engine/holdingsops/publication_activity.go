// Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-29.
package holdingsops

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
)

const PublicationPageSize = 32

// PublicationOperationRef is internal durable identity, never producer authority input.
type PublicationOperationRef struct {
	OperationID string `json:"operation_id"`
	Fingerprint string `json:"fingerprint"`
	Scope       Scope  `json:"scope"`
}
type PublicationEventRef struct {
	Operation   PublicationOperationRef `json:"operation"`
	Sequence    int64                   `json:"event_sequence"`
	EventDigest string                  `json:"event_digest"`
}
type PublicationScanRequest struct {
	Operation     PublicationOperationRef `json:"operation"`
	AfterSequence int64                   `json:"after_sequence"`
}
type PublicationPage struct {
	Events            []PublicationEventRef `json:"events"`
	ThroughSequence   int64                 `json:"through_sequence"`
	LastEventSequence int64                 `json:"last_event_sequence"`
}

// PublicationBinding joins already-configured owner/producer/root authority with
// its dedicated writer client. The registry is built only by trusted composition.
type PublicationBinding struct {
	Service   *Service
	Publisher PublicationPhaseClient
}
type PublicationWorker struct{ bindings map[Scope]PublicationBinding }

// NewPublicationWorker reuses existing Services/pools; it opens no connection.
func NewPublicationWorker(bindings []PublicationBinding) (*PublicationWorker, error) {
	if len(bindings) == 0 || len(bindings) > 256 {
		return nil, ErrScope
	}
	w := &PublicationWorker{bindings: map[Scope]PublicationBinding{}}
	for _, binding := range bindings {
		if binding.Service == nil || binding.Publisher == nil {
			return nil, ErrUnavailable
		}
		scope := binding.Service.authority.scope
		if scope.Owner == "" || scope.Producer == "" {
			return nil, ErrScope
		}
		if _, exists := w.bindings[scope]; exists {
			return nil, ErrConflict
		}
		w.bindings[scope] = binding
	}
	return w, nil
}
func validPublicationOperation(ref PublicationOperationRef) bool {
	return validReference(ref.OperationID, ref.Fingerprint) && validText(ref.Scope.Owner, 1024) && validText(ref.Scope.Producer, 128)
}
func (w *PublicationWorker) binding(scope Scope) (PublicationBinding, error) {
	if w == nil {
		return PublicationBinding{}, ErrUnavailable
	}
	binding, found := w.bindings[scope]
	if !found {
		return PublicationBinding{}, ErrScope
	}
	return binding, nil
}
func (w *PublicationWorker) readOperation(ctx context.Context, ref PublicationOperationRef) (Operation, PublicationBinding, error) {
	if !validPublicationOperation(ref) {
		return Operation{}, PublicationBinding{}, ErrInvalid
	}
	binding, e := w.binding(ref.Scope)
	if e != nil {
		return Operation{}, binding, e
	}
	op, e := binding.Service.Read(ctx, ref.OperationID)
	if e != nil {
		return Operation{}, binding, e
	}
	if op.Scope != ref.Scope || op.Fingerprint != ref.Fingerprint {
		return Operation{}, binding, ErrConflict
	}
	return op, binding, nil
}

// Scan reads a bounded committed-event page and returns references only.
// Already-projected events advance the cursor without repeating any ELT phase.
func (w *PublicationWorker) Scan(ctx context.Context, in PublicationScanRequest) (PublicationPage, error) {
	if in.AfterSequence < 0 {
		return PublicationPage{}, ErrInvalid
	}
	_, binding, e := w.readOperation(ctx, in.Operation)
	if e != nil {
		return PublicationPage{}, e
	}
	events, e := binding.Service.Events(ctx, in.Operation.OperationID, in.AfterSequence, PublicationPageSize)
	if e != nil {
		return PublicationPage{}, e
	}
	// Read the operation after the page, as the event and operation snapshots are independent.
	op, _, e := w.readOperation(ctx, in.Operation)
	if e != nil {
		return PublicationPage{}, e
	}
	page := PublicationPage{Events: []PublicationEventRef{}, ThroughSequence: in.AfterSequence, LastEventSequence: op.LastEventSequence}
	if page.ThroughSequence > page.LastEventSequence {
		return PublicationPage{}, ErrConflict
	}
	for _, event := range events {
		if event.OperationID != op.OperationID || event.Fingerprint != op.Fingerprint ||
			event.Event.Sequence != page.ThroughSequence+1 || event.Event.Sequence > op.LastEventSequence {
			return PublicationPage{}, ErrUnavailable
		}
		digest, e := HashJSON(event.Event)
		if e != nil || digest != event.EventDigest {
			return PublicationPage{}, ErrConflict
		}
		page.ThroughSequence = event.Event.Sequence
		if event.Publication.Projection == nil {
			page.Events = append(page.Events, PublicationEventRef{Operation: in.Operation, Sequence: event.Event.Sequence, EventDigest: event.EventDigest})
		}
	}
	if len(events) == 0 && in.AfterSequence < op.LastEventSequence {
		return PublicationPage{}, ErrUnavailable
	}
	return page, nil
}

func (w *PublicationWorker) committed(ctx context.Context, ref PublicationEventRef) (Operation, RecordedEvent, PublicationBinding, error) {
	if ref.Sequence < 1 || !hashPattern.MatchString(ref.EventDigest) {
		return Operation{}, RecordedEvent{}, PublicationBinding{}, ErrInvalid
	}
	op, binding, e := w.readOperation(ctx, ref.Operation)
	if e != nil {
		return op, RecordedEvent{}, binding, e
	}
	events, e := binding.Service.Events(ctx, op.OperationID, ref.Sequence-1, 1)
	if e != nil {
		return op, RecordedEvent{}, binding, e
	}
	if len(events) != 1 || events[0].Event.Sequence != ref.Sequence {
		return op, RecordedEvent{}, binding, ErrNotFound
	}
	event := events[0]
	digest, e := HashJSON(event.Event)
	if e != nil || event.OperationID != op.OperationID || event.Fingerprint != op.Fingerprint ||
		event.EventDigest != ref.EventDigest || digest != ref.EventDigest {
		return op, RecordedEvent{}, binding, ErrConflict
	}
	return op, event, binding, nil
}
func publicationEventRef(ref PublicationEventRef) EventRef {
	return EventRef{OperationID: ref.Operation.OperationID, Sequence: ref.Sequence, EventDigest: ref.EventDigest}
}

// Normalize loads a committed event, calls only normalization, then freezes that
// response independently. Saved normalization wins over a lost Activity response.
func (w *PublicationWorker) Normalize(ctx context.Context, ref PublicationEventRef) (PublicationEventRef, error) {
	op, event, binding, e := w.committed(ctx, ref)
	if e != nil {
		return ref, e
	}
	if event.Publication.Normalization != nil {
		return ref, nil
	}
	raw, e := json.Marshal(event.Event)
	if e != nil || len(raw) > MaxPayload {
		return ref, ErrInvalid
	}
	sum := sha256.Sum256(raw)
	if hex.EncodeToString(sum[:]) != ref.EventDigest {
		return ref, ErrConflict
	}
	normalized, e := binding.Publisher.Normalize(ctx, PublicationNormalizeRequest{
		OperationID: op.OperationID, Fingerprint: op.Fingerprint, Action: op.Intent.Action,
		EventDigest: ref.EventDigest, EventJSON: string(raw),
	})
	if e != nil {
		return ref, e
	}
	_, e = binding.Service.SaveNormalization(ctx, publicationEventRef(ref), event.Publication.Revision, normalized)
	return ref, e
}

// Import loads the frozen normalization and independently commits its importer
// receipt. A repeated HTTP import is an existing importer replay, never a provider action.
func (w *PublicationWorker) Import(ctx context.Context, ref PublicationEventRef) (PublicationEventRef, error) {
	_, event, binding, e := w.committed(ctx, ref)
	if e != nil {
		return ref, e
	}
	if event.Publication.Import != nil {
		return ref, nil
	}
	if event.Publication.Normalization == nil {
		return ref, ErrConflict
	}
	receipt, e := binding.Publisher.Import(ctx, PublicationImportRequest{
		OperationID: ref.Operation.OperationID, EventSequence: ref.Sequence, EventDigest: ref.EventDigest,
		Normalization: *event.Publication.Normalization,
	})
	if e != nil {
		return ref, e
	}
	_, e = binding.Service.SaveImport(ctx, publicationEventRef(ref), event.Publication.Revision, receipt)
	return ref, e
}

// Project publishes only an imported exact normalization and saves its separate
// latest/superseded receipt. This method never calls a provider or starts an index job.
func (w *PublicationWorker) Project(ctx context.Context, ref PublicationEventRef) (PublicationEventRef, error) {
	_, event, binding, e := w.committed(ctx, ref)
	if e != nil {
		return ref, e
	}
	if event.Publication.Projection != nil {
		return ref, nil
	}
	if event.Publication.Normalization == nil || event.Publication.Import == nil {
		return ref, ErrConflict
	}
	receipt, e := binding.Publisher.Project(ctx, PublicationProjectRequest{
		PublicationImportRequest: PublicationImportRequest{
			OperationID: ref.Operation.OperationID, EventSequence: ref.Sequence, EventDigest: ref.EventDigest,
			Normalization: *event.Publication.Normalization,
		},
		ImportReceipt: *event.Publication.Import,
	})
	if e != nil {
		return ref, e
	}
	_, e = binding.Service.SaveProjection(ctx, publicationEventRef(ref), event.Publication.Revision, receipt)
	return ref, e
}
