package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1: the Go Activities of the evolved package workflow).
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task datesfix: AI-chat P1 dates come from the chats, not the file).

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// Settings the E1 Activities read (through Activities fields filled at worker start).
const (
	PlatformStoreEnv = "PLATFORM_STORE"
	BrainStagesEnv   = "PACKAGE_BRAIN_STAGES"
	ReviewAPIURLEnv  = "PLATFORM_API_URL"
)

var messagingMetadataProposers = map[string]func(*Activities, context.Context, MetadataProposalRequest) MetadataProposal{
	parseonly.FormatSMSBackupXML: (*Activities).proposeSMSMetadata,
}

// ObjectHeader answers a version-pinned HEAD; acquisition.LazyObjectClient and *s3.Client both satisfy it.
type ObjectHeader interface {
	HeadObject(context.Context, *s3.HeadObjectInput, ...func(*s3.Options)) (*s3.HeadObjectOutput, error)
}

// platformStorePattern is "namespace/database", for example propria/platform (docs/OWNER-RULES.md).
var platformStorePattern = regexp.MustCompile(`^[A-Za-z0-9_]+/[A-Za-z0-9_]+$`)

// ProcessBindings reports the bindings a run pins at its start: the platform store, the registry version and the
// Brain stages switch (E1 §2d, §2e).
// Inputs: the package ID (for the log only). Outputs: Bindings. Effects: none; it reads the worker's settings. It
// fails non-retryably, naming the setting, when PLATFORM_STORE is unset or malformed or the registry is not loaded.
// Choose it as the first Activity of an E1 run; its answer is recorded in history, so replay never re-reads settings.
func (a *Activities) ProcessBindings(ctx context.Context, in BindingsRequest) (Bindings, error) {
	if a == nil || a.Registry == nil {
		return Bindings{}, temporal.NewNonRetryableApplicationError("format registry not loaded: set "+FormatRegistryEnv+" on the Go worker to the tracked registry/formats.yaml", "PackageProcessUnconfigured", nil)
	}
	store := strings.TrimSpace(a.PlatformStore)
	if !platformStorePattern.MatchString(store) {
		return Bindings{}, temporal.NewNonRetryableApplicationError("platform store not configured: set "+PlatformStoreEnv+" to namespace/database (for example propria/platform)", "PackageProcessUnconfigured", nil)
	}
	return Bindings{PlatformStore: store, RegistryVersion: a.Registry.Version, RegistryFormats: a.Registry.Len(), BrainStagesEnabled: a.BrainStagesEnabled}, nil
}

// DetectMemberFromRegistry detects a member's format from its bytes and resolves it through the format registry.
// Inputs: the legacy DetectRequest plus the registry version the run pinned. Outputs: the Detection with SourceKind
// (for an unregistered member), SourceType and RegistryVersion set. Effects: exactly those of DetectMemberFormat
// (one backend read for a registered member, one pinned ranged B2 GET). It fails non-retryably when the registry is
// not loaded, when the worker's registry differs from the pinned version, or when the detected format is not in the
// registry (fail loudly, never a silent needs_parser). Choose it for E1 children; legacy children keep
// detect_member_format_activity.
func (a *Activities) DetectMemberFromRegistry(ctx context.Context, in RegistryDetectRequest) (Detection, error) {
	if a == nil || a.Registry == nil {
		return Detection{}, temporal.NewNonRetryableApplicationError("format registry not loaded: set "+FormatRegistryEnv+" on the Go worker", "PackageProcessUnconfigured", nil)
	}
	if in.RegistryVersion != a.Registry.Version {
		return Detection{}, temporal.NewNonRetryableApplicationError(fmt.Sprintf("format registry changed since the run started (run pinned %s, worker has %s): start a new run", in.RegistryVersion, a.Registry.Version), "PackageProcessRegistryChanged", nil)
	}
	detected, err := a.DetectMemberFormat(ctx, in.DetectRequest)
	if err != nil {
		return Detection{}, err
	}
	entry, ok := a.Registry.Lookup(detected.DetectedFormat)
	if !ok {
		return Detection{}, temporal.NewNonRetryableApplicationError(fmt.Sprintf("detected format %q is not in the format registry (version %s): add it to registry/formats.yaml", detected.DetectedFormat, a.Registry.Version), "PackageProcessUnknownFormat", nil)
	}
	if in.OccurrenceID == "" {
		kind := SourceKindFor(detected)
		detected = ApplySourceKind(detected, kind)
		detected.SourceKind = kind
	}
	detected.SourceType, detected.RegistryVersion = entry.SourceType, a.Registry.Version
	return detected, nil
}

// p1SourceType proposes P1's source_type from the registry's source type. source_type is the kind only; first,
// second or third party is the separate source_party field, which the device holder decides (B4).
func p1SourceType(registryType string) (json.RawMessage, string) {
	if p1SourceTypes[registryType] {
		return jsonString(registryType), "format registry source_type"
	}
	return json.RawMessage("null"), "format registry gives no source type for this format"
}

