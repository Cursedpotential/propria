package postgres

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"net/url"
	"os"
	"path/filepath"
	"reflect"

	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/nativereview"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/Cursedpotential/probata/engine/sourceformat"
	"github.com/jackc/pgx/v5"
)

// NativeReviewStore verifies existing source/catalog authority and owns only additive native review metadata.
// Inputs: least-privilege pool, existing memo-verified workflow reader, private catalog receipt root.
// Outputs: optional native review adapter. Effects: none on construction, no catalog/schema mutation.
type NativeReviewStore struct {
	db        SourcePlacementDB
	workflows nativereview.StatusReader
	root      string
}

// NewNativeReviewStore requires actual authority dependencies; no fallback identities or source registration.
// Inputs: configured DB/workflows/root. Outputs: store/error. Effects: validation only.
func NewNativeReviewStore(db SourcePlacementDB, workflows nativereview.StatusReader, root string) (*NativeReviewStore, error) {
	if db == nil || workflows == nil || !filepath.IsAbs(root) {
		return nil, collectionreview.ErrUnavailable
	}
	return &NativeReviewStore{db, workflows, root}, nil
}

// nativeCatalog mirrors the unchanged ai-context-catalog/v1 metadata, never introduces a v2 catalog.
// Inputs/outputs: existing typed JSON. Effects: none; equality against independent SQL readback is required.
type nativeCatalog struct {
	Contract          string                `json:"contract"`
	Operation         string                `json:"operation"`
	SourceVersionID   string                `json:"source_version_id"`
	SourceRef         string                `json:"source_ref"`
	ProviderVersionID string                `json:"provider_version_id"`
	SourceFormat      string                `json:"source_format"`
	OriginalSHA256    string                `json:"original_sha256"`
	PackageRef        string                `json:"package_ref"`
	ManifestRef       string                `json:"manifest_ref"`
	ManifestSHA256    string                `json:"manifest_sha256"`
	ReceiptRef        string                `json:"receipt_ref"`
	ReceiptSHA256     string                `json:"receipt_sha256"`
	Members           []nativeCatalogMember `json:"members"`
}
type nativeCatalogMember struct {
	Path      string `json:"path"`
	SourceRef string `json:"source_ref"`
	ObjectRef string `json:"object_ref"`
	VersionID string `json:"version_id"`
	SHA256    string `json:"sha256"`
	Bytes     int64  `json:"bytes"`
}

// readNativeCatalog opens the exact bounded catalog receipt under the configured private worker root.
// Inputs: trusted progress reference/digest. Outputs: original v1 payload and digest. Effects: local read only.
func (s *NativeReviewStore) readNativeCatalog(ref, digest string) (nativeCatalog, string, error) {
	var zero nativeCatalog
	u, e := url.Parse(ref)
	if e != nil || u.Scheme != "file" || u.Host != "" || u.RawQuery != "" || u.Fragment != "" {
		return zero, "", nativereview.Dependency("catalog_receipt_unavailable")
	}
	rel, e := filepath.Rel(s.root, u.Path)
	if e != nil || !filepath.IsLocal(rel) {
		return zero, "", nativereview.Dependency("catalog_receipt_outside_root")
	}
	root, e := os.OpenRoot(s.root)
	if e != nil {
		return zero, "", nativereview.Dependency("catalog_receipt_unavailable")
	}
	defer root.Close()
	f, e := root.Open(rel)
	if e != nil {
		return zero, "", nativereview.Dependency("catalog_receipt_unavailable")
	}
	defer f.Close()
	stat, e := f.Stat()
	if e != nil || !stat.Mode().IsRegular() || stat.Size() > 256<<10 {
		return zero, "", nativereview.Dependency("catalog_receipt_byte_limit")
	}
	raw, e := io.ReadAll(io.LimitReader(f, (256<<10)+1))
	sum := sha256.Sum256(raw)
	if e != nil || len(raw) > 256<<10 || hex.EncodeToString(sum[:]) != digest {
		return zero, "", nativereview.Dependency("catalog_receipt_digest_mismatch")
	}
	var receipt struct {
		Payload       nativeCatalog `json:"payload"`
		PayloadSHA256 string        `json:"payload_sha256"`
		Status        string        `json:"status"`
	}
	if json.Unmarshal(raw, &receipt) != nil || receipt.Status != "complete" || receipt.Payload.Contract != "ai-context-catalog/v1" {
		return zero, "", nativereview.Dependency("catalog_receipt_invalid")
	}
	return receipt.Payload, receipt.PayloadSHA256, nil
}

