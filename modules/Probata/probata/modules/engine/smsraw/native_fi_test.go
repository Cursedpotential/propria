package smsraw

import (
	"bytes"
	"context"
	"strings"
	"testing"
	"time"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

func TestFiHistoryPreservesExactCarrierEvent(t *testing.T) {
	header := "Date (-04:00),Time (-04:00),Phone #,Type,Duration,Rate,Cost\r\n"
	line := "\"May\u00a017,\u00a02026\",12:16\u202fPM,Unknown,Received text,0:00,0,0\r\n"
	var got parseonly.Record
	err := parseFi(context.Background(), formatGoogleFiHistory, strings.NewReader(header+line), func(_ context.Context, rec parseonly.Record) error {
		got = rec
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(got.Raw, []byte(line)) || got.Content != "" || got.Sender != "" || got.OccurredAt.Format(time.RFC3339) != "2026-05-17T16:16:00Z" {
		t.Fatalf("wrong carrier evidence record: %+v", got)
	}
	row, err := nativeFiRow(NativeInput{Format: formatGoogleFiHistory, SHA256: "pinned"}, ProcessRequest{VersionID: "version"}, "source", 1, got)
	if err != nil {
		t.Fatal(err)
	}
	if row["event_type"] != "text_event" || row["direction"] != "inbound" || row["time_precision"] != "minute" || row["message_body_available"] != false || row["source_b2_version_id"] != "version" {
		t.Fatalf("wrong projection: %v", row)
	}
	for _, key := range []string{"body", "thread_key", "owner_phone_as_recorded"} {
		if _, exists := row[key]; exists {
			t.Fatalf("invented field: %s", key)
		}
	}
}

func TestFiTakeoutDistinctAccountAndUsage(t *testing.T) {
	header := strings.Join(fiTakeoutFields, "\t") + "\n"
	line := "+12025550101\tUSAGE_TYPE_CALL\t2025-01-09 23:07:14 Z\t2025-01-09 23:07:20 Z\tDIRECTION_OUTGOING\tDuration: 1\tUS\tUS\t+12025550102\t\tTMOBILE\tUNKNOWN\t2025-01-09 00:00:00 Z\tfalse\tfalse\tfalse\tfalse"
	count := 0
	err := parseFi(context.Background(), formatGoogleFiTakeout, strings.NewReader(header+line), func(_ context.Context, rec parseonly.Record) error {
		count++
		if !bytes.Equal(rec.Raw, []byte(line)) || rec.OccurredAt.Format(time.RFC3339) != "2025-01-09T23:07:14Z" {
			t.Fatalf("bad source record: %+v", rec)
		}
		row, err := nativeFiRow(NativeInput{Format: formatGoogleFiTakeout, SHA256: "pin"}, ProcessRequest{VersionID: "version"}, "source", count, rec)
		if err != nil {
			return err
		}
		if row["owner_phone_as_recorded"] != "+12025550101" || row["remote_phone_as_recorded"] != "+12025550102" || row["direction"] != "outbound" || row["event_type"] != "call" {
			t.Fatalf("wrong account event: %v", row)
		}
		return nil
	})
	if err != nil || count != 1 {
		t.Fatalf("count %d error %v", count, err)
	}
}

func TestFiRejectedMalformedAndEmptyHistory(t *testing.T) {
	header := "Date (-04:00),Time (-04:00),Phone #,Type,Duration,Rate,Cost\n"
	count := 0
	emit := func(_ context.Context, _ parseonly.Record) error { count++; return nil }
	if err := parseFi(context.Background(), formatGoogleFiHistory, strings.NewReader(header), emit); err != nil || count != 0 {
		t.Fatalf("header only should produce no rows: %d %v", count, err)
	}
	if err := parseFi(context.Background(), formatGoogleFiHistory, strings.NewReader(header+"not a date,12:35 PM,Unknown,Missed call,,,\n"), emit); err == nil || count != 0 {
		t.Fatalf("must reject invalid source timestamp before write: %d %v", count, err)
	}
	if !wholeNativeSource(formatGoogleFiHistory) || !wholeNativeSource(formatGoogleFiTakeout) || wholeNativeSource(parseonly.FormatGoogleVoice) {
		t.Fatal("wrong native source scope")
	}
}
