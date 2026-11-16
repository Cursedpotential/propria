package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1 exit test: an MMS part lands beside the source at its
// relative path). The object store is an in-memory stand-in: no B2 bucket may be written from a test.

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/parser"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// memoryCreateOnly is an in-memory create-only object store with S3 PutIfAbsent semantics.
type memoryCreateOnly struct {
	mu      sync.Mutex
	objects map[string][]byte
	types   map[string]string
}

func (m *memoryCreateOnly) PutIfAbsent(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, contentType string) error {
	data, err := io.ReadAll(body)
	if err != nil {
		return err
	}
	if int64(len(data)) != size {
		return io.ErrShortWrite
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	full := bucket + "/" + key
	if existing, ok := m.objects[full]; ok {
		if !bytes.Equal(existing, data) {
			return os.ErrExist
		}
		return nil
	}
	m.objects[full], m.types[full] = data, contentType
	return nil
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

const besideSource = "b2://salem-data/vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/sms-20250218025955.xml"

// smsWithOneMMS is one SMS and one MMS with two parts that share a name, so the repeat rule is exercised too.
var smsWithOneMMS = []byte(`<?xml version="1.0" encoding="UTF-8"?><smses count="2">` +
	`<sms protocol="0" address="+15551234567" date="1700000000000" type="1" body="see you at six" read="1" />` +
	`<mms date="1700000001000" msg_box="1" read="1"><parts>` +
	`<part seq="0" ct="image/png" name="photo.png" data="aW1hZ2Utb25l" />` +
	`<part seq="1" ct="image/png" name="photo.png" data="aW1hZ2UtdHdv" />` +
	`</parts><addrs><addr address="+15551234567" type="137" /></addrs></mms></smses>`)

func TestBesideSourceSinkWritesMMSPartsBesideTheSourceWithRelativePaths(t *testing.T) {
	scratch := t.TempDir()
	store := &memoryCreateOnly{objects: map[string][]byte{}, types: map[string]string{}}
	raw := &memoryRaw{records: map[string][]byte{}}
	sink, err := NewBesideSourceSink(besideSource, scratch, store, raw)
	if err != nil {
		t.Fatal(err)
	}
	adapters, err := NewAllWithArtifactSink(func(context.Context, string) (io.ReadCloser, error) {
		return io.NopCloser(bytes.NewReader(smsWithOneMMS)), nil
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
	input := parser.ParserInput{ContractVersion: parser.ContractVersion, SourceVersionRef: "source-version-sms", DeclaredFormat: parseonly.FormatSMSBackupXML,
		FileOrMember: parser.Locator{Type: parser.LocatorWholeObject, ObjectRef: parser.ObjectRef{StorageClass: "immutable_object_store", URI: besideSource}}}
	var records []parser.RawRecordEnvelope
	accounting, err := sms.Parse(context.Background(), input, recordSink{records: &records})
	if err != nil {
		t.Fatal(err)
	}
	if accounting.Emitted != 2 || accounting.Attachments != 2 {
		t.Fatalf("accounting=%+v", accounting)
	}
	folder := "salem-data/vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/"
	want := map[string]string{
		"sms-20250218025955.attachments/element-2/photo.png":     "image-one",
		"sms-20250218025955.attachments/element-2/001-photo.png": "image-two",
	}
	for relative, content := range want {
		got, ok := store.objects[folder+relative]
		if !ok || string(got) != content {
			t.Fatalf("object %s = %q (present %v); objects: %v", relative, got, ok, keys(store.objects))
		}
		if store.types[folder+relative] != "image/png" {
			t.Fatalf("content type of %s = %q", relative, store.types[folder+relative])
		}
	}
	for ordinal, relative := range []string{"sms-20250218025955.attachments/element-2/photo.png", "sms-20250218025955.attachments/element-2/001-photo.png"} {
		got, ok := sink.RelativePath("element:2", uint64(ordinal))
		if !ok || got != relative {
			t.Fatalf("relative path of part %d = %q, %v; want %q", ordinal, got, ok, relative)
		}
		// The relative path resolves from the source file's own folder to the stored object.
		if filepath.ToSlash(filepath.Join(filepath.Dir("vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/sms-20250218025955.xml"), got)) !=
			"vault/propria-containers/ctr_test/SMS-KK-8102689630-021825/"+relative {
			t.Fatal("relative path does not resolve beside the source")
		}
	}
	mms := records[1]
	if len(mms.Attachments) != 2 || !strings.HasPrefix(mms.Attachments[0].Locator.ObjectRef.URI, "b2://"+folder) || mms.Attachments[0].Locator.ObjectRef.StorageClass != BesideSourceStorageClass {
		t.Fatalf("MMS attachment locators = %+v", mms.Attachments)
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

// TestBesideSourceSinkParsesACallLogWithoutWritingAnything shows calls XML goes through the same SBV route and sink:
// a call record has no parts, so nothing is written beside the source.
func TestBesideSourceSinkParsesACallLogWithoutWritingAnything(t *testing.T) {
	calls := []byte(`<calls count="1"><call number="+15551234567" duration="17" date="1700000000000" type="3" /></calls>`)
	store := &memoryCreateOnly{objects: map[string][]byte{}, types: map[string]string{}}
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
	input := parser.ParserInput{ContractVersion: parser.ContractVersion, SourceVersionRef: "source-version-calls", DeclaredFormat: "callsbackuprestore_xml",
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
	store := &memoryCreateOnly{objects: map[string][]byte{}, types: map[string]string{}}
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