// ResolveOriginal derives original UUID/provider/package coordinates from the actual source and fixed catalog.
// Inputs: authenticated scope, opaque source label and actor-verified original workflow progress.
// Outputs: original binding. Effects: read-only SQL/files; no admission or registration for missing inputs.
func (s *NativeReviewStore) ResolveOriginal(ctx context.Context, scope collectionreview.Scope, label, workflow string, p proffer.ContextProgress) (nativereview.Original, error) {
	var zero nativereview.Original
	if collectionreview.ValidateScope(scope) != nil || !nativereview.Bounded(label, 300) || !nativereview.Bounded(workflow, 512) {
		return zero, collectionreview.ErrInvalid
	}
	if p.ActorSubjectUID != scope.ActorSubjectUID {
		return zero, nativereview.Dependency("original_not_owned")
	}
	if !nativereview.ValidUUID(p.SourceVersionRef) || !nativereview.ValidUUID(p.ReceiptRef) {
		return zero, nativereview.Dependency("registered_original_required")
	}
	if p.SourceWorkflowID != "" && p.SourceWorkflowID != workflow {
		return zero, nativereview.Dependency("original_workflow_required")
	}
	if p.Package == nil || !p.Package.Complete || p.Package.CatalogStatus != "complete" {
		return zero, nativereview.Dependency("original_catalog_required")
	}
	catalog, digest, e := s.readNativeCatalog(p.Package.CatalogReceiptRef, p.Package.CatalogReceiptSHA256)
	if e != nil {
		return zero, e
	}
	if catalog.SourceVersionID != p.SourceVersionRef || catalog.ManifestRef != p.Package.ManifestRef || catalog.ManifestSHA256 != p.Package.ManifestSHA256 || catalog.ReceiptRef != p.Package.ReceiptRef || catalog.ReceiptSHA256 != p.Package.ReceiptSHA256 {
		return zero, nativereview.Dependency("catalog_progress_mismatch")
	}
	name := "original.json"
	if sourceformat.CanonicalFormatID(catalog.SourceFormat) == sourceformat.GeminiMarkdown {
		name = "original.md"
	}
	var original nativeCatalogMember
	count := 0
	for _, m := range catalog.Members {
		if m.Path == name {
			original = m
			count++
		}
	}
	if count != 1 || original.SHA256 != catalog.OriginalSHA256 {
		return zero, nativereview.Dependency("catalog_original_required")
	}
	out := nativereview.Original{SourceLabel: label, WorkflowID: workflow, SourceVersionID: p.SourceVersionRef, RegistrationReceiptRef: p.ReceiptRef, SourceRef: catalog.SourceRef, ProviderVersionID: catalog.ProviderVersionID, PackageRef: catalog.PackageRef, SourceFormat: catalog.SourceFormat, CatalogOperation: catalog.Operation, CatalogSHA256: digest, OriginalRef: original.SourceRef, OriginalObjectRef: original.ObjectRef, OriginalObjectVersion: original.VersionID, OriginalSHA256: original.SHA256, OriginalBytes: original.Bytes}
	units := &ContextCollectionUnits{db: s.db}
	tx, e := units.beginSourceUnits(ctx, scope, true)
	if e != nil {
		return zero, e
	}
	defer tx.Rollback(context.WithoutCancel(ctx))
	if e = verifyNativeOriginal(ctx, tx, scope, out); e != nil {
		return zero, e
	}
	return out, nil
}

