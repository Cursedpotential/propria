package holdingsops

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"time"

	"github.com/google/uuid"
)

// Service separates trusted producer authority and pure state transitions from persistence.
// It never calls a provider, starts a workflow, opens a database or applies a migration.
type Service struct {
	store     Store
	authority Authority
	now       func() time.Time
}

func NewService(store Store, authority Authority, clock func() time.Time) (*Service, error) {
	if store == nil || authority.scope.Owner == "" || len(authority.roots) == 0 {
		return nil, ErrScope
	}
	if clock == nil {
		clock = time.Now
	}
	return &Service{store: store, authority: authority, now: clock}, nil
}
func (s *Service) admit(op Operation) error {
	if op.Scope != s.authority.scope {
		return ErrNotFound
	}
	if !validReference(op.OperationID, op.Fingerprint) || op.Revision < 1 || len(op.Steps) != len(op.Intent.Steps) || op.ActiveStep < -1 || op.ActiveStep >= len(op.Steps) {
		return ErrUnavailable
	}
	for i, step := range op.Steps {
		if step.StepID != op.Intent.Steps[i].StepID {
			return ErrUnavailable
		}
	}
	return op.Intent.validate(s.authority)
}

// Reserve commits an immutable request before a caller can claim a physical effect.
func (s *Service) Reserve(ctx context.Context, intent Intent) (Operation, error) {
	if e := intent.validate(s.authority); e != nil {
		return Operation{}, e
	}
	intent, e := copyValue(intent)
	if e != nil {
		return Operation{}, e
	}
	fp, e := HashJSON(struct {
		Version string
		Scope   Scope
		Intent  Intent
	}{ContractVersion, s.authority.scope, intent})
	if e != nil {
		return Operation{}, e
	}
	id, e := uuid.NewRandom()
	if e != nil {
		return Operation{}, ErrUnavailable
	}
	now := s.now().UTC()
	op := Operation{OperationID: id.String(), Scope: s.authority.scope, Fingerprint: fp, Intent: intent,
		Revision: 1, EffectState: "reserved", ActiveStep: -1, CreatedAt: now, UpdatedAt: now}
	for _, step := range intent.Steps {
		op.Steps = append(op.Steps, StepProgress{StepID: step.StepID})
	}
	return s.store.Reserve(ctx, op)
}
func (s *Service) Read(ctx context.Context, id string) (Operation, error) {
	if !validUUID(id) {
		return Operation{}, ErrInvalid
	}
	op, e := s.store.Read(ctx, s.authority.scope, id)
	if e != nil {
		return Operation{}, e
	}
	if e = s.admit(op); e != nil {
		return Operation{}, e
	}
	return op, nil
}

// ReadByClient recovers a committed reservation before a producer rebuilds mutable provider pins.
// It returns no effect permission and preserves the existing owner/producer scope.
func (s *Service) ReadByClient(ctx context.Context, clientOperationID string) (Operation, error) {
	if !validUUID(clientOperationID) {
		return Operation{}, ErrInvalid
	}
	op, e := s.store.ReadByClient(ctx, s.authority.scope, clientOperationID)
	if e != nil {
		return Operation{}, e
	}
	if e = s.admit(op); e != nil {
		return Operation{}, e
	}
	if op.Intent.ClientOperationID != clientOperationID {
		return Operation{}, ErrUnavailable
	}
	return op, nil
}

type ClaimRequest struct {
	OperationID      string `json:"operation_id"`
	Fingerprint      string `json:"fingerprint"`
	ExpectedRevision int64  `json:"expected_revision"`
	StepID           string `json:"step_id"`
}
type ClaimResult struct {
	Operation       Operation `json:"operation"`
	DispatchAllowed bool      `json:"dispatch_allowed"`
}

func validReference(id, fp string) bool { return validUUID(id) && hashPattern.MatchString(fp) }

