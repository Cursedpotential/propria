package smsraw

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/csv"
	"errors"
	"fmt"
	"io"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

const (
	formatGoogleFiHistory = "google_fi_history_csv"
	formatGoogleFiTakeout = "google_fi_records_tsv"
)

var fiTakeoutFields = []string{
	"User phone number", "Usage Type", "Start Date/Time", "End Date/Time", "Direction", "Directional Usage",
	"User country", "Remote Country", "Remote phone number", "Equipment ID", "Carrier", "Network Carrier",
	"Network Carrier Start Date/Time", "Is WiFi", "Is Hosted Voice", "Is Hangouts", "Is Voicemail",
}
var fiHistoryDate = regexp.MustCompile(`^Date \(([+-][0-9]{2}:[0-9]{2})\)$`)

func fiFields(raw []byte, tab bool) ([]string, error) {
	p := csv.NewReader(strings.NewReader(string(raw)))
	if tab {
		p.Comma = '\t'
	}
	p.FieldsPerRecord = -1
	row, err := p.Read()
	if err != nil {
		return nil, err
	}
	if _, err := p.Read(); err != io.EOF {
		return nil, errors.New("unexpected extra native record")
	}
	return row, nil
}

// parseFi preserves physical record bytes and byte offsets, uses only the
// source's explicit timezone, and emits account carrier events, not messages.
// The source formats have single-line records. Reject multiline CSV rather than
// silently changing evidence offsets or pretending its remainder is a new event.
func parseFi(ctx context.Context, format string, content io.Reader, emit func(context.Context, parseonly.Record) error) error {
	if format != formatGoogleFiHistory && format != formatGoogleFiTakeout {
		return errors.New("unknown Google Fi source format")
	}
	tab := format == formatGoogleFiTakeout
	reader := bufio.NewReader(content)
	headerBytes, err := reader.ReadBytes('\n')
	if err != nil && err != io.EOF {
		return err
	}
	header, err := fiFields([]byte(strings.TrimPrefix(string(headerBytes), "\uFEFF")), tab)
	if err != nil {
		return fmt.Errorf("Google Fi header: %w", err)
	}
	offset := ""
	if tab {
		if strings.Join(header, "\t") != strings.Join(fiTakeoutFields, "\t") {
			return errors.New("unexpected Google Fi Takeout header")
		}
	} else {
		if len(header) != 7 {
			return errors.New("unexpected Google Fi history header")
		}
		m := fiHistoryDate.FindStringSubmatch(header[0])
		if len(m) != 2 || header[1] != "Time ("+m[1]+")" ||
			strings.Join(header[2:], ",") != "Phone #,Type,Duration,Rate,Cost" {
			return errors.New("Google Fi history lacks explicit matching offset and expected fields")
		}
		offset = m[1]
	}
	position := int64(len(headerBytes))
	for line := 2; ; line++ {
		if err := ctx.Err(); err != nil {
			return err
		}
		raw, readErr := reader.ReadBytes('\n')
		if readErr != nil && readErr != io.EOF {
			return readErr
		}
		if len(raw) == 0 {
			return nil
		}
		start := position
		position += int64(len(raw))
		if strings.TrimSpace(string(raw)) != "" {
			row, err := fiFields(raw, tab)
			if err != nil || len(row) != len(header) {
				return fmt.Errorf("malformed Google Fi native line %d", line)
			}
			fields := make(map[string]string, len(header))
			for i, name := range header {
				fields[name] = row[i]
			}
			meta := map[string]any{"platform": "google_fi", "fields": fields, "message_body_available": false}
			var stamp time.Time
			if tab {
				stamp, err = time.Parse("2006-01-02 15:04:05 Z07:00", row[2])
				meta["raw_timestamp"], meta["precision"] = row[2], "second"
				meta["owner_phone_as_recorded"], meta["remote_phone_as_recorded"] = row[0], row[8]
				meta["usage_type"], meta["direction_as_recorded"] = row[1], row[4]
				meta["event_type"], meta["direction"] = fiTakeoutType(row[1]), fiTakeoutDirection(row[4])
				if row[3] != "" {
					if end, endErr := time.Parse("2006-01-02 15:04:05 Z07:00", row[3]); endErr == nil {
						meta["end_timestamp"] = end.UTC().Format(time.RFC3339Nano)
					}
				}
			} else {
				clock := strings.Join(strings.Fields(row[0]+" "+row[1]), " ") + " " + offset
				stamp, err = time.Parse("Jan 2, 2006 3:04 PM -07:00", clock)
				if err != nil {
					stamp, err = time.Parse("January 2, 2006 3:04 PM -07:00", clock)
				}
				meta["raw_timestamp"], meta["precision"] = row[0]+" "+row[1], "minute"
				meta["source_offset"], meta["remote_phone_as_recorded"] = offset, row[2]
				meta["usage_type"] = row[3]
				meta["event_type"], meta["direction"] = fiHistoryType(row[3])
			}
			if err != nil {
				return fmt.Errorf("invalid Google Fi timestamp at line %d: %w", line, err)
			}
			utc := stamp.UTC()
			rec := parseonly.Record{
				Status: parseonly.StatusParsed, Kind: "object", Metadata: meta,
				OccurredAt: &utc, SourcePos: fmt.Sprintf("line:%d bytes:%d-%d", line, start, position),
				Raw: raw,
			}
			if err := emit(ctx, rec); err != nil {
				return err
			}
		}
		if readErr == io.EOF {
			return nil
		}
	}
}

