package acquisition

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/stretchr/testify/require"
)

type fakeGDriveServer struct {
	t *testing.T

	tokenCalls   atomic.Int32
	listCalls    atomic.Int32
	fileMetaCall atomic.Int32
	revMetaCall  atomic.Int32
	mediaCalls   atomic.Int32

	wantClientID     string
	wantClientSecret string
	wantRefreshToken string
	currentToken     string

	fail429Count     atomic.Int32
	forceStaleFolder atomic.Bool
	force401Once     atomic.Bool
	reportedSize     string
	fileHeadRev      string
	headBody         []byte
	oldRevBody       []byte
}

func (f *fakeGDriveServer) handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/oauth/token", func(w http.ResponseWriter, r *http.Request) {
		f.tokenCalls.Add(1)
		if r.Method != http.MethodPost {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		require.NoError(f.t, r.ParseForm())
		if r.Form.Get("grant_type") != "refresh_token" ||
			r.Form.Get("client_id") != f.wantClientID ||
			r.Form.Get("client_secret") != f.wantClientSecret ||
			r.Form.Get("refresh_token") != f.wantRefreshToken {
			http.Error(w, `{"error":"invalid_grant"}`, http.StatusUnauthorized)
			return
		}
		tok := fmt.Sprintf("access-%d", f.tokenCalls.Load())
		f.currentToken = tok
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{
			"access_token": tok,
			"expires_in":   3600,
			"token_type":   "Bearer",
		})
	})

	mux.HandleFunc("/drive/v3/files", func(w http.ResponseWriter, r *http.Request) {
		if !f.authorize(w, r) {
			return
		}
		if f.fail429Count.Add(-1) >= 0 {
			w.Header().Set("Retry-After", "0")
			http.Error(w, "rate limited", http.StatusTooManyRequests)
			return
		}
		f.listCalls.Add(1)
		q := r.URL.Query().Get("q")
		w.Header().Set("Content-Type", "application/json")

		switch {
		case strings.Contains(q, "'root-folder' in parents") && strings.Contains(q, "name = 'intake'"):
			folderID := "folder-intake-v1"
			if f.forceStaleFolder.Load() {
				folderID = "folder-intake-v2"
			}
			_ = json.NewEncoder(w).Encode(map[string]any{
				"files": []map[string]any{{
					"id":       folderID,
					"name":     "intake",
					"mimeType": gdriveFolderMimeType,
				}},
			})
		case strings.Contains(q, "'folder-intake-v1' in parents") && strings.Contains(q, "name = 'export.pdf'"):
			if f.forceStaleFolder.Load() {
				http.Error(w, `{"error":{"code":404,"message":"File not found"}}`, http.StatusNotFound)
				return
			}
			f.writeHeadFileList(w)
		case strings.Contains(q, "'folder-intake-v2' in parents") && strings.Contains(q, "name = 'export.pdf'"):
			f.writeHeadFileList(w)
		default:
			_ = json.NewEncoder(w).Encode(map[string]any{"files": []any{}})
		}
	})

	mux.HandleFunc("/drive/v3/files/", func(w http.ResponseWriter, r *http.Request) {
		if !f.authorize(w, r) {
			return
		}
		rest := strings.TrimPrefix(r.URL.Path, "/drive/v3/files/")
		parts := strings.Split(rest, "/")

		// /drive/v3/files/{fileId}/revisions/{revId}
		if len(parts) == 3 && parts[1] == "revisions" {
			fileID, revID := parts[0], parts[2]
			if fileID != "file-123" || revID != "rev-1" {
				http.Error(w, "revision not found", http.StatusNotFound)
				return
			}
			if r.URL.Query().Get("alt") == "media" {
				f.mediaCalls.Add(1)
				w.Header().Set("Content-Type", "application/pdf")
				w.Header().Set("Content-Length", fmt.Sprintf("%d", len(f.oldRevBody)))
				_, _ = w.Write(f.oldRevBody)
				return
			}
			f.revMetaCall.Add(1)
			w.Header().Set("Content-Type", "application/json")
			_ = json.NewEncoder(w).Encode(map[string]any{
				"id":   "rev-1",
				"size": fmt.Sprintf("%d", len(f.oldRevBody)),
			})
			return
		}

		// /drive/v3/files/{fileId}
		if len(parts) == 1 {
			fileID := parts[0]
			if fileID != "file-123" {
				http.Error(w, "file not found", http.StatusNotFound)
				return
			}
			if r.URL.Query().Get("alt") == "media" {
				f.mediaCalls.Add(1)
				w.Header().Set("Content-Type", "application/pdf")
				w.Header().Set("Content-Length", fmt.Sprintf("%d", len(f.headBody)))
				_, _ = w.Write(f.headBody)
				return
			}
			f.fileMetaCall.Add(1)
			sizeStr := f.reportedSize
			if sizeStr == "" {
				sizeStr = fmt.Sprintf("%d", len(f.headBody))
			}
			w.Header().Set("Content-Type", "application/json")
			_ = json.NewEncoder(w).Encode(map[string]any{
				"id":             "file-123",
				"name":           "export.pdf",
				"mimeType":       "application/pdf",
				"size":           sizeStr,
				"headRevisionId": f.fileHeadRev,
			})
			return
		}

		http.Error(w, "not found", http.StatusNotFound)
	})

	return mux
}