// Claim grants dispatch only for a newly committed step claim. Replays return no permission.
// Next-step admission runs under the same row lock as the persisted checkpoint read.
func (s *Service) Claim(ctx context.Context, in ClaimRequest) (ClaimResult, error) {
	if !validReference(in.OperationID, in.Fingerprint) || in.ExpectedRevision < 1 {
		return ClaimResult{}, ErrInvalid
	}
	granted := false
	op, e := s.store.Mutate(ctx, s.authority.scope, in.OperationID, func(op Operation) (Operation, []RecordedEvent, error) {
		if e := s.admit(op); e != nil {
			return op, nil, e
		}
		if op.Fingerprint != in.Fingerprint {
			return op, nil, ErrConflict
		}
		index := -1
		for i, step := range op.Intent.Steps {
			if step.StepID == in.StepID {
				index = i
				break
			}
		}
		if index < 0 {
			return op, nil, ErrInvalid
		}
		if op.ActiveStep == index && op.Steps[index].Claimed {
			return op, nil, nil
		}
		if op.Revision != in.ExpectedRevision || (op.EffectState != "reserved" && op.EffectState != "in_flight") {
			return op, nil, ErrConflict
		}
		if index != op.ActiveStep+1 {
			return op, nil, ErrConflict
		}
		for i := 0; i < index; i++ {
			if !op.Steps[i].Complete || op.Steps[i].VerifiedResultCount != op.Intent.Steps[i].ExpectedMembers {
				return op, nil, ErrConflict
			}
		}
		step := op.Intent.Steps[index]
		if op.Intent.Action == "move" && step.Target == "source" && destructive(step.EffectMode) {
			copied := false
			for i := 0; i < index; i++ {
				p := op.Intent.Steps[i]
				if p.Target == "destination" && (p.EffectMode == "b2_copy_new_version" || p.EffectMode == "gdrive_copy") && op.Steps[i].Complete && op.Steps[i].VerifiedResultCount == p.ExpectedMembers {
					copied = true
				}
			}
			if !copied {
				return op, nil, ErrConflict
			}
		}
		if op.AttemptID == "" {
			id, e := uuid.NewRandom()
			if e != nil {
				return op, nil, ErrUnavailable
			}
			op.AttemptID = id.String()
		}
		op.ActiveStep = index
		op.CompletionDigest = ""
		op.OutcomeEvidenceRef = ""
		op.Steps[index].Claimed = true
		op.EffectState = "in_flight"
		op.Revision++
		op.UpdatedAt = s.now().UTC()
		op.DispatchPending = true
		granted = true
		return op, nil, nil
	})
	if e != nil {
		return ClaimResult{}, e
	} // A commit error never releases dispatch permission.
	return ClaimResult{Operation: op, DispatchAllowed: granted}, nil
}

type CheckpointRequest struct {
	OperationID      string   `json:"operation_id"`
	Fingerprint      string   `json:"fingerprint"`
	AttemptID        string   `json:"attempt_id"`
	ExpectedRevision int64    `json:"expected_revision"`
	StepID           string   `json:"step_id"`
	Events           []Event  `json:"events"`
	Coverage         Coverage `json:"coverage"`
}

