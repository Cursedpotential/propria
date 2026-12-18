package plg_gateway_seafile_s3

import (
	"io"
	"net/http"
	"path"
	"strconv"
	"strings"

	"google.golang.org/api/drive/v3"
)

const sourceVersion = "X-Propria-Source-Version"

// Studio uses the existing authenticated gateway connection. Resolve the source
// relative to its grant, without changing the library's block namespace.
func (d *driveRoot) revision(w http.ResponseWriter, r *http.Request, key string) {
	id, rev, ok := strings.Cut(r.Header.Get(sourceVersion), ":")
	if !ok || id == "" || rev == "" || strings.ContainsAny(id+rev, "/:"+string(rune(92))) || !validPath(key) {
		w.WriteHeader(http.StatusBadRequest)
		return
	}
	ctx := r.Context()
	src := driveRoot{GDrive: d.GDrive, root: d.source}
	parent, name := path.Split(key)
	// A pinned read can use an existing folder shortcut, as Workbench does.
	// Retirement still requires the original physical path under this grant.
	followFolderShortcuts := r.Method == http.MethodGet || r.Method == http.MethodHead
	dir, err := src.findPath(ctx, parent, followFolderShortcuts)
	if err != nil || dir.MimeType != folder {
		w.WriteHeader(http.StatusConflict)
		return
	}
	get := func() (*drive.File, error) {
		return d.Client.Files.Get(id).Context(ctx).SupportsAllDrives(true).
			Fields("id,name,parents,trashed,headRevisionId,size,sha256Checksum,capabilities(canTrash)").Do()
	}
	matches := func(f *drive.File) bool {
		return f != nil && f.Id == id && f.Name == name && len(f.Parents) == 1 &&
			f.Parents[0] == dir.Id && f.HeadRevisionId == rev && len(f.Sha256Checksum) == 64 &&
			f.Sha256Checksum == r.Header.Get("X-Propria-SHA256")
	}
	f, err := get()
	if err != nil {
		w.WriteHeader(http.StatusBadGateway)
		return
	}
	if !matches(f) {
		w.WriteHeader(http.StatusConflict)
		return
	}
	if r.Method == http.MethodDelete && !f.Trashed {
		if f.Capabilities == nil || !f.Capabilities.CanTrash {
			w.WriteHeader(http.StatusForbidden)
			return
		}
		update := d.Client.Files.Update(id, &drive.File{Trashed: true}).Context(ctx).SupportsAllDrives(true)
		if tag := f.Header.Get("ETag"); tag != "" {
			update.Header().Set("If-Match", tag)
		}
		if _, err = update.Do(); err != nil {
			w.WriteHeader(http.StatusBadGateway)
			return
		}
		f, err = get()
		if err != nil || !matches(f) || !f.Trashed {
			w.WriteHeader(http.StatusConflict)
			return
		}
	}
	w.Header().Set(sourceVersion, id+":"+rev)
	w.Header().Set("X-Propria-SHA256", f.Sha256Checksum)
	w.Header().Set("X-Propria-Can-Trash", strconv.FormatBool(f.Capabilities != nil && f.Capabilities.CanTrash))
	if f.Trashed {
		others, err := src.children(dir.Id, name)
		if err != nil || len(others) != 0 {
			w.WriteHeader(http.StatusConflict)
			return
		}
		if r.Method == http.MethodDelete {
			w.WriteHeader(http.StatusNoContent)
		} else {
			w.WriteHeader(http.StatusGone)
		}
		return
	}
	switch r.Method {
	case http.MethodHead:
		w.Header().Set("Content-Length", strconv.FormatInt(f.Size, 10))
	case http.MethodGet:
		call := d.Client.Revisions.Get(id, rev).Context(ctx)
		if value := r.Header.Get("Range"); value != "" {
			call.Header().Set("Range", value)
		}
		res, err := call.Download()
		if err != nil {
			w.WriteHeader(http.StatusBadGateway)
			return
		}
		defer res.Body.Close()
		for _, h := range []string{"Content-Type", "Content-Length", "Content-Range"} {
			if value := res.Header.Get(h); value != "" {
				w.Header().Set(h, value)
			}
		}
		w.WriteHeader(res.StatusCode)
		if _, err = io.Copy(w, res.Body); err != nil {
			panic(http.ErrAbortHandler)
		}
	default:
		w.WriteHeader(http.StatusMethodNotAllowed)
	}
}
