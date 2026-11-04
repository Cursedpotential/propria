// Byline: Claude Code · Fable 5.1 · 2026-09-20 (cross-host upload:// resolution tests)
package acquisition

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/stretchr/testify/require"
)

// originServer mounts the object handler the way the starter does and presents
// every request as a tailnet peer, which httptest's loopback socket is not.
func originServer(t *testing.T, root string, peer string) *httptest.Server {
	t.Helper()
	handler, err := NewUploadObjectHandler(root)
	require.NoError(t, err)
	mux := http.NewServeMux()
	mux.Handle("GET "+UploadObjectPathPrefix+"{sha256}", handler)
	mux.Handle("HEAD "+UploadObjectPathPrefix+"{sha256}", handler)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		r.RemoteAddr = peer
		mux.ServeHTTP(w, r)
	}))
	t.Cleanup(server.Close)
	return server
}

// persistentUploadTestRoot keeps synthetic sealed objects in the designated
// E-drive scratch area. Test cleanup never removes source fixtures.
func persistentUploadTestRoot(t *testing.T) string {
	t.Helper()
	base := os.Getenv("PLACEMENT_TEST_FIXTURE_ROOT")
	if base == "" {
		t.Skip("set PLACEMENT_TEST_FIXTURE_ROOT to preserve synthetic source fixtures")
	}
	require.NoError(t, os.MkdirAll(base, 0o700))
	root, err := os.MkdirTemp(base, "sealed-object-")
	require.NoError(t, err)
	t.Logf("preserved synthetic upload fixture root: %s", root)
	return root
}

// retainedPreviewFixture writes a synthetic immutable object without staging or cleanup.
// Inputs: preserved fixture root and bytes. Output: digest address. Effects: creates one
// synthetic object; choose for read-only transport tests without invoking upload cleanup.
func retainedPreviewFixture(t *testing.T, root string, content []byte) string {
	t.Helper()
	digest := sha256.Sum256(content)
	hexDigest := hex.EncodeToString(digest[:])
	objectPath, err := digestObjectPath(root, hexDigest)
	require.NoError(t, err)
	require.NoError(t, os.MkdirAll(filepath.Dir(objectPath), 0o700))
	require.NoError(t, os.WriteFile(objectPath, content, 0o440))
	return hexDigest
}

func sealForTest(t *testing.T, root string, content []byte) string {
	t.Helper()
	sealed, err := sealStream(context.Background(), root, bytes.NewReader(content))
	require.NoError(t, err)
	return hex.EncodeToString(sealed.ContentSHA256)
}

func TestStreamingRemoteUploadResolverHashesWithoutALocalCopy(t *testing.T) {
	originRoot := t.TempDir()
	content := bytes.Repeat([]byte("uploaded-on-another-host"), 4_000)
	digestHex := sealForTest(t, originRoot, content)
	server := originServer(t, originRoot, "100.64.1.2:1234")

	resolver, open, err := NewStreamingRemoteUploadResolver(server.URL, 1<<20, server.Client())
	require.NoError(t, err)
	result, err := resolver(context.Background(), proffer.Ref("upload://"+digestHex))
	require.NoError(t, err)

	want := sha256.Sum256(content)
	require.Equal(t, want[:], result.ContentSHA256)
	require.Equal(t, int64(len(content)), result.ByteLength)
	require.Equal(t, storageClassObjectStore, result.StorageClass)
	require.True(t, strings.HasPrefix(result.ObjectURI, server.URL+UploadObjectPathPrefix), result.ObjectURI)

	// The reference opens the same bytes from the origin; nothing was kept here.
	body, err := open(context.Background(), result.ObjectURI)
	require.NoError(t, err)
	defer body.Close()
	got, err := io.ReadAll(body)
	require.NoError(t, err)
	require.Equal(t, content, got)
	_, err = open(context.Background(), "http://elsewhere.invalid/x")
	require.Error(t, err)
}

func TestStreamingRemoteUploadResolverFailsClosedWhenOriginReturnsOtherBytes(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte("not the bytes that were asked for"))
	}))
	t.Cleanup(server.Close)
	resolver, _, err := NewStreamingRemoteUploadResolver(server.URL, 1<<20, server.Client())
	require.NoError(t, err)

	asked := sha256.Sum256([]byte("the real upload"))
	_, err = resolver(context.Background(), proffer.Ref("upload://"+hex.EncodeToString(asked[:])))
	require.ErrorContains(t, err, "does not match")
}

func TestStreamingRemoteUploadResolverRejectsMissingOversizedAndMalformed(t *testing.T) {
	originRoot := t.TempDir()
	content := bytes.Repeat([]byte("x"), 4_096)
	digestHex := sealForTest(t, originRoot, content)
	server := originServer(t, originRoot, "100.64.1.2:1234")

	resolver, _, err := NewStreamingRemoteUploadResolver(server.URL, 1<<20, server.Client())
	require.NoError(t, err)
	absent := sha256.Sum256([]byte("never uploaded"))
	_, err = resolver(context.Background(), proffer.Ref("upload://"+hex.EncodeToString(absent[:])))
	require.ErrorContains(t, err, "answered 404")

	_, err = resolver(context.Background(), proffer.Ref("r2://bucket/key"))
	require.Error(t, err)

	bounded, _, err := NewStreamingRemoteUploadResolver(server.URL, 1_024, server.Client())
	require.NoError(t, err)
	_, err = bounded(context.Background(), proffer.Ref("upload://"+digestHex))
	require.ErrorContains(t, err, "exceeds")
}