func jsonString(value string) json.RawMessage {
	encoded, _ := json.Marshal(value)
	return encoded
}

// notProposedYet is the source of every P1 value nothing proposes before the B4 labels Activity (task D9).
const notProposedYet = "not proposed yet: the B4 labels Activity (D9) fills it; Matt can set it now"

// ProposeFileMetadata builds one file's P1 proposal: each adjustable value, what is proposed and where it came from.
// Inputs: the member's pins, detection, generation and the pinned bindings. Outputs: a MetadataProposal at revision 1
// listing every P1 field that applies (document fields only for documents; content_dates only for AI chats;
// identifier_person only once raw identifiers are known, which B4 provides). Effects: at most one version-pinned B2
// HEAD, for the file creation date (the object's last-modified time); for an AI-chat file, GETs of its parsed records
// at {PLATFORM_API_URL}/context/records (readContentDates). A failed HEAD or read leaves the value null with the
// reason; it never fails the file. Proposed values are never final: Matt approves, corrects or changes them at P1.
// Choose it once per verified file. The B4 labels Activity (D9) extends this answer with real labels behind the same
// field names.
//
// AI chats (Matt 2026-11-16 22:15–22:16, task datesfix, Claude Code · Opus 5.5): the file's own date is kept as
// file_created_at, provenance only ("when it got created that should still be there"), and is never proposed as when
// anything happened or became known. content_dates carries the dates inside the chats, per conversation; discovered_at
// is proposed provisionally from the chats' own first and last message times, never from the file date; with no dated
// message it stays null (Matt 22:20: record the dates provisionally; the horizon is resolved later).
func (a *Activities) ProposeFileMetadata(ctx context.Context, in MetadataProposalRequest) (MetadataProposal, error) {
	if strings.TrimSpace(in.FileKey) == "" || strings.TrimSpace(in.PackageID) == "" {
		return MetadataProposal{}, temporal.NewNonRetryableApplicationError("file key and package required", "PackageProcessSelection", nil)
	}
	if propose := messagingMetadataProposers[in.DetectedFormat]; in.SourceType == "messaging" && propose != nil {
		return propose(a, ctx, in), nil
	}
	null := json.RawMessage("null")
	created, createdSource := null, "no B2 object pin for this member"
	if a != nil && in.SourceRef != "" {
		created, createdSource = a.objectCreated(ctx, in.SourceRef, in.B2Version)
	}
	sourceType, sourceTypeSource := p1SourceType(in.SourceType)
	discovered, discoveredSource := null, "no file creation date to propose from"
	var content *ContentDates
	contentValue, contentSource := null, ""
	if in.SourceType == sourceTypeAIChat {
		createdSource += "; provenance only: when this copy of the file was written, not when anything in the chats happened (Matt 2026-11-16 22:15)"
		discoveredSource = "not proposed from the file date for an AI chat (Matt 2026-11-16 22:15)"
		if a == nil {
			contentSource = "the parsed records cannot be read: no worker settings"
		} else if dates, err := a.readContentDates(ctx, in); err != nil {
			contentSource = "the chats' own dates could not be read: " + err.Error()
		} else {
			content, contentSource = &dates, dates.Source
			contentValue, _ = json.Marshal(dates)
			if dates.FirstMessageAt != "" {
				discovered, _ = json.Marshal(map[string]string{"from": dates.FirstMessageAt, "to": dates.LastMessageAt})
				discoveredSource = "provisional, from the chats' own first and last message times (each conversation's own dates are in " +
					"content_dates); not from the file date (Matt 2026-11-16 22:15); the horizon is settled later (Matt 22:20)"
			} else {
				discoveredSource += "; no message in the chats carries its own time"
			}
		}
	} else if string(created) != "null" {
		discovered, discoveredSource = created, "proposed from the file creation date (owner 2026-11-15 14:21)"
	}
	fields := []ProposedField{
		{Field: "file_created_at", Value: created, Source: createdSource},
		{Field: "device_timezone", Value: null, Source: notProposedYet},
		{Field: "tz_source", Value: null, Source: notProposedYet},
		{Field: "discovered_at", Value: discovered, Source: discoveredSource},
		{Field: "source_type", Value: sourceType, Source: sourceTypeSource},
		{Field: "source_party", Value: null, Source: notProposedYet},
		{Field: "device_holder", Value: null, Source: notProposedYet},
		{Field: "device_id", Value: null, Source: notProposedYet},
		{Field: "platform", Value: null, Source: notProposedYet},
		{Field: "export_tool", Value: null, Source: notProposedYet},
		{Field: "acquired_at", Value: null, Source: notProposedYet},
		{Field: "acquisition_method", Value: null, Source: notProposedYet},
	}
	if in.SourceType == "messaging" {
		fields = append(fields, ProposedField{Field: "backup_holder", Value: null, Source: "The file does not record who held the backup."})
	}
	if in.SourceType == "document" {
		for _, name := range []string{"document_author", "document_date", "document_court", "document_type"} {
			fields = append(fields, ProposedField{Field: name, Value: null, Source: notProposedYet})
		}
	}
	proposal := MetadataProposal{FileKey: in.FileKey, Revision: 1}
	if in.SourceType == sourceTypeAIChat {
		fields = append(fields, ProposedField{Field: "content_dates", Value: contentValue, Source: contentSource})
		if content != nil {
			proposal.ContentRange = content.Range()
		}
	}
	proposal.Fields = fields
	return proposal, nil
}