func coverageValid(c Coverage, step EffectStep) bool {
	if c.Scope != step.CoverageScope || c.ManifestDigest != step.ManifestDigest || c.ExpectedMembers != step.ExpectedMembers || c.VerifiedMembers < 0 || c.VerifiedMembers > c.ExpectedMembers {
		return false
	}
	if c.Scope == "single_object" && c.ExpectedMembers != 1 {
		return false
	}
	return !c.Complete || c.VerifiedMembers == c.ExpectedMembers
}
func expectedObject(intent Intent, object ProviderObject, recursive bool) bool {
	candidates := []*ProviderObject{intent.Source}
	if intent.Destination != nil {
		candidates = append(candidates, intent.Destination.Expected.Object)
	}
	for _, pin := range candidates {
		if pin == nil {
			continue
		}
		if samePin(*pin, object) && sameRef(pin.RecordedRef, object.RecordedRef) && compatibleByteMetadata(*pin, object) {
			return true
		}
		if recursive && pin.Root == object.Root && pin.Kind == "directory" && under(object.Locator, pin.Locator) && object.Locator != pin.Locator && object.RecordedRef == nil {
			return true
		}
	}
	return false
}
func target(step EffectStep, intent Intent) (Root, string) {
	if step.Target == "source" {
		return intent.Source.Root, intent.Source.Locator
	}
	return intent.Destination.Root, intent.Destination.Locator
}
func identityEqual(a, b ProviderObject) bool { return a.Root == b.Root && a.NativeID == b.NativeID }
func transferPinMatches(pin TransferPin, object ProviderObject) bool {
	return pin.Root == object.Root && pin.NativeID == object.NativeID && pin.Version == object.Version && pin.VersionSource == object.VersionSource && pin.Locator == object.Locator
}
func verifiedSHA256(object ProviderObject, expected string) bool {
	for _, d := range object.Digests {
		if d.Algorithm == "sha256" && d.Value == expected && d.Scope == "full" && d.Verified {
			return true
		}
	}
	return false
}
func validTransferProof(event Event, step EffectStep) bool {
	p := event.TransferProof
	if p == nil || event.Before == nil || event.After == nil || !p.WholeObject ||
		!transferPinMatches(p.Source, *event.Before) || !transferPinMatches(p.Destination, *event.After) ||
		!validText(p.RequestRef, 2048) || !validText(p.ReceiptRef, 2048) || p.ReceiptRef != event.ProviderReceipt.EvidenceRef ||
		!validText(p.SourceReadRef, 2048) || !validText(p.DestinationReadRef, 2048) ||
		!exactReadableBytes(*event.Before) || !exactReadableBytes(*event.After) {
		return false
	}
	if p.SourceInputBasis != "exact_version_input" && p.SourceInputBasis != "content_equivalence" {
		return false
	}
	if step.RequiredSourceInputBasis == "exact_version_input" && p.SourceInputBasis != "exact_version_input" {
		return false
	}
	switch p.Mechanism {
	case "b2_copy_file", "b2_copy_part_finish_large_file":
		// C must bind the immutable source ID in the authenticated request(s) and
		// validate whole ordered ranges/finish receipts for a large copy. Account
		// registry labels are not evidence of the native authorization account.
		if step.EffectMode != "b2_copy_new_version" || p.Source.Provider != "b2" || p.Destination.Provider != "b2" ||
			p.SourceInputBasis != "exact_version_input" {
			return false
		}
	case "gdrive_files_copy":
		// files.copy takes a live file ID, not an exact selected revision. Even
		// matching full-byte proofs cannot upgrade its input provenance.
		if step.EffectMode != "gdrive_copy" || p.Source.Provider != "gdrive" || p.Destination.Provider != "gdrive" ||
			p.SourceInputBasis != "content_equivalence" {
			return false
		}
	default:
		return false
	}
	return p.Basis == "verified_full_bytes" && hashPattern.MatchString(p.SHA256) && p.Size != nil &&
		event.Before.Size != nil && event.After.Size != nil && *p.Size == *event.Before.Size && *p.Size == *event.After.Size &&
		compatibleByteMetadata(*event.Before, *event.After) &&
		verifiedSHA256(*event.Before, p.SHA256) && verifiedSHA256(*event.After, p.SHA256)
}
func (s *Service) validateEvent(event Event, step EffectStep, intent Intent) error {
	if event.Sequence < 1 || event.StepID != step.StepID || event.EffectMode != step.EffectMode || event.ObservedAt.IsZero() || !event.Verification.ProviderVerified {
		return ErrInvalid
	}
	if event.ProviderReceipt.StatusCode < 200 || event.ProviderReceipt.StatusCode > 299 || !validText(event.ProviderReceipt.EvidenceRef, 2048) {
		return ErrInvalid
	}
	switch event.ProviderReceipt.ConditionalStrength {
	case "provider_conditional", "checked_before_effect", "not_applicable":
	default:
		return ErrInvalid
	}
	if event.ProviderReceipt.ConditionalStrength == "provider_conditional" && !supportsProviderCondition(step.EffectMode) {
		return ErrConflict
	}
	if (step.RequiredConditionalStrength == "provider_conditional" && event.ProviderReceipt.ConditionalStrength != "provider_conditional") ||
		(step.RequiredConditionalStrength == "checked_before_effect" && event.ProviderReceipt.ConditionalStrength != "checked_before_effect" && event.ProviderReceipt.ConditionalStrength != "provider_conditional") {
		return ErrConflict
	}
	for _, o := range []*ProviderObject{event.Before, event.After} {
		if o != nil {
			if !o.Root.valid() || !s.authority.allows(o.Root) {
				return ErrScope
			}
			if !o.valid() {
				return ErrInvalid
			}
		}
	}
	if event.Before != nil && !expectedObject(intent, *event.Before, step.CoverageScope == "directory_members") {
		return ErrConflict
	}
	if step.CoverageScope == "directory_members" {
		if !validText(event.Verification.MemberRef, 1024) || event.Verification.ManifestDigest != step.ManifestDigest {
			return ErrInvalid
		}
	} else if event.Verification.MemberRef != "" || event.Verification.ManifestDigest != "" {
		return ErrInvalid
	}
	root, locator := target(step, intent)
	inTarget := func(o *ProviderObject) bool {
		return o != nil && o.Root == root && (o.Locator == locator || (step.CoverageScope == "directory_members" && under(o.Locator, locator)))
	}
	switch event.Kind {
	case "present":
		if !inTarget(event.After) || event.After.RecordedRef != nil || event.Verification.Removal != "" {
			return ErrInvalid
		}
		if destructive(step.EffectMode) {
			return ErrInvalid
		}
		copyStep := copyMode(step.EffectMode)
		if event.TransferProof != nil && (!copyStep || !validTransferProof(event, step)) {
			return ErrConflict
		}
		if copyStep && !validTransferProof(event, step) {
			return ErrConflict
		}
		if intent.Action == "mkdir" && event.After.Kind != "directory" {
			return ErrConflict
		}
		if step.EffectMode == "gdrive_relocate" && (event.Before == nil || event.Before.NativeID != event.After.NativeID) {
			return ErrConflict
		}
		if intent.Action == "put" {
			if event.After.Kind != "file" {
				return ErrConflict
			}
			if intent.Destination.Expected.State == "exact" {
				expected := intent.Destination.Expected.Object
				if event.Before == nil || !samePin(*expected, *event.Before) || !sameRef(expected.RecordedRef, event.Before.RecordedRef) {
					return ErrConflict
				}
				if event.After.Provider == "gdrive" && (!identityEqual(*expected, *event.After) || event.Relation != "") {
					return ErrConflict
				}
				if event.After.Provider == "b2" && (identityEqual(*expected, *event.After) || event.Relation != "replaces") {
					return ErrConflict
				}
			} else if event.Before != nil || event.Relation != "" {
				return ErrConflict
			}
			if event.After.Size == nil || *event.After.Size != intent.Payload.Size {
				return ErrConflict
			}
			matched := false
			for _, d := range event.After.Digests {
				if d.Algorithm == "sha256" && d.Value == intent.Payload.SHA256 && d.Verified && d.Scope == "full" {
					matched = true
				}
			}
			if !matched {
				return ErrConflict
			}
		}
		if intent.Action == "copy" || intent.Action == "move" {
			if event.Before == nil || intent.Source == nil || !samePin(*intent.Source, *event.Before) ||
				!sameRef(intent.Source.RecordedRef, event.Before.RecordedRef) || !compatibleByteMetadata(*intent.Source, *event.Before) {
				return ErrConflict
			}
			if (step.EffectMode == "b2_copy_new_version" || step.EffectMode == "gdrive_copy") && event.Before.NativeID == event.After.NativeID {
				return ErrConflict
			}
			if event.After.Provider == "b2" && intent.Destination.Expected.State == "exact" && event.After.NativeID == intent.Destination.Expected.Object.NativeID {
				return ErrConflict
			}
		}
		switch event.Relation {
		case "":
			if event.Before != nil && !identityEqual(*event.Before, *event.After) {
				return ErrInvalid
			}
		case "copied_from":
			if intent.Action != "copy" || event.Before == nil {
				return ErrInvalid
			}
		case "moved_from":
			if intent.Action != "move" || event.Before == nil {
				return ErrInvalid
			}
		case "replaces":
			if intent.Action != "put" || event.Before == nil || intent.Destination.Expected.State != "exact" || event.Before.Root != event.After.Root || event.Before.Locator != event.After.Locator || identityEqual(*event.Before, *event.After) {
				return ErrInvalid
			}
		default:
			return ErrInvalid
		}
	case "removed":
		if !inTarget(event.Before) || event.After != nil || event.Relation != "" || event.TransferProof != nil {
			return ErrInvalid
		}
		var expected *ProviderObject
		if step.Target == "source" {
			expected = intent.Source
		} else {
			expected = intent.Destination.Expected.Object
		}
		if expected == nil || (!samePin(*expected, *event.Before) && !(step.CoverageScope == "directory_members" && expected.Root == event.Before.Root && expected.Kind == "directory" && under(event.Before.Locator, expected.Locator))) {
			return ErrConflict
		}
		switch event.Verification.Removal {
		case "verified_deleted":
			if !destructive(step.EffectMode) || step.EffectMode == "b2_hide" {
				return ErrInvalid
			}
		case "verified_superseded":
			if event.Before.Provider != "b2" || (step.EffectMode != "b2_put_new_version" && step.EffectMode != "b2_copy_new_version" && step.EffectMode != "b2_hide") {
				return ErrInvalid
			}
		default:
			return ErrInvalid
		}
	default:
		return ErrInvalid
	}
	return nil
}

