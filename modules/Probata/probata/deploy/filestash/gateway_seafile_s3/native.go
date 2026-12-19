package plg_gateway_seafile_s3

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"math/rand"
	"net/http"
	"os"
	"path"
	"strings"
	"sync"
	"time"

	"github.com/mickael-kerjean/filestash/server/common"
	gdrive "github.com/mickael-kerjean/filestash/server/plugin/plg_backend_gdrive"
	s3 "github.com/mickael-kerjean/filestash/server/plugin/plg_backend_s3"
	"google.golang.org/api/drive/v3"
	"google.golang.org/api/googleapi"
)

type Profile struct {
	Bucket      string
	Backend     string
	Credentials string
	Root        string
	Account     string
}

type grant struct {
	SourceRoot   string `json:"root_folder_id"`
	ClientID     string `json:"client_id"`
	ClientSecret string `json:"client_secret"`
	Refresh      string `json:"refresh_token"`
	Access       string `json:"access_key_id"`
	Secret       string `json:"secret_access_key"`
	Region       string `json:"region"`
	Endpoint     string `json:"endpoint_url"`
}

func (c Profile) connect() (common.IBackend, error) {
	var g grant
	raw, err := os.ReadFile(c.Credentials)
	if err != nil {
		return nil, err
	}
	if json.Unmarshal(raw, &g) != nil {
		return nil, errors.New("invalid provider grant")
	}
	app := &common.App{Context: context.Background()}
	switch c.Backend {
	case "gdrive":
		if g.ClientID == "" || g.ClientSecret == "" || g.Refresh == "" || c.Account == "" || c.Root == "" {
			return nil, errors.New("incomplete Drive connection")
		}
		backend, err := gdrive.GDrive{}.InitManaged(g.ClientID, g.ClientSecret, g.Refresh, app)
		if err != nil {
			return nil, err
		}
		native := backend.(gdrive.GDrive)
		about, err := native.Client.About.Get().Fields("user(emailAddress)").Do()
		if err != nil {
			return nil, err
		}
		if about.User == nil || !strings.EqualFold(about.User.EmailAddress, c.Account) {
			return nil, errors.New("Drive identity mismatch")
		}
		root, err := native.Client.Files.Get(c.Root).Fields(fields).Do()
		if err != nil {
			return nil, err
		}
		if root.Trashed || root.MimeType != folder {
			return nil, errors.New("invalid Drive root")
		}
		source := root
		if g.SourceRoot != "" && g.SourceRoot != c.Root {
			source, err = native.Client.Files.Get(g.SourceRoot).Fields(fields).Do()
			if err != nil {
				return nil, err
			}
			if source.Trashed || source.MimeType != folder {
				return nil, errors.New("invalid Drive source root")
			}
		}
		return &driveRoot{GDrive: native, root: root, source: source, blockWrites: make(chan struct{}, 2)}, nil
	case "s3":
		if g.Access == "" || g.Secret == "" || g.Endpoint == "" || g.Region == "" || !bucketName.MatchString(c.Root) {
			return nil, errors.New("incomplete S3 connection")
		}
		return s3.S3Backend{}.Init(map[string]string{"access_key_id": g.Access, "secret_access_key": g.Secret, "region": g.Region, "endpoint": g.Endpoint}, app)
	}
	return nil, errors.New("unknown storage backend")
}

// Scope the native connector to a Drive folder ID. Its ordinary path resolver
// searches by name across the account and its Stat method is unimplemented.
type driveRoot struct {
	gdrive.GDrive
	root        *drive.File
	source      *drive.File
	writing     sync.Map
	blockWrites chan struct{}
}

const folder = "application/vnd.google-apps.folder"
const fields = "id,name,size,modifiedTime,mimeType,trashed"

// Drive permits repeated names and literal slashes. Present unique path segments
// without renaming files. Resolve aliases only inside the selected parent.
const driveAlias = "~drive~"

func alias(f *drive.File) string {
	return driveAlias + f.Id + "~" + strings.NewReplacer("/", "Ã¢Ë†â€¢", string(rune(92)), "Ã¢Â§Âµ").Replace(f.Name)
}

func quote(s string) string {
	slash := string(rune(92))
	return "'" + strings.NewReplacer(slash, slash+slash, "'", slash+"'").Replace(s) + "'"
}
func (d *driveRoot) children(id, name string) ([]*drive.File, error) {
	if strings.HasPrefix(name, driveAlias) {
		fileID, _, ok := strings.Cut(strings.TrimPrefix(name, driveAlias), "~")
		if !ok || !validPath(fileID) || strings.Contains(fileID, "/") {
			return nil, fs.ErrInvalid
		}
		f, err := d.Client.Files.Get(fileID).Fields(googleapi.Field(fields + ",parents")).Do()
		if err != nil {
			return nil, err
		}
		if f.Trashed || len(f.Parents) != 1 || f.Parents[0] != id || alias(f) != name {
			return nil, fs.ErrNotExist
		}
		return []*drive.File{f}, nil
	}
	q := quote(id) + " in parents and trashed = false"
	if name != "" {
		q += " and name = " + quote(name)
	}
	var result []*drive.File
	err := d.Client.Files.List().Q(q).PageSize(1000).Fields(googleapi.Field("nextPageToken,files("+fields+")")).Pages(context.Background(), func(page *drive.FileList) error {
		result = append(result, page.Files...)
		return nil
	})
	return result, err
}
func (d *driveRoot) find(p string) (*drive.File, error) {
	return d.findPath(context.Background(), p, false)
}

