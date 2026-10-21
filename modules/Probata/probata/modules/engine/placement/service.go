package placement

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"path"
	"reflect"
	"strings"

	"golang.org/x/text/unicode/norm"
)

// Config restricts placement to one explicitly configured ordinary-source corpus.
// Inputs: B2 bucket/root and per-member/member-count budgets; outputs: service limits. Effects: none; choose a SourceCorpus suffix, without arbitrary caller destinations.
type Config struct {
	Bucket         string
	Prefix         string
	MaxMemberBytes int64
	MaxMembers     int
}

// Service exposes one catalog/provider-backed placement authority for all clients.
// Inputs: catalog, retained-version provider and validated config; outputs: shared operations. Effects: injected I/O only; choose atomic methods for Temporal and Recover for synchronous adapters/tests.
type Service struct {
	catalog  Catalog
	provider Provider
	config   Config
}

// NewService validates configured limits without connecting to external services.
// Inputs: injected catalog/provider and root; outputs: service or configuration error. Effects: none; choose before registering named Activities or routes.
func NewService(c Catalog, p Provider, config Config) (*Service, error) {
	if c == nil || p == nil || config.Bucket == "" || strings.ContainsAny(config.Bucket, "/\\?#@:\r\n") || !safePath(config.Prefix) || path.Base(config.Prefix) != "SourceCorpus" || config.MaxMemberBytes <= 0 || config.MaxMemberBytes > 1<<40 || config.MaxMembers < 1 || config.MaxMembers > 4096 {
		return nil, errors.New("placement requires catalog/provider, bounded limits and configured SourceCorpus root")
	}
	return &Service{catalog: c, provider: p, config: config}, nil
}

// ReadUnit retrieves shared declarations without imposing placement or case scope.
// Inputs: stable catalog unit ID; outputs: exact unit or actionable dependency error. Effects: catalog read; choose for inspection and cross-client reloads.
func (s *Service) ReadUnit(ctx context.Context, id string) (Unit, error) {
	u, e := s.catalog.ReadUnit(ctx, id)
	if e != nil {
		return Unit{}, problem(e, id, "", "")
	}
	return u, nil
}

// RegisterUnit records an explicitly verified acquisition identity and received member map.
// Inputs: unit with verified identity provenance; outputs: catalog-created stable unit. Effects: catalog write only; choose for uploads, never identity inference by bytes.
func (s *Service) RegisterUnit(ctx context.Context, u Unit) (Unit, error) {
	if u.UnitID == "" || u.IdentityRef == "" || u.IdentityProvenance.ValidationRef == "" || !safeSlug(u.UnitSlug) || u.ContentVersion == "" || u.MemberRevision == 0 || len(u.Members) == 0 || len(u.Members) > s.config.MaxMembers {
		return Unit{}, block("identity_conflict", "A catalog-verifiable acquisition identity and explicit native members are required.", "compare-identity", u.UnitID, "", "", ErrConflict)
	}
	// New acquisition registration cannot assert final placement or self-issue a receipt.
	if u.FinalHome != nil || len(u.FinalMembers) > 0 {
		return Unit{}, block("invalid_receipt", "Verify an existing catalog home through placement; upload registration cannot confer final placement.", "verify-existing-home", u.UnitID, "", "", ErrConflict)
	}
	if e := s.validateMemberMap(u, false); e != nil {
		return Unit{}, e
	}
	u.IdentityVerified = false
	out, e := s.catalog.RegisterUnit(ctx, u)
	if e != nil {
		return Unit{}, problem(e, u.UnitID, "", "")
	}
	if !out.IdentityVerified {
		return Unit{}, block("identity_conflict", "The catalog could not verify the acquisition identity provenance.", "compare-identity", u.UnitID, "", "", ErrConflict)
	}
	return out, nil
}

