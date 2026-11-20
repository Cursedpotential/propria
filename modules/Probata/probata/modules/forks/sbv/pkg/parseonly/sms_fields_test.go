package parseonly

// Every SMS Backup & Restore attribute reaches the parse-only record (owner rule,
// Matt 2026-11-16: "every goddamn field is extracted"). The field key is SyncTech's
// page, saved in the Propria repo at
// docs/references/files/sms-backup-restore/synctech-xml-fields.md.
// All values below are synthetic test data; no real backup is read.
// Byline: Claude Code · Opus 5.5 · 2026-11-20.

import (
	"context"
	"encoding/xml"
	"io"
	"reflect"
	"strings"
	"testing"
)

const syntheticSMSHeaderComment = "File Created By SMS Backup & Restore v99.0.0 on 01/01/2000 00:00:00 (synthetic test data)"

const syntheticSMSBackup = `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<!--` + syntheticSMSHeaderComment + `-->
<?xml-stylesheet type="text/xsl" href="sms.xsl"?>
<smses count="2" backup_set="00000000-test-0000-0000-000000000000" backup_date="946684800000" type="archive" test_root_column="kept">
  <sms protocol="0" address="+15550000001" date="946684800000" date_sent="946684799000" type="1" subject="null" body="synthetic sms &amp; text" toa="null" sc_toa="null" service_center="+15550009999" read="1" status="-1" locked="1" sub_id="2" readable_date="Jan 1, 2000 12:00:00 AM" contact_name="Test Contact" s_chat="1" test_sms_column="" />
  <mms date="946684801000" date_sent="946684800500" msg_box="1" m_type="132" read="1" status="0" locked="0" sub_id="1" ct_t="application/vnd.wap.multipart.related" text_only="0" m_size="5" m_id="mid-test" tr_id="tr-test" restricted="0" sub="null" sub_cs="106" ct_l="http://example.invalid/mms" exp="604800" pri="129" rr="129" resp_st="128" address="+15550000001" readable_date="Jan 1, 2000 12:00:01 AM" contact_name="Test Contact" test_mms_column="kept">
    <parts>
      <part seq="-1" ct="application/smil" name="null" chset="null" cid="&lt;smil&gt;" cl="smil.xml" text="&lt;smil/&gt;" />
      <part seq="0" ct="image/png" name="test.png" chset="null" cid="&lt;test&gt;" cl="test.png" text="null" test_part_column="kept" data="aW1hZ2U=" />
    </parts>
    <addrs>
      <addr address="+15550000001" type="137" charset="106" test_addr_column="kept" />
      <addr address="insert-address-token" type="151" charset="106" />
    </addrs>
  </mms>
</smses>`

const syntheticCallsBackup = `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<!--` + syntheticSMSHeaderComment + `-->
<calls count="1" backup_set="00000000-test-0000-0000-000000000001" backup_date="946684800001" type="archive">
  <call number="+15550000002" duration="42" date="946684802000" type="1" presentation="1" subscription_id="1" subscription_component_name="com.example.test/TestConnectionService" post_dial_digits=",123" readable_date="Jan 1, 2000 12:00:02 AM" contact_name="Test Contact" test_call_column="kept" />
</calls>`

// sourceElement is one element's name and attributes read independently of
// the importer, straight from the test XML.
type sourceElement struct {
	name  string
	attrs map[string]string
}

// sourceElements walks the XML with encoding/xml and returns, in document order,
// the root, sms, mms, part, addr and call elements with every attribute.
func sourceElements(t *testing.T, input string) []sourceElement {
	t.Helper()
	decoder := xml.NewDecoder(strings.NewReader(input))
	var out []sourceElement
	for {
		token, err := decoder.RawToken()
		if err == io.EOF {
			return out
		}
		if err != nil {
			t.Fatal(err)
		}
		start, ok := token.(xml.StartElement)
		if !ok {
			continue
		}
		switch start.Name.Local {
		case "smses", "calls", "sms", "mms", "part", "addr", "call":
			attrs := make(map[string]string, len(start.Attr))
			for _, attr := range start.Attr {
				attrs[attr.Name.Local] = attr.Value
			}
			out = append(out, sourceElement{name: start.Name.Local, attrs: attrs})
		}
	}
}

func parseSynthetic(t *testing.T, input string) []Record {
	t.Helper()
	importer, err := New(FormatSMSBackupXML)
	if err != nil {
		t.Fatal(err)
	}
	var records []Record
	if err := importer.ParseWithArtifacts(context.Background(), strings.NewReader(input), "source-version-test", newImmutableTestSink(t),
		func(_ context.Context, record Record) error {
			records = append(records, record)
			return nil
		}); err != nil {
		t.Fatal(err)
	}
	return records
}

func stringMap(t *testing.T, label string, value any) map[string]string {
	t.Helper()
	raw, ok := value.(map[string]interface{})
	if !ok {
		t.Fatalf("%s is %T, want an attribute map", label, value)
	}
	out := make(map[string]string, len(raw))
	for key, item := range raw {
		text, ok := item.(string)
		if !ok {
			t.Fatalf("%s[%s] is %T, want string", label, key, item)
		}
		out[key] = text
	}
	return out
}