// Checkpoint commits verified intermediate events before any subsequent effect may be claimed.
// Frozen event timestamps are preserved; a receipt does not infer removal from copy lineage.
func (s *Service) Checkpoint(ctx context.Context, in CheckpointRequest) (Operation, error) {
	if !validReference(in.OperationID, in.Fingerprint) || !validUUID(in.AttemptID) || len(in.Events) == 0 || len(in.Events) > MaxEvents {
		return Operation{}, ErrInvalid
	}
	in, e := copyValue(in)
	if e != nil {
		return Operation{}, e
	}
	for i := range in.Events {
		in.Events[i].ObservedAt = in.Events[i].ObservedAt.UTC()
	}
	digest, e := HashJSON(struct {
		Step     string
		Events   []Event
		Coverage Coverage
	}{in.StepID, in.Events, in.Coverage})
	if e != nil {
		return Operation{}, e
	}
	return s.store.Mutate(ctx, s.authority.scope, in.OperationID, func(op Operation) (Operation, []RecordedEvent, error) {
		if e := s.admit(op); e != nil {
			return op, nil, e
		}
		if op.Fingerprint != in.Fingerprint || op.AttemptID != in.AttemptID || op.ActiveStep < 0 {
			return op, nil, ErrConflict
		}
		i := op.ActiveStep
		step, progress := op.Intent.Steps[i], op.Steps[i]
		if step.StepID != in.StepID {
			return op, nil, ErrConflict
		}
		if progress.LastCheckpointDigest == digest {
			return op, nil, nil
		}
		if op.Revision != in.ExpectedRevision || progress.Complete || (op.EffectState != "in_flight" && op.EffectState != "uncertain") {
			return op, nil, ErrConflict
		}
		if !coverageValid(in.Coverage, step) || in.Coverage.VerifiedMembers < progress.Coverage.VerifiedMembers {
			return op, nil, ErrInvalid
		}
		records := make([]RecordedEvent, 0, len(in.Events))
		for j, event := range in.Events {
			if event.Sequence != op.LastEventSequence+int64(j)+1 {
				return op, nil, ErrConflict
			}
			if e := s.validateEvent(event, step, op.Intent); e != nil {
				return op, nil, e
			}
			h, e := HashJSON(event)
			if e != nil {
				return op, nil, e
			}
			records = append(records, RecordedEvent{OperationID: op.OperationID, Fingerprint: op.Fingerprint,
				EventDigest: h, Event: event, Publication: Publication{Revision: 1, UpdatedAt: s.now().UTC()}})
		}
		progress.Coverage = in.Coverage
		progress.Complete = in.Coverage.Complete
		progress.LastCheckpointDigest = digest
		op.Steps[i] = progress
		op.LastEventSequence += int64(len(records))
		if progress.Complete {
			op.EffectState = "in_flight"
			op.ErrorCode = ""
		}
		op.Revision++
		op.UpdatedAt = s.now().UTC()
		op.DispatchPending = true
		return op, records, nil
	})
}

