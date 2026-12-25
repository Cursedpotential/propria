package smsraw

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"reflect"
	"strconv"
	"time"

	"github.com/Cursedpotential/probata/engine/dedicatedelt"
)

const (
	formatGoogleFiHistory = dedicatedelt.FormatGoogleFiHistory
	formatGoogleFiTakeout = dedicatedelt.FormatGoogleFiRecords
	formatGooglePhotos    = dedicatedelt.FormatGooglePhotosComments
)

// stageStructuredNative is a transport adapter, not a parser: one named
// retained DuckDB query processes the exact pinned source. The existing
// native stage owns scratch output, approved count and whole-byte digest,
// and will not publish anything unless the client verifies the terminal
// template/SHA/count and the native writer completes its own source check.
func stageStructuredNative(ctx context.Context, n NativeInput, r ProcessRequest, source string, original io.Reader, rows io.Writer) (int, error) {
	sql, ok := dedicatedelt.NativeRawTemplate(n.Format)
	if !ok {
		return 0, errors.New("no retained native raw DuckDB template")
	}
	client, err := dedicatedelt.FromEnv()
	if err != nil {
		return 0, err
	}
	if client == nil {
		return 0, errors.New("native raw DuckDB service is not configured")
	}
	templateSHA := dedicatedelt.TemplateHash(sql)
	stream, err := client.Extract(ctx, n.Format, templateSHA, source, original, r.SourceSize)
	if err != nil {
		return 0, err
	}
	defer stream.Close()
	encoder := json.NewEncoder(rows)
	ordinal := 0
	for {
		raw, err := stream.Next(ctx)
		if errors.Is(err, io.EOF) {
			return ordinal, nil
		}
		if err != nil {
			return 0, err
		}
		ordinal++
		if ordinal > n.ExpectedCount {
			return 0, errors.New("native DuckDB extraction exceeded the reviewed count")
		}
		row, err := structuredNativeRow(n, r, source, templateSHA, ordinal, raw)
		if err != nil {
			return 0, fmt.Errorf("native DuckDB row %d: %w", ordinal, err)
		}
		if err := encoder.Encode(row); err != nil {
			return 0, err
		}
	}
}

func decodeNativeJSONObject(data []byte) (map[string]any, error) {
	var out map[string]any
	d := json.NewDecoder(bytes.NewReader(data))
	d.UseNumber()
	if err := d.Decode(&out); err != nil || out == nil {
		return nil, errors.New("invalid structured native JSON object")
	}
	var extra any
	if err := d.Decode(&extra); err != io.EOF {
		return nil, errors.New("trailing data in structured native JSON")
	}
	return out, nil
}