func (d *driveRoot) findPath(ctx context.Context, p string, followFolderShortcuts bool) (*drive.File, error) {
	f := d.root
	p = strings.Trim(p, "/")
	if p == "" {
		return f, nil
	}
	if !fs.ValidPath(p) {
		return nil, fs.ErrInvalid
	}
	for _, name := range strings.Split(p, "/") {
		if f.MimeType != folder {
			return nil, fs.ErrInvalid
		}
		a, err := d.children(f.Id, name)
		if err != nil {
			return nil, err
		}
		if len(a) == 0 {
			return nil, fs.ErrNotExist
		}
		if len(a) != 1 {
			return nil, errors.New("ambiguous Drive path")
		}
		f = a[0]
		if followFolderShortcuts && f.MimeType == "application/vnd.google-apps.shortcut" {
			target, err := d.folderShortcut(ctx, f.Id)
			if err != nil {
				return nil, err
			}
			f = target
		}
	}
	return f, nil
}

func (d *driveRoot) folderShortcut(ctx context.Context, id string) (*drive.File, error) {
	shortcut, err := d.Client.Files.Get(id).Context(ctx).SupportsAllDrives(true).
		Fields("trashed,shortcutDetails(targetId,targetMimeType)").Do()
	if err != nil {
		return nil, err
	}
	details := shortcut.ShortcutDetails
	if shortcut.Trashed || details == nil || details.TargetMimeType != folder || details.TargetId == "" {
		return nil, fs.ErrNotExist
	}
	target, err := d.Client.Files.Get(details.TargetId).Context(ctx).SupportsAllDrives(true).
		Fields(fields).Do()
	if err != nil {
		return nil, err
	}
	if target.Trashed || target.MimeType != folder {
		return nil, fs.ErrNotExist
	}
	return target, nil
}

func info(f *drive.File) os.FileInfo {
	t, _ := time.Parse(time.RFC3339, f.ModifiedTime)
	kind := "file"
	if f.MimeType == folder {
		kind = "directory"
	}
	return &common.File{FName: f.Name, FType: kind, FTime: t.Unix(), FSize: f.Size}
}
func (d *driveRoot) Stat(p string) (os.FileInfo, error) {
	f, e := d.find(p)
	if e != nil {
		return nil, e
	}
	return info(f), nil
}
func (d *driveRoot) Ls(p string) ([]os.FileInfo, error) {
	f, e := d.find(p)
	if e != nil {
		return nil, e
	}
	children, e := d.children(f.Id, "")
	if e != nil {
		return nil, e
	}
	out := make([]os.FileInfo, 0, len(children))
	names := map[string]int{}
	for _, v := range children {
		names[v.Name]++
	}
	for _, v := range children {
		if names[v.Name] > 1 || !validPath(v.Name) || strings.Contains(v.Name, "/") || strings.HasPrefix(v.Name, driveAlias) {
			v.Name = alias(v)
		}
		out = append(out, info(v))
	}
	return out, nil
}
func (d *driveRoot) Cat(p string) (io.ReadCloser, error) {
	f, e := d.find(p)
	if e != nil {
		return nil, e
	}
	return d.open(f)
}

func (d *driveRoot) open(f *drive.File) (io.ReadCloser, error) {
	if f.MimeType == folder {
		return nil, fs.ErrInvalid
	}
	r, e := d.Client.Files.Get(f.Id).Download()
	if e != nil {
		return nil, e
	}
	return r.Body, nil
}
func (d *driveRoot) Mkdir(p string) error { return d.Save(p, nil) }
func (d *driveRoot) Touch(p string) error { return d.Save(p, strings.NewReader("")) }
func (d *driveRoot) Save(p string, r io.Reader) error {
	_, err := d.put(p, r)
	return err
}
func (d *driveRoot) put(p string, r io.Reader) (os.FileInfo, error) {
	return d.putWithParents(p, r, nil)
}