func (f *fakeGDriveServer) writeHeadFileList(w http.ResponseWriter) {
	sizeStr := f.reportedSize
	if sizeStr == "" {
		sizeStr = fmt.Sprintf("%d", len(f.headBody))
	}
	_ = json.NewEncoder(w).Encode(map[string]any{
		"files": []map[string]any{{
			"id":             "file-123",
			"name":           "export.pdf",
			"mimeType":       "application/pdf",
			"size":           sizeStr,
			"headRevisionId": f.fileHeadRev,
		}},
	})
}

func (f *fakeGDriveServer) authorize(w http.ResponseWriter, r *http.Request) bool {
	if f.force401Once.CompareAndSwap(true, false) {
		http.Error(w, "token expired", http.StatusUnauthorized)
		return false
	}
	auth := r.Header.Get("Authorization")
	if auth == "" || auth != "Bearer "+f.currentToken {
		http.Error(w, "unauthorized", http.StatusUnauthorized)
		return false
	}
	return true
}

func TestGDriveResolverResolvesPathCachesFolderAndInvalidatesOn404(t *testing.T) {
	headBytes := bytes.Repeat([]byte("drive-head-payload-"), 128)
	fake := &fakeGDriveServer{
		t:                t,
		wantClientID:     "cid",
		wantClientSecret: "csec",
		wantRefreshToken: "rtok",
		fileHeadRev:      "rev-2",
		headBody:         headBytes,
	}
	srv := httptest.NewServer(fake.handler())
	defer srv.Close()

	client, err := NewGDriveClient(GDriveConfig{
		ClientID:     "cid",
		ClientSecret: "csec",
		RefreshToken: "rtok",
		RootFolderID: "root-folder",
		APIBase:      srv.URL,
		TokenURL:     srv.URL + "/oauth/token",
		HTTPClient:   srv.Client(),
	})
	require.NoError(t, err)
	client.retryBaseDelay = time.Millisecond

	root := t.TempDir()
	resolver, err := newGDriveAcquisitionResolverWithClient(root, "gdrive", client)
	require.NoError(t, err)

	// First call: refreshes token once, resolves intake -> export.pdf, seals bytes.
	fake.fail429Count.Store(2)
	res1, err := resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/intake/export.pdf"))
	require.NoError(t, err)
	wantDigest := sha256.Sum256(headBytes)
	require.Equal(t, storageClassSealed, res1.StorageClass)
	require.Equal(t, wantDigest[:], res1.ContentSHA256)
	require.Equal(t, int64(len(headBytes)), res1.ByteLength)
	require.Equal(t, int32(1), fake.tokenCalls.Load())
	require.Equal(t, int32(2), fake.listCalls.Load())

	// Second call: folder "intake" is cached so only 1 list call is made, and token is cached.
	res2, err := resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/intake/export.pdf"))
	require.NoError(t, err)
	require.Equal(t, res1.ContentSHA256, res2.ContentSHA256)
	require.Equal(t, int32(1), fake.tokenCalls.Load())
	require.Equal(t, int32(3), fake.listCalls.Load())

	// Simulate cached folder going stale (404) + 401 forcing token re-refresh.
	fake.forceStaleFolder.Store(true)
	fake.force401Once.Store(true)
	res3, err := resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/intake/export.pdf"))
	require.NoError(t, err)
	require.Equal(t, res1.ContentSHA256, res3.ContentSHA256)
	require.Equal(t, int32(2), fake.tokenCalls.Load())
}