// verifyNativeOriginal checks actual successful registration and independent unchanged catalog readback.
// Inputs: transaction, scope and original. Outputs: dependency/error. Effects: SELECT only.
func verifyNativeOriginal(ctx context.Context, tx pgx.Tx, scope collectionreview.Scope, o nativereview.Original) error {
	var matched bool
	e := tx.QueryRow(ctx, `SELECT EXISTS(SELECT 1 FROM context.source_version v JOIN context.source s ON s.id=v.source_id
 JOIN context.source_metadata m ON m.source_version_id=v.id AND m.metadata_class='record_native' AND m.extractor_id='context-source-registration'
 JOIN context.activity_receipt ar ON ar.id=m.extraction_activity_receipt_id AND ar.status='success'
 JOIN context.activity_execution ae ON ae.id=ar.activity_execution_id AND ae.source_version_id=v.id
 WHERE v.id=$1::uuid AND ar.id=$2::uuid AND v.workflow_id=$3 AND ae.workflow_id=$3
 AND ae.activity_name='context_register_source_activity' AND ar.result_ref->>'ref_kind'='source_version' AND ar.result_ref->>'ref_id'=v.id::text
 AND v.matter_id=$4::uuid AND v.court_case_id=$5::uuid AND m.metadata->>'matter_id'=$4::uuid::text AND m.metadata->>'court_case_id'=$5::uuid::text
 AND s.source_key=$6 AND m.metadata->>'source_ref'=$6 AND m.metadata->>'provider_version_id'=$7 AND m.metadata->>'package_ref'=$8
 AND v.declared_format=$9 AND m.metadata->>'declared_format'=$9 AND $9 = ANY($10::text[])
 AND m.metadata->>'workflow_id'=$3 AND m.metadata->>'request_id'=v.submission_idempotency_key)`, o.SourceVersionID, o.RegistrationReceiptRef, o.WorkflowID, scope.MatterID, scope.CourtCaseID, o.SourceRef, o.ProviderVersionID, o.PackageRef, o.SourceFormat, nativeAIDeclaredFormats()).Scan(&matched)
	if e != nil {
		return collectionreview.ErrUnavailable
	}
	if !matched {
		return nativereview.Dependency("original_registration_coordinates_mismatch")
	}
	var raw []byte
	e = tx.QueryRow(ctx, `SELECT source_occurrence_api.read_ai_context_package($1::text,$2::text)`, o.CatalogOperation, o.CatalogSHA256).Scan(&raw)
	if e != nil || len(raw) == 0 || len(raw) > 256<<10 {
		return nativereview.Dependency("catalog_independent_readback_unavailable")
	}
	var c nativeCatalog
	if json.Unmarshal(raw, &c) != nil || c.Contract != "ai-context-catalog/v1" || c.Operation != o.CatalogOperation || c.SourceVersionID != o.SourceVersionID || c.SourceRef != o.SourceRef || c.ProviderVersionID != o.ProviderVersionID || c.PackageRef != o.PackageRef || c.SourceFormat != o.SourceFormat || c.OriginalSHA256 != o.OriginalSHA256 {
		return nativereview.Dependency("catalog_original_coordinates_mismatch")
	}
	expected := nativeCatalogMember{Path: "original.json", SourceRef: o.OriginalRef, ObjectRef: o.OriginalObjectRef, VersionID: o.OriginalObjectVersion, SHA256: o.OriginalSHA256, Bytes: o.OriginalBytes}
	if sourceformat.CanonicalFormatID(o.SourceFormat) == sourceformat.GeminiMarkdown {
		expected.Path = "original.md"
	}
	count := 0
	for _, m := range c.Members {
		if reflect.DeepEqual(m, expected) {
			count++
		}
	}
	if count != 1 {
		return nativereview.Dependency("catalog_original_member_mismatch")
	}
	return nil
}

// nativeAIDeclaredFormats lists the declared formats a native AI context registration may carry: the two provider
// declarations and the Gemini Markdown registry ID with the ID it carried before the 2026-11-22 rename.
// Inputs: none. Outputs: the SQL ANY list. Effects: none.
func nativeAIDeclaredFormats() []string {
	return append([]string{"chatgpt", "claude"}, sourceformat.FormatIDsStoredAs(sourceformat.GeminiMarkdown)...)
}
