package sbvsummary

// Byline: Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary). The large inputs are generated on the fly; no large
// file is committed. Field checks use the SBV fork's synthetic sample backup.

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"runtime"
	"strings"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/humancontext"
	"go.temporal.io/sdk/temporal"
)

const sampleBackup = "../../forks/sbv/backend/testdata/sample_backup.xml"

func readSample(t *testing.T) []byte {
	t.Helper()
	data, err := os.ReadFile(sampleBackup)
	if err != nil {
		t.Fatal(err)
	}
	return data
}

func TestSummarizeSampleBackupFields(t *testing.T) {
	data := readSample(t)
	scratch := t.TempDir()
	summary, err := Summarize(context.Background(), bytes.NewReader(data), "smsbackuprestore_sms_xml", scratch)
	if err != nil {
		t.Fatal(err)
	}
	if summary.Root != "smses" || summary.DeclaredCount == nil || *summary.DeclaredCount != 95 {
		t.Fatalf("root/count %q %v", summary.Root, summary.DeclaredCount)
	}
	if summary.Kinds["sms"] != 55 || summary.Kinds["mms"] != 5 || summary.Kinds["call"] != 10 || summary.Rejected != 0 || summary.RecordsSeen != 70 {
		t.Fatalf("counts kinds=%v seen=%d rejected=%d", summary.Kinds, summary.RecordsSeen, summary.Rejected)
	}
	if summary.BytesRead != int64(len(data)) {
		t.Fatalf("bytes read %d of %d", summary.BytesRead, len(data))
	}
	if summary.FirstAt == nil || summary.FirstAt.UnixMilli() != 1699550400000 || summary.LastAt == nil || summary.LastAt.UnixMilli() != 1700910000000 {
		t.Fatalf("dates %v %v", summary.FirstAt, summary.LastAt)
	}
	if summary.ParserID != "sbv_streaming:smsbackuprestore_sms_xml" || summary.Format != "smsbackuprestore_sms_xml" {
		t.Fatalf("identity %q %q", summary.ParserID, summary.Format)
	}
	var mom *Person
	for i := range summary.People {
		if summary.People[i].Identity == "+15551234567" {
			mom = &summary.People[i]
		}
		if summary.People[i].Identity == "self" || summary.People[i].Identity == "" {
			t.Fatalf("placeholder identity listed: %#v", summary.People[i])
		}
	}
	if mom == nil || !contains(mom.ContactNames, "Mom") || mom.Records == 0 || mom.Sent == 0 || mom.Received == 0 {
		t.Fatalf("Mom identity %#v in %#v", mom, summary.People)
	}
	if int64(len(summary.People)) != summary.PeopleTotal || summary.PeopleOverflow {
		t.Fatalf("people bound %d/%d", len(summary.People), summary.PeopleTotal)
	}
	if entries, _ := os.ReadDir(scratch); len(entries) != 0 {
		t.Fatalf("scratch left files: %v", entries)
	}
}

func TestSummarizeRefusesOtherFormatsAndBytes(t *testing.T) {
	if _, err := Summarize(context.Background(), strings.NewReader("<smses/>"), "imessage_txt", ""); !errors.Is(err, ErrFormat) {
		t.Fatalf("other format: %v", err)
	}
	if _, err := Summarize(context.Background(), strings.NewReader("hello, world"), "smsbackuprestore_sms_xml", ""); !errors.Is(err, ErrFormat) {
		t.Fatalf("other bytes: %v", err)
	}
}

