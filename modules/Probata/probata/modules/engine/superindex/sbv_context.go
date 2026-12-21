package superindex

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/sourceformat"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"go.temporal.io/sdk/activity"
)

const SBVExtractContextActivityName = "sbv_extract_context_activity"
const (
	sbvBatchBytes = 4 * 1024 * 1024
	// Match the Intake WireBatch protocol's maximum request length.
	sbvWireMaxRecords = 500
)

// SBVContextActivities streams one registered human-messaging original through the existing SBV parser for its format.
// Inputs: authenticated selection and configured source opener. Outputs: bounded extraction receipts.
// Effects: original GET, private scratch staging and hosted context publication; never custody or models.
type SBVContextActivities struct {
	backendURL, scratchRoot, smsScratchRoot string
	opener                                  humancontext.SourceOpener
	batchRecords                            int
	openSMSAttachmentStore                  func(string) (sbvadapter.CreateOnlyStore, error)
}

// NewSBVContextActivities wires existing backend/object-store transports without reading originals.
// Inputs: backend URL, preprovisioned DeriveScratchDir, source opener and configured record limit.
// Output: Activity implementation. Effects: none; register Extract on the existing Go worker.
func NewSBVContextActivities(backendURL, scratchRoot, smsScratchRoot string, opener humancontext.SourceOpener, batchRecords int, openSMSAttachmentStore func(string) (sbvadapter.CreateOnlyStore, error)) (*SBVContextActivities, error) {
	if opener == nil || strings.TrimSpace(scratchRoot) == "" || strings.TrimSpace(smsScratchRoot) == "" {
		return nil, errors.New("SBV source opener and scratch root required")
	}
	if batchRecords < 1 || batchRecords > sbvWireMaxRecords {
		return nil, fmt.Errorf("SBV batch record limit must be between 1 and %d", sbvWireMaxRecords)
	}
	// Subject belongs to each request; validate static transport settings with a non-persisted sentinel.
	if _, err := sbvadapter.NewContextBackend(backendURL, "configuration-check"); err != nil {
		return nil, err
	}
	return &SBVContextActivities{
		backendURL: backendURL, scratchRoot: scratchRoot, smsScratchRoot: smsScratchRoot, opener: opener,
		batchRecords: batchRecords, openSMSAttachmentStore: openSMSAttachmentStore,
	}, nil
}

// SBVContextReceipt records extraction only; independent verification is a separate Activity.
// Inputs: hosted completion readback. Outputs: source generation/count/digest references; effects: none.
type SBVContextReceipt struct {
	Status        string `json:"status"`
	GenerationKey string `json:"generation_key"`
	RecordCount   int64  `json:"record_count"`
	SHA256        string `json:"sha256"`
	ParserID      string `json:"parser_id"`
	ParserVersion string `json:"parser_version"`
}

type sbvSourceVersion struct {
	MatterID          string `json:"matter_id"`
	UnitID            string `json:"unit_id"`
	OccurrenceID      string `json:"occurrence_id"`
	VersionID         string `json:"version_id"`
	SourceRef         string `json:"source_ref"`
	ProviderVersionID string `json:"provider_version_id"`
	SourceKind        string `json:"source_kind"`
	Metadata          struct {
		ByteLength         *int64 `json:"byte_length"`
		Bytes              *int64 `json:"bytes"`
		ETag               string `json:"etag"`
		DeclaredFormat     string `json:"declared_format"`
		ArchiveMember      string `json:"archive_member"`
		ArchiveMemberBytes int64  `json:"archive_member_bytes"`
	} `json:"metadata"`
}