// EditUnit saves separate boundary/category edits with optimistic revision checks.
// Inputs: selected nullable facts, expected revision and decision provenance; outputs: updated shared unit. Effects: catalog facts only; choose without moving an existing final home.
func (s *Service) EditUnit(ctx context.Context, e UnitEdit) (Unit, error) {
	if e.UnitID == "" || e.ExpectedRevision == 0 || e.DecisionRef == "" || e.Boundary == nil && e.Category == nil && e.PackageFormat == nil && e.Members == nil {
		return Unit{}, block("invalid_edit", "Select a boundary, category or explicit member association with the current catalog revision and decision reference.", "edit-unit", e.UnitID, "", "", ErrConflict)
	}
	if e.Boundary != nil && !validBoundary(*e.Boundary) {
		return Unit{}, block("missing_boundary", "Choose Independent source or Atomic package/export.", "edit-boundary", e.UnitID, "", "", nil)
	}
	if e.Category != nil && !validCategory(*e.Category) {
		return Unit{}, block("missing_category", "Choose an approved SourceCorpus category.", "edit-category", e.UnitID, "", "", nil)
	}
	if e.Members != nil {
		prior, err := s.ReadUnit(ctx, e.UnitID)
		if err != nil {
			return Unit{}, err
		}
		if e.ExpectedMemberRevision == nil || *e.ExpectedMemberRevision != prior.MemberRevision {
			return Unit{}, block("revision_conflict", "Member association requires the current exact membership revision.", "review-members", e.UnitID, "", "", ErrConflict)
		}
		candidate := prior
		candidate.Members = *e.Members
		if err = s.validateMemberMap(candidate, false); err != nil {
			return Unit{}, err
		}
		changed := false
		for _, old := range prior.Members {
			found := false
			for _, next := range candidate.Members {
				if old.MemberID == next.MemberID {
					found = true
					if old.Required && (!next.Required || old.NativePath != next.NativePath) {
						return Unit{}, block("membership_conflict", "A required native member cannot be removed, renamed or waived by association.", "review-members", e.UnitID, "", old.MemberID, ErrConflict)
					}
					changed = changed || old.SHA256 != "" && (old.SHA256 != next.SHA256 || old.Bytes != next.Bytes)
				}
			}
			if old.Required && !found {
				return Unit{}, block("missing_member", "Keep every required native member while associating the correct retained source.", "review-members", e.UnitID, "", old.MemberID, ErrConflict)
			}
		}
		if changed && (e.ContentVersion == nil || *e.ContentVersion == "" || *e.ContentVersion == prior.ContentVersion) {
			return Unit{}, block("source_version_required", "Changed received bytes require an explicit new content version; the original pins remain retained.", "review-source-version", e.UnitID, "", "", ErrConflict)
		}
	}
	out, err := s.catalog.EditUnit(ctx, e)
	if err != nil {
		return Unit{}, problem(err, e.UnitID, "", "")
	}
	return out, nil
}