// structuredNativeRow projects the retained template's generic contract into
// the explicitly authorized raw table. Its JSON row is derived, not a byte
// fragment of the original. The original source SHA, exact version and native
// record ordinal are the evidence anchor; no counterfeit raw byte hash, byte
// position, message body, sender or recipient is invented.
func structuredNativeRow(n NativeInput, r ProcessRequest, source, templateSHA string, ordinal int, raw json.RawMessage) (map[string]any, error) {
	var envelope struct {
		Stored   string `json:"stored_bytes"`
		Fields   string `json:"native_fields"`
		Metadata string `json:"native_metadata"`
	}
	if err := json.Unmarshal(raw, &envelope); err != nil || envelope.Stored == "" || envelope.Fields == "" || envelope.Metadata == "" || ordinal < 1 {
		return nil, errors.New("invalid retained native row envelope")
	}
	fields, err := decodeNativeJSONObject([]byte(envelope.Fields))
	if err != nil {
		return nil, err
	}
	meta, err := decodeNativeJSONObject([]byte(envelope.Metadata))
	if err != nil {
		return nil, err
	}
	stored, err := decodeNativeJSONObject([]byte(envelope.Stored))
	if err != nil {
		return nil, err
	}
	rowOrdinal, _ := meta["record_ordinal"].(json.Number)
	if rowOrdinal.String() != strconv.Itoa(ordinal) || meta["duckdb_template"] != n.Format ||
		meta["stored_bytes_representation"] != "duckdb_canonical_source_row_json" ||
		meta["source_byte_offsets_available"] != false || !reflect.DeepEqual(meta["source_row"], stored) {
		return nil, errors.New("native template source row or ordinal differs from the reviewed source contract")
	}
	timestamp, _ := fields["occurred_at"].(string)
	stamp, err := time.Parse(time.RFC3339Nano, timestamp)
	if err != nil {
		return nil, errors.New("native template did not provide an explicit source timestamp")
	}
	rawStamp, _ := fields["raw_timestamp"].(string)
	if rawStamp == "" {
		return nil, errors.New("native template did not retain its source timestamp")
	}
	projection, err := json.Marshal(map[string]any{"fields": fields, "metadata": meta})
	if err != nil {
		return nil, err
	}
	row := map[string]any{
		"record_id":                n.SHA256 + "_" + strconv.Itoa(ordinal),
		"derived_row_sha256":       fmt.Sprintf("%x", sha256.Sum256([]byte(envelope.Stored))),
		"native_projection_sha256": fmt.Sprintf("%x", sha256.Sum256(projection)),
		"record_payload_kind":      "duckdb_canonical_source_row_json",
		"format":                   n.Format, "source_id": r.SourceID, "source_b2_address": source, "source_b2_version_id": r.VersionID,
		"source_sha256": n.SHA256, "ordinal": ordinal, "template_sha256": templateSHA,
		"source_position": fmt.Sprintf("record_ordinal:%d", ordinal), "source_byte_offsets_available": false,
		"date": strconv.FormatInt(stamp.UnixMilli(), 10), "date_sort": stamp.UnixMilli(), "raw_timestamp": rawStamp,
		"metadata": meta, "native_record": stored,
	}
	if archive := archiveSource(r.SourceStore); archive != nil {
		row["archive_member"] = archive.Member
		row["archive_lineage"] = archive
		row["source_manifest_sha256"] = r.SourceStore.Pin.Manifest
	}
	copyField := func(key string) {
		if val, ok := fields[key]; ok && val != nil {
			row[key] = val
		}
	}
	direction, _ := fields["direction"].(string)
	event, _ := fields["event_type"].(string)
	if n.Format == formatGooglePhotos {
		if direction != "unknown" || fields["identity_resolution"] != "unresolved_missing_author_and_recipients" {
			return nil, errors.New("Photos source does not establish a sender or recipient")
		}
		if event != "comment" && event != "reaction" {
			return nil, errors.New("unexpected Photos interaction")
		}
		body, isText := fields["body"].(string)
		liked, hasLiked := fields["liked"].(bool)
		if !isText || (event == "comment" && body == "") || (event == "reaction" && (body != "" || !hasLiked)) {
			return nil, errors.New("Photos interaction lacks its source text or reaction flag")
		}
		url, _ := fields["content_url"].(string)
		if url == "" {
			return nil, errors.New("Photos source content reference missing")
		}
		row["platform"], row["element"], row["time_status"] = "google_photos", event, "source_epoch"
		row["source_position"] = fmt.Sprintf("sharedAlbumComments[%d]", ordinal-1)
		row["body"], row["content_url"], row["event_type"], row["direction"] = body, url, event, direction
		copyField("identity_resolution")
		copyField("content_owner_name")
		if hasLiked {
			row["liked"] = liked
		}
	} else {
		if n.Format != formatGoogleFiHistory && n.Format != formatGoogleFiTakeout {
			return nil, errors.New("unexpected native raw format")
		}
		if fields["message_body_available"] != false || fields["record_kind"] != "object" || (direction != "inbound" && direction != "outbound" && direction != "unknown") || event == "" {
			return nil, errors.New("Fi metadata must not represent a message body")
		}
		if _, present := fields["body"]; present {
			return nil, errors.New("Fi export cannot supply a message body")
		}
		row["platform"], row["element"], row["time_status"] = "google_fi", "usage_event", "source_offset"
		row["event_type"], row["direction"], row["message_body_available"] = event, direction, false
		for _, key := range []string{"usage_type", "time_precision", "remote_phone_as_recorded", "owner_phone_as_recorded", "direction_as_recorded", "end_timestamp", "source_offset"} {
			copyField(key)
		}
		if n.Format == formatGoogleFiHistory {
			if _, present := row["owner_phone_as_recorded"]; present {
				return nil, errors.New("Fi portal file lacks an account line")
			}
		}
	}
	return row, nil
}