func objectAt(t *testing.T, label string, value any, index int) map[string]interface{} {
	t.Helper()
	list, ok := value.([]interface{})
	if !ok || index >= len(list) {
		t.Fatalf("%s is %T (len?) without index %d", label, value, index)
	}
	object, ok := list[index].(map[string]interface{})
	if !ok {
		t.Fatalf("%s[%d] is %T", label, index, list[index])
	}
	return object
}

func assertNamed(t *testing.T, label string, object map[string]interface{}, want map[string]string) {
	t.Helper()
	for field, value := range want {
		if object[field] != value {
			t.Fatalf("%s.%s = %#v, want %q", label, field, object[field], value)
		}
	}
}

func assertBackupRoot(t *testing.T, record Record, root sourceElement) {
	t.Helper()
	value, ok := record.Metadata["BackupRoot"].(map[string]interface{})
	if !ok {
		t.Fatalf("%s BackupRoot missing: %#v", record.SourcePos, record.Metadata["BackupRoot"])
	}
	if got := stringMap(t, "BackupRoot.Attributes", value["Attributes"]); !reflect.DeepEqual(got, root.attrs) {
		t.Fatalf("root attributes = %v, want %v", got, root.attrs)
	}
	assertNamed(t, "BackupRoot", value, map[string]string{
		"Element": root.name, "Count": root.attrs["count"], "BackupSet": root.attrs["backup_set"],
		"BackupDate": root.attrs["backup_date"], "Type": root.attrs["type"],
		"HeaderComment": syntheticSMSHeaderComment,
	})
}

func TestSMSBackupEveryAttributeReachesTheRecord(t *testing.T) {
	elements := sourceElements(t, syntheticSMSBackup)
	// root, sms, mms, part, part, addr, addr
	if len(elements) != 7 {
		t.Fatalf("fixture elements = %d", len(elements))
	}
	records := parseSynthetic(t, syntheticSMSBackup)
	if len(records) != 2 || records[0].SourcePos != "element:1" || records[1].SourcePos != "element:2" {
		t.Fatalf("records = %d, positions must not count the root: %+v", len(records), records)
	}
	for _, record := range records {
		if record.Status != StatusParsed {
			t.Fatalf("%s status %s: %s", record.SourcePos, record.Status, record.StatusReason)
		}
		assertBackupRoot(t, record, elements[0])
	}

	sms := records[0].Metadata
	if got := stringMap(t, "sms.Attributes", sms["Attributes"]); !reflect.DeepEqual(got, elements[1].attrs) {
		t.Fatalf("sms attributes = %v, want %v", got, elements[1].attrs)
	}
	assertNamed(t, "sms", sms, map[string]string{"DateSent": "946684799000", "Locked": "1", "SChat": "1"})

	mms := records[1].Metadata
	if got := stringMap(t, "mms.Attributes", mms["Attributes"]); !reflect.DeepEqual(got, elements[2].attrs) {
		t.Fatalf("mms attributes = %v, want %v", got, elements[2].attrs)
	}
	assertNamed(t, "mms", mms, map[string]string{
		"DateSent": "946684800500", "Status": "0", "Locked": "0", "SubID": "1", "TextOnly": "0",
		"Restricted": "0", "SubCS": "106", "CTL": "http://example.invalid/mms", "Exp": "604800",
		"Pri": "129", "RespSt": "128",
	})
	for index, source := range elements[3:5] {
		part := objectAt(t, "mms.Parts", mms["Parts"], index)
		want := make(map[string]string, len(source.attrs))
		for key, value := range source.attrs {
			want[key] = value
		}
		if _, present := want["data"]; present {
			want["data"] = "" // the payload is the attachment artifact, never held here
		}
		if got := stringMap(t, "part.Attributes", part["Attributes"]); !reflect.DeepEqual(got, want) {
			t.Fatalf("part %d attributes = %v, want %v", index, got, want)
		}
		assertNamed(t, "part", part, map[string]string{"CID": source.attrs["cid"]})
	}
	for index, source := range elements[5:7] {
		addr := objectAt(t, "mms.Addrs", mms["Addrs"], index)
		if got := stringMap(t, "addr.Attributes", addr["Attributes"]); !reflect.DeepEqual(got, source.attrs) {
			t.Fatalf("addr %d attributes = %v, want %v", index, got, source.attrs)
		}
	}
	if len(records[1].Attachments) != 1 || records[1].Attachments[0].ByteCount != int64(len("image")) {
		t.Fatalf("attachment handling changed: %+v", records[1].Attachments)
	}
}

func TestCallsBackupEveryAttributeReachesTheRecord(t *testing.T) {
	elements := sourceElements(t, syntheticCallsBackup)
	if len(elements) != 2 {
		t.Fatalf("fixture elements = %d", len(elements))
	}
	records := parseSynthetic(t, syntheticCallsBackup)
	if len(records) != 1 || records[0].Kind != "call" || records[0].SourcePos != "element:1" {
		t.Fatalf("records = %+v", records)
	}
	assertBackupRoot(t, records[0], elements[0])
	call := records[0].Metadata
	if got := stringMap(t, "call.Attributes", call["Attributes"]); !reflect.DeepEqual(got, elements[1].attrs) {
		t.Fatalf("call attributes = %v, want %v", got, elements[1].attrs)
	}
	assertNamed(t, "call", call, map[string]string{
		"SubscriptionComponentName": "com.example.test/TestConnectionService", "PostDialDigits": ",123",
	})
}