func sbvSelection(in SynapseRequest) (sbvadapter.ContextSelection, error) {
	if in.Subject == "" || in.MatterID == "" || in.UnitID == "" || in.OccurrenceID == "" || in.VersionID == "" || in.GenerationID == "" {
		return sbvadapter.ContextSelection{}, errors.New("exact SBV source selection required")
	}
	return sbvadapter.ContextSelection{MatterID: in.MatterID, UnitID: in.UnitID, OccurrenceID: in.OccurrenceID, VersionID: in.VersionID, GenerationID: in.GenerationID}, nil
}
func sbvOriginal(source sbvSourceVersion, in SynapseRequest, format string) (humancontext.Source, error) {
	if source.MatterID != in.MatterID || source.UnitID != in.UnitID || source.OccurrenceID != in.OccurrenceID || source.VersionID != in.VersionID || source.SourceKind != "human_messaging" || source.SourceRef == "" || source.ProviderVersionID == "" {
		return humancontext.Source{}, errors.New("SBV registered source selection or native provider version differs")
	}
	uri, err := url.Parse(source.SourceRef)
	vaultMessenger := err == nil && uri.Scheme == "seafile" &&
		(format == parseonly.FormatFacebookJSON || format == parseonly.FormatFacebookHTML)
	if err != nil || (!vaultMessenger && !objectstores.IsSupportedPrimaryScheme(uri.Scheme)) || uri.Host == "" {
		return humancontext.Source{}, errors.New("SBV original must be the registered object-store source")
	}
	out := humancontext.Source{SourceRef: source.SourceRef, SourceVersionRef: source.VersionID, ProviderVersionID: source.ProviderVersionID, ETag: source.Metadata.ETag, Format: format}
	if source.Metadata.ByteLength != nil {
		out.ByteLength = *source.Metadata.ByteLength
	} else if source.Metadata.Bytes != nil {
		out.ByteLength = *source.Metadata.Bytes
	}
	if out.ByteLength < 0 {
		return humancontext.Source{}, errors.New("SBV source byte length invalid")
	}
	return out, nil
}

func (a *SBVContextActivities) openOriginal(ctx context.Context, original humancontext.Source, archiveMember string, memberBytes int64) (io.ReadCloser, humancontext.Source, error) {
	if archiveMember != "" || memberBytes != 0 {
		ranged, ok := a.opener.(acquisition.PinnedRangeOpener)
		if !ok || original.Format != parseonly.FormatIMessageHTML {
			return nil, original, errors.New("SBV ZIP payload requires iMessage HTML and a pinned range opener")
		}
		reader, err := acquisition.OpenPinnedZIPMember(ctx, ranged, original, archiveMember, memberBytes)
		return reader, original, err
	}
	reader, observed, err := a.opener.Open(ctx, original)
	if err != nil {
		return nil, original, err
	}
	if reader == nil {
		return nil, original, errors.New("SBV original opener returned no reader")
	}
	if observed.SourceRef != original.SourceRef || observed.SourceVersionRef != original.SourceVersionRef || observed.ProviderVersionID != original.ProviderVersionID || original.ByteLength > 0 && observed.ByteLength != original.ByteLength || original.ETag != "" && !humancontext.SameETag(original.ETag, observed.ETag) {
		_ = reader.Close()
		return nil, original, errors.New("SBV original provider pins changed")
	}
	return reader, observed, nil
}

type sbvProgressReader struct {
	ctx       context.Context
	reader    io.Reader
	bytes     int64
	records   *int64
	last      time.Time
	lastBytes int64
}

func (r *sbvProgressReader) Read(p []byte) (int, error) {
	if err := r.ctx.Err(); err != nil {
		return 0, err
	}
	n, err := r.reader.Read(p)
	r.bytes += int64(n)
	if r.bytes-r.lastBytes >= 1048576 || time.Since(r.last) >= 5*time.Second {
		activity.RecordHeartbeat(r.ctx, map[string]int64{"source_bytes": r.bytes, "records": *r.records})
		r.last = time.Now()
		r.lastBytes = r.bytes
	}
	return n, err
}

// SBVContextRequest selects one registered member and names its registry format.
// Inputs: the exact source selection, the registry format ID the package run detected (for example
// smsbackuprestore_sms_xml, never an SBV importer ID) and that format's parser ID (sbvadapter.StreamingParserID).
// Outputs: the Extract and sbv_verify_context_activity input. Effects: none. The format travels in the request
// because a container member is registered with no declared format.
// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).
type SBVContextRequest struct {
	SynapseRequest
	Format      string                   `json:"format"`
	ParserID    string                   `json:"parser_id"`
	VaultMember *acquisition.VaultMember `json:"vault_member,omitempty"`
}

// NewSBVContextRequest builds the request for one member and format, with the parser ID from the shared identity.
// Inputs: the selection and the registry format ID. Outputs: the request. Effects: none.
func NewSBVContextRequest(selection SynapseRequest, format string) SBVContextRequest {
	return SBVContextRequest{SynapseRequest: selection, Format: format, ParserID: sbvadapter.StreamingParserID(format)}
}

