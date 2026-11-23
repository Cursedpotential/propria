package parseonly

// ParseMetadata (task sbvsummary): MMS payloads are counted, never decoded or stored, and no file is left behind.
// All values are synthetic test data. Byline: Claude Code · Opus 5.5 · 2026-11-23.

import (
	"context"
	"os"
	"strings"
	"testing"
)

func TestParseMetadataCountsMMSPayloadsWithoutStoringThem(t *testing.T) {
	importer, err := New(FormatSMSBackupXML)
	if err != nil {
		t.Fatal(err)
	}
	scratch := t.TempDir()
	var records []Record
	err = importer.ParseMetadata(context.Background(), strings.NewReader(syntheticSMSBackup), scratch, func(_ context.Context, record Record) error {
		records = append(records, record)
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(records) != 2 {
		t.Fatalf("records = %d, want 2", len(records))
	}
	sms, mms := records[0], records[1]
	if sms.Status != StatusParsed || sms.Content != "synthetic sms & text" || len(sms.Raw) == 0 {
		t.Fatalf("sms record %#v", sms)
	}
	if mms.Status != StatusParsed || len(mms.Raw) != 0 || mms.RawLocator != nil {
		t.Fatalf("mms kept raw bytes: %#v", mms)
	}
	if len(mms.Attachments) != 1 {
		t.Fatalf("mms attachments = %#v", mms.Attachments)
	}
	attachment := mms.Attachments[0]
	if attachment.EncodedBytes != int64(len("aW1hZ2U=")) || attachment.MIME != "image/png" || attachment.OriginalName != "test.png" ||
		attachment.ConversionStatus != "payload_not_read" || attachment.Locator.URI != "" || attachment.DigestSHA256 != "" || attachment.ByteCount != 0 {
		t.Fatalf("attachment %#v", attachment)
	}
	if name, _ := mms.Metadata["ContactName"].(string); name != "Test Contact" {
		t.Fatalf("mms metadata contact name %q", name)
	}
	entries, err := os.ReadDir(scratch)
	if err != nil {
		t.Fatal(err)
	}
	if len(entries) != 0 {
		t.Fatalf("scratch not cleaned: %v", entries)
	}
}

func TestParseMetadataMalformedMMSIsARejectNotAFailure(t *testing.T) {
	importer, err := New(FormatSMSBackupXML)
	if err != nil {
		t.Fatal(err)
	}
	input := `<smses count="2"><mms date="x" msg_box="1"><parts><part seq="0" ct="image/png" data="aW1hZ2U=" /></parts></mms>` +
		`<sms address="+15550000001" date="946684800000" type="1" body="after" /></smses>`
	var statuses []Status
	err = importer.ParseMetadata(context.Background(), strings.NewReader(input), t.TempDir(), func(_ context.Context, record Record) error {
		statuses = append(statuses, record.Status)
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(statuses) != 2 || statuses[0] != StatusRejected || statuses[1] != StatusParsed {
		t.Fatalf("statuses = %v", statuses)
	}
}
