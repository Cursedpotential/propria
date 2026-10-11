package placement

import "context"

// Admit validates explicit application processing against exact completed catalog and retained-provider proof.
// Inputs: stable unit/content/member revision, completed receipt and selected member IDs; outputs: exact source locators only.
// Effects: catalog reads and bounded independent GETs; choose at every processing entry point. Discovery/inspection do not call this gate.
func (s *Service) Admit(ctx context.Context, in AdmissionRequest) (Admission, error) {
	if in.UnitID == "" || in.ContentVersion == "" || in.MemberRevision == 0 || in.ReceiptID == "" {
		return Admission{}, block("needs_placement", "Place this source or verify its existing final home before requesting application processing.", "place-or-verify-existing", in.UnitID, "", "", nil)
	}
	receipt, e := s.Receipt(ctx, in.ReceiptID)
	if e != nil {
		return Admission{}, e
	}
	if receipt.UnitID != in.UnitID || receipt.ContentVersion != in.ContentVersion || receipt.MemberRevision != in.MemberRevision {
		return Admission{}, block("invalid_receipt", "The selected receipt belongs to another source/content/member revision.", "compare-receipt", in.UnitID, receipt.OperationID, "", ErrConflict)
	}
	op, e := s.catalog.ReadOperation(ctx, receipt.OperationID)
	if e != nil {
		return Admission{}, problem(e, in.UnitID, receipt.OperationID, "")
	}
	if op.ReceiptID != in.ReceiptID {
		return Admission{}, block("invalid_receipt", "The requested receipt is not the completed proof for this operation.", "compare-receipt", in.UnitID, receipt.OperationID, "", ErrConflict)
	}
	receipt, e = s.checkedReceipt(ctx, op)
	if e != nil {
		return Admission{}, e
	}
	if len(in.MemberIDs) == 0 || len(in.MemberIDs) > s.config.MaxMembers {
		return Admission{}, block("missing_selection", "Select the native members to process from this verified unit.", "review-members", in.UnitID, receipt.OperationID, "", nil)
	}
	// Recheck the complete package, not just the requested member, before application admission.
	for _, m := range receipt.Members {
		if e = s.verify(ctx, m.Location, m.SHA256, m.Bytes); e != nil {
			return Admission{}, problem(e, in.UnitID, receipt.OperationID, m.MemberID)
		}
	}
	result := Admission{Receipt: receipt}
	seen := map[string]bool{}
	for _, id := range in.MemberIDs {
		if seen[id] {
			return Admission{}, block("membership_conflict", "A processing selection repeats one native member.", "review-members", in.UnitID, receipt.OperationID, id, ErrConflict)
		}
		seen[id] = true
		found := false
		for _, member := range receipt.Members {
			if member.MemberID == id {
				result.Members = append(result.Members, member)
				found = true
				break
			}
		}
		if !found {
			return Admission{}, block("membership_conflict", "The requested native member is outside the completed placement receipt.", "review-members", in.UnitID, receipt.OperationID, id, ErrConflict)
		}
	}
	return result, nil
}
