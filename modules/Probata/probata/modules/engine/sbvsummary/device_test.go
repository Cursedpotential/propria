package sbvsummary

// The summary's Device: whose phone the backup came from. All numbers below are synthetic. Byline: Claude Code ·
// Sonnet 5.5 · 2026-11-23 (task sbvdevice).

import (
	"context"
	"fmt"
	"os"
	"strings"
	"testing"
)

const ownLine = "5550001111"

// mmsXML writes one MMS element; addrs are "number:type" pairs.
func mmsXML(box int, id int, addrs ...string) string {
	var b strings.Builder
	fmt.Fprintf(&b, `<mms date="%d" msg_box="%d" read="1" thread_id="1" sub="null" ct_t="application/vnd.wap.multipart.related" m_id="m%d" m_type="128" readable_date="x" contact_name="(Unknown)"><parts><part seq="0" ct="text/plain" name="null" text="hi" /></parts><addrs>`, 1700000000000+int64(id)*1000, box, id)
	for _, a := range addrs {
		parts := strings.SplitN(a, ":", 2)
		fmt.Fprintf(&b, `<addr address="%s" type="%s" charset="106" />`, parts[0], parts[1])
	}
	b.WriteString(`</addrs></mms>`)
	return b.String()
}

func backup(records ...string) string {
	return `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><smses count="` + fmt.Sprint(len(records)) + `">` + strings.Join(records, "") + `</smses>`
}

func smsXML(id int, address string) string {
	return fmt.Sprintf(`<sms protocol="0" address="%s" date="%d" type="%d" body="hello" read="1" status="-1" thread_id="1" readable_date="x" contact_name="Pal" />`, address, 1700000000000+int64(id)*1000, 1+id%2)
}

