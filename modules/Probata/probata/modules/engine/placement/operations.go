package placement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"reflect"
)

// OperationRef is the bounded durable reference passed through Temporal history.
// Inputs: caller operation ID; outputs: journal lookup key. Effects: none; choose over serializing a complete member manifest into workflow inputs.
type OperationRef struct {
	OperationID string `json:"operation_id"`
}

// Resolution identifies only members scheduled by the workflow.
// Inputs: persisted immutable operation; outputs: member IDs and existing completion reference. Effects: none; choose references rather than source bytes/history payloads.
type Resolution struct {
	OperationID string   `json:"operation_id"`
	MemberIDs   []string `json:"member_ids"`
	ReceiptID   string   `json:"receipt_id,omitempty"`
	Complete    bool     `json:"complete"`
}

// MemberActivityRequest selects one member from an immutable durable plan.
// Inputs: operation and member IDs; outputs: atomic copy/verify input. Effects: none; choose for independently retried Activities.
type MemberActivityRequest struct {
	OperationID string `json:"operation_id"`
	MemberID    string `json:"member_id"`
}

// Completion carries only the independently read-back receipt reference through workflow history.
// Inputs: finalized receipt; outputs: stable source/version proof reference. Effects: none; choose over embedding source/member manifests.
type Completion struct {
	OperationID    string `json:"operation_id"`
	ReceiptID      string `json:"receipt_id"`
	UnitID         string `json:"unit_id"`
	ContentVersion string `json:"content_version"`
	MemberRevision uint64 `json:"member_revision"`
}

// Status reads durable progress and revalidates completed catalog proof independently.
// Inputs: operation ID; outputs: journal or actionable dependency error. Effects: catalog reads; choose for any client reopening an Intake/Sources operation.
func (s *Service) Status(ctx context.Context, id string) (Operation, error) {
	op, e := s.catalog.ReadOperation(ctx, id)
	if e != nil {
		return Operation{}, problem(e, "", id, "")
	}
	if op.State == "completed" {
		if _, e = s.checkedReceipt(ctx, op); e != nil {
			return Operation{}, e
		}
	}
	return op, nil
}

// Resolve reads the exact durable plan and journals one bounded execution attempt.
// Inputs: operation reference; outputs: bounded member references or completion reference. Effects: catalog CAS only; choose as the first placement Activity.
func (s *Service) Resolve(ctx context.Context, in OperationRef) (Resolution, error) {
	op, e := s.Status(ctx, in.OperationID)
	if e != nil {
		return Resolution{}, e
	}
	result := Resolution{OperationID: in.OperationID}
	if op.State == "completed" {
		result.Complete = true
		result.ReceiptID = op.ReceiptID
		return result, nil
	}
	if e = s.checkSnapshot(ctx, op); e != nil {
		return Resolution{}, e
	}
	prior := op.Revision
	op.Attempts++
	op.State = "running"
	op.Blocker = nil
	op, e = s.catalog.UpdateOperation(ctx, op, prior)
	if e != nil {
		return Resolution{}, problem(e, op.Plan.Unit.UnitID, in.OperationID, "")
	}
	for _, m := range op.Plan.Members {
		result.MemberIDs = append(result.MemberIDs, m.Member.MemberID)
	}
	return result, nil
}