type CompleteRequest struct {
	OperationID      string `json:"operation_id"`
	Fingerprint      string `json:"fingerprint"`
	AttemptID        string `json:"attempt_id"`
	ExpectedRevision int64  `json:"expected_revision"`
	StepID           string `json:"step_id"`
	Outcome          string `json:"outcome"`
	VerifiedNoEffect bool   `json:"verified_no_effect,omitempty"`
	ErrorCode        string `json:"error_code,omitempty"`
	EvidenceRef      string `json:"evidence_ref,omitempty"`
}

// Complete records terminal success, verified no-effect rejection, or uncertainty; it never dispatches.
func (s *Service) Complete(ctx context.Context, in CompleteRequest) (Operation, error) {
	if !validReference(in.OperationID, in.Fingerprint) || !validUUID(in.AttemptID) {
		return Operation{}, ErrInvalid
	}
	digest, e := HashJSON(struct {
		Attempt, Step            string
		Revision                 int64
		Outcome, Error, Evidence string
		VerifiedNoEffect         bool
	}{in.AttemptID, in.StepID, in.ExpectedRevision, in.Outcome, in.ErrorCode, in.EvidenceRef, in.VerifiedNoEffect})
	if e != nil {
		return Operation{}, e
	}
	return s.store.Mutate(ctx, s.authority.scope, in.OperationID, func(op Operation) (Operation, []RecordedEvent, error) {
		if e := s.admit(op); e != nil {
			return op, nil, e
		}
		if op.Fingerprint != in.Fingerprint || op.AttemptID != in.AttemptID {
			return op, nil, ErrConflict
		}
		if op.ActiveStep < 0 || op.Intent.Steps[op.ActiveStep].StepID != in.StepID {
			return op, nil, ErrConflict
		}
		if op.CompletionDigest == digest {
			return op, nil, nil
		}
		if op.Revision != in.ExpectedRevision || (op.EffectState != "in_flight" && op.EffectState != "uncertain") {
			return op, nil, ErrConflict
		}
		switch in.Outcome {
		case "applied":
			if op.ActiveStep != len(op.Steps)-1 || in.ErrorCode != "" || in.VerifiedNoEffect {
				return op, nil, ErrConflict
			}
			for i, step := range op.Steps {
				if !step.Complete || step.VerifiedResultCount != op.Intent.Steps[i].ExpectedMembers {
					return op, nil, ErrConflict
				}
			}
			op.EffectState = "provider_succeeded"
		case "rejected":
			if !in.VerifiedNoEffect || op.LastEventSequence != 0 || !validText(in.EvidenceRef, 2048) || !codePattern.MatchString(in.ErrorCode) {
				return op, nil, ErrConflict
			}
			op.EffectState = "rejected"
		case "uncertain":
			if !codePattern.MatchString(in.ErrorCode) || in.VerifiedNoEffect {
				return op, nil, ErrInvalid
			}
			op.EffectState = "uncertain"
		default:
			return op, nil, ErrInvalid
		}
		op.CompletionDigest = digest
		op.OutcomeEvidenceRef = in.EvidenceRef
		op.ErrorCode = in.ErrorCode
		op.Revision++
		op.UpdatedAt = s.now().UTC()
		op.DispatchPending = true
		return op, nil, nil
	})
}

