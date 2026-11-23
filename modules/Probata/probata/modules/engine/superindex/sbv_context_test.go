package superindex

import (
	"encoding/json"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"reflect"
	"testing"
	"time"
)

func TestSBVSourceBindingRequiresExactOriginalProviderAndUnit(t *testing.T) {
	in := SynapseRequest{Subject: "actor", MatterID: "matter", UnitID: "unit", OccurrenceID: "occ", VersionID: "version", GenerationID: "gen"}
	source := sbvSourceVersion{MatterID: in.MatterID, UnitID: in.UnitID, OccurrenceID: in.OccurrenceID, VersionID: in.VersionID, SourceKind: "human_messaging", SourceRef: "b2://bucket/original.xml", ProviderVersionID: "native-provider-version"}
	size := int64(9000000000)
	source.Metadata.ByteLength = &size
	source.Metadata.ETag = "opaque"
	actual, err := sbvOriginal(source, in, "smsbackuprestore_sms_xml")
	if err != nil {
		t.Fatal(err)
	}
	if actual.ByteLength != size || actual.ProviderVersionID != "native-provider-version" || actual.SourceVersionRef != "version" {
		t.Fatalf("provider pins changed: %#v", actual)
	}
	source.UnitID = "other"
	if _, err := sbvOriginal(source, in, "smsbackuprestore_sms_xml"); err == nil {
		t.Fatal("different unit accepted")
	}
	source.UnitID = in.UnitID
	source.ProviderVersionID = ""
	if _, err := sbvOriginal(source, in, "smsbackuprestore_sms_xml"); err == nil {
		t.Fatal("latest provider version accepted")
	}
	in.GenerationID = ""
	if _, err := sbvSelection(in); err == nil {
		t.Fatal("selection without a generation accepted")
	}
}
func TestSBVWirePreservesEveryNativeFieldAcrossOuterBatchJSON(t *testing.T) {
	when := time.Date(2026, 10, 30, 12, 0, 0, 123000000, time.UTC)
	record := parseonly.Record{Status: parseonly.StatusParsed, StatusReason: "native reason", Kind: "message", SourcePos: "mms:17", Raw: []byte{0, 1, 2, 255}, OccurredAt: &when, Participants: []string{"self", "other"}, Sender: "other", Recipients: []parseonly.Recipient{{Identity: "self", Role: "to"}}, Content: "all content Ω", Metadata: map[string]any{"native": map[string]any{"value": "retained"}}, RawLocator: &parseonly.ArtifactLocator{StorageClass: "surrealfs_chunked", URI: "surrealfs+chunks:///raw/manifest.json", ContentHash: "binary-sha"}, Attachments: []parseonly.Attachment{{AttachmentOrdinal: 2, ParentSourcePos: "mms:17", SourceAssociation: "source", OriginalName: "native.jpg", MIME: "image/jpeg", DigestSHA256: "binary-sha", ByteCount: 100, ConversionStatus: "decoded", Locator: parseonly.ArtifactLocator{StorageClass: "surrealfs_chunked", URI: "surrealfs+chunks:///attachment/manifest.json", ContentHash: "binary-sha"}}}, AttachmentReferences: []parseonly.AttachmentReference{{URIOriginal: "missing.jpg", ResolutionStatus: "unresolved", SourceReportedMissing: true}}, AttachmentFailures: []parseonly.AttachmentFailure{{AttachmentOrdinal: 3, ParentSourcePos: "mms:17", ConversionStatus: "failed", ConversionError: "invalid base64"}}, CapturedAttachments: 2}
	wire, err := json.Marshal(record)
	if err != nil {
		t.Fatal(err)
	}
	body, err := json.Marshal(sbvBatch{Selection: sbvadapter.ContextSelection{VersionID: "source"}, WireRecords: []string{string(wire)}})
	if err != nil {
		t.Fatal(err)
	}
	var batch sbvBatch
	if err := json.Unmarshal(body, &batch); err != nil {
		t.Fatal(err)
	}
	if batch.WireRecords[0] != string(wire) {
		t.Fatal("wire JSON changed in transport")
	}
	var recovered parseonly.Record
	if err := json.Unmarshal([]byte(batch.WireRecords[0]), &recovered); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(record, recovered) {
		t.Fatalf("native fields changed: %#v", recovered)
	}
}
