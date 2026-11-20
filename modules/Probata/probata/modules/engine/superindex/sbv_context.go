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

	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"go.temporal.io/sdk/activity"
)

const SBVExtractContextActivityName = "sbv_extract_context_activity"
const sbvBatchBytes = 4 * 1024 * 1024

// SBVContextActivities streams SMS Backup & Restore originals through the existing SBV parser.
// Inputs: authenticated selection and configured source opener. Outputs: bounded extraction receipts.
// Effects: original GET, private scratch staging and hosted context publication; never custody or models.
type SBVContextActivities struct {
	backendURL, scratchRoot string
	opener                  humancontext.SourceOpener
}

// NewSBVContextActivities wires existing backend/object-store transports without reading originals.
// Inputs: backend URL, preprovisioned DeriveScratchDir and HumanObjectSource opener.
// Output: Activity implementation. Effects: none; register Extract on the existing Go worker.
func NewSBVContextActivities(backendURL, scratchRoot string, opener humancontext.SourceOpener) (*SBVContextActivities, error) {
	if opener == nil || strings.TrimSpace(scratchRoot) == "" {
		return nil, errors.New("SBV source opener and scratch root required")
	}
	// Subject belongs to each request; validate static transport settings with a non-persisted sentinel.
	if _, err := sbvadapter.NewContextBackend(backendURL, "configuration-check"); err != nil {
		return nil, err
	}
	return &SBVContextActivities{backendURL: backendURL, scratchRoot: scratchRoot, opener: opener}, nil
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
		ByteLength     *int64 `json:"byte_length"`
		Bytes          *int64 `json:"bytes"`
		ETag           string `json:"etag"`
		DeclaredFormat string `json:"declared_format"`
	} `json:"metadata"`
}