type EventRef struct {
	OperationID string
	Sequence    int64
	EventDigest string
}

func (s *Service) Events(ctx context.Context, id string, after int64, limit int) ([]RecordedEvent, error) {
	if _, e := s.Read(ctx, id); e != nil {
		return nil, e
	}
	if after < 0 || limit < 1 || limit > MaxEvents {
		return nil, ErrInvalid
	}
	return s.store.Events(ctx, s.authority.scope, id, after, limit)
}
func (s *Service) publication(ctx context.Context, ref EventRef, revision int64, f func(Publication) (Publication, error)) (RecordedEvent, error) {
	if !validReference(ref.OperationID, ref.EventDigest) || ref.Sequence < 1 || revision < 1 {
		return RecordedEvent{}, ErrInvalid
	}
	if _, e := s.Read(ctx, ref.OperationID); e != nil {
		return RecordedEvent{}, e
	}
	return s.store.MutatePublication(ctx, s.authority.scope, ref.OperationID, ref.Sequence, func(event RecordedEvent) (Publication, error) {
		if event.EventDigest != ref.EventDigest {
			return event.Publication, ErrConflict
		}
		next, e := f(event.Publication)
		if e != nil {
			return event.Publication, e
		}
		if exactJSON(next, event.Publication) {
			return event.Publication, nil
		}
		if event.Publication.Revision != revision {
			return event.Publication, ErrConflict
		}
		next.Revision = revision + 1
		next.UpdatedAt = s.now().UTC()
		return next, nil
	})
}
func normalizedRefs(n Normalization) ([]RecordedRef, error) {
	if len(n.ObservationsJSON) == 0 || len(n.ObservationsJSON) > MaxPayload || !hashPattern.MatchString(n.Digest) {
		return nil, ErrInvalid
	}
	sum := sha256.Sum256([]byte(n.ObservationsJSON))
	if hex.EncodeToString(sum[:]) != n.Digest {
		return nil, ErrConflict
	}
	var refs []RecordedRef
	if json.Unmarshal([]byte(n.ObservationsJSON), &refs) != nil || len(refs) == 0 || len(refs) > MaxEvents {
		return nil, ErrInvalid
	}
	seen := map[string]bool{}
	for _, r := range refs {
		if !validText(r.OccurrenceID, 1024) || !hashPattern.MatchString(r.ObservationID) || seen[r.ObservationID] {
			return nil, ErrInvalid
		}
		seen[r.ObservationID] = true
	}
	return refs, nil
}