// CopyMember reconciles a durable exact member result or asks the provider for operation-owned add-only copy.
// Inputs: operation/member references; outputs: retained version pin. Effects: catalog journal and operation-owned copy guarded by durable write intent.
// Provider.Copy must reconcile owned metadata before retry; verification independently reads exact bytes and never accepts a foreign equal-byte object.
// Choose this separate Activity before VerifyMember; missing/mismatched previously pinned versions require repair instead of blind recopy.
func (s *Service) CopyMember(ctx context.Context, in MemberActivityRequest) (MemberResult, error) {
	op, p, e := s.memberPlan(ctx, in)
	if e != nil {
		return MemberResult{}, e
	}
	for _, prior := range op.Members {
		if prior.MemberID == in.MemberID {
			if e = s.verify(ctx, prior.Location, p.Member.SHA256, p.Member.Bytes); e != nil {
				return MemberResult{}, s.journalFailure(ctx, op, in.MemberID, e)
			}
			return prior, nil
		}
	}
	result := MemberResult{MemberID: in.MemberID, Location: p.Destination, SHA256: p.Member.SHA256, Bytes: p.Member.Bytes}
	if !p.Retain {
		result.Location, e = s.provider.Copy(ctx, p.Member.Source, p.Destination, reservationToken(op.Plan.OperationID, in.MemberID), p.Member.SHA256, p.Member.Bytes)
		if e != nil {
			return MemberResult{}, s.journalFailure(ctx, op, in.MemberID, e)
		}
	}
	if !exact(result.Location) || !sameKey(result.Location, p.Destination) || (p.Retain && result.Location != p.Destination) {
		return MemberResult{}, s.journalFailure(ctx, op, in.MemberID, ErrConflict)
	}
	rev := op.Revision
	op.Members = append(op.Members, result)
	op.State = "running"
	op.Blocker = nil
	if _, e = s.catalog.UpdateOperation(ctx, op, rev); e != nil {
		return MemberResult{}, problem(e, op.Plan.Unit.UnitID, in.OperationID, in.MemberID)
	}
	return result, nil
}

