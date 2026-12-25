package plg_gateway_seafile_s3

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	gdrive "github.com/mickael-kerjean/filestash/server/plugin/plg_backend_gdrive"
	"google.golang.org/api/drive/v3"
	"google.golang.org/api/option"
)

func TestValidSourceDigests(t *testing.T) {
	sha := strings.Repeat("a", 64)
	md5 := strings.Repeat("b", 32)
	for _, tc := range []struct {
		retain   bool
		sha, md5 string
		want     bool
	}{
		{false, sha, "", true}, {false, "", md5, false}, {false, sha, md5, false},
		{true, "", md5, true}, {true, sha, md5, true}, {true, sha, "", true},
		{true, "", "", false}, {true, "", "wrong", false}, {true, "wrong", md5, false},
	} {
		if validSourceDigests(tc.retain, tc.sha, tc.md5) != tc.want {
			t.Errorf("validSourceDigests(%v, %q, %q)", tc.retain, tc.sha, tc.md5)
		}
	}
}

func TestRetainedSourceRevisionHTTP(t *testing.T) {
	md5 := strings.Repeat("b", 32)
	sha := ""
	patches := 0
	root := &drive.File{Id: "root", MimeType: folder}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodPatch {
			patches++
			t.Errorf("retained request tried to delete source")
		}
		switch {
		case strings.HasSuffix(r.URL.Path, "/files/file"):
			w.Header().Set("Content-Type", "application/json")
			fmt.Fprintf(w, `{"id":"file","name":"Original.zip","parents":["root"],"headRevisionId":"rev","size":"4","sha256Checksum":"%s","md5Checksum":"%s","capabilities":{"canTrash":true}}`, sha, md5)
		case strings.HasSuffix(r.URL.Path, "/files/file/revisions/rev"):
			w.Header().Set("Content-Length", "4")
			fmt.Fprint(w, "test")
		default:
			t.Errorf("unexpected Drive request: %s", r.URL.Path)
			w.WriteHeader(http.StatusNotFound)
		}
	}))
	defer server.Close()
	client, err := drive.NewService(context.Background(), option.WithEndpoint(server.URL+"/"), option.WithoutAuthentication())
	if err != nil {
		t.Fatal(err)
	}
	d := &driveRoot{GDrive: gdrive.GDrive{Client: client}, root: root, source: root}
	request := func(method, expectedSHA, expectedMD5 string, retain bool) *httptest.ResponseRecorder {
		req := httptest.NewRequest(method, "/source/fixture/Original.zip", nil)
		req.Header.Set(sourceVersion, "file:rev")
		req.Header.Set("X-Propria-SHA256", expectedSHA)
		req.Header.Set("X-Propria-MD5", expectedMD5)
		if retain {
			req.Header.Set("X-Propria-Retain-Source", "true")
		}
		out := httptest.NewRecorder()
		d.revision(out, req, "Original.zip")
		return out
	}
	if out := request(http.MethodHead, "", md5, true); out.Code != 200 || out.Header().Get("X-Propria-MD5") != md5 {
		t.Fatalf("retained HEAD failed: %d", out.Code)
	}
	if out := request(http.MethodGet, "", md5, true); out.Code != 200 || out.Body.String() != "test" {
		t.Fatalf("retained GET failed: %d", out.Code)
	}
	if out := request(http.MethodDelete, "", md5, true); out.Code != http.StatusForbidden || patches != 0 {
		t.Fatalf("retained DELETE not rejected: %d", out.Code)
	}
	if out := request(http.MethodHead, "", strings.Repeat("c", 32), true); out.Code != http.StatusConflict {
		t.Fatalf("wrong MD5 not rejected: %d", out.Code)
	}
	if out := request(http.MethodHead, "", md5, false); out.Code != http.StatusBadRequest {
		t.Fatalf("MD5 move not rejected: %d", out.Code)
	}
	sha = strings.Repeat("a", 64)
	if out := request(http.MethodHead, sha, "", false); out.Code != 200 {
		t.Fatalf("legacy SHA HEAD failed: %d", out.Code)
	}
}
