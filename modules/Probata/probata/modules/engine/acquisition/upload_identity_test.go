package acquisition

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"testing"

	"github.com/Cursedpotential/probata/engine/sourceidentity"
)

// deniedUploadBody detects body consumption before the canonical write fence.
// Inputs: read buffer; outputs: panic. Effects: none; choose for early-admission tests.
type deniedUploadBody struct{}

// Read rejects any attempted body read; inputs: buffer; outputs: panic; effects: none.
func (deniedUploadBody) Read([]byte) (int, error) { panic("denied upload body read") }

// Close satisfies the request body contract; inputs: none; outputs: nil; effects: none.
func (deniedUploadBody) Close() error { return nil }

// TestUploadCanonicalFencePrecedesSealing denies explicit DEV and invalid modes before reading or retaining bytes.
// Inputs: query/header mode variants; outputs: rejection. Effects: zero body, filesystem or workflow calls.
func TestUploadCanonicalFencePrecedesSealing(t *testing.T) {
	h := &UploadIngress{cfg: UploadIngressConfig{Root: "unreachable", MaxBytes: 1024}}
	for _, tc := range []struct {
		query, header string
		status        int
	}{
		{"?mode=DEV", "", 409}, {"?operating_mode=TEST", "", 409}, {"", "DEV", 409}, {"?mode=unknown", "", 422},
	} {
		r := httptest.NewRequest(http.MethodPost, "/acquisition/upload"+tc.query, nil)
		r.Body = deniedUploadBody{}
		r.RemoteAddr = "100.64.1.2:1234"
		r.Header.Set("X-Propria-Operating-Mode", tc.header)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != tc.status {
			t.Fatalf("%s/%s: %d %s", tc.query, tc.header, w.Code, w.Body.String())
		}
	}
}

// TestUploadMintsIndependentAuthenticatedAcquisitions preserves landing bytes and gives equal uploads distinct source identities.
// Inputs: synthetic bytes; outputs: two authenticated receipts. Effects: isolated seal writes only, no workflow or provider calls.
func TestUploadMintsIndependentAuthenticatedAcquisitions(t *testing.T) {
	root, err := os.MkdirTemp(os.Getenv("TEMP"), "probata-upload-identity-")
	if err != nil {
		t.Fatal(err)
	}
	t.Log("preserved upload fixture:", root)
	key := bytes.Repeat([]byte("k"), 32)
	h, err := NewUploadIngress(UploadIngressConfig{Root: root, MaxBytes: 1024, SigningKey: key})
	if err != nil {
		t.Fatal(err)
	}
	var receipts []uploadAcceptedResponse
	for i := 0; i < 2; i++ {
		req := httptest.NewRequest(http.MethodPost, "/acquisition/upload", bytes.NewBufferString("synthetic equal bytes"))
		req.RemoteAddr = "100.64.1.2:1234"
		w := httptest.NewRecorder()
		h.ServeHTTP(w, req)
		if w.Code != 201 {
			t.Fatal(w.Code, w.Body.String())
		}
		var r uploadAcceptedResponse
		if json.Unmarshal(w.Body.Bytes(), &r) != nil {
			t.Fatal("invalid upload reply")
		}
		if sourceidentity.Verify(key, r.ValidationRef, sourceidentity.Receipt{AcquisitionID: r.AcquisitionID, AcquisitionRef: r.AcquisitionRef, SHA256: r.SHA256, ByteLength: r.ByteLength}) != nil {
			t.Fatal("unsigned upload")
		}
		receipts = append(receipts, r)
	}
	if receipts[0].AcquisitionID == receipts[1].AcquisitionID || receipts[0].AcquisitionRef != receipts[1].AcquisitionRef {
		t.Fatal("acquisition identity incorrectly tied to equal bytes")
	}
	path, err := digestObjectPath(root, receipts[0].SHA256)
	if err != nil {
		t.Fatal(err)
	}
	if raw, err := os.ReadFile(path); err != nil || string(raw) != "synthetic equal bytes" {
		t.Fatal("landing not inspectable", err)
	}
}
