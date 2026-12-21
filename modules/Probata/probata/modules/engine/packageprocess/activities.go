package packageprocess

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/url"
	"strings"

	"github.com/Cursedpotential/probata/engine/acquisition"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

// RangeOpener opens a registered original whole or by byte range, checking the B2 version and ETag pins.
// Inputs: a humancontext.Source with its pins. Outputs: a reader. Effects: read-only provider GET. The production
// implementation is acquisition.HumanObjectSource.
type RangeOpener interface {
	humancontext.SourceOpener
	OpenRange(ctx context.Context, source humancontext.Source, start, end int64) (io.ReadCloser, error)
}

// Activities holds the dependencies of the Go Activities of STEP 2.
// Inputs: the Intake backend URL and service token, and the B2 opener. Outputs: detect_member_format_activity.
// Effects: none at construction. A zero or nil value is a configured-off worker: its Activities fail with a
// non-retryable error naming the missing configuration instead of silently skipping.
type Activities struct {
	BackendURL string
	Opener     RangeOpener
	// E1 settings (Claude Code · Opus 5.5 · 2026-11-16), read once at worker start by profferworker:
	// Registry is the loaded format registry (FORMAT_REGISTRY_FILE); PlatformStore is PLATFORM_STORE
	// ("namespace/database"); BrainStagesEnabled is PACKAGE_BRAIN_STAGES=on (off until B3); ReviewAPIURL is
	// PLATFORM_API_URL, where the review API stores Matt's decisions; Heads answers version-pinned HEADs per scheme
	// for the P1 file creation date. A missing setting fails the Activity that needs it, naming the setting.
	Registry           *FormatRegistry
	PlatformStore      string
	BrainStagesEnabled bool
	ReviewAPIURL       string
	Heads              map[string]ObjectHeader
	HTTP               *http.Client
}

