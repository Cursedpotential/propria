package superindex

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/humancontext"
	"go.temporal.io/sdk/testsuite"
)

// memoryOpener serves one in-memory original with exactly the pins the registered source declares.
type memoryOpener struct{ data string }

// Open returns the bytes with the source's own pins echoed back as observed.
// Inputs: the registered source. Outputs: a reader and the observed pins. Effects: none.
func (m memoryOpener) Open(_ context.Context, s humancontext.Source) (io.ReadCloser, humancontext.Source, error) {
	return io.NopCloser(strings.NewReader(m.data)), s, nil
}

// runSBVExtract runs Extract against a stand-in Intake backend and reports the batches it received.
// Inputs: the original SMS XML. Outputs: the receipt, error and the sizes of every posted batch body.
// Effects: a local httptest server and a temporary scratch directory only.
func runSBVExtract(t *testing.T, xml string) (SBVContextReceipt, error, []int) {
	t.Helper()
	var mu sync.Mutex
	var sizes []int
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "" {
			t.Error("the SBV backend call must carry no Authorization header")
		}
		switch {
		case r.URL.Path == "/context/source":
			size := int64(len(xml))
			json.NewEncoder(w).Encode(map[string]any{
				"matter_id": "matter", "unit_id": "unit", "occurrence_id": "occ", "version_id": "ver", "source_ref": "b2://bucket/vault/propria-containers/container/sms.xml",
				"provider_version_id": "b2v", "source_kind": "human_messaging", "metadata": map[string]any{"byte_length": size},
			})
		case r.URL.Path == "/context/sbv/batches":
			body, _ := io.ReadAll(r.Body)
			mu.Lock()
			sizes = append(sizes, len(body))
			mu.Unlock()
			w.WriteHeader(http.StatusOK)
		case r.URL.Path == "/context/sbv/complete":
			var in struct {
				RecordCount int64  `json:"record_count"`
				SHA256      string `json:"sha256"`
			}
			json.NewDecoder(r.Body).Decode(&in)
			json.NewEncoder(w).Encode(map[string]any{"status": "extracted", "generation_key": "g", "record_count": in.RecordCount, "sha256": in.SHA256})
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()
	scratch := t.TempDir()
	a, err := NewSBVContextActivities(server.URL, scratch, scratch, memoryOpener{data: xml}, sbvWireMaxRecords, nil)
	if err != nil {
		t.Fatal(err)
	}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	env.RegisterActivity(a.Extract)
	value, err := env.ExecuteActivity(a.Extract, NewSBVContextRequest(SynapseRequest{Subject: "owner", MatterID: "matter", UnitID: "unit", OccurrenceID: "occ", VersionID: "ver", GenerationID: "gen"}, "smsbackuprestore_sms_xml"))
	var receipt SBVContextReceipt
	if err == nil {
		err = value.Get(&receipt)
	}
	mu.Lock()
	defer mu.Unlock()
	return receipt, err, append([]int(nil), sizes...)
}

// TestSBVEmptyBackupCompletesWithZeroRecords proves an empty backup is a complete extraction of 0 records.
func TestSBVEmptyBackupCompletesWithZeroRecords(t *testing.T) {
	receipt, err, sizes := runSBVExtract(t, `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><smses count="0"></smses>`)
	if err != nil {
		t.Fatalf("empty backup failed: %v", err)
	}
	if receipt.Status != "extracted" || receipt.RecordCount != 0 || len(sizes) != 0 {
		t.Fatalf("receipt %+v batches %v, want extracted with 0 records and no batch", receipt, sizes)
	}
}

// TestSBVRecordOverTheOldBoundIsPublishedNotFatal proves a 5 MiB record is sent as its own batch.
func TestSBVRecordOverTheOldBoundIsPublishedNotFatal(t *testing.T) {
	big := strings.Repeat("x", 5<<20)
	xml := `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><smses count="2">` +
		`<sms protocol="0" address="+15550100" date="1700000000000" type="1" body="small" read="1" status="-1" date_sent="0" readable_date="x" contact_name="(Unknown)" />` +
		`<sms protocol="0" address="+15550100" date="1700000001000" type="1" body="` + big + `" read="1" status="-1" date_sent="0" readable_date="x" contact_name="(Unknown)" />` +
		`</smses>`
	receipt, err, sizes := runSBVExtract(t, xml)
	if err != nil {
		t.Fatalf("oversize record was fatal: %v", err)
	}
	if receipt.RecordCount != 2 {
		t.Fatalf("receipt %+v, want 2 records", receipt)
	}
	largest := 0
	for _, s := range sizes {
		if s > largest {
			largest = s
		}
	}
	if largest <= sbvBatchBytes {
		t.Fatalf("no batch exceeded the old %d byte bound (sizes %v); the oversize record was not published whole", sbvBatchBytes, sizes)
	}
}

// postedBatch is what the stand-in backend decodes from one /context/sbv/batches body.
type postedBatch struct {
	ParserID      string   `json:"parser_id"`
	ParserVersion string   `json:"parser_version"`
	FirstOrdinal  int64    `json:"first_ordinal"`
	WireRecords   []string `json:"wire_records"`
}

// extractFormat runs Extract for one registry format against a stand-in backend and returns every posted batch
// and the completion body. Inputs: the format, the source bytes and the request parser ID. Outputs: receipt,
// error, batches and the completion request. Effects: a local httptest server and a temporary directory only.
// Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).
func extractFormat(t *testing.T, format, data, parserID string) (SBVContextReceipt, error, []postedBatch, map[string]any) {
	t.Helper()
	var mu sync.Mutex
	var batches []postedBatch
	var complete map[string]any
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/context/source":
			json.NewEncoder(w).Encode(map[string]any{
				"matter_id": "matter", "unit_id": "unit", "occurrence_id": "occ", "version_id": "ver", "source_ref": "b2://bucket/vault/propria-containers/container/member",
				"provider_version_id": "b2v", "source_kind": "human_messaging", "metadata": map[string]any{"byte_length": len(data)},
			})
		case "/context/sbv/batches":
			var batch postedBatch
			json.NewDecoder(r.Body).Decode(&batch)
			mu.Lock()
			batches = append(batches, batch)
			mu.Unlock()
		case "/context/sbv/complete":
			var in map[string]any
			json.NewDecoder(r.Body).Decode(&in)
			mu.Lock()
			complete = in
			mu.Unlock()
			json.NewEncoder(w).Encode(map[string]any{"status": "extracted", "generation_key": "g", "record_count": in["record_count"], "sha256": in["sha256"]})
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()
	scratch := t.TempDir()
	a, err := NewSBVContextActivities(server.URL, scratch, scratch, memoryOpener{data: data}, sbvWireMaxRecords, nil)
	if err != nil {
		t.Fatal(err)
	}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	env.RegisterActivity(a.Extract)
	request := NewSBVContextRequest(SynapseRequest{Subject: "owner", MatterID: "matter", UnitID: "unit", OccurrenceID: "occ", VersionID: "ver", GenerationID: "gen"}, format)
	request.ParserID = parserID
	value, err := env.ExecuteActivity(a.Extract, request)
	var receipt SBVContextReceipt
	if err == nil {
		err = value.Get(&receipt)
	}
	mu.Lock()
	defer mu.Unlock()
	return receipt, err, batches, complete
}

// TestSBVExtractIsFormatGeneric proves a non-SMS format streams through Extract under its own parser identity,
// with contiguous 1-based ordinals carried as first_ordinal, and that the SMS identity is the shared one.
func TestSBVExtractIsFormatGeneric(t *testing.T) {
	transcript := "May 17, 2022  5:29:42 PM (Read by you)\nMe\nSee attached\n/Attachments/IMG_1.jpeg\n" +
		"May 17, 2022  5:31:00 PM\nAlex Example\nOn my way\n"
	receipt, err, batches, complete := extractFormat(t, "imessage_txt", transcript, "sbv_streaming:imessage_txt")
	if err != nil {
		t.Fatalf("imessage_txt extract: %v", err)
	}
	if receipt.RecordCount != 2 || receipt.ParserID != "sbv_streaming:imessage_txt" || receipt.ParserVersion != "1.5.0" {
		t.Fatalf("receipt %+v", receipt)
	}
	if len(batches) != 1 || batches[0].ParserID != "sbv_streaming:imessage_txt" || batches[0].FirstOrdinal != 1 || len(batches[0].WireRecords) != 2 {
		t.Fatalf("batches %+v", batches)
	}
	if complete["parser_id"] != "sbv_streaming:imessage_txt" {
		t.Fatalf("completion %v", complete)
	}
	sms := `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><smses count="1"><sms protocol="0" address="+15550100" date="1700000000000" type="1" body="hi" read="1" status="-1" /></smses>`
	receipt, err, batches, _ = extractFormat(t, "smsbackuprestore_sms_xml", sms, "sbv_streaming:smsbackuprestore_sms_xml")
	if err != nil || receipt.ParserID != "sbv_streaming:smsbackuprestore_sms_xml" || len(batches) != 1 || batches[0].FirstOrdinal != 1 {
		t.Fatalf("sms receipt %+v err %v batches %+v", receipt, err, batches)
	}
	// A call log is read by the SMS importer under its own identity, and keeps its element:N positions.
	calls := `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><calls count="2"><call number="+15550100" duration="42" date="1700000000000" type="1" /><call number="+15550101" duration="0" date="1700000001000" type="3" /></calls>`
	receipt, err, batches, _ = extractFormat(t, "smsbackuprestore_calls_xml", calls, "sbv_streaming:smsbackuprestore_calls_xml")
	if err != nil || receipt.RecordCount != 2 || receipt.ParserID != "sbv_streaming:smsbackuprestore_calls_xml" || len(batches) != 1 || batches[0].FirstOrdinal != 1 {
		t.Fatalf("calls receipt %+v err %v batches %+v", receipt, err, batches)
	}
	var second struct{ SourcePos, Kind string }
	if err := json.Unmarshal([]byte(batches[0].WireRecords[1]), &second); err != nil || second.SourcePos != "element:2" || second.Kind != "call" {
		t.Fatalf("second call record %+v %v", second, err)
	}
}

// TestSBVFirstOrdinalFollowsTheStreamAcrossBatches proves the second batch's first_ordinal is the 1-based stream
// position of its first record, when a record too large for the first batch is published alone.
func TestSBVFirstOrdinalFollowsTheStreamAcrossBatches(t *testing.T) {
	big := strings.Repeat("x", 5<<20)
	xml := `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><smses count="2">` +
		`<sms protocol="0" address="+15550100" date="1700000000000" type="1" body="small" read="1" status="-1" />` +
		`<sms protocol="0" address="+15550100" date="1700000001000" type="1" body="` + big + `" read="1" status="-1" />` +
		`</smses>`
	_, err, batches, _ := extractFormat(t, "smsbackuprestore_sms_xml", xml, "sbv_streaming:smsbackuprestore_sms_xml")
	if err != nil || len(batches) != 2 || batches[0].FirstOrdinal != 1 || batches[1].FirstOrdinal != 2 ||
		len(batches[0].WireRecords) != 1 || len(batches[1].WireRecords) != 1 {
		t.Fatalf("err %v batches %d %+v", err, len(batches), func() []int64 {
			out := []int64{}
			for _, b := range batches {
				out = append(out, b.FirstOrdinal)
			}
			return out
		}())
	}
}

// TestSBVExtractRefusesWrongFormatOrIdentity proves Extract refuses bytes its format's importer does not
// recognise, a format with no SBV route and a parser ID that is not the format's.
func TestSBVExtractRefusesWrongFormatOrIdentity(t *testing.T) {
	sms := `<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><smses count="1"><sms protocol="0" address="+15550100" date="1700000000000" type="1" body="hi" read="1" status="-1" /></smses>`
	if _, err, _, _ := extractFormat(t, "imessage_txt", sms, "sbv_streaming:imessage_txt"); err == nil || !strings.Contains(err.Error(), "does not match the SBV imessage_txt grammar") {
		t.Fatalf("SMS bytes under imessage_txt: %v", err)
	}
	if _, err, _, _ := extractFormat(t, "csv", "a,b\n1,2\n", "sbv_streaming:csv"); err == nil || !strings.Contains(err.Error(), "no SBV streaming route") {
		t.Fatalf("csv: %v", err)
	}
	if _, err, _, _ := extractFormat(t, "smsbackuprestore_sms_xml", sms, "sbv_streaming_sms"); err == nil || !strings.Contains(err.Error(), "parser ID") {
		t.Fatalf("old parser id: %v", err)
	}
}
