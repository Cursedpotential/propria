package humancontext

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"github.com/Cursedpotential/probata/engine/xmlsourceframes"
	"io"
	"os"
	"strings"
	"testing"
)

type testSource struct {
	content     string
	opens       int
	lengthDelta int64
}

func (s *testSource) Open(_ context.Context, pin Source) (io.ReadCloser, Source, error) {
	s.opens++
	pin.ByteLength = int64(len(s.content)) + s.lengthDelta
	return io.NopCloser(strings.NewReader(s.content)), pin, nil
}

type testExtractor struct{}

func (testExtractor) Extract(_ context.Context, source Source, rows []xmlsourceframes.Lexeme) (Record, error) {
	var ordinal int64
	var body string
	for _, row := range rows {
		if row.RecordOrdinal > 0 {
			ordinal = row.RecordOrdinal
		}
		if row.Name == "body" {
			value, _ := base64.StdEncoding.DecodeString(row.RawValueBase64)
			body = string(value)
		}
	}
	native, _ := json.Marshal(map[string]any{"record_kind": "message", "body": body, "direction": "received", "participants": []string{"synthetic"}, "source_locator": map[string]any{"source_ref": source.SourceRef, "source_version_ref": source.SourceVersionRef, "record_ordinal": ordinal}})
	return Record{Ordinal: ordinal, Status: "complete", Native: native}, nil
}

type testMetadata map[string]Result

func (m testMetadata) LookupStage(_ context.Context, _ Request, stage string) (Result, bool, error) {
	r, ok := m[stage]
	return r, ok, nil
}
func (m testMetadata) RecordStage(_ context.Context, _ Request, r Result) (Result, error) {
	r.ReceiptRef = "synthetic-receipt-" + r.Stage
	m[r.Stage] = r
	return r, nil
}

type testEmbedder struct{}

func (testEmbedder) Embed(_ context.Context, texts []string) ([][]float32, error) {
	vectors := make([][]float32, len(texts))
	for j := range vectors {
		vectors[j] = []float32{0.25, 0.5}
	}
	return vectors, nil
}

// TestNativePathAndIndependentReadback covers stage retry, source order, pagination and escaped-root rejection.
// Fixture: synthetic native XML only. Effects: disposable derivative files under the test root, no live stores.
func TestNativePathAndIndependentReadback(t *testing.T) {
	ctx := context.Background()
	source := &testSource{content: `<smses><sms body="first"/><sms body="second"/><sms body="third"/></smses>`}
	meta := testMetadata{}
	b := &Bundles{Root: t.TempDir(), Opener: source, Extractor: testExtractor{}, Metadata: meta}
	req := Request{ContractVersion: Contract, WorkflowID: "synthetic-workflow", Source: Source{SourceRef: "synthetic://sms.xml", SourceVersionRef: "synthetic-version", RegistrationReceiptRef: "synthetic-registration", Format: "smsbackuprestore_sms_xml"}}
	framed, err := b.Frame(ctx, req)
	if err != nil {
		t.Fatal(err)
	}
	again, err := b.Frame(ctx, req)
	if err != nil || again != framed || source.opens != 1 {
		t.Fatalf("framing retry: %+v %v opens %d", again, err, source.opens)
	}
	req.ManifestRef = framed.ManifestRef
	extracted, err := b.Extract(ctx, req)
	if err != nil {
		t.Fatal(err)
	}
	page, err := b.ReadPage(ctx, extracted.ManifestRef, 0, 2)
	if err != nil || len(page.Records) != 2 || page.NextOffset == nil || *page.NextOffset != 2 || page.Total != 3 {
		t.Fatalf("page %+v %v", page, err)
	}
	next, err := b.ReadPage(ctx, extracted.ManifestRef, *page.NextOffset, 2)
	if err != nil || len(next.Records) != 1 || next.Records[0].Ordinal != 3 || next.NextOffset != nil {
		t.Fatalf("next %+v %v", next, err)
	}
	if _, err := b.ReadPage(ctx, "file:///etc/passwd", 0, 1); err == nil {
		t.Fatal("escaped root accepted")
	}
}

// TestPinMismatchAndMalformedRemainder preserves honest partial status and rejects changed original lengths.
// Inputs: synthetic mismatched metadata/truncated XML. Outputs: errors/partial receipts; no original writes.
func TestPinMismatchAndMalformedRemainder(t *testing.T) {
	req := Request{ContractVersion: Contract, WorkflowID: "synthetic", Source: Source{SourceRef: "synthetic://sms.xml", SourceVersionRef: "version", RegistrationReceiptRef: "registration", ByteLength: 100}}
	b := &Bundles{Root: t.TempDir(), Opener: &testSource{content: `<smses/>`}, Extractor: testExtractor{}}
	if _, err := b.Frame(context.Background(), req); err == nil {
		t.Fatal("changed length accepted")
	}
	req.Source.ByteLength = 0
	b.Opener = &testSource{content: `<smses><sms body="first"/><sms body="cut`}
	result, err := b.Frame(context.Background(), req)
	if err != nil || result.Status != "partial" {
		t.Fatalf("malformed framing %+v %v", result, err)
	}
	manifest, err := b.ReadManifest(result.ManifestRef)
	if err != nil || manifest.Framing.Complete || manifest.Framing.Bytes != int64(len(b.Opener.(*testSource).content)) {
		t.Fatalf("accounting %+v %v", manifest, err)
	}
	p, err := b.path(manifest.SpansRef)
	if err != nil {
		t.Fatal(err)
	}
	spans, err := os.ReadFile(p)
	if err != nil || !strings.Contains(string(spans), `"kind":"unparsed"`) {
		t.Fatalf("unparsed remainder missing %s %v", spans, err)
	}
}