func TestSummarizeCallsBackup(t *testing.T) {
	input := `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><calls count="2">` +
		`<call number="5550000002" duration="42" date="946684802000" type="1" contact_name="Test Contact" />` +
		`<call number="+15550000002" duration="0" date="946684900000" type="3" contact_name="Test Contact" /></calls>`
	summary, err := Summarize(context.Background(), strings.NewReader(input), "smsbackuprestore_calls_xml", t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if summary.Root != "calls" || summary.Kinds["call"] != 2 || len(summary.People) != 1 || summary.People[0].Calls != 2 ||
		summary.People[0].Identity != "+15550000002" || !contains(summary.People[0].ContactNames, "Test Contact") {
		t.Fatalf("calls summary %#v", summary)
	}
}

// syntheticBackup generates an SMS Backup & Restore XML of n records on the fly: SMS from a rotating set of
// identities and, every mmsEvery records, an MMS with an inline payloadBytes-long base64 part. It counts the bytes it
// has produced, and every sampleEvery records it calls sample (used to read the heap while the parser runs).
type syntheticBackup struct {
	n, next, mmsEvery, payloadBytes, people, sampleEvery int
	buf                                                  bytes.Buffer
	produced                                             int64
	header, footer                                       bool
	sample                                               func()
}

func (g *syntheticBackup) Read(p []byte) (int, error) {
	for g.buf.Len() < len(p) {
		switch {
		case !g.header:
			fmt.Fprintf(&g.buf, "<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>\n<smses count=\"%d\" backup_date=\"946684800000\">\n", g.n)
			g.header = true
		case g.next < g.n:
			i := g.next
			g.next++
			if g.sample != nil && g.sampleEvery > 0 && i%g.sampleEvery == 0 {
				g.sample()
			}
			address := fmt.Sprintf("+1555%07d", i%g.people)
			date := int64(946684800000) + int64(i)*1000
			if g.mmsEvery > 0 && i%g.mmsEvery == g.mmsEvery-1 {
				fmt.Fprintf(&g.buf, `<mms date="%d" msg_box="2" address="%s" contact_name="Person %d" m_type="128"><parts>`+
					`<part seq="0" ct="image/jpeg" name="photo%d.jpg" cl="photo%d.jpg" data="`, date, address, i%g.people, i, i)
				g.buf.WriteString(strings.Repeat("QUFB", g.payloadBytes/4))
				fmt.Fprintf(&g.buf, `" /></parts><addrs><addr address="%s" type="151" charset="106" /></addrs></mms>`+"\n", address)
			} else {
				fmt.Fprintf(&g.buf, `<sms protocol="0" address="%s" date="%d" type="%d" body="synthetic message %d with some text to give it a realistic length" read="1" contact_name="Person %d" />`+"\n",
					address, date, 1+i%2, i, i%g.people)
			}
		case !g.footer:
			g.buf.WriteString("</smses>\n")
			g.footer = true
		default:
			if g.buf.Len() == 0 {
				return 0, io.EOF
			}
			n, _ := g.buf.Read(p)
			g.produced += int64(n)
			return n, nil
		}
	}
	n, _ := g.buf.Read(p)
	g.produced += int64(n)
	return n, nil
}

func liveHeap() uint64 {
	runtime.GC()
	var stats runtime.MemStats
	runtime.ReadMemStats(&stats)
	return stats.HeapAlloc
}

// TestSummarizeStaysInConstantMemory streams 200,000 records (about 100 MB, with a 64 KB inline payload every 200th
// record) and checks the live heap never grows by more than 32 MiB while the parser runs.
func TestSummarizeStaysInConstantMemory(t *testing.T) {
	if testing.Short() {
		t.Skip("large stream")
	}
	const records = 200_000
	baseline := liveHeap()
	var peak uint64
	gen := &syntheticBackup{n: records, mmsEvery: 200, payloadBytes: 64 << 10, people: 500, sampleEvery: 20_000}
	gen.sample = func() {
		if heap := liveHeap(); heap > peak {
			peak = heap
		}
	}
	scratch := t.TempDir()
	started := time.Now()
	summary, err := Summarize(context.Background(), gen, "smsbackuprestore_sms_xml", scratch)
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("streamed %d bytes in %s; baseline heap %d, peak %d", gen.produced, time.Since(started), baseline, peak)
	if gen.produced < 90<<20 {
		t.Fatalf("generator produced only %d bytes", gen.produced)
	}
	if peak > baseline+32<<20 {
		t.Fatalf("live heap grew from %d to %d bytes while streaming %d bytes", baseline, peak, gen.produced)
	}
	if summary.RecordsSeen != records || summary.Rejected != 0 || summary.Kinds["mms"] != records/200 || summary.Kinds["sms"] != records-records/200 {
		t.Fatalf("counts seen=%d rejected=%d kinds=%v", summary.RecordsSeen, summary.Rejected, summary.Kinds)
	}
	if summary.DeclaredCount == nil || *summary.DeclaredCount != records || summary.BytesRead != gen.produced {
		t.Fatalf("declared %v, bytes %d of %d", summary.DeclaredCount, summary.BytesRead, gen.produced)
	}
	if summary.PeopleTotal != 500 || len(summary.People) != MaxPeople || summary.People[0].Records != records/500 {
		t.Fatalf("people total=%d listed=%d first=%#v", summary.PeopleTotal, len(summary.People), summary.People[0])
	}
	if summary.FirstAt.UnixMilli() != 946684800000 || summary.LastAt.UnixMilli() != 946684800000+int64(records-1)*1000 {
		t.Fatalf("dates %v %v", summary.FirstAt, summary.LastAt)
	}
	if entries, _ := os.ReadDir(scratch); len(entries) != 0 {
		t.Fatalf("scratch left files: %v", entries)
	}
}

func TestSummarizeCapsTheIdentityTable(t *testing.T) {
	gen := &syntheticBackup{n: MaxTrackedIdentities + 500, people: MaxTrackedIdentities + 500}
	summary, err := Summarize(context.Background(), gen, "smsbackuprestore_sms_xml", t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if !summary.PeopleOverflow || summary.PeopleTotal != MaxTrackedIdentities || summary.UntrackedRecords != 500 || len(summary.People) != MaxPeople {
		t.Fatalf("overflow=%v total=%d untracked=%d listed=%d", summary.PeopleOverflow, summary.PeopleTotal, summary.UntrackedRecords, len(summary.People))
	}
}

func TestFirstPageStopsReadingAfterTheLimit(t *testing.T) {
	gen := &syntheticBackup{n: 200_000, mmsEvery: 10, payloadBytes: 4 << 10, people: 50}
	page, err := FirstPage(context.Background(), gen, "smsbackuprestore_sms_xml", 50, 0, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if len(page.Messages) != 50 || page.TruncationReason != "row_limit" {
		t.Fatalf("messages=%d reason=%q", len(page.Messages), page.TruncationReason)
	}
	// The whole stream is over 60 MB; the page must stop within the first few hundred KB.
	if page.BytesRead > 512<<10 || gen.produced > 1<<20 || gen.next > 1000 {
		t.Fatalf("read too far: bytes=%d produced=%d records generated=%d", page.BytesRead, gen.produced, gen.next)
	}
	mms := page.Messages[9]
	if mms.Kind != "mms" || len(mms.Attachments) != 1 || mms.Attachments[0].EncodedBytes != 4<<10 || mms.Attachments[0].ContentType != "image/jpeg" || mms.Direction != "outgoing" {
		t.Fatalf("mms row %#v", mms)
	}
}

func TestFirstPageByteCapStopsAHugeRecord(t *testing.T) {
	gen := &syntheticBackup{n: 10, mmsEvery: 1, payloadBytes: 8 << 20, people: 2}
	page, err := FirstPage(context.Background(), gen, "smsbackuprestore_sms_xml", 50, 2<<20, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if page.TruncationReason != "scan_byte_limit" || len(page.Messages) != 0 || page.BytesRead > 2<<20 {
		t.Fatalf("page %#v", page)
	}
}

func TestFirstPageSampleFields(t *testing.T) {
	page, err := FirstPage(context.Background(), bytes.NewReader(readSample(t)), "smsbackuprestore_sms_xml", 3, 0, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if len(page.Messages) != 3 {
		t.Fatalf("messages %d", len(page.Messages))
	}
	first := page.Messages[0]
	if first.ID != "element:1" || first.Kind != "sms" || first.Direction != "incoming" || first.DateMS == nil || *first.DateMS != 1699564800000 ||
		first.Body != "Hi honey! Are you free for dinner this Sunday?" || len(first.Participants) != 1 || first.Participants[0] != "+15551234567" {
		t.Fatalf("first row %#v", first)
	}
	if page.Messages[1].Direction != "outgoing" {
		t.Fatalf("second row %#v", page.Messages[1])
	}
}

func TestFirstPageWholeSmallFile(t *testing.T) {
	data := readSample(t)
	page, err := FirstPage(context.Background(), bytes.NewReader(data), "smsbackuprestore_sms_xml", 50, 0, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if len(page.Messages) != 50 || page.TruncationReason != "row_limit" || page.BytesRead >= int64(len(data)) {
		t.Fatalf("messages=%d reason=%q bytes=%d", len(page.Messages), page.TruncationReason, page.BytesRead)
	}
	tiny := `<?xml version='1.0'?><smses count="1"><sms address="+15550000001" date="946684800000" type="1" body="only" /></smses>`
	page, err = FirstPage(context.Background(), strings.NewReader(tiny), "smsbackuprestore_sms_xml", 50, 0, t.TempDir())
	if err != nil || len(page.Messages) != 1 || page.TruncationReason != "" {
		t.Fatalf("tiny page %#v %v", page, err)
	}
}

type fakeOpener struct {
	data []byte
	err  error
	got  humancontext.Source
}

func (f *fakeOpener) Open(_ context.Context, source humancontext.Source) (io.ReadCloser, humancontext.Source, error) {
	f.got = source
	if f.err != nil {
		return nil, source, f.err
	}
	source.ETag = "\"etag-1\""
	source.ProviderVersionID = "v-1"
	source.ByteLength = int64(len(f.data))
	return io.NopCloser(bytes.NewReader(f.data)), source, nil
}

func TestSummarizeActivityReadsByReference(t *testing.T) {
	opener := &fakeOpener{data: readSample(t)}
	activities := &Activities{Opener: opener, Scratch: t.TempDir()}
	result, err := activities.Summarize(context.Background(), SummaryRequest{SourceRef: "b2://bucket/folder/sms-20231120000000.xml", Format: "smsbackuprestore_sms_xml"})
	if err != nil {
		t.Fatal(err)
	}
	if result.Source.ETag != "\"etag-1\"" || result.Source.ProviderVersionID != "v-1" || result.Source.ByteLength != int64(len(opener.data)) || result.Summary.RecordsSeen != 70 {
		t.Fatalf("result %#v", result)
	}
	if opener.got.SourceRef != "b2://bucket/folder/sms-20231120000000.xml" || opener.got.ProviderVersionID != "" {
		t.Fatalf("opened %#v", opener.got)
	}
}

func TestSummarizeActivityErrorClasses(t *testing.T) {
	var app *temporal.ApplicationError
	_, err := (&Activities{}).Summarize(context.Background(), SummaryRequest{SourceRef: "b2://b/k.xml", Format: "smsbackuprestore_sms_xml"})
	if !errors.As(err, &app) || app.Type() != ErrorConfiguration || !app.NonRetryable() {
		t.Fatalf("unconfigured: %v", err)
	}
	activities := &Activities{Opener: &fakeOpener{data: []byte("not xml")}}
	for _, request := range []SummaryRequest{
		{SourceRef: "b2://b/../k.xml", Format: "smsbackuprestore_sms_xml"},
		{SourceRef: "/local/path.xml", Format: "smsbackuprestore_sms_xml"},
		{SourceRef: "b2://b/k.xml", Format: "imessage_txt"},
		{SourceRef: "b2://b/k.xml", Format: "smsbackuprestore_sms_xml"},
	} {
		_, err := activities.Summarize(context.Background(), request)
		if !errors.As(err, &app) || app.Type() != ErrorInvalid || !app.NonRetryable() {
			t.Fatalf("%#v: %v", request, err)
		}
	}
	_, err = (&Activities{Opener: &fakeOpener{err: errors.New("gone")}}).Summarize(context.Background(), SummaryRequest{SourceRef: "b2://b/k.xml", Format: "smsbackuprestore_sms_xml"})
	if !errors.As(err, &app) || app.Type() != ErrorRead || app.NonRetryable() {
		t.Fatalf("read failure: %v", err)
	}
}
