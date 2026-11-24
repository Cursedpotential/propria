package sbvsummary

// The summary as a Temporal Activity on the proffer worker. Byline: Claude Code · Opus 5.5 · 2026-11-23 (task
// sbvsummary).

import (
	"context"
	"errors"
	"io"
	"net/url"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/humancontext"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

const (
	// SummaryActivityName is the registered name of Activities.Summarize.
	SummaryActivityName = "summarize_sms_backup_activity"
	// Error types: invalid requests, unrecognised bytes and an unconfigured worker are final; a read that failed
	// is retried.
	ErrorInvalid       = "SmsSummaryInvalid"
	ErrorConfiguration = "SmsSummaryConfiguration"
	ErrorRead          = "SmsSummaryRead"
)

// SummaryRequest names one backup by reference: an object-store locator (b2://bucket/key), the provider version and
// ETag when known (an empty version reads the current one), and the registry format ID.
type SummaryRequest struct {
	SourceRef         string `json:"source_ref"`
	ProviderVersionID string `json:"provider_version_id,omitempty"`
	ETag              string `json:"etag,omitempty"`
	Format            string `json:"format"`
}

// SourcePins are the coordinates of the bytes actually read.
type SourcePins struct {
	SourceRef         string `json:"source_ref"`
	ProviderVersionID string `json:"provider_version_id,omitempty"`
	ETag              string `json:"etag,omitempty"`
	ByteLength        int64  `json:"byte_length"`
}

// SummaryResult is the Activity output: the pins read and the Summary.
type SummaryResult struct {
	Source  SourcePins `json:"source"`
	Summary Summary    `json:"summary"`
}

// Activities reads backups through the worker's object-store opener. Opener nil fails every call as unconfigured.
// Scratch is the directory for the importer's per-MMS spool files.
type Activities struct {
	Opener  humancontext.SourceOpener
	Scratch string
	// Holders is the number-to-person reference for Summary.Device.Holder; nil leaves the holder null.
	Holders *Holders
}

// locatorKey is the object key of a locator (the backup's path, in which a device folder names the phone's number).
func locatorKey(ref string) string {
	u, err := url.Parse(ref)
	if err != nil {
		return ""
	}
	return strings.TrimPrefix(u.Path, "/")
}

// validLocator accepts scheme://bucket/key with no credentials, query, fragment, backslash or "..".
func validLocator(ref string) bool {
	u, err := url.Parse(ref)
	if err != nil || u.Scheme == "" || u.Host == "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" {
		return false
	}
	key := strings.TrimPrefix(u.Path, "/")
	if key == "" || strings.Contains(key, "\\") {
		return false
	}
	for _, part := range strings.Split(key, "/") {
		if part == ".." {
			return false
		}
	}
	return true
}

// Summarize streams one SMS Backup & Restore XML through SBV and returns its Summary (Activity
// summarize_sms_backup_activity).
//
// Inputs: SummaryRequest (references only). Output: SummaryResult (the pins read and the Summary; no message text).
// Effects: one streamed object-store GET, read to the end in constant memory, with a heartbeat every MiB or five
// seconds; small scratch spool files removed as it goes. Stores nothing. Errors: SmsSummaryInvalid (final) for a bad
// request, another format or bytes SBV does not recognise; SmsSummaryConfiguration (final) when the worker has no
// object store; SmsSummaryRead (retried) when the object cannot be read or the stream breaks. Choose it for SMS
// detection metadata on a Container Studio candidate (ContainerStudioSmsProposeWorkflow).
func (a *Activities) Summarize(ctx context.Context, request SummaryRequest) (SummaryResult, error) {
	if a == nil || a.Opener == nil {
		return SummaryResult{}, temporal.NewNonRetryableApplicationError("the SMS summary has no object store configured on this worker", ErrorConfiguration, nil)
	}
	if !validLocator(request.SourceRef) || len(request.ProviderVersionID) > 512 || len(request.ETag) > 512 {
		return SummaryResult{}, temporal.NewNonRetryableApplicationError("source_ref must be an object locator scheme://bucket/key", ErrorInvalid, nil)
	}
	if _, err := smsFormat(request.Format); err != nil {
		return SummaryResult{}, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	reader, observed, err := a.Opener.Open(ctx, humancontext.Source{SourceRef: request.SourceRef,
		ProviderVersionID: request.ProviderVersionID, ETag: request.ETag, Format: request.Format})
	if err != nil {
		return SummaryResult{}, temporal.NewApplicationError("the backup could not be opened: "+err.Error(), ErrorRead)
	}
	if reader == nil {
		return SummaryResult{}, temporal.NewApplicationError("the object opener returned no reader", ErrorRead)
	}
	defer reader.Close()
	var source io.Reader = reader
	if activity.IsActivity(ctx) {
		source = &heartbeatReader{ctx: ctx, r: reader, last: time.Now()}
	}
	summary, err := SummarizeWith(ctx, source, request.Format, a.Scratch, Options{SourcePath: locatorKey(request.SourceRef), Holders: a.Holders})
	if err != nil {
		if errors.Is(err, ErrFormat) {
			return SummaryResult{}, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
		}
		if ctx.Err() != nil {
			return SummaryResult{}, ctx.Err()
		}
		return SummaryResult{}, temporal.NewApplicationError("the backup could not be read to its end: "+err.Error(), ErrorRead)
	}
	pins := SourcePins{SourceRef: request.SourceRef, ProviderVersionID: observed.ProviderVersionID, ETag: observed.ETag,
		ByteLength: observed.ByteLength}
	if pins.ByteLength <= 0 {
		pins.ByteLength = summary.BytesRead
	}
	return SummaryResult{Source: pins, Summary: summary}, nil
}

// heartbeatReader records the bytes read as the Activity's heartbeat every MiB or five seconds.
type heartbeatReader struct {
	ctx  context.Context
	r    io.Reader
	n    int64
	beat int64
	last time.Time
}

func (h *heartbeatReader) Read(p []byte) (int, error) {
	n, err := h.r.Read(p)
	h.n += int64(n)
	if h.n-h.beat >= 1<<20 || time.Since(h.last) >= 5*time.Second {
		activity.RecordHeartbeat(h.ctx, map[string]int64{"bytes_read": h.n})
		h.beat, h.last = h.n, time.Now()
	}
	return n, err
}