func fiTakeoutType(usage string) string {
	switch usage {
	case "USAGE_TYPE_CALL":
		return "call"
	case "USAGE_TYPE_RCS":
		return "rcs_event"
	case "USAGE_TYPE_SMS", "USAGE_TYPE_TEXT":
		return "text_event"
	case "USAGE_TYPE_MMS":
		return "mms_event"
	default:
		return "unknown"
	}
}

func fiTakeoutDirection(direction string) string {
	switch direction {
	case "DIRECTION_INCOMING", "DIRECTION_INBOUND":
		return "inbound"
	case "DIRECTION_OUTGOING", "DIRECTION_OUTBOUND":
		return "outbound"
	default:
		return "unknown"
	}
}

func fiHistoryType(usage string) (string, string) {
	switch strings.ToLower(strings.TrimSpace(usage)) {
	case "incoming call", "received call":
		return "call", "inbound"
	case "outgoing call", "placed call":
		return "call", "outbound"
	case "missed call":
		return "missed_call", "inbound"
	case "received text", "incoming text":
		return "text_event", "inbound"
	case "sent text", "outgoing text":
		return "text_event", "outbound"
	default:
		return "unknown", "unknown"
	}
}

func nativeFiRow(n NativeInput, r ProcessRequest, source string, ordinal int, rec parseonly.Record) (map[string]any, error) {
	if rec.Kind != "object" || rec.Content != "" || rec.OccurredAt == nil || len(rec.Raw) == 0 ||
		n.ThreadKey != "" || rec.Metadata["platform"] != "google_fi" || rec.Metadata["message_body_available"] != false {
		return nil, errors.New("invalid metadata-only Google Fi native record")
	}
	row := map[string]any{
		"record_id": n.SHA256 + "_" + strconv.Itoa(ordinal), "record_hash": fmt.Sprintf("%x", sha256.Sum256(rec.Raw)),
		"platform": "google_fi", "format": n.Format, "element": "usage_event",
		"usage_type": rec.Metadata["usage_type"], "event_type": rec.Metadata["event_type"], "direction": rec.Metadata["direction"],
		"date": strconv.FormatInt(rec.OccurredAt.UnixMilli(), 10), "date_sort": rec.OccurredAt.UnixMilli(),
		"raw_timestamp": rec.Metadata["raw_timestamp"], "time_status": "source_offset", "time_precision": rec.Metadata["precision"],
		"message_body_available": false, "remote_phone_as_recorded": rec.Metadata["remote_phone_as_recorded"],
		"source_id": r.SourceID, "source_b2_address": source, "source_b2_version_id": r.VersionID,
		"source_sha256": n.SHA256, "source_position": rec.SourcePos, "ordinal": ordinal,
		"metadata": rec.Metadata, "native_record": rec,
	}
	if owner, exists := rec.Metadata["owner_phone_as_recorded"]; exists {
		row["owner_phone_as_recorded"] = owner
	}
	return row, nil
}