// reservationToken unambiguously scopes provider recovery ownership to one operation/member pair.
// Inputs: durable operation/member IDs; outputs: bounded metadata token. Effects: none; choose over delimiter concatenation that can alias distinct requests.
func reservationToken(operation, member string) string {
	raw, _ := json.Marshal([]string{operation, member})
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

// VerifyMember independently streams the exact retained member pin and journals full-byte agreement.
// Inputs: operation/member references; outputs: verified retained pin. Effects: bounded GET and catalog CAS; choose after copy and on recoveries.
func (s *Service) VerifyMember(ctx context.Context, in MemberActivityRequest) (MemberResult, error) {
	op, p, e := s.memberPlan(ctx, in)
	if e != nil {
		return MemberResult{}, e
	}
	for i, result := range op.Members {
		if result.MemberID == in.MemberID {
			if e = s.verify(ctx, result.Location, p.Member.SHA256, p.Member.Bytes); e != nil {
				return MemberResult{}, s.journalFailure(ctx, op, in.MemberID, e)
			}
			result.Verified = true
			rev := op.Revision
			op.Members[i] = result
			op.Blocker = nil
			if _, e = s.catalog.UpdateOperation(ctx, op, rev); e != nil {
				return MemberResult{}, problem(e, op.Plan.Unit.UnitID, in.OperationID, in.MemberID)
			}
			return result, nil
		}
	}
	return MemberResult{}, block("incomplete_operation", "This member has no durable retained-version result; resume the same operation.", "resume-operation", op.Plan.Unit.UnitID, in.OperationID, in.MemberID, nil)
}

// Finalize atomically records complete required-member proof and independently reads catalog receipt/home back.
// Inputs: operation reference; outputs: bounded completion reference. Effects: catalog finalization and fresh reads; choose only after all verification Activities succeed.
func (s *Service) Finalize(ctx context.Context, in OperationRef) (Completion, error) {
	op, e := s.catalog.ReadOperation(ctx, in.OperationID)
	if e != nil {
		return Completion{}, problem(e, "", in.OperationID, "")
	}
	if op.State != "completed" {
		if e = s.checkSnapshot(ctx, op); e != nil {
			return Completion{}, e
		}
		if e = completeMembers(op.Plan, op.Members); e != nil {
			return Completion{}, s.journalFailure(ctx, op, "", e)
		}
		receipt, err := s.catalog.Finalize(ctx, in.OperationID, op.Revision)
		if err != nil {
			return Completion{}, problem(err, op.Plan.Unit.UnitID, in.OperationID, "")
		}
		fresh, err := s.catalog.ReadOperation(ctx, in.OperationID)
		if err != nil {
			return Completion{}, problem(err, op.Plan.Unit.UnitID, in.OperationID, "")
		}
		op = fresh
		got, err := s.checkedReceipt(ctx, op)
		if err != nil {
			return Completion{}, err
		}
		if !reflect.DeepEqual(receipt, got) {
			return Completion{}, block("invalid_receipt", "The independent catalog receipt differs from finalization; compare and recover this operation.", "compare-receipt", op.Plan.Unit.UnitID, in.OperationID, "", ErrConflict)
		}
	}
	receipt, e := s.checkedReceipt(ctx, op)
	if e != nil {
		return Completion{}, e
	}
	return Completion{OperationID: in.OperationID, ReceiptID: receipt.ReceiptID, UnitID: receipt.UnitID, ContentVersion: receipt.ContentVersion, MemberRevision: receipt.MemberRevision}, nil
}

// Recover drives the same atomic units synchronously for CLI/API adapters and synthetic fault tests.
// Inputs: persisted operation ID; outputs: independently checked completion. Effects: sequential Resolve/CopyMember/VerifyMember/Finalize only; choose Temporal Workflow for normal durable background execution.
func (s *Service) Recover(ctx context.Context, id string) (Completion, error) {
	refs, e := s.Resolve(ctx, OperationRef{OperationID: id})
	if e != nil {
		return Completion{}, e
	}
	for _, member := range refs.MemberIDs {
		in := MemberActivityRequest{OperationID: id, MemberID: member}
		if _, e = s.CopyMember(ctx, in); e != nil {
			return Completion{}, e
		}
		if _, e = s.VerifyMember(ctx, in); e != nil {
			return Completion{}, e
		}
	}
	return s.Finalize(ctx, OperationRef{OperationID: id})
}

// Receipt reads one immutable catalog receipt without conferring admission by mere presence.
// Inputs: receipt ID; outputs: recorded proof or actionable error. Effects: catalog read; choose Admit to validate a processing request.
func (s *Service) Receipt(ctx context.Context, id string) (Receipt, error) {
	v, e := s.catalog.ReadReceipt(ctx, id)
	if e != nil {
		return Receipt{}, problem(e, "", "", "")
	}
	return v, nil
}

// memberPlan resolves one immutable member pin and guards the source snapshot before I/O.
// Inputs: operation/member refs; outputs: catalog journal and selected plan member. Effects: catalog reads; choose internally for independently retryable Activities.
func (s *Service) memberPlan(ctx context.Context, in MemberActivityRequest) (Operation, PlannedMember, error) {
	op, e := s.catalog.ReadOperation(ctx, in.OperationID)
	if e != nil {
		return Operation{}, PlannedMember{}, problem(e, "", in.OperationID, in.MemberID)
	}
	if e = s.checkSnapshot(ctx, op); e != nil {
		return Operation{}, PlannedMember{}, e
	}
	for _, p := range op.Plan.Members {
		if p.Member.MemberID == in.MemberID {
			return op, p, nil
		}
	}
	return Operation{}, PlannedMember{}, block("membership_conflict", "The selected member is outside this immutable operation snapshot.", "review-members", op.Plan.Unit.UnitID, in.OperationID, in.MemberID, ErrConflict)
}

// checkSnapshot rejects changed received content/boundaries while allowing separate category correction.
// Inputs: immutable plan; outputs: blocker or nil. Effects: catalog read; choose before copy and finalization so stale plans cannot place newer originals.
func (s *Service) checkSnapshot(ctx context.Context, op Operation) error {
	u, e := s.ReadUnit(ctx, op.Plan.Unit.UnitID)
	if e != nil {
		return e
	}
	p := op.Plan.Unit
	if u.UnitID != p.UnitID || u.IdentityRef != p.IdentityRef || !u.IdentityVerified || u.ContentVersion != p.ContentVersion || u.MemberRevision != p.MemberRevision || u.Boundary != p.Boundary || u.PackageFormat != p.PackageFormat || !reflect.DeepEqual(u.Members, p.Members) {
		return block("revision_conflict", "The source boundary or exact member snapshot changed; compare this operation and explicitly review a new plan.", "compare-operation", p.UnitID, op.Plan.OperationID, "", ErrConflict)
	}
	if u.FinalHome != nil && *u.FinalHome != op.Plan.Home {
		return block("location_conflict", "Another operation established a different final home; compare the existing placement before copying any more members.", "compare-location", p.UnitID, op.Plan.OperationID, "", ErrConflict)
	}
	return nil
}

// journalFailure records an incomplete attempt without losing prior member pins or changing final placement.
// Inputs: current journal/member and failure; outputs: actionable original failure. Effects: best-effort catalog CAS; choose after copy/readback failure.
func (s *Service) journalFailure(ctx context.Context, op Operation, member string, e error) error {
	issue := problem(e, op.Plan.Unit.UnitID, op.Plan.OperationID, member)
	var b *Blocker
	_ = errors.As(issue, &b)
	if op.State != "completed" {
		rev := op.Revision
		op.State = "incomplete"
		op.Blocker = b
		_, _ = s.catalog.UpdateOperation(ctx, op, rev)
	}
	return issue
}

// completeMembers checks every declared retained result, including all required companions.
// Inputs: immutable plan and durable member results; outputs: blocker or nil. Effects: none; choose before catalog commit and independent receipt validation.
func completeMembers(p Plan, results []MemberResult) error {
	if len(results) != len(p.Members) {
		return block("incomplete_operation", "The operation has not verified its complete native member set.", "resume-operation", p.Unit.UnitID, p.OperationID, "", nil)
	}
	seen := map[string]bool{}
	for _, result := range results {
		if seen[result.MemberID] {
			return block("invalid_receipt", "Duplicate retained member results cannot establish package completion.", "compare-receipt", p.Unit.UnitID, p.OperationID, result.MemberID, ErrConflict)
		}
		seen[result.MemberID] = true
		found := false
		for _, m := range p.Members {
			if m.Member.MemberID == result.MemberID {
				found = true
				if !result.Verified || result.SHA256 != m.Member.SHA256 || result.Bytes != m.Member.Bytes || !exact(result.Location) || !sameKey(result.Location, m.Destination) || (m.Retain && result.Location != m.Destination) {
					return block("incomplete_operation", "A native member lacks exact verified provider-version proof.", "resume-operation", p.Unit.UnitID, p.OperationID, result.MemberID, nil)
				}
			}
		}
		if !found {
			return block("invalid_receipt", "The receipt contains a member outside the immutable unit snapshot.", "compare-receipt", p.Unit.UnitID, p.OperationID, result.MemberID, ErrConflict)
		}
	}
	return nil
}

// checkedReceipt independently compares receipt, journal and persisted final home/member pins.
// Inputs: completed operation; outputs: validated catalog proof. Effects: independent catalog reads; choose before reporting completion or admitting processing.
func (s *Service) checkedReceipt(ctx context.Context, op Operation) (Receipt, error) {
	invalid := func() (Receipt, error) {
		return Receipt{}, block("invalid_receipt", "Completed placement proof does not agree with the exact catalog unit, operation and retained member pins.", "compare-receipt", op.Plan.Unit.UnitID, op.Plan.OperationID, "", ErrConflict)
	}
	if op.State != "completed" || op.ReceiptID == "" {
		return Receipt{}, block("incomplete_operation", "Placement remains incomplete; resume the same operation before processing.", "resume-operation", op.Plan.Unit.UnitID, op.Plan.OperationID, "", nil)
	}
	r, e := s.catalog.ReadReceipt(ctx, op.ReceiptID)
	if e != nil {
		return Receipt{}, problem(e, op.Plan.Unit.UnitID, op.Plan.OperationID, "")
	}
	if r.ReceiptID != op.ReceiptID || r.OperationID != op.Plan.OperationID || r.Fingerprint != op.Plan.Fingerprint || r.UnitID != op.Plan.Unit.UnitID || r.ContentVersion != op.Plan.Unit.ContentVersion || r.MemberRevision != op.Plan.Unit.MemberRevision || r.Home != op.Plan.Home || !reflect.DeepEqual(r.Members, op.Members) {
		return invalid()
	}
	if e = completeMembers(op.Plan, r.Members); e != nil {
		return Receipt{}, e
	}
	u, e := s.ReadUnit(ctx, r.UnitID)
	if e != nil {
		return Receipt{}, e
	}
	if !u.IdentityVerified || u.IdentityRef != op.Plan.Unit.IdentityRef || u.Boundary != op.Plan.Unit.Boundary || u.PackageFormat != op.Plan.Unit.PackageFormat || !reflect.DeepEqual(u.Members, op.Plan.Unit.Members) || u.ContentVersion != r.ContentVersion || u.MemberRevision != r.MemberRevision || u.FinalHome == nil || *u.FinalHome != r.Home || !reflect.DeepEqual(u.FinalMembers, r.Members) {
		return invalid()
	}
	return r, nil
}
