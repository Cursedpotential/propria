package parseonly

// Probe the actual retained XML decoder's incoming representation.
// This fixture contains no case material and runs only in the VPS task copy.

import (
	"context"
	"strings"
	"testing"
)

func TestIncomingXMLContractProbe(t *testing.T) {
	input := `<smses count="1"><sms address="+15555550123" date="1700000000000" type="5" body="Native &amp; exact" read="0" status="64" protocol="0" sub_id="2" contact_name="Fixture contact" vendor_field="retain-me" /></smses>`
	importer, err := New(FormatSMSBackupXML)
	if err != nil {
		t.Fatal(err)
	}
	var rows []Record
	err = importer.Parse(context.Background(), strings.NewReader(input), func(_ context.Context, row Record) error {
		rows = append(rows, row)
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != 1 {
		t.Fatalf("records=%d, want one retained SMS", len(rows))
	}
	row := rows[0]
	if row.Metadata["Type"] != "5" || row.Metadata["Status"] != "64" {
		t.Fatalf("actual XML metadata does not match the retained Go schema: %v", row.Metadata)
	}
	if !strings.Contains(string(row.Raw), `vendor_field="retain-me"`) {
		t.Fatal("original XML attribute was not retained in the source record")
	}
	_, lowerCaseType := row.Metadata["type"]
	_, vendorInProjection := row.Metadata["vendor_field"]
	t.Logf("source_position=%s; typed_Go_fields=true; lowercase_type=%v; unknown_attribute_in_metadata=%v; unknown_attribute_in_raw=true",
		row.SourcePos, lowerCaseType, vendorInProjection)
}