// Limit concurrent Seafile block PUTs to this Drive connection. Reissue only
// requests that Drive explicitly rejected for quota and can replay in memory.
func (d *driveRoot) putBlock(ctx context.Context, p string, body io.Reader, size int64, createParents func() error) (os.FileInfo, error) {
	select {
	case d.blockWrites <- struct{}{}:
		defer func() { <-d.blockWrites }()
	case <-ctx.Done():
		return nil, ctx.Err()
	}

	// Preserve streaming behavior for sizes outside the Drive client's existing
	// single-chunk upload budget.
	if size < 0 || size > googleapi.DefaultUploadChunkSize {
		return d.putWithParents(p, body, createParents)
	}
	data, err := io.ReadAll(io.LimitReader(body, size+1))
	if err != nil {
		return nil, err
	}
	if int64(len(data)) != size {
		return nil, io.ErrUnexpectedEOF
	}

	for attempt := 0; ; attempt++ {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		info, err := d.putWithParents(p, bytes.NewReader(data), createParents)
		if !driveRateLimited(err) || attempt == 6 {
			return info, err
		}
		delay := (time.Second << attempt) + time.Duration(rand.Intn(1000))*time.Millisecond
		common.Log.Warning("Drive block write rate-limited; retry %d in %s", attempt+1, delay)
		timer := time.NewTimer(delay)
		select {
		case <-timer.C:
		case <-ctx.Done():
			timer.Stop()
			return nil, ctx.Err()
		}
	}
}

func driveRateLimited(err error) bool {
	var provider *googleapi.Error
	if !errors.As(err, &provider) {
		return false
	}
	if provider.Code == http.StatusTooManyRequests {
		return true
	}
	if provider.Code != http.StatusForbidden {
		return false
	}
	for _, item := range provider.Errors {
		if item.Reason == "userRateLimitExceeded" || item.Reason == "rateLimitExceeded" {
			return true
		}
	}
	return false
}

func (d *driveRoot) putWithParents(p string, r io.Reader, createParents func() error) (os.FileInfo, error) {
	p = path.Clean(p)
	if p == "/" || p == "." {
		return nil, fs.ErrInvalid
	}
	if _, busy := d.writing.LoadOrStore(p, true); busy {
		return nil, fs.ErrExist
	}
	defer d.writing.Delete(p)
	parent, e := d.find(path.Dir(p))
	if missing(e) && createParents != nil {
		if e = createParents(); e != nil {
			return nil, e
		}
		parent, e = d.find(path.Dir(p))
	}
	if e != nil {
		return nil, e
	}
	if parent.MimeType != folder {
		return nil, fs.ErrInvalid
	}
	name := path.Base(p)
	a, e := d.children(parent.Id, name)
	if e != nil {
		return nil, e
	}
	if len(a) > 1 {
		return nil, fs.ErrExist
	}
	var saved *drive.File
	if len(a) == 1 {
		if r == nil || a[0].MimeType == folder {
			return nil, fs.ErrExist
		}
		saved, e = d.Client.Files.Update(a[0].Id, &drive.File{}).Media(r).Fields(fields).Do()
	} else {
		f := &drive.File{Name: name, Parents: []string{parent.Id}}
		if r == nil {
			f.MimeType = folder
		}
		call := d.Client.Files.Create(f).Fields(fields)
		if r != nil {
			call = call.Media(r)
		}
		saved, e = call.Do()
	}
	if e != nil {
		return nil, e
	}
	return info(saved), nil
}
func (d *driveRoot) Rm(p string) error {
	f, e := d.find(p)
	if e != nil {
		return e
	}
	if f.Id == d.root.Id {
		return fs.ErrPermission
	}
	_, e = d.Client.Files.Update(f.Id, &drive.File{Trashed: true}).Do()
	return e
}
func (d *driveRoot) Mv(from, to string) error {
	p := path.Clean(to)
	if _, busy := d.writing.LoadOrStore(p, true); busy {
		return fs.ErrExist
	}
	defer d.writing.Delete(p)
	f, e := d.find(from)
	if e != nil {
		return e
	}
	if f.Id == d.root.Id {
		return fs.ErrPermission
	}
	if strings.HasPrefix(path.Base(to), driveAlias) {
		return fs.ErrInvalid
	}
	if _, e = d.find(to); !errors.Is(e, fs.ErrNotExist) {
		if e == nil {
			return fs.ErrExist
		}
		return e
	}
	src, e := d.find(path.Dir(path.Clean(from)))
	if e != nil {
		return e
	}
	dst, e := d.find(path.Dir(path.Clean(to)))
	if e != nil {
		return e
	}
	update := d.Client.Files.Update(f.Id, &drive.File{Name: path.Base(to)})
	if src.Id != dst.Id {
		update = update.AddParents(dst.Id).RemoveParents(src.Id)
	}
	_, e = update.Do()
	return e
}

func (c Profile) Verify() error {
	b, e := c.connect()
	if e != nil {
		return e
	}
	p := "/"
	if c.Backend == "s3" {
		p += c.Root + "/"
	}
	i, e := b.Stat(p)
	if e != nil {
		return e
	}
	if !i.IsDir() {
		return fs.ErrInvalid
	}
	return nil
}
