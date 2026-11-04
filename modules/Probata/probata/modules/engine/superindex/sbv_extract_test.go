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
				"matter_id": "matter", "unit_id": "unit", "occurrence_id": "occ", "version_id": "ver", "source_ref": "b2://bucket/sms.xml",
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
	a, err := NewSBVContextActivities(server.URL, t.TempDir(), memoryOpener{data: xml})
	if err != nil {
		t.Fatal(err)
	}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestActivityEnvironment()
	env.RegisterActivity(a.Extract)
	value, err := env.ExecuteActivity(a.Extract, SynapseRequest{Subject: "owner", MatterID: "matter", UnitID: "unit", OccurrenceID: "occ", VersionID: "ver", GenerationID: "gen"})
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
