package acquisition

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// TestDocumentUploadActualHandlerPythonResolver checks the real sealed Go handler against the Python document adapter.
// Inputs: explicit VPS Python runner and owned retained fixture root. Outputs: exact byte digest or bounded refusal.
// Effects: synthetic retained files and loopback GETs only; no provider, database or case writes.
// Choose for the cross-language upload contract, including the handler's intentionally absent ETag.
func TestDocumentUploadActualHandlerPythonResolver(t *testing.T) {
	runner, retained := os.Getenv("DOCUMENT_UPLOAD_PYTHON_RUNNER"), os.Getenv("U01_TEST_RETAIN_ROOT")
	if runner == "" {
		t.Skip("requires explicit synthetic Python runner on authorized VPS")
	}
	if runtime.GOOS == "windows" || !filepath.IsAbs(runner) || !filepath.IsAbs(retained) || !strings.Contains(retained, "/wb-u01-") {
		t.Fatal("owned VPS fixture root and runner required")
	}
	root, err := os.MkdirTemp(retained, "document-upload-handler-")
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("retained fixture: %s", root)
	body := []byte("# Synthetic account 😀\r\nRetained café text.\r\n")
	digest := sealForTest(t, root, body)
	handler, err := NewUploadObjectHandler(root)
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct {
		name, etag, failure string
		changed             bool
		maximum             int
	}{
		{name: "actual_handler_without_etag", maximum: 1024},
		{name: "matching_etag", etag: digest, maximum: 1024},
		{name: "conflicting_etag", etag: strings.Repeat("b", 64), maximum: 1024, failure: "unavailable or changed"},
		{name: "changed_body_without_etag", changed: true, maximum: 1024, failure: "bytes differ"},
		{name: "bounded_body", maximum: 1, failure: "exceeds source bound"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			mux := http.NewServeMux()
			mux.Handle("GET "+UploadObjectPathPrefix+"{sha256}", handler)
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				r.RemoteAddr = "100.64.1.2:1234"
				response := httptest.NewRecorder()
				mux.ServeHTTP(response, r)
				if response.Code != http.StatusOK || response.Header().Get("ETag") != "" {
					t.Error("actual handler contract changed")
				}
				for key, values := range response.Header() {
					for _, value := range values {
						w.Header().Add(key, value)
					}
				}
				if tc.etag != "" {
					w.Header().Set("ETag", fmt.Sprintf("%q", tc.etag))
				}
				payload := response.Body.Bytes()
				if tc.changed {
					payload = append([]byte(nil), payload...)
					payload[0] = '!'
				}
				w.WriteHeader(response.Code)
				_, _ = w.Write(payload)
			}))
			defer server.Close()
			params, _ := json.Marshal(map[string]any{"contract_version": "document-context-v1", "source_ref": "upload://" + digest, "source_version_id": "3d267a43-2427-451d-9514-00d3543cab36", "source_kind": "narrative", "source_format": "markdown", "max_source_bytes": tc.maximum})
			code := `import hashlib,json,os
from server.analysis.document_context import _source_bytes,ContextInvalid
try:
 body=_source_bytes(json.loads(os.environ["DOCUMENT_UPLOAD_PARAMS"]))
 print(json.dumps({"sha256":hashlib.sha256(body).hexdigest(),"byte_length":len(body)}))
except ContextInvalid as error:
 print(json.dumps({"error":str(error)}))
`
			cmd := exec.Command(runner)
			cmd.Env = append(os.Environ(), "UPLOAD_ORIGIN_URL="+server.URL, "DOCUMENT_UPLOAD_PARAMS="+string(params))
			cmd.Stdin = strings.NewReader(code)
			var stdout, stderr bytes.Buffer
			cmd.Stdout = &stdout
			cmd.Stderr = &stderr
			err := cmd.Run()
			_ = os.WriteFile(filepath.Join(root, tc.name+".json"), stdout.Bytes(), 0600)
			_ = os.WriteFile(filepath.Join(root, tc.name+".stderr"), stderr.Bytes(), 0600)
			if err != nil {
				t.Fatalf("Python adapter failed: %v %s", err, stderr.String())
			}
			var got struct {
				SHA256     string `json:"sha256"`
				ByteLength int    `json:"byte_length"`
				Error      string `json:"error"`
			}
			if err = json.Unmarshal(stdout.Bytes(), &got); err != nil {
				t.Fatal(err)
			}
			if tc.failure != "" {
				if !strings.Contains(got.Error, tc.failure) {
					t.Fatalf("expected %q; got %+v", tc.failure, got)
				}
				return
			}
			want := sha256.Sum256(body)
			if got.Error != "" || got.SHA256 != hex.EncodeToString(want[:]) || got.ByteLength != len(body) {
				t.Fatalf("source changed: %+v", got)
			}
		})
	}
}
