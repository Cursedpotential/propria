// Byline: Claude Code · Fable 5.1 · 2026-09-20 (cross-host upload:// resolution, D-132)
package acquisition

import (
	"errors"
	"net/http"
	"strings"

	"github.com/Cursedpotential/probata/engine/proffer"
)

// UploadObjectPathPrefix is where the host that owns the upload seal root
// serves sealed upload objects by digest: GET or HEAD <prefix>{sha256}.
const UploadObjectPathPrefix = "/acquisition/upload/"

// NewUploadObjectHandler serves retained upload metadata and bytes by digest.
// Inputs: sealed upload root and tailnet GET/HEAD requests for one SHA-256.
// Outputs: ETag-pinned metadata or full/range bytes. Effects: reads one existing
// regular object without rehashing; use for preview transport, while the remote
// resolver remains the full-download-and-verify path for acquisition.
func NewUploadObjectHandler(root string) (http.Handler, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("acquisition: upload object handler root is required")
	}
	if _, err := prepareSealRoot(root); err != nil {
		return nil, err
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			w.Header().Set("Allow", "GET, HEAD")
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		if !authorizedTailnetPeer(r) {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		digestHex, err := parseUploadRef(proffer.Ref(uploadRefScheme + "://" + r.PathValue("sha256")))
		if err != nil {
			http.Error(w, "malformed upload digest", http.StatusBadRequest)
			return
		}
		objectPath, err := digestObjectPath(root, digestHex)
		if err != nil {
			http.Error(w, "malformed upload digest", http.StatusBadRequest)
			return
		}
		object, err := openRegularNonAliasFile(objectPath)
		if err != nil {
			http.Error(w, "upload object not found", http.StatusNotFound)
			return
		}
		defer object.Close()
		info, err := object.Stat()
		if err != nil || !info.Mode().IsRegular() {
			http.Error(w, "upload object not found", http.StatusNotFound)
			return
		}
		w.Header().Set("Content-Type", "application/octet-stream")
		w.Header().Set("ETag", `"`+digestHex+`"`)
		w.Header().Set("Accept-Ranges", "bytes")
		http.ServeContent(w, r, digestHex, info.ModTime(), object)
	}), nil
}

// ObjectHandler serves the objects this ingress sealed; see NewUploadObjectHandler.
func (u *UploadIngress) ObjectHandler() (http.Handler, error) {
	return NewUploadObjectHandler(u.cfg.Root)
}