// Plan freezes exact catalog inputs and reserves a deterministic home, or reuses identical replay.
// Inputs: caller operation key and source revision pins; outputs: durable immutable operation. Effects: bounded provider HEADs and catalog reservation; choose before any copy.
func (s *Service) Plan(ctx context.Context, r PlanRequest) (Operation, error) {
	if !safeID(r.OperationID) || r.UnitID == "" || r.ContentVersion == "" || r.MemberRevision == 0 || r.ExpectedRevision == 0 {
		return Operation{}, block("invalid_request", "Select the exact source, content and membership revision with a caller operation key.", "refresh-selection", r.UnitID, r.OperationID, "", nil)
	}
	prior, e := s.catalog.ReadOperation(ctx, r.OperationID)
	if e == nil {
		if !reflect.DeepEqual(prior.Plan.Request, r) {
			return Operation{}, block("changed_replay", "This operation key already pins another request; resume that operation or create an explicit new request.", "compare-operation", r.UnitID, r.OperationID, "", ErrConflict)
		}
		return prior, nil
	}
	if !errors.Is(e, ErrNotFound) {
		return Operation{}, problem(e, r.UnitID, r.OperationID, "")
	}
	u, e := s.ReadUnit(ctx, r.UnitID)
	if e != nil {
		return Operation{}, e
	}
	if u.Revision != r.ExpectedRevision || u.ContentVersion != r.ContentVersion || u.MemberRevision != r.MemberRevision {
		return Operation{}, block("revision_conflict", "The source declaration changed; reload and review its exact member revision.", "edit-unit", r.UnitID, r.OperationID, "", ErrConflict)
	}
	if e = s.validateUnit(u); e != nil {
		return Operation{}, e
	}
	p := Plan{OperationID: r.OperationID, Request: r, Unit: u, Home: Location{Provider: "b2", Bucket: s.config.Bucket, Key: path.Join(s.config.Prefix, u.Category, u.UnitSlug)}}
	if u.FinalHome != nil {
		p.Home = *u.FinalHome
		if !s.allowedHome(p.Home) {
			return Operation{}, block("location_conflict", "The catalog final home is outside the configured ordinary SourceCorpus; compare its verified identity and location.", "compare-location", u.UnitID, r.OperationID, "", ErrConflict)
		}
	}
	for _, m := range u.Members {
		if optionalAbsent(m) {
			continue
		}
		dst := Location{Provider: p.Home.Provider, Bucket: p.Home.Bucket, Key: path.Join(p.Home.Key, m.NativePath)}
		retain := u.FinalHome != nil
		if retain {
			found := false
			for _, v := range u.FinalMembers {
				if v.MemberID == m.MemberID && v.Verified && v.SHA256 == m.SHA256 && v.Bytes == m.Bytes && sameKey(v.Location, dst) && exact(v.Location) {
					dst = v.Location
					found = true
					break
				}
			}
			if !found {
				return Operation{}, block("missing_member", "The existing final home lacks an exact verified member pin; review and associate the correct retained version.", "review-members", u.UnitID, r.OperationID, m.MemberID, nil)
			}
		}
		if !retain {
			source, e := s.provider.Head(ctx, m.Source)
			if e != nil {
				return Operation{}, problem(e, u.UnitID, r.OperationID, m.MemberID)
			}
			if source != m.Source {
				return Operation{}, block("source_version_conflict", "The provider did not confirm the exact received source version.", "compare-location", u.UnitID, r.OperationID, m.MemberID, ErrConflict)
			}
		}
		observed, e := s.provider.Head(ctx, dst)
		if retain {
			if e != nil {
				return Operation{}, problem(e, u.UnitID, r.OperationID, m.MemberID)
			}
			if observed != dst {
				return Operation{}, block("location_conflict", "The final-home provider version differs from the catalog pin.", "compare-location", u.UnitID, r.OperationID, m.MemberID, ErrConflict)
			}
		} else if e == nil {
			return Operation{}, block("destination_collision", "The proposed destination already exists without verified ownership for this operation; compare identities and exact versions.", "compare-collision", u.UnitID, r.OperationID, m.MemberID, ErrConflict)
		} else if !errors.Is(e, ErrNotFound) {
			return Operation{}, problem(e, u.UnitID, r.OperationID, m.MemberID)
		}
		p.Members = append(p.Members, PlannedMember{Member: m, Destination: dst, Retain: retain})
	}
	raw, _ := json.Marshal(p)
	digest := sha256.Sum256(raw)
	p.Fingerprint = hex.EncodeToString(digest[:])
	out, e := s.catalog.CreateOperation(ctx, p)
	if e != nil {
		return Operation{}, problem(e, u.UnitID, r.OperationID, "")
	}
	if out.Plan.Fingerprint != p.Fingerprint {
		return Operation{}, block("changed_replay", "The operation journal does not match the selected immutable plan.", "compare-operation", u.UnitID, r.OperationID, "", ErrConflict)
	}
	return out, nil
}

// validateUnit checks ordinary-source prerequisites without inventing scope or native schemas.
// Inputs: catalog unit; outputs: specific blocker. Effects: none; choose before planning a complete source boundary.
func (s *Service) validateUnit(u Unit) error {
	if !u.IdentityVerified || u.IdentityRef == "" || u.UnitID == "" || !safeSlug(u.UnitSlug) {
		return block("identity_conflict", "The catalog identity or stable unit name is unverified; compare existing acquisition mappings.", "compare-identity", u.UnitID, "", "", ErrConflict)
	}
	if !validBoundary(u.Boundary) {
		return block("missing_boundary", "Mark this unit as Independent source or Atomic package/export.", "edit-boundary", u.UnitID, "", "", nil)
	}
	if !validCategory(u.Category) {
		return block("missing_category", "Classify this unit with an approved SourceCorpus category.", "edit-category", u.UnitID, "", "", nil)
	}
	if strings.Contains(strings.ToLower(u.PackageFormat), "ai-context") {
		return block("unsupported_native", "Native AI-context placement keeps its existing v1 contract and requires its separate pending integration.", "review-native-route", u.UnitID, "", "", nil)
	}
	return s.validateMembers(u)
}

// validateMembers rejects unsafe paths, missing required pins and duplicate native mappings.
// Inputs: explicit unit members; outputs: blocker or nil. Effects: none; choose over recursive membership inference or silent skips.
func (s *Service) validateMembers(u Unit) error {
	return s.validateMemberMap(u, true)
}