func TestUploadObjectHandlerRejectsNonTailnetPeerMalformedDigestAndWrongMethod(t *testing.T) {
	root := t.TempDir()
	digestHex := sealForTest(t, root, []byte("payload"))

	for _, peer := range []string{"192.0.2.1:1234", "100.63.1.2:1234", "100.128.1.2:1234", "127.0.0.1:1234"} {
		server := originServer(t, root, peer)
		resp, err := server.Client().Get(server.URL + UploadObjectPathPrefix + digestHex)
		require.NoError(t, err)
		resp.Body.Close()
		require.Equal(t, http.StatusUnauthorized, resp.StatusCode, peer)
	}

	server := originServer(t, root, "100.64.1.2:1234")
	for _, bad := range []string{"abc", "..%2f..%2fetc%2fpasswd", "ZZ" + digestHex[2:]} {
		resp, err := server.Client().Get(server.URL + UploadObjectPathPrefix + bad)
		require.NoError(t, err)
		resp.Body.Close()
		require.NotEqual(t, http.StatusOK, resp.StatusCode, bad)
	}

	handler, err := NewUploadObjectHandler(root)
	require.NoError(t, err)
	req := httptest.NewRequest(http.MethodPost, UploadObjectPathPrefix+digestHex, nil)
	req.RemoteAddr = "100.64.1.2:1234"
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, req)
	require.Equal(t, http.StatusMethodNotAllowed, recorder.Code)
}

func TestUploadObjectHandlerServesHeadRangeAndDigestPreconditions(t *testing.T) {
	root := persistentUploadTestRoot(t)
	content := []byte("retained-upload-preview")
	digestHex := retainedPreviewFixture(t, root, content)
	server := originServer(t, root, "100.64.1.2:1234")
	url := server.URL + UploadObjectPathPrefix + digestHex
	etag := `"` + digestHex + `"`

	head, err := server.Client().Head(url)
	require.NoError(t, err)
	defer head.Body.Close()
	require.Equal(t, http.StatusOK, head.StatusCode)
	require.Equal(t, etag, head.Header.Get("ETag"))
	require.Equal(t, "bytes", head.Header.Get("Accept-Ranges"))
	require.Equal(t, len(content), int(head.ContentLength))
	body, err := io.ReadAll(head.Body)
	require.NoError(t, err)
	require.Empty(t, body)

	request, err := http.NewRequest(http.MethodGet, url, nil)
	require.NoError(t, err)
	request.Header.Set("Range", "bytes=2-7")
	request.Header.Set("If-Match", etag)
	partial, err := server.Client().Do(request)
	require.NoError(t, err)
	defer partial.Body.Close()
	require.Equal(t, http.StatusPartialContent, partial.StatusCode)
	require.Equal(t, "bytes 2-7/"+strconv.Itoa(len(content)), partial.Header.Get("Content-Range"))
	partialBytes, err := io.ReadAll(partial.Body)
	require.NoError(t, err)
	require.Equal(t, content[2:8], partialBytes)

	request, err = http.NewRequest(http.MethodGet, url, nil)
	require.NoError(t, err)
	request.Header.Set("If-Match", `"`+strings.Repeat("b", 64)+`"`)
	failed, err := server.Client().Do(request)
	require.NoError(t, err)
	defer failed.Body.Close()
	require.Equal(t, http.StatusPreconditionFailed, failed.StatusCode)
}

func TestUploadObjectHandlerRejectsSymlinkAlias(t *testing.T) {
	root := persistentUploadTestRoot(t)
	digestHex := retainedPreviewFixture(t, root, []byte("aliased upload"))
	objectPath := filepath.Join(root, "objects", "sha256", digestHex[:2], digestHex+".source")
	alias := filepath.Join(root, "objects", "sha256", digestHex[:2], "alias.source")
	if err := os.Symlink(objectPath, alias); err != nil {
		t.Skipf("symlink creation unavailable in this environment: %v", err)
	}
	if _, err := openRegularNonAliasFile(alias); err == nil {
		t.Fatal("symlink alias unexpectedly opened")
	}
}

func TestStreamingRemoteUploadResolverConfigValidation(t *testing.T) {
	client := http.DefaultClient
	for _, tc := range []struct {
		origin string
		max    int64
		client *http.Client
	}{
		{"ftp://100.64.1.2", 1, client},
		{"not a url", 1, client},
		{"http://100.64.1.2:8091", 0, client},
		{"http://100.64.1.2:8091", 1, nil},
	} {
		_, _, err := NewStreamingRemoteUploadResolver(tc.origin, tc.max, tc.client)
		require.Error(t, err)
	}
	_, err := NewUploadObjectHandler("")
	require.Error(t, err)
}