// Registrar is the part of a Temporal worker that registration needs.
type Registrar interface {
	RegisterWorkflowWithOptions(interface{}, workflow.RegisterOptions)
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register installs package processing, member extraction, S5 publication and their Go Activities on a worker.
// Inputs: the registrar, the (possibly nil) Activities and the receipt Activity group. Outputs: four workflow and
// seven Activity registrations: detect_member_format_activity (legacy children), detect_member_registry_activity,
// package_process_bindings_activity, package_file_metadata_proposal_activity, review_decision_lookup_activity,
// package_review_reminder_activity and package_process_receipt_activity. Effects: registry mutation only. A nil
// Activities registers fail-closed Activities, so a member never waits unclaimed; each names the missing setting.
// The Python steps (PythonSteps: resolve, register, enrich, verify, archive, context products, DuckDB, chunk plan) are
// registered on this same Go worker by profferworker.registerPythonSteps and run as capped child processes
// (engine/steprunner). Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1; pymove).
func Register(r Registrar, a *Activities, receipts ReceiptActivities) {
	if a == nil {
		a = &Activities{}
	}
	r.RegisterWorkflowWithOptions(PackageProcessWorkflow, workflow.RegisterOptions{Name: PackageProcessWorkflowName})
	r.RegisterWorkflowWithOptions(MemberExtractWorkflow, workflow.RegisterOptions{Name: MemberExtractWorkflowName})
	r.RegisterWorkflowWithOptions(AnalysisPublishWorkflow, workflow.RegisterOptions{Name: AnalysisPublishWorkflowName})
	r.RegisterWorkflowWithOptions(SelectedMessagesWorkflow, workflow.RegisterOptions{Name: SelectedMessagesWorkflowName})
	r.RegisterActivityWithOptions(a.DetectMemberFormat, activity.RegisterOptions{Name: DetectActivityName})
	r.RegisterActivityWithOptions(a.DetectMemberFromRegistry, activity.RegisterOptions{Name: RegistryDetectActivityName})
	r.RegisterActivityWithOptions(a.ProcessBindings, activity.RegisterOptions{Name: BindingsActivityName})
	r.RegisterActivityWithOptions(a.ProposeFileMetadata, activity.RegisterOptions{Name: MetadataProposalActivityName})
	r.RegisterActivityWithOptions(a.LookupReviewDecision, activity.RegisterOptions{Name: ReviewLookupActivityName})
	r.RegisterActivityWithOptions(a.RecordReviewReminder, activity.RegisterOptions{Name: ReviewReminderActivityName})
	r.RegisterActivityWithOptions(receipts.RecordPackageProcessReceipt, activity.RegisterOptions{Name: ReceiptActivityName})
}

// registeredSource is the part of the Intake backend's /context/source answer detection needs.
type registeredSource struct {
	MatterID          string `json:"matter_id"`
	UnitID            string `json:"unit_id"`
	OccurrenceID      string `json:"occurrence_id"`
	VersionID         string `json:"version_id"`
	SourceRef         string `json:"source_ref"`
	ProviderVersionID string `json:"provider_version_id"`
	SourceKind        string `json:"source_kind"`
	Metadata          struct {
		ByteLength *int64 `json:"byte_length"`
		Bytes      *int64 `json:"bytes"`
		ETag       string `json:"etag"`
	} `json:"metadata"`
}

// DetectMemberFormat reads a member's leading bytes through its pinned B2 version and decides its route.
// Inputs: the trusted actor, matter, package and the member's occurrence and version IDs. Outputs: a Detection
// (detected format, route, DuckDB template, reason). Effects: one Intake backend read of the registered source and
// one version- and ETag-pinned ranged B2 GET of at most PrefixBytes; nothing is written or hashed. Choose it as the
// first step of every member; it detects from bytes only, so a name or declared format never decides a parser.
// The prefix bound limits detection, never extraction, which streams the whole member in later steps.
//
// A container member has no registered source yet (empty OccurrenceID): when SourceRef and ProviderVersionID are set
// the registered-source lookup is skipped, the prefix is read through those pins (ByteLength is the pinned size),
// and the detection is returned without ApplySourceKind, because the member's source kind is derived from this very
// detection afterwards (SourceKindFor) and registered by the next step.
func (a *Activities) DetectMemberFormat(ctx context.Context, in DetectRequest) (Detection, error) {
	var empty Detection
	if a != nil && in.VaultMember != nil {
		if in.VaultMember.Package != in.PackageID {
			return empty, temporal.NewNonRetryableApplicationError("vault member belongs to a different Package", "PackageProcessSelection", nil)
		}
		fileHost := *a
		fileHost.Opener = acquisition.VaultSource{Member: *in.VaultMember}
		a = &fileHost
	}
	if a == nil || a.Opener == nil || strings.TrimSpace(a.BackendURL) == "" {
		return empty, temporal.NewNonRetryableApplicationError("member detection is not configured: set INTAKE_CONTEXT_BACKEND_URL and INTAKE_CONTEXT_BACKEND_TOKEN_FILE on the Go worker", "PackageProcessUnconfigured", nil)
	}
	if in.OccurrenceID == "" && in.VersionID == "" && in.SourceRef != "" && in.ProviderVersionID != "" {
		return a.detectUnregistered(ctx, in)
	}
	if in.Subject == "" || in.MatterID == "" || in.PackageID == "" || in.OccurrenceID == "" || in.VersionID == "" {
		return empty, temporal.NewNonRetryableApplicationError("exact member selection required", "PackageProcessSelection", nil)
	}
	backend, err := sbvadapter.NewContextBackend(a.BackendURL, in.Subject)
	if err != nil {
		return empty, temporal.NewNonRetryableApplicationError("member detection backend configuration is incomplete", "PackageProcessUnconfigured", nil)
	}
	query := url.Values{"matter_id": {in.MatterID}, "occurrence_id": {in.OccurrenceID}, "version_id": {in.VersionID}}
	var registered registeredSource
	if err := backend.Call(ctx, http.MethodGet, "/context/source?"+query.Encode(), nil, &registered); err != nil {
		return empty, err
	}
	if registered.MatterID != in.MatterID || registered.UnitID != in.PackageID || registered.OccurrenceID != in.OccurrenceID || registered.VersionID != in.VersionID || registered.SourceRef == "" || registered.ProviderVersionID == "" {
		return empty, temporal.NewNonRetryableApplicationError("registered source, package or provider version pin differs from the selected member", "PackageProcessSelection", nil)
	}
	source := humancontext.Source{SourceRef: registered.SourceRef, SourceVersionRef: registered.VersionID, ProviderVersionID: registered.ProviderVersionID, ETag: registered.Metadata.ETag}
	if registered.Metadata.ByteLength != nil {
		source.ByteLength = *registered.Metadata.ByteLength
	} else if registered.Metadata.Bytes != nil {
		source.ByteLength = *registered.Metadata.Bytes
	}
	detected, err := a.detectPinned(ctx, source, in.Path)
	if err != nil {
		return empty, err
	}
	return ApplySourceKind(detected, registered.SourceKind), nil
}

// detectUnregistered detects the format of a container member from the pins its package recorded.
// Inputs: a DetectRequest with empty OccurrenceID and VersionID and with SourceRef and ProviderVersionID set.
// Outputs: the Detection of the member's leading bytes, with the table's route and no source-kind downgrade.
// Effects: one version-pinned B2 read of at most PrefixBytes; the Intake backend is not called because nothing is
// registered yet. The identities must still be present, so a request cannot read outside a trusted selection.
func (a *Activities) detectUnregistered(ctx context.Context, in DetectRequest) (Detection, error) {
	var empty Detection
	if in.Subject == "" || in.MatterID == "" || in.PackageID == "" || in.Path == "" {
		return empty, temporal.NewNonRetryableApplicationError("exact member selection required", "PackageProcessSelection", nil)
	}
	source := humancontext.Source{SourceRef: in.SourceRef, SourceVersionRef: in.ProviderVersionID, ProviderVersionID: in.ProviderVersionID, ByteLength: in.ByteLength}
	return a.detectPinned(ctx, source, in.Path)
}

// readPrefix reads at most PrefixBytes from the pinned original.
// Inputs: the registered source with its pins. Outputs: the leading bytes. Effects: one pinned GET, ranged when
// the byte length is registered, otherwise an opened stream that is closed after the prefix.
func (a *Activities) readPrefix(ctx context.Context, source humancontext.Source) ([]byte, error) {
	if source.ByteLength < 0 {
		return nil, temporal.NewNonRetryableApplicationError("registered byte length is invalid", "PackageProcessSelection", nil)
	}
	if source.ByteLength == 0 {
		// Unknown or empty: open the pinned object and read only its first bytes.
		reader, observed, err := a.Opener.Open(ctx, source)
		if err != nil {
			return nil, errors.New("pinned member original unavailable")
		}
		defer reader.Close()
		_ = observed
		return readUpTo(reader, PrefixBytes)
	}
	end := min(source.ByteLength, PrefixBytes)
	reader, err := a.Opener.OpenRange(ctx, source, 0, end)
	if err != nil {
		return nil, errors.New("pinned member prefix unavailable")
	}
	defer reader.Close()
	return readUpTo(reader, end)
}

// readUpTo reads up to limit bytes and treats a short read at EOF as complete.
func readUpTo(reader io.Reader, limit int64) ([]byte, error) {
	data, err := io.ReadAll(io.LimitReader(reader, limit))
	if err != nil {
		return nil, errors.New("pinned member prefix read failed")
	}
	return data, nil
}