func TestGDriveResolverVersionedHeadAndHistoricalRevision(t *testing.T) {
	headBytes := []byte("head-revision-v2-bytes")
	oldBytes := []byte("historical-revision-v1-bytes")
	fake := &fakeGDriveServer{
		t:                t,
		wantClientID:     "cid",
		wantClientSecret: "csec",
		wantRefreshToken: "rtok",
		fileHeadRev:      "rev-2",
		headBody:         headBytes,
		oldRevBody:       oldBytes,
	}
	srv := httptest.NewServer(fake.handler())
	defer srv.Close()

	root := t.TempDir()
	resolver, err := NewGDriveAcquisitionResolver(root, GDriveConfig{
		ClientID:     "cid",
		ClientSecret: "csec",
		RefreshToken: "rtok",
		RootFolderID: "root-folder",
		APIBase:      srv.URL,
		TokenURL:     srv.URL + "/oauth/token",
		HTTPClient:   srv.Client(),
	})
	require.NoError(t, err)

	// Pinning head revision skips folder listing and resolves directly by fileId.
	resHead, err := resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/ignored/path.pdf?versionId=file-123%3Arev-2"))
	require.NoError(t, err)
	headSum := sha256.Sum256(headBytes)
	require.Equal(t, headSum[:], resHead.ContentSHA256)
	require.Zero(t, fake.listCalls.Load())

	// Pinning historical revision fetches /revisions/rev-1 metadata + media.
	resOld, err := resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/ignored/path.pdf?versionId=file-123%3Arev-1"))
	require.NoError(t, err)
	oldSum := sha256.Sum256(oldBytes)
	require.Equal(t, oldSum[:], resOld.ContentSHA256)
	require.Equal(t, int64(len(oldBytes)), resOld.ByteLength)
	require.Equal(t, int32(1), fake.revMetaCall.Load())

	// Missing/nonexistent revision fails closed.
	_, err = resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/ignored/path.pdf?versionId=file-123%3Arev-999"))
	require.Error(t, err)

	// Malformed versionId and path traversal fail closed before any Drive API call.
	beforeMeta := fake.fileMetaCall.Load()
	for _, bad := range []proffer.Ref{
		"gdrive://salem85-drive/a.pdf?versionId=",
		"gdrive://salem85-drive/a.pdf?versionId=null",
		"gdrive://salem85-drive/a.pdf?versionId=file-123:",
		"gdrive://salem85-drive/a.pdf?versionId=file-123:a:b",
		"gdrive://salem85-drive/../secret.pdf",
		"r2://salem85-drive/a.pdf",
	} {
		_, err = resolver(context.Background(), bad)
		require.Errorf(t, err, "expected failure for %q", bad)
	}
	require.Equal(t, beforeMeta, fake.fileMetaCall.Load())
}

func TestGDriveResolverFailsClosedOnMetadataSizeMismatch(t *testing.T) {
	fake := &fakeGDriveServer{
		t:                t,
		wantClientID:     "cid",
		wantClientSecret: "csec",
		wantRefreshToken: "rtok",
		fileHeadRev:      "rev-2",
		headBody:         []byte("actual-bytes"),
		reportedSize:     "99999",
	}
	srv := httptest.NewServer(fake.handler())
	defer srv.Close()

	resolver, err := NewGDriveAcquisitionResolver(t.TempDir(), GDriveConfig{
		ClientID:     "cid",
		ClientSecret: "csec",
		RefreshToken: "rtok",
		RootFolderID: "root-folder",
		APIBase:      srv.URL,
		TokenURL:     srv.URL + "/oauth/token",
		HTTPClient:   srv.Client(),
	})
	require.NoError(t, err)

	_, err = resolver(context.Background(), proffer.Ref("gdrive://salem85-drive/intake/export.pdf"))
	require.Error(t, err)
}