// sbvBatch is one published wire batch. FirstOrdinal is the 1-based stream ordinal of its first wire record, so
// the Intake side numbers records whose source position is not element:N (2026-11-21, task sbvroutes).
type sbvBatch struct {
	Selection     sbvadapter.ContextSelection `json:"selection"`
	ParserID      string                      `json:"parser_id"`
	ParserVersion string                      `json:"parser_version"`
	FirstOrdinal  int64                       `json:"first_ordinal"`
	WireRecords   []string                    `json:"wire_records"`
}

// Extract preserves every parseonly.Record field and complete wire JSON from streaming SBV parsing.
// Inputs: exact authenticated refs plus the member's registry format and parser ID; original bytes never enter
// Temporal history. Output: extracted receipt. Effects: B2 reads, owned scratch and hosted Surreal publications.
// Choose it for every SBV-routed format, followed by independent SBV verification. It refuses a format with no
// SBV streaming route, a parser ID that is not that format's, and bytes the format's own SBV importer does not
// recognise. Generalised from SMS-only by Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes); SMS behaviour,
// including the 1.5.0 full-attribute wire, is unchanged apart from the parser identity.
func (a *SBVContextActivities) Extract(ctx context.Context, in SBVContextRequest) (SBVContextReceipt, error) {
	var empty SBVContextReceipt
	selection, err := sbvSelection(in.SynapseRequest)
	if err != nil {
		return empty, err
	}
	importerFormat, hintName, err := sbvadapter.StreamingImporter(in.Format)
	if err != nil {
		return empty, err
	}
	parserID := sbvadapter.StreamingParserID(in.Format)
	if in.ParserID != parserID {
		return empty, fmt.Errorf("SBV parser ID %q is not %q for format %q", in.ParserID, parserID, in.Format)
	}
	backend, err := sbvadapter.NewContextBackend(a.backendURL, in.Subject)
	if err != nil {
		return empty, err
	}
	query := url.Values{"matter_id": {in.MatterID}, "occurrence_id": {in.OccurrenceID}, "version_id": {in.VersionID}}
	var registered sbvSourceVersion
	if err := backend.Call(ctx, http.MethodGet, "/context/source?"+query.Encode(), nil, &registered); err != nil {
		return empty, err
	}
	original, err := sbvOriginal(registered, in.SynapseRequest, in.Format)
	if err != nil {
		return empty, err
	}
	if in.VaultMember != nil {
		if in.VaultMember.Package != in.UnitID {
			return empty, errors.New("vault member belongs to a different Package")
		}
		fileHost := *a
		fileHost.opener = acquisition.VaultSource{Member: *in.VaultMember}
		a = &fileHost
	}
	reader, observed, err := a.openOriginal(ctx, original, registered.Metadata.ArchiveMember, registered.Metadata.ArchiveMemberBytes)
	if err != nil {
		return empty, fmt.Errorf("SBV registered original unavailable: %w", err)
	}
	defer func() { _ = reader.Close() }()
	version := sbvadapter.StreamingWireVersion(in.Format)
	if ranged, ok := a.opener.(acquisition.PinnedRangeOpener); ok && version == sbvadapter.StreamingSMSVersion && observed.ByteLength > 0 {
		reader = smsthreads.ResumePinnedBody(ctx, reader, observed.ByteLength, func(ctx context.Context, offset int64) (io.ReadCloser, error) {
			return ranged.OpenRange(ctx, observed, offset, observed.ByteLength)
		})
	}
	var count int64
	progress := &sbvProgressReader{ctx: ctx, reader: reader, records: &count, last: time.Now()}
	probeBytes := parseonly.DetectHeadBytes
	if importerFormat == parseonly.FormatFacebookJSON || importerFormat == parseonly.FormatFacebookHTML || registered.Metadata.ArchiveMember != "" {
		// The export can place its transcript signature after a long page header.
		probeBytes = int(sourceformat.ReadLimit)
	}
	buffered := bufio.NewReaderSize(progress, probeBytes)
	head, peekErr := buffered.Peek(probeBytes)
	if peekErr != nil && peekErr != io.EOF {
		return empty, fmt.Errorf("SBV original prefix read failed: %w", peekErr)
	}
	if detected, ok := parseonly.DetectFormat(head, hintName); !ok || detected != importerFormat {
		return empty, fmt.Errorf("registered source does not match the SBV %s grammar", in.Format)
	}
	var sink parseonly.ImmutableArtifactSink
	if version == sbvadapter.StreamingSMSVersion {
		var attachmentStore sbvadapter.CreateOnlyStore
		if a.openSMSAttachmentStore != nil {
			uri, _ := url.Parse(original.SourceRef)
			attachmentStore, err = a.openSMSAttachmentStore(uri.Scheme)
			if err != nil {
				return empty, err
			}
		}
		sink, err = sbvadapter.NewBesideSourceSink(original.SourceRef, a.smsScratchRoot, attachmentStore, sbvadapter.OriginalXMLRecordStore{
			SourceRef: original.SourceRef, ProviderVersionID: original.ProviderVersionID, ByteLength: observed.ByteLength,
		})
	} else {
		sink, err = sbvadapter.NewSurrealArtifactSink(a.scratchRoot, selection, backend)
	}
	if err != nil {
		return empty, err
	}
	importer, err := parseonly.New(importerFormat)
	if err != nil {
		return empty, err
	}
	// The parser ID and version come from the shared identity (sbvadapter.StreamingParserIdentity), which
	// packageprocess/workflow.go and agent/tools.go also hash; Intake investigation/sbv_context.py validates it.
	batch := sbvBatch{Selection: selection, ParserID: parserID, ParserVersion: version, WireRecords: []string{}}
	var batchBytes int
	digest := sha256.New()
	flush := func() error {
		if len(batch.WireRecords) == 0 {
			return nil
		}
		if err := backend.Call(ctx, http.MethodPost, "/context/sbv/batches", batch, nil); err != nil {
			activity.GetLogger(ctx).Warn("SBV Intake batch write failed", "records", len(batch.WireRecords),
				"wire_bytes", batchBytes, "error", err)
			return err
		}
		batch.WireRecords = []string{}
		activity.RecordHeartbeat(ctx, map[string]int64{"source_bytes": progress.bytes, "records": count})
		return nil
	}
	emit := func(emitCtx context.Context, record parseonly.Record) error {
		if err := emitCtx.Err(); err != nil {
			return err
		}
		wire, err := json.Marshal(record)
		if err != nil {
			return fmt.Errorf("SBV native record encoding failed: %w", err)
		}
		ordinal := count + 1
		if len(batch.WireRecords) == 0 {
			batch.FirstOrdinal = ordinal
		}
		candidate := batch
		candidate.WireRecords = append(append([]string{}, batch.WireRecords...), string(wire))
		body, err := json.Marshal(candidate)
		if err != nil {
			return fmt.Errorf("SBV wire batch encoding failed: %w", err)
		}
		if len(batch.WireRecords) > 0 && len(body) > sbvBatchBytes {
			if err := flush(); err != nil {
				return err
			}
			batch.FirstOrdinal = ordinal
			candidate = batch
			candidate.WireRecords = []string{string(wire)}
			body, err = json.Marshal(candidate)
			if err != nil {
				return fmt.Errorf("SBV wire batch encoding failed: %w", err)
			}
		}
		// A single record larger than sbvBatchBytes is published alone as its own batch: there is no per-record size cap.
		batch.WireRecords = candidate.WireRecords
		batchBytes = len(body)
		digest.Write(wire)
		digest.Write([]byte{'\n'})
		count++
		if len(batch.WireRecords) == a.batchRecords {
			return flush()
		}
		return nil
	}
	if err := importer.ParseWithArtifacts(ctx, buffered, in.VersionID, sink, emit); err != nil {
		return empty, fmt.Errorf("SBV source parsing or artifact publication failed: %w", err)
	}
	// An empty backup is a complete extraction of 0 records, not an error.
	if err := flush(); err != nil {
		return empty, err
	}
	sha := hex.EncodeToString(digest.Sum(nil))
	request := map[string]any{"selection": selection, "parser_id": parserID, "parser_version": version,
		"record_count": count, "sha256": sha, "algorithm": "sbv-wire-ndjson-v1"}
	var complete SBVContextReceipt
	if err := backend.Call(ctx, http.MethodPost, "/context/sbv/complete", request, &complete); err != nil {
		return empty, err
	}
	if complete.Status != "extracted" || complete.RecordCount != count || complete.SHA256 != sha {
		return empty, fmt.Errorf("SBV extraction completion readback differs")
	}
	complete.ParserID = parserID
	complete.ParserVersion = version
	return complete, nil
}
