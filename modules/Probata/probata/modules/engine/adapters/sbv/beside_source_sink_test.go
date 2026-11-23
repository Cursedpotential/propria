package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1 exit test; S1b: shared attachments/ folder, one file stored once,
// version ID on the wire entry). The object store is an in-memory stand-in: no B2 bucket may be written from a test.

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/parser"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// memoryCreateOnly is an in-memory create-only object store with S3 PutIfAbsent semantics and per-key versions.
type memoryCreateOnly struct {
	mu       sync.Mutex
	objects  map[string][]byte
	types    map[string]string
	versions map[string]string
	puts     int
}

// CreateOnlyVersioned stores the object if the key is free; an identical replay returns the existing version and a
// different body returns os.ErrExist (errors.Is fs.ErrExist), like derive/smsthreads.S3Store.
func (m *memoryCreateOnly) CreateOnlyVersioned(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, contentType string) (string, error) {
	data, err := io.ReadAll(body)
	if err != nil {
		return "", err
	}
	if int64(len(data)) != size {
		return "", io.ErrShortWrite
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.versions == nil {
		m.versions = map[string]string{}
	}
	full := bucket + "/" + key
	if existing, ok := m.objects[full]; ok {
		if !bytes.Equal(existing, data) {
			return "", os.ErrExist
		}
		return m.versions[full], nil
	}
	m.puts++
	m.objects[full], m.types[full] = data, contentType
	m.versions[full] = "v1:" + full
	return m.versions[full], nil
}

// PutIfAbsent is the unversioned form of CreateOnlyVersioned.
func (m *memoryCreateOnly) PutIfAbsent(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, contentType string) error {
	_, err := m.CreateOnlyVersioned(ctx, bucket, key, body, size, contentType)
	return err
}

// memoryRaw keeps raw MMS records in memory.
type memoryRaw struct{ records map[string][]byte }

func (m *memoryRaw) StoreRawRecord(_ context.Context, a parseonly.Artifact, staged string) (parseonly.ArtifactLocator, error) {
	data, err := os.ReadFile(staged)
	if err != nil {
		return parseonly.ArtifactLocator{}, err
	}
	m.records[a.ParentSourcePos] = data
	sum := sha256.Sum256(data)
	return parseonly.ArtifactLocator{StorageClass: "test_raw", URI: "raw://" + a.ParentSourcePos, ContentHash: hex.EncodeToString(sum[:])}, nil
}

const (
	besideSource = "b2://salem-data/vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/sms-20250218025955.xml"
	sourceB      = "b2://salem-data/vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/sms-20250219000000.xml"
	sourceC      = "b2://salem-data/vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/sms-20250220000000.xml"
	folder       = "salem-data/vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/"
	oneB64       = "aW1hZ2Utb25l" // image-one
	twoB64       = "aW1hZ2UtdHdv" // image-two
)

// smsWithOneMMS is one SMS and one MMS with two parts that share a name but differ in bytes.
var smsWithOneMMS = mmsXML([2]string{"photo.png", oneB64}, [2]string{"photo.png", twoB64})

// mmsXML builds one SMS plus one MMS whose parts are (name, base64 data) pairs.
func mmsXML(parts ...[2]string) []byte {
	var b strings.Builder
	b.WriteString(`<?xml version="1.0" encoding="UTF-8"?><smses count="2"><sms protocol="0" address="+15551234567" date="1700000000000" type="1" body="see you at six" read="1" /><mms date="1700000001000" msg_box="1" read="1"><parts>`)
	for i, p := range parts {
		fmt.Fprintf(&b, `<part seq="%d" ct="image/png" name="%s" data="%s" />`, i, p[0], p[1])
	}
	b.WriteString(`</parts><addrs><addr address="+15551234567" type="137" /></addrs></mms></smses>`)
	return []byte(b.String())
}

// sha8 is the first 8 hex of the SHA-256 of the text, the prefix the sink gives a different file with a taken name.
func sha8(data string) string {
	sum := sha256.Sum256([]byte(data))
	return hex.EncodeToString(sum[:])[:8]
}

func newStore() *memoryCreateOnly {
	return &memoryCreateOnly{objects: map[string][]byte{}, types: map[string]string{}}
}

// parseSMS runs one SMS XML through the SBV adapter with the given sink and returns its records.
func parseSMS(t *testing.T, source string, sink *BesideSourceSink, xml []byte) []parser.RawRecordEnvelope {
	t.Helper()
	adapters, err := NewAllWithArtifactSink(func(context.Context, string) (io.ReadCloser, error) {
		return io.NopCloser(bytes.NewReader(xml)), nil
	}, sink)
	if err != nil {
		t.Fatal(err)
	}
	var sms parser.Adapter
	for _, adapter := range adapters {
		if adapter.Capability().ParserID == "sbv_"+parseonly.FormatSMSBackupXML {
			sms = adapter
		}
	}
	if sms == nil || !sms.Capability().SupportsAttachments {
		t.Fatal("NewAllWithArtifactSink returned no attachment-capable SMS adapter")
	}
	input := parser.ParserInput{ContractVersion: parser.ContractVersion, SourceVersionRef: "source-version-" + source, DeclaredFormat: parseonly.FormatSMSBackupXML,
		FileOrMember: parser.Locator{Type: parser.LocatorWholeObject, ObjectRef: parser.ObjectRef{StorageClass: "immutable_object_store", URI: source}}}
	var records []parser.RawRecordEnvelope
	if _, err := sms.Parse(context.Background(), input, recordSink{records: &records}); err != nil {
		t.Fatal(err)
	}
	return records
}

func TestBesideSourceSinkWritesMMSPartsIntoTheSharedAttachmentsFolder(t *testing.T) {
	scratch := t.TempDir()
	store := newStore()
	raw := &memoryRaw{records: map[string][]byte{}}
	sink, err := NewBesideSourceSink(besideSource, scratch, store, raw)
	if err != nil {
		t.Fatal(err)
	}
	records := parseSMS(t, besideSource, sink, smsWithOneMMS)
	if len(records) < 2 {
		t.Fatalf("records=%d", len(records))
	}
	second := "attachments/" + sha8("image-two") + "-photo.png"
	want := map[string]string{"attachments/photo.png": "image-one", second: "image-two"}
	for relative, content := range want {
		got, ok := store.objects[folder+relative]
		if !ok || string(got) != content {
			t.Fatalf("object %s = %q (present %v); objects: %v", relative, got, ok, keys(store.objects))
		}
		if store.types[folder+relative] != "image/png" {
			t.Fatalf("content type of %s = %q", relative, store.types[folder+relative])
		}
	}
	if len(store.objects) != 2 {
		t.Fatalf("objects: %v", keys(store.objects))
	}
	for ordinal, relative := range []string{"attachments/photo.png", second} {
		got, ok := sink.RelativePath("element:2", uint64(ordinal))
		if !ok || got != relative {
			t.Fatalf("relative path of part %d = %q, %v; want %q", ordinal, got, ok, relative)
		}
		version, ok := sink.VersionID("element:2", uint64(ordinal))
		if !ok || version != "v1:"+folder+relative {
			t.Fatalf("version of part %d = %q, %v", ordinal, version, ok)
		}
		// The relative path resolves from the source file's own folder to the stored object.
		if filepath.ToSlash(filepath.Join("vault/propria-containers/ctr_test/SMS-KK-8102689630-021825", got)) !=
			"vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/"+relative {
			t.Fatal("relative path does not resolve beside the source")
		}
	}
	var mms parser.RawRecordEnvelope
	for _, record := range records {
		if len(record.Attachments) > 0 {
			mms = record
		}
	}
	if len(mms.Attachments) != 2 || !strings.HasPrefix(mms.Attachments[0].Locator.ObjectRef.URI, "b2://"+folder) || mms.Attachments[0].Locator.ObjectRef.StorageClass != BesideSourceStorageClass {
		t.Fatalf("MMS attachment locators = %+v", mms.Attachments)
	}
	for _, attachment := range mms.Attachments {
		var meta struct {
			RelativePath string `json:"relative_path"`
			VersionID    string `json:"version_id"`
		}
		if err := json.Unmarshal(attachment.NativeMetadata, &meta); err != nil || !strings.HasPrefix(meta.RelativePath, "attachments/") || meta.VersionID == "" {
			t.Fatalf("wire entry lacks relative_path/version_id: %s (%v)", attachment.NativeMetadata, err)
		}
	}
	if len(raw.records["element:2"]) == 0 {
		t.Fatal("the raw MMS record was not handed to the raw-record store")
	}
	// Nothing is left on scratch: every staged part was removed after its verified write, and the attempt is closed.
	leftovers, err := os.ReadDir(scratch)
	if err != nil {
		t.Fatal(err)
	}
	if len(leftovers) != 0 {
		t.Fatalf("scratch still holds %d entries", len(leftovers))
	}
}

// TestBesideSourceSinkStoresEachFileOnceAcrossRecordsAndXMLs shows the same image is never duplicated: not inside one
// XML (same SHA-256 seen) and not by a second XML in the same package folder (create-only identical replay); a different
// image under a taken name gets the 8-hex prefix and the first file is left untouched.
func TestBesideSourceSinkStoresEachFileOnceAcrossRecordsAndXMLs(t *testing.T) {
	store := newStore()
	first, err := NewBesideSourceSink(besideSource, t.TempDir(), store, &memoryRaw{records: map[string][]byte{}})
	if err != nil {
		t.Fatal(err)
	}
	parseSMS(t, besideSource, first, mmsXML([2]string{"photo.png", oneB64}, [2]string{"copy-of-photo.png", oneB64}))
	if len(store.objects) != 1 || store.puts != 1 {
		t.Fatalf("same bytes twice in one XML: objects=%v puts=%d", keys(store.objects), store.puts)
	}
	a, _ := first.RelativePath("element:2", 0)
	b, _ := first.RelativePath("element:2", 1)
	if a != "attachments/photo.png" || b != a {
		t.Fatalf("relative paths %q %q", a, b)
	}
	second, err := NewBesideSourceSink(sourceB, t.TempDir(), store, &memoryRaw{records: map[string][]byte{}})
	if err != nil {
		t.Fatal(err)
	}
	records := parseSMS(t, sourceB, second, mmsXML([2]string{"photo.png", oneB64}))
	if len(store.objects) != 1 || store.puts != 1 {
		t.Fatalf("a second XML duplicated the image: %v puts=%d", keys(store.objects), store.puts)
	}
	again, _ := second.RelativePath("element:2", 0)
	v1, _ := first.VersionID("element:2", 0)
	v2, _ := second.VersionID("element:2", 0)
	if again != a || v1 == "" || v1 != v2 || attachmentCount(records) != 1 {
		t.Fatalf("second XML points at %q version %q, first %q version %q", again, v2, a, v1)
	}
	third, err := NewBesideSourceSink(sourceC, t.TempDir(), store, &memoryRaw{records: map[string][]byte{}})
	if err != nil {
		t.Fatal(err)
	}
	parseSMS(t, sourceC, third, mmsXML([2]string{"photo.png", twoB64}))
	prefixed := "attachments/" + sha8("image-two") + "-photo.png"
	if got, _ := third.RelativePath("element:2", 0); got != prefixed {
		t.Fatalf("third XML relative path %q, want %q", got, prefixed)
	}
	if string(store.objects[folder+"attachments/photo.png"]) != "image-one" || string(store.objects[folder+prefixed]) != "image-two" || len(store.objects) != 2 {
		t.Fatalf("objects: %v", keys(store.objects))
	}
}

// TestBesideSourceSinkParsesACallLogWithoutWritingAnything shows calls XML goes through the same SBV route and sink:
// a call record has no parts, so nothing is written beside the source.
func TestBesideSourceSinkParsesACallLogWithoutWritingAnything(t *testing.T) {
	calls := []byte(`<calls count="1"><call number="+15551234567" duration="17" date="1700000000000" type="3" /></calls>`)
	store := newStore()
	sink, err := NewBesideSourceSink("b2://salem-data/vault/propria-containers/ctr_test/CALLS/calls-20250218.xml", t.TempDir(), store, &memoryRaw{records: map[string][]byte{}})
	if err != nil {
		t.Fatal(err)
	}
	adapter, err := NewWithArtifactSink(parseonly.FormatSMSBackupXML, func(context.Context, string) (io.ReadCloser, error) {
		return io.NopCloser(bytes.NewReader(calls)), nil
	}, sink)
	if err != nil {
		t.Fatal(err)
	}
	input := parser.ParserInput{ContractVersion: parser.ContractVersion, SourceVersionRef: "source-version-calls", DeclaredFormat: "smsbackuprestore_calls_xml",
		FileOrMember: parser.Locator{Type: parser.LocatorWholeObject, ObjectRef: parser.ObjectRef{StorageClass: "immutable_object_store", URI: "b2://calls"}}}
	var records []parser.RawRecordEnvelope
	accounting, err := adapter.Parse(context.Background(), input, recordSink{records: &records})
	if err != nil {
		t.Fatal(err)
	}
	if accounting.Emitted != 1 || accounting.Attachments != 0 || len(store.objects) != 0 {
		t.Fatalf("calls accounting=%+v objects=%d", accounting, len(store.objects))
	}
}

func TestBesideSourceSinkRefusesSourcesOutsideAContainerHome(t *testing.T) {
	store := newStore()
	for _, ref := range []string{
		"b2://salem-data/archive/vault/v1/sms-20250218025955.xml",
		"b2://salem-data/vault/propria-containers/sms.xml",
		"not a uri",
	} {
		if _, err := NewBesideSourceSink(ref, t.TempDir(), store, nil); err == nil {
			t.Fatalf("%s was accepted", ref)
		}
	}
}

func keys(m map[string][]byte) []string {
	out := make([]string, 0, len(m))
	for key := range m {
		out = append(out, key)
	}
	return out
}

// attachmentCount returns the number of attachments across the parsed records.
func attachmentCount(records []parser.RawRecordEnvelope) int {
	count := 0
	for _, record := range records {
		count += len(record.Attachments)
	}
	return count
}