// SaveNormalization freezes exact Python catalog JSON bytes; it never recomputes catalog IDs.
func (s *Service) SaveNormalization(ctx context.Context, ref EventRef, revision int64, n Normalization) (RecordedEvent, error) {
	if _, e := normalizedRefs(n); e != nil {
		return RecordedEvent{}, e
	}
	return s.publication(ctx, ref, revision, func(p Publication) (Publication, error) {
		if p.Normalization != nil {
			if !exactJSON(*p.Normalization, n) {
				return p, ErrConflict
			}
			return p, nil
		}
		p.Normalization = &n
		return p, nil
	})
}
func validIDs(ids []string) bool {
	if len(ids) == 0 || len(ids) > MaxEvents {
		return false
	}
	seen := map[string]bool{}
	for _, id := range ids {
		if !hashPattern.MatchString(id) || seen[id] {
			return false
		}
		seen[id] = true
	}
	return true
}
func sameIDs(a, b []string) bool {
	if len(a) != len(b) {
		return false
	}
	m := map[string]bool{}
	for _, id := range a {
		m[id] = true
	}
	for _, id := range b {
		if !m[id] {
			return false
		}
	}
	return true
}
func (s *Service) SaveImport(ctx context.Context, ref EventRef, revision int64, receipt ImportReceipt) (RecordedEvent, error) {
	if receipt.Inserted < 0 || receipt.Replayed < 0 || !validIDs(receipt.ObservationIDs) || receipt.Inserted+receipt.Replayed != int64(len(receipt.ObservationIDs)) {
		return RecordedEvent{}, ErrInvalid
	}
	return s.publication(ctx, ref, revision, func(p Publication) (Publication, error) {
		if p.Normalization == nil {
			return p, ErrConflict
		}
		refs, e := normalizedRefs(*p.Normalization)
		if e != nil {
			return p, e
		}
		ids := make([]string, 0, len(refs))
		for _, r := range refs {
			ids = append(ids, r.ObservationID)
		}
		if !sameIDs(ids, receipt.ObservationIDs) {
			return p, ErrConflict
		}
		if p.Import != nil {
			if !sameIDs(p.Import.ObservationIDs, receipt.ObservationIDs) {
				return p, ErrConflict
			}
			return p, nil
		}
		p.Import = &receipt
		return p, nil
	})
}
func (s *Service) SaveProjection(ctx context.Context, ref EventRef, revision int64, receipt ProjectionReceipt) (RecordedEvent, error) {
	if receipt.Changed < 0 || (receipt.State != "projected" && receipt.State != "superseded") {
		return RecordedEvent{}, ErrInvalid
	}
	if receipt.State == "projected" && !validIDs(receipt.PublishedObservationIDs) {
		return RecordedEvent{}, ErrInvalid
	}
	if receipt.State == "superseded" && (!validIDs(receipt.PublishedObservationIDs) || len(receipt.SupersededBy) == 0) {
		return RecordedEvent{}, ErrInvalid
	}
	return s.publication(ctx, ref, revision, func(p Publication) (Publication, error) {
		if p.Import == nil || p.Normalization == nil {
			return p, ErrConflict
		}
		refs, e := normalizedRefs(*p.Normalization)
		if e != nil {
			return p, e
		}
		occurrences := map[string]bool{}
		for _, r := range refs {
			occurrences[r.OccurrenceID] = true
		}
		for _, r := range receipt.SupersededBy {
			if !occurrences[r.OccurrenceID] || !hashPattern.MatchString(r.ObservationID) {
				return p, ErrConflict
			}
		}
		if receipt.State == "superseded" {
			newer := []string{}
			for _, r := range receipt.SupersededBy {
				newer = append(newer, r.ObservationID)
			}
			if !sameIDs(newer, receipt.PublishedObservationIDs) {
				return p, ErrConflict
			}
		}
		if receipt.State == "projected" && !sameIDs(p.Import.ObservationIDs, receipt.PublishedObservationIDs) {
			newer := []string{}
			for _, r := range receipt.SupersededBy {
				newer = append(newer, r.ObservationID)
			}
			if !sameIDs(newer, receipt.PublishedObservationIDs) {
				return p, ErrConflict
			}
		}
		if p.Projection != nil {
			if p.Projection.State != receipt.State || !sameIDs(p.Projection.PublishedObservationIDs, receipt.PublishedObservationIDs) || !exactJSON(p.Projection.SupersededBy, receipt.SupersededBy) {
				return p, ErrConflict
			}
			return p, nil
		}
		p.Projection = &receipt
		return p, nil
	})
}