func TestObjectStoreResolversWiresGDriveFromCredentialFileAndEnv(t *testing.T) {
	headBytes := []byte("wired-via-object-stores-json")
	fake := &fakeGDriveServer{
		t:                t,
		wantClientID:     "nested-cid",
		wantClientSecret: "nested-csec",
		wantRefreshToken: "rclone-rtok",
		fileHeadRev:      "rev-2",
		headBody:         headBytes,
	}
	srv := httptest.NewServer(fake.handler())
	defer srv.Close()

	dir := t.TempDir()
	// 1. Single credential file under a custom scheme name ("archive") with type=gdrive_oauth
	singleFile := filepath.Join(dir, "archive-gdrive.json")
	require.NoError(t, os.WriteFile(singleFile, []byte(fmt.Sprintf(`{
		"type": "gdrive_oauth",
		"client_id": "nested-cid",
		"client_secret": "nested-csec",
		"refresh_token": "rclone-rtok",
		"root_folder_id": "root-folder",
		"api_base": %q,
		"token_url": %q
	}`, srv.URL, srv.URL+"/oauth/token")), 0o600))

	// 2. Separate Google Cloud nested client file + rclone token file via the registered document
	clientFile := filepath.Join(dir, "oauth-client.json")
	require.NoError(t, os.WriteFile(clientFile, []byte(`{"installed":{"client_id":"nested-cid","client_secret":"nested-csec"}}`), 0o600))
	tokenFile := filepath.Join(dir, "oauth-token.json")
	require.NoError(t, os.WriteFile(tokenFile, []byte(`{"refresh_token":"rclone-rtok","expiry":"2020-01-01T00:00:00Z"}`), 0o600))

	driveFile := filepath.Join(dir, "drive.json")
	doc, err := json.Marshal(map[string]string{
		"client_file": clientFile, "token_file": tokenFile, "root_folder_id": "root-folder",
		"api_base": srv.URL, "token_url": srv.URL + "/oauth/token",
	})
	require.NoError(t, err)
	require.NoError(t, os.WriteFile(driveFile, doc, 0o600))

	// Missing b2 secret file must still construct lazily without failing startup.
	missingB2 := filepath.Join(dir, "missing-b2.json")
	stores := objectstores.Stores{
		"archive": singleFile,
		"gdrive":  driveFile,
		"b2":      missingB2,
	}

	resolvers, err := ObjectStoreResolvers(t.TempDir(), stores)
	require.NoError(t, err)
	require.Contains(t, resolvers, "archive")
	require.Contains(t, resolvers, "gdrive")
	require.Contains(t, resolvers, "b2")

	wantSum := sha256.Sum256(headBytes)

	resArchive, err := resolvers["archive"](context.Background(), proffer.Ref("archive://salem85-drive/intake/export.pdf"))
	require.NoError(t, err)
	require.Equal(t, wantSum[:], resArchive.ContentSHA256)

	resGDrive, err := resolvers["gdrive"](context.Background(), proffer.Ref("gdrive://salem85-drive/intake/export.pdf"))
	require.NoError(t, err)
	require.Equal(t, wantSum[:], resGDrive.ContentSHA256)

	// Missing S3 credential still fails lazily naming the file.
	_, err = resolvers["b2"](context.Background(), proffer.Ref("b2://bucket/key"))
	require.Error(t, err)
	require.Contains(t, err.Error(), missingB2)

	// Missing gdrive credential path also fails lazily on first use, not at construction.
	missingGDrive := filepath.Join(dir, "missing-gdrive.json")
	lazyResolvers, err := ObjectStoreResolvers(t.TempDir(), objectstores.Stores{"gdrive": missingGDrive})
	require.NoError(t, err)
	_, err = lazyResolvers["gdrive"](context.Background(), proffer.Ref("gdrive://salem85-drive/intake/export.pdf"))
	require.Error(t, err)
	require.Contains(t, err.Error(), missingGDrive)
}