// objectCreated reads the version-pinned last-modified time of a B2 object.
func (a *Activities) objectCreated(ctx context.Context, sourceRef, versionID string) (json.RawMessage, string) {
	uri, err := url.Parse(sourceRef)
	if err != nil || uri.Host == "" {
		return json.RawMessage("null"), "source reference is not an object URI"
	}
	header := a.Heads[uri.Scheme]
	if header == nil {
		return json.RawMessage("null"), "no object client for scheme " + uri.Scheme
	}
	input := &s3.HeadObjectInput{Bucket: aws.String(uri.Host), Key: aws.String(strings.TrimPrefix(uri.Path, "/"))}
	if versionID != "" {
		input.VersionId = aws.String(versionID)
	}
	out, err := header.HeadObject(ctx, input)
	if err != nil || out.LastModified == nil {
		return json.RawMessage("null"), "B2 HEAD of the pinned version failed"
	}
	return jsonString(out.LastModified.UTC().Format(time.RFC3339)), "B2 object last-modified time of the pinned version"
}

// LookupReviewDecision reads Matt's stored decision from the review API (task S2).
// Inputs: the decision ID the Update carried. Outputs: the StoredDecision exactly as the API answers it. Effects:
// one GET {PLATFORM_API_URL}/v1/reviews/decisions/{decision_id} over the tailnet (the Platform API has no bearer;
// the tailnet is the boundary). 404 fails non-retryably with type ReviewDecisionNotFound; 503 and transport errors
// are retried. Choose it inside a decision Update handler, which then acts only on the stored record.
func (a *Activities) LookupReviewDecision(ctx context.Context, in LookupRequest) (StoredDecision, error) {
	var empty StoredDecision
	if a == nil || strings.TrimSpace(a.ReviewAPIURL) == "" {
		return empty, temporal.NewNonRetryableApplicationError("review decisions cannot be read: set "+ReviewAPIURLEnv+" on the Go worker", "ReviewDecisionNotFound", nil)
	}
	if err := validDecisionID(in.DecisionID); err != nil {
		return empty, err
	}
	client := a.HTTP
	if client == nil {
		client = &http.Client{Timeout: 5 * time.Second}
	}
	endpoint := strings.TrimRight(a.ReviewAPIURL, "/") + "/v1/reviews/decisions/" + url.PathEscape(in.DecisionID)
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, endpoint, nil)
	if err != nil {
		return empty, temporal.NewNonRetryableApplicationError("review API URL is invalid", "ReviewDecisionNotFound", nil)
	}
	response, err := client.Do(request)
	if err != nil {
		return empty, errors.New("review API unreachable")
	}
	defer response.Body.Close()
	switch {
	case response.StatusCode == http.StatusNotFound:
		return empty, temporal.NewNonRetryableApplicationError("decision "+in.DecisionID+" is not stored", "ReviewDecisionNotFound", nil)
	case response.StatusCode < 200 || response.StatusCode >= 300:
		return empty, fmt.Errorf("review API answered HTTP %d", response.StatusCode)
	}
	var stored StoredDecision
	if err := json.NewDecoder(io.LimitReader(response.Body, 1<<20)).Decode(&stored); err != nil {
		return empty, temporal.NewNonRetryableApplicationError("review API answer is not a stored decision", "ReviewDecisionMismatch", nil)
	}
	return stored, nil
}

// RecordReviewReminder records the reminder of everything still waiting on Matt.
// Inputs: the run and its pending reviews. Outputs: the channel used and how many wait. Effects: one worker log
// line per waiting file, in the Activity's own history entry. Owner C6 (2026-11-16): push notifications come later
// and links are sent in replies for now, so the reminder is a durable record, not a message. Choose it only from
// the reminder loop.
func (a *Activities) RecordReviewReminder(ctx context.Context, in ReminderRequest) (ReminderResult, error) {
	logger := activity.GetLogger(ctx)
	for _, review := range in.Reviews {
		logger.Info("package review waiting on Matt", "workflow_id", in.WorkflowID, "package_id", in.PackageID, "file_key", review.FileKey,
			"path", review.Path, "pause", review.Pause, "revision", review.Revision, "waiting_since", review.WaitingSince, "reminders_sent", review.RemindersSent)
	}
	return ReminderResult{Channel: "worker_log", Waiting: len(in.Reviews)}, nil
}