func sbvSelection(in SynapseRequest) (sbvadapter.ContextSelection, error) {
	if in.Subject == "" || in.MatterID == "" || in.UnitID == "" || in.OccurrenceID == "" || in.VersionID == "" || in.GenerationID == "" {
		return sbvadapter.ContextSelection{}, errors.New("exact SBV source selection required")
	}
	return sbvadapter.ContextSelection{MatterID: in.MatterID, UnitID: in.UnitID, OccurrenceID: in.OccurrenceID, VersionID: in.VersionID, GenerationID: in.GenerationID}, nil
}
func sbvOriginal(source sbvSourceVersion, in SynapseRequest) (humancontext.Source, error) {
	if source.MatterID != in.MatterID || source.UnitID != in.UnitID || source.OccurrenceID != in.OccurrenceID || source.VersionID != in.VersionID || source.SourceKind != "human_messaging" || source.SourceRef == "" || source.ProviderVersionID == "" {
		return humancontext.Source{}, errors.New("SBV registered source selection or native provider version differs")
	}
	uri, err := url.Parse(source.SourceRef)
	if err != nil || uri.Scheme != "b2" || uri.Host == "" {
		return humancontext.Source{}, errors.New("SBV original must be the registered B2 source")
	}
	out := humancontext.Source{SourceRef: source.SourceRef, SourceVersionRef: source.VersionID, ProviderVersionID: source.ProviderVersionID, ETag: source.Metadata.ETag, Format: parseonly.FormatSMSBackupXML}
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

type sbvBatch struct {
	Selection     sbvadapter.ContextSelection `json:"selection"`
	ParserID      string                      `json:"parser_id"`
	ParserVersion string                      `json:"parser_version"`
	WireRecords   []string                    `json:"wire_records"`
}

// Extract preserves every parseonly.Record field and complete wire JSON from streaming SMS parsing.
// Inputs: exact authenticated SynapseRequest refs; original bytes never enter Temporal history.
// Output: extracted receipt. Effects: B2 reads, owned scratch and hosted Surreal publications.
// Choose only for the SBV SMS parser exception, followed by independent SBV verification.
func (a *SBVContextActivities) Extract(ctx context.Context, in SynapseRequest) (SBVContextReceipt, error) {
	var empty SBVContextReceipt
	selection, err := sbvSelection(in)
	if err != nil {
		return empty, err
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
	original, err := sbvOriginal(registered, in)
	if err != nil {
		return empty, err
	}
	reader, observed, err := a.opener.Open(ctx, original)
	if err != nil {
		return empty, errors.New("SBV registered original unavailable")
	}
	if reader == nil {
		return empty, errors.New("SBV original opener returned no reader")
	}
	defer reader.Close()
	if observed.SourceRef != original.SourceRef || observed.SourceVersionRef != original.SourceVersionRef || observed.ProviderVersionID != original.ProviderVersionID || original.ByteLength > 0 && observed.ByteLength != original.ByteLength || original.ETag != "" && !humancontext.SameETag(original.ETag, observed.ETag) {
		return empty, errors.New("SBV original provider pins changed")
	}
	var count int64
	progress := &sbvProgressReader{ctx: ctx, reader: reader, records: &count, last: time.Now()}
	buffered := bufio.NewReaderSize(progress, parseonly.DetectHeadBytes)
	head, peekErr := buffered.Peek(parseonly.DetectHeadBytes)
	if peekErr != nil && peekErr != io.EOF {
		return empty, errors.New("SBV original prefix read failed")
	}
	format, ok := parseonly.DetectFormat(head, "source.xml")
	if !ok || format != parseonly.FormatSMSBackupXML {
		return empty, errors.New("registered source does not match the SBV SMS Backup grammar")
	}
	sink, err := sbvadapter.NewSurrealArtifactSink(a.scratchRoot, selection, backend)
	if err != nil {
		return empty, err
	}
	importer, err := parseonly.New(parseonly.FormatSMSBackupXML)
	if err != nil {
		return empty, err
	}
	// 1.5.0 (Claude Code · Opus 5.5 · 2026-11-20): full attribute capture; keep in step with
	// packageprocess/workflow.go and Intake investigation/sbv_context.py PARSER_VERSION.
	batch := sbvBatch{Selection: selection, ParserID: "sbv_streaming_sms", ParserVersion: "1.5.0", WireRecords: []string{}}
	digest := sha256.New()
	flush := func() error {
		if len(batch.WireRecords) == 0 {
			return nil
		}
		if err := backend.Call(ctx, http.MethodPost, "/context/sbv/batches", batch, nil); err != nil {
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
			return errors.New("SBV native record encoding failed")
		}
		candidate := batch
		candidate.WireRecords = append(append([]string{}, batch.WireRecords...), string(wire))
		body, err := json.Marshal(candidate)
		if err != nil {
			return errors.New("SBV wire batch encoding failed")
		}
		if len(batch.WireRecords) > 0 && (len(candidate.WireRecords) > 500 || len(body) > sbvBatchBytes) {
			if err := flush(); err != nil {
				return err
			}
			candidate = batch
			candidate.WireRecords = []string{string(wire)}
			body, err = json.Marshal(candidate)
			if err != nil {
				return errors.New("SBV wire batch encoding failed")
			}
		}
		// A single record larger than sbvBatchBytes is published alone as its own batch: there is no per-record size cap.
		batch.WireRecords = candidate.WireRecords
		digest.Write(wire)
		digest.Write([]byte{'\n'})
		count++
		if len(batch.WireRecords) == 500 {
			return flush()
		}
		return nil
	}
	if err := importer.ParseWithArtifacts(ctx, buffered, in.VersionID, sink, emit); err != nil {
		return empty, errors.New("SBV source parsing or artifact publication failed")
	}
	// An empty backup is a complete extraction of 0 records, not an error.
	if err := flush(); err != nil {
		return empty, err
	}
	sha := hex.EncodeToString(digest.Sum(nil))
	request := map[string]any{"selection": selection, "record_count": count, "sha256": sha, "algorithm": "sbv-wire-ndjson-v1"}
	var complete SBVContextReceipt
	if err := backend.Call(ctx, http.MethodPost, "/context/sbv/complete", request, &complete); err != nil {
		return empty, err
	}
	if complete.Status != "extracted" || complete.RecordCount != count || complete.SHA256 != sha {
		return empty, fmt.Errorf("SBV extraction completion readback differs")
	}
	complete.ParserID = "sbv_streaming_sms"
	complete.ParserVersion = "1.5.0"
	return complete, nil
}