func summarize(t *testing.T, xml string, opts Options) Summary {
	t.Helper()
	s, err := SummarizeWith(context.Background(), strings.NewReader(xml), "smsbackuprestore_sms_xml", t.TempDir(), opts)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func TestDeviceOwnLineFromSentMMSFromAddress(t *testing.T) {
	var records []string
	for i := 0; i < 4; i++ {
		// Sent MMS: the phone's own line is the from (137); the other parties are to (151).
		records = append(records, mmsXML(2, i, ownLine+":137", fmt.Sprintf("555200000%d:151", i)))
	}
	// A received MMS: someone else is from (137), the own line is to (151).
	records = append(records, mmsXML(1, 9, "5552000001:137", ownLine+":151"))
	holders := NewHolders("people.json", map[string][]string{"Test Holder": {"+1" + ownLine}, "Other": {"+15559998888"}})
	s := summarize(t, backup(records...), Options{Holders: holders})
	d := s.Device
	if d.Number == nil || *d.Number != "+1"+ownLine {
		t.Fatalf("number %v basis %v", d.Number, d.Basis)
	}
	if d.Confidence != "high" || len(d.Candidates) == 0 || d.Candidates[0].Number != "+1"+ownLine || d.Candidates[0].EvidenceCount != 5 {
		t.Fatalf("confidence %q candidates %#v", d.Confidence, d.Candidates)
	}
	if d.Holder == nil || *d.Holder != "Test Holder" {
		t.Fatalf("holder %v basis %v", d.Holder, d.Basis)
	}
	joined := strings.Join(d.Basis, "|")
	if !strings.Contains(joined, "sent MMS from-address (type 137)") || !strings.Contains(joined, "check passed") {
		t.Fatalf("basis %v", d.Basis)
	}
}

func TestDeviceHolderNullWithoutReference(t *testing.T) {
	var records []string
	for i := 0; i < 3; i++ {
		records = append(records, mmsXML(2, i, ownLine+":137", fmt.Sprintf("555200000%d:151", i)))
	}
	d := summarize(t, backup(records...), Options{}).Device
	if d.Number == nil || d.Holder != nil || !contains(d.Basis, "holder not mapped") {
		t.Fatalf("%#v", d)
	}
	// A reference that does not list the number also leaves the holder null and says so.
	d = summarize(t, backup(records...), Options{Holders: NewHolders("people.json", map[string][]string{"X": {"+15559998888"}})}).Device
	if d.Holder != nil || !strings.Contains(strings.Join(d.Basis, "|"), "holder not mapped: number not in people.json") {
		t.Fatalf("%#v", d)
	}
	// A number listed under two people resolves to nobody.
	amb := NewHolders("people.json", map[string][]string{"A": {"+1" + ownLine}, "B": {ownLine}})
	if d = summarize(t, backup(records...), Options{Holders: amb}).Device; d.Holder != nil {
		t.Fatalf("ambiguous holder %v", d.Holder)
	}
}

func TestDeviceNoMMSIsNullAndLow(t *testing.T) {
	s := summarize(t, backup(smsXML(1, "5553334444"), smsXML(2, "5553334444"), smsXML(3, "5553335555")), Options{
		SourcePath: "SourceCorpus/messaging/sms/5550001111/sms.xml"})
	d := s.Device
	if d.Number != nil || d.Holder != nil || d.Confidence != "low" || len(d.Candidates) != 0 {
		t.Fatalf("%#v", d)
	}
	if !strings.Contains(strings.Join(d.Basis, "|"), "no MMS records") {
		t.Fatalf("basis %v", d.Basis)
	}
}

func TestDevicePathBreaksATieAndCorroborates(t *testing.T) {
	// Two sent MMS naming different from-lines: the stream alone proves nothing, the path names one candidate.
	records := []string{mmsXML(2, 1, "5550001111:137", "5552000001:151"), mmsXML(2, 2, "5550002222:137", "5552000002:151")}
	none := summarize(t, backup(records...), Options{}).Device
	if none.Number != nil || none.Confidence != "low" || len(none.Candidates) != 2 {
		t.Fatalf("%#v", none)
	}
	byPath := summarize(t, backup(records...), Options{SourcePath: "casevault/SourceCorpus/messaging/smsbackup/5550002222/sms-20250218025955.xml"}).Device
	if byPath.Number == nil || *byPath.Number != "+15550002222" || byPath.Confidence != "medium" {
		t.Fatalf("%#v", byPath)
	}
	// A folder number that is not a candidate proves nothing (the backup's 14-digit timestamp is not a number either).
	other := summarize(t, backup(records...), Options{SourcePath: "x/5559990000/sms-20250218025955.xml"}).Device
	if other.Number != nil {
		t.Fatalf("%#v", other)
	}
	// A path naming a different candidate than the proven one lowers confidence.
	many := []string{}
	for i := 0; i < 4; i++ {
		many = append(many, mmsXML(2, i, ownLine+":137", fmt.Sprintf("555200000%d:151", i)))
	}
	many = append(many, mmsXML(2, 8, "5550002222:137", "5552000001:151"))
	conflict := summarize(t, backup(many...), Options{SourcePath: "x/5550002222/a.xml"}).Device
	if conflict.Number == nil || *conflict.Number != "+1"+ownLine || conflict.Confidence != "low" {
		t.Fatalf("%#v", conflict)
	}
}

func TestDeviceNumberInNearlyEveryMMSWithoutSentEvidence(t *testing.T) {
	// Received MMS only, the own line is a to-address in groups of changing others; the one number in every MMS is it.
	var records []string
	for i := 0; i < 6; i++ {
		records = append(records, mmsXML(1, i, fmt.Sprintf("555200000%d:137", i), ownLine+":151", fmt.Sprintf("555300000%d:151", i)))
	}
	d := summarize(t, backup(records...), Options{}).Device
	if d.Number == nil || *d.Number != "+1"+ownLine || d.Confidence != "medium" {
		t.Fatalf("%#v", d)
	}
	// One friend and the own line are both in every MMS of a one-to-one thread: the 151 (to) votes decide, not the
	// constant party.
	records = nil
	for i := 0; i < 6; i++ {
		records = append(records, mmsXML(1, i, "5552000009:137", ownLine+":151"))
	}
	d = summarize(t, backup(records...), Options{}).Device
	if d.Number == nil || *d.Number != "+1"+ownLine || d.Confidence != "medium" {
		t.Fatalf("%#v", d)
	}
	if !strings.Contains(strings.Join(d.Basis, "|"), "received MMS to-address (type 151)") {
		t.Fatalf("basis %v", d.Basis)
	}
}

func TestDeviceSampleBackupIsNotGuessed(t *testing.T) {
	d := summarize(t, string(readSample(t)), Options{}).Device
	// The fork's synthetic sample has different from-addresses on every sent MMS: nothing proves one line.
	if d.Number != nil || d.Holder != nil || d.Confidence != "low" {
		t.Fatalf("%#v", d)
	}
	if len(d.Candidates) == 0 || !strings.Contains(strings.Join(d.Basis, "|"), "do not agree") {
		t.Fatalf("candidates %#v basis %v", d.Candidates, d.Basis)
	}
}

func TestLoadHoldersReadsPeopleShape(t *testing.T) {
	dir := t.TempDir()
	path := dir + "/people.json"
	if err := os.WriteFile(path, []byte(`{"_byline":"x","people":{"A B":["+15550001111","(555) 000-2222"]},"accounts":{"A B":["a@b.c"]}}`), 0o600); err != nil {
		t.Fatal(err)
	}
	h, err := LoadHolders(path)
	if err != nil {
		t.Fatal(err)
	}
	if p, ok := h.Lookup("+15550002222"); !ok || p != "A B" || h.Label != "people.json" {
		t.Fatalf("%q %v %q", p, ok, h.Label)
	}
	if _, ok := h.Lookup("+15550003333"); ok {
		t.Fatal("unknown number resolved")
	}
}