// validateMemberMap preserves inspectable missing slots but requires all exact pins at placement time.
// Inputs: native member map and placement pin requirement; outputs: blocker or nil. Effects: none; choose relaxed validation only for catalog preparation edits.
func (s *Service) validateMemberMap(u Unit, requirePins bool) error {
	if len(u.Members) == 0 || len(u.Members) > s.config.MaxMembers {
		return block("missing_member", "Select the complete explicit native member set within the placement budget.", "review-members", u.UnitID, "", "", nil)
	}
	ids := map[string]bool{}
	paths := map[string]bool{}
	required := false
	for _, m := range u.Members {
		if !safeID(m.MemberID) || !safePath(m.NativePath) {
			return block("unsupported_native_path", "The native member identity/path is unsafe or unsupported; review it without silently renaming originals.", "review-members", u.UnitID, "", m.MemberID, ErrConflict)
		}
		if m.Bytes < 0 || m.Bytes > s.config.MaxMemberBytes || m.SHA256 != "" && !validDigest(m.SHA256) || requirePins && !optionalAbsent(m) && (!validDigest(m.SHA256) || !exact(m.Source)) {
			return block("missing_member", "A native member needs its exact received provider version, digest and bounded size before placement.", "locate-upload-associate", u.UnitID, "", m.MemberID, nil)
		}
		normalized := strings.ToLower(norm.NFC.String(m.NativePath))
		if ids[m.MemberID] || paths[normalized] {
			return block("membership_conflict", "Two member declarations claim the same identity or case/Unicode-equivalent native path.", "review-members", u.UnitID, "", m.MemberID, ErrConflict)
		}
		ids[m.MemberID] = true
		paths[normalized] = true
		required = required || m.Required
	}
	if !required {
		return block("missing_member", "At least one received member must be required; review the native boundary.", "review-members", u.UnitID, "", "", nil)
	}
	return nil
}

// allowedHome validates a retained home within this configured corpus without reclassifying it.
// Inputs: catalog home; outputs: scope check. Effects: none; choose during category correction to preserve initial physical home.
func (s *Service) allowedHome(l Location) bool {
	return l.Provider == "b2" && l.Bucket == s.config.Bucket && safePath(l.Key) && strings.HasPrefix(l.Key, s.config.Prefix+"/") && l.VersionID == ""
}

// verify hashes exactly one retained member version using a bounded streaming read.
// Inputs: exact location/digest/size; outputs: independent byte proof. Effects: GET only; choose after copy and during receipt admission.
func (s *Service) verify(ctx context.Context, l Location, digest string, size int64) error {
	if !exact(l) || !validDigest(digest) || size < 0 || size > s.config.MaxMemberBytes {
		return ErrConflict
	}
	r, e := s.provider.Open(ctx, l)
	if e != nil {
		return e
	}
	defer r.Close()
	h := sha256.New()
	reader := io.LimitReader(r, size+1)
	buf := make([]byte, 64*1024)
	var n int64
	for {
		if e = ctx.Err(); e != nil {
			return e
		}
		count, err := reader.Read(buf)
		if count > 0 {
			n += int64(count)
			_, _ = h.Write(buf[:count])
			if n > size {
				return ErrConflict
			}
		}
		if err == io.EOF {
			break
		}
		if err != nil {
			return err
		}
		if count == 0 {
			return io.ErrNoProgress
		}
	}
	if n != size || hex.EncodeToString(h.Sum(nil)) != digest {
		return ErrConflict
	}
	return nil
}

// block creates a Sources-actionable typed failure; inputs: invariant/context; outputs: blocker. Effects: none; choose over generic disabled-state errors.
func block(code, message, action, unit, operation, member string, cause error) *Blocker {
	return &Blocker{Code: code, Message: message, Action: action, UnitID: unit, OperationID: operation, MemberID: member, Cause: cause}
}

// problem preserves not-found/conflict/outage distinctions with selected-source recovery context.
// Inputs: dependency error and IDs; outputs: blocker. Effects: none; choose at external catalog/provider boundaries.
func problem(e error, unit, operation, member string) error {
	var b *Blocker
	if errors.As(e, &b) {
		contextual := *b
		if contextual.UnitID == "" {
			contextual.UnitID = unit
		}
		if contextual.OperationID == "" {
			contextual.OperationID = operation
		}
		if contextual.MemberID == "" {
			contextual.MemberID = member
		}
		return &contextual
	}
	if errors.Is(e, ErrConflict) {
		return block("revision_conflict", "The catalog revision, reserved destination or exact version conflicts; compare the selected operation before retry.", "compare-operation", unit, operation, member, e)
	}
	if errors.Is(e, ErrNotFound) {
		return block("missing_member", "The selected catalog record or exact retained member is absent; locate or associate it before resuming.", "locate-upload-associate", unit, operation, member, e)
	}
	return block("service_unavailable", "The catalog or storage dependency could not be checked; retain this selection and recheck its status.", "dependency-status-retry", unit, operation, member, fmt.Errorf("%w: %v", ErrUnavailable, e))
}

// safeID accepts bounded identifiers without control characters; inputs: ID; outputs: validity. Effects: none; choose for journal/member references, not filenames.
func safeID(v string) bool { return len(v) > 0 && len(v) <= 256 && !strings.ContainsAny(v, "\r\n\x00") }

// safeSlug accepts one stable portable organizer level; inputs: catalog slug; outputs: validity. Effects: none; choose without renaming native member paths.
func safeSlug(v string) bool {
	if len(v) == 0 || len(v) > 80 || v == "." || v == ".." {
		return false
	}
	for _, r := range v {
		if !(r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' || r >= '0' && r <= '9' || r == '-' || r == '_' || r == '.') {
			return false
		}
	}
	return !strings.HasSuffix(v, ".") && safePath(v)
}

// safePath checks canonical portable relative paths; inputs: native/root path; outputs: validity. Effects: none; choose before joining deterministic destinations.
func safePath(v string) bool {
	if v == "" || len(v) > 2048 || path.Clean(v) != v || strings.HasPrefix(v, "/") || strings.ContainsAny(v, "\\\x00\r\n<>:\"|?*") {
		return false
	}
	for _, r := range v {
		if r < 32 {
			return false
		}
	}
	for _, part := range strings.Split(v, "/") {
		if part == ".." || part == "." || part == "" || strings.HasSuffix(part, ".") || strings.HasSuffix(part, " ") {
			return false
		}
		base := strings.ToUpper(strings.SplitN(part, ".", 2)[0])
		if base == "CON" || base == "PRN" || base == "AUX" || base == "NUL" || len(base) == 4 && (strings.HasPrefix(base, "COM") || strings.HasPrefix(base, "LPT")) && base[3] >= '1' && base[3] <= '9' {
			return false
		}
	}
	return true
}

// exact checks complete immutable provider coordinates; inputs: location; outputs: validity. Effects: none; choose before any source GET.
func exact(v Location) bool {
	if !safePath(v.Key) || v.VersionID == "" || v.VersionID == "null" || len(v.VersionID) > 2048 {
		return false
	}
	for _, r := range v.VersionID {
		if r < 32 || r == 127 {
			return false
		}
	}
	if v.Provider == "upload" {
		return v.Bucket == "" && validDigest(v.Key) && v.VersionID == v.Key
	}
	return (v.Provider == "b2" || v.Provider == "r2") && v.Bucket != "" && !strings.ContainsAny(v.Bucket, "/\\?#@:\r\n")
}

// optionalAbsent identifies an explicitly optional declaration without a received exact source pin.
// Inputs: declared member; outputs: omission eligibility for the physical plan. Effects: none; choose without dropping the declaration from the immutable Unit snapshot.
func optionalAbsent(m Member) bool { return !m.Required && m.Source.VersionID == "" }

// validDigest accepts canonical SHA-256; inputs: digest; outputs: validity. Effects: none; choose before accepting retained bytes.
func validDigest(v string) bool {
	if len(v) != 64 {
		return false
	}
	_, e := hex.DecodeString(v)
	return e == nil && strings.ToLower(v) == v
}

// validBoundary recognizes the two approved source declarations; inputs: boundary; outputs: validity. Effects: none; choose independently of category.
func validBoundary(v string) bool { return v == "independent" || v == "atomic-package" }

// validCategory recognizes only accepted SourceCorpus categories; inputs: category; outputs: validity. Effects: none; choose without inventing global classifications.
func validCategory(v string) bool {
	switch v {
	case "social", "sms", "calls", "email", "screenshots", "photos", "video", "audio", "geospatial", "financial", "public-record", "documents", "exports":
		return true
	}
	return false
}

// sameKey compares physical object coordinates independent of provider version; inputs: two locations; outputs: equality. Effects: none; choose only for location matching, never logical identity.
func sameKey(a, b Location) bool {
	return a.Provider == b.Provider && a.Bucket == b.Bucket && a.Key == b.Key
}
