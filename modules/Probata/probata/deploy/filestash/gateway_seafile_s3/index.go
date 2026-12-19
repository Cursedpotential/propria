package plg_gateway_seafile_s3

import (
	"context"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"github.com/mickael-kerjean/filestash/server/pkg/share"
	"github.com/mickael-kerjean/net/webdav"
	"io"
	"io/fs"
	"net/http"
	"os"
	"path"
	"regexp"
	"sort"
	"strings"

	"github.com/gorilla/mux"
	"github.com/rclone/gofakes3"
	"google.golang.org/api/googleapi"

	. "github.com/mickael-kerjean/filestash/server/common"
)

var bucketName = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$`)

func init() {
	Hooks.Register.HttpEndpoint(register)
}

func register(router *mux.Router) error {
	filename := os.Getenv("FILESTASH_STORAGE_CONNECTIONS")
	user := os.Getenv("FILESTASH_SEAFILE_S3_ACCESS_KEY_ID")
	secret := os.Getenv("FILESTASH_SEAFILE_S3_SECRET_ACCESS_KEY")
	if filename == "" && user == "" && secret == "" {
		return nil
	}
	if user == "" || secret == "" {
		return errors.New("missing gateway credentials")
	}
	data, err := os.ReadFile(filename)
	if err != nil {
		return err
	}
	var profiles []Profile
	if json.Unmarshal(data, &profiles) != nil || len(profiles) == 0 {
		return errors.New("invalid storage profiles")
	}
	stores := &blocks{backends: map[string]IBackend{}, roots: map[string]string{}}
	for _, c := range profiles {
		if !bucketName.MatchString(c.Bucket) || stores.backends[c.Bucket] != nil {
			return errors.New("invalid or duplicate gateway bucket")
		}
		backend, e := c.connect()
		if e != nil {
			return fmt.Errorf("connect %s: %w", c.Bucket, e)
		}
		root := "/"
		if c.Backend == "s3" {
			root = "/" + c.Root + "/"
		}
		stores.backends[c.Bucket] = backend
		stores.roots[c.Bucket] = root
		prefix := "/dav/" + c.Bucket
		lock := share.NewWebdavLock()
		source := "/source/" + c.Bucket + "/"
		handler := func(w http.ResponseWriter, r *http.Request) {
			u, p, ok := r.BasicAuth()
			if !ok || subtle.ConstantTimeCompare([]byte(u), []byte(user)) != 1 || subtle.ConstantTimeCompare([]byte(p), []byte(secret)) != 1 {
				w.Header().Set("WWW-Authenticate", `Basic realm="Filestash"`)
				http.Error(w, "Unauthorized", 401)
				return
			}
			if strings.TrimSuffix(path.Clean(r.URL.Path), "/") != strings.TrimSuffix(r.URL.Path, "/") {
				http.Error(w, "Invalid path", 400)
				return
			}
			if strings.HasPrefix(r.URL.Path, source) {
				d, ok := backend.(*driveRoot)
				if !ok {
					http.Error(w, "Drive profile required", http.StatusBadRequest)
					return
				}
				d.revision(w, r, strings.TrimPrefix(r.URL.Path, source))
				return
			}
			h := webdav.Handler{Prefix: prefix, FileSystem: share.NewWebdavFs(backend, c.Bucket, root, r), LockSystem: lock}
			h.ServeHTTP(w, r)
		}
		router.PathPrefix(prefix + "/").HandlerFunc(handler)
		router.PathPrefix(source).HandlerFunc(handler)
	}
	server := gofakes3.New(stores, gofakes3.WithV4Auth(map[string]string{user: secret}))
	router.MatcherFunc(func(r *http.Request, _ *mux.RouteMatch) bool {
		return strings.HasPrefix(r.Header.Get("Authorization"), "AWS4-HMAC-SHA256 ")
	}).Handler(server.Server())
	return nil
}

type blocks struct {
	backends map[string]IBackend
	roots    map[string]string
}

var _ gofakes3.Backend = (*blocks)(nil)

func validPath(key string) bool {
	return fs.ValidPath(key) && key != "." && !strings.ContainsAny(key, string([]byte{92, 0}))
}
func missing(e error) bool { return errors.Is(e, fs.ErrNotExist) || errors.Is(e, ErrNotFound) }

func etagHash(info fs.FileInfo) []byte {
	digest := sha256.Sum256([]byte(fmt.Sprintf("%d:%d", info.Size(), info.ModTime().UnixNano())))
	return digest[:16]
}

func etag(info fs.FileInfo) string {
	return fmt.Sprintf("%q", hex.EncodeToString(etagHash(info)))
}

func (b *blocks) ListBuckets(context.Context) ([]gofakes3.BucketInfo, error) {
	var out []gofakes3.BucketInfo
	for name := range b.backends {
		out = append(out, gofakes3.BucketInfo{Name: name})
	}
	return out, nil
}
func (b *blocks) BucketExists(_ context.Context, name string) (bool, error) {
	return b.backends[name] != nil, nil
}
func (b *blocks) CreateBucket(context.Context, string) error {
	return gofakes3.ErrMethodNotAllowed
}

func (b *blocks) DeleteBucket(context.Context, string) error {
	return gofakes3.ErrMethodNotAllowed
}

func (b *blocks) validateKey(bucket, key string) error {
	if b.backends[bucket] == nil {
		return gofakes3.BucketNotFound(bucket)
	}
	if !validPath(key) {
		return gofakes3.ErrInvalidArgument
	}
	return nil
}

func (b *blocks) ListBucket(ctx context.Context, name string, prefix *gofakes3.Prefix, page gofakes3.ListBucketPage) (*gofakes3.ObjectList, error) {
	if b.backends[name] == nil {
		return nil, gofakes3.BucketNotFound(name)
	}
	if prefix == nil {
		prefix = &gofakes3.Prefix{}
	}
	backend := b.backends[name]
	start := "."
	if lastSlash := strings.LastIndexByte(prefix.Prefix, '/'); lastSlash > 0 {
		start = prefix.Prefix[:lastSlash]
		if !validPath(start) {
			return gofakes3.NewObjectList(), nil
		}
	}
	type entry struct {
		prefix  bool
		content gofakes3.Content
	}
	results := make(map[string]entry)
	var walk func(string) error
	walk = func(dir string) error {
		if err := ctx.Err(); err != nil {
			return err
		}
		root := b.roots[name]
		if dir != "." {
			root += dir + "/"
		}
		items, err := backend.Ls(root)
		if missing(err) {
			return nil
		}
		if err != nil {
			return err
		}
		for _, info := range items {
			if !validPath(info.Name()) || strings.Contains(info.Name(), "/") {
				return fs.ErrInvalid
			}
			key := path.Join(dir, info.Name())
			if info.IsDir() {
				if !strings.HasPrefix(key+"/", prefix.Prefix) && !strings.HasPrefix(prefix.Prefix, key+"/") {
					continue
				}
				if prefix.Delimiter == "/" && strings.HasPrefix(key+"/", prefix.Prefix) {
					results[key+"/"] = entry{prefix: true}
					continue
				}
				var m gofakes3.PrefixMatch
				if prefix.Match(key+"/", &m) && m.CommonPrefix {
					results[m.AsCommonPrefix().Prefix] = entry{prefix: true}
					continue
				}
				if err := walk(key); err != nil {
					return err
				}
				continue
			}
			var match gofakes3.PrefixMatch
			if !prefix.Match(key, &match) {
				continue
			}
			if match.CommonPrefix {
				results[match.AsCommonPrefix().Prefix] = entry{prefix: true}
				continue
			}
			results[key] = entry{content: gofakes3.Content{Key: key, ETag: etag(info), Size: info.Size(), LastModified: gofakes3.NewContentTime(info.ModTime())}}
		}
		return nil
	}
	if err := walk(start); err != nil {
		return nil, err
	}
	keys := make([]string, 0, len(results))
	for key := range results {
		if !page.HasMarker || key > page.Marker {
			keys = append(keys, key)
		}
	}
	sort.Strings(keys)
	list := gofakes3.NewObjectList()
	if page.MaxKeys > 0 && int64(len(keys)) > page.MaxKeys {
		list.IsTruncated = true
		keys = keys[:page.MaxKeys]
		list.NextMarker = keys[len(keys)-1]
	}
	for _, key := range keys {
		item := results[key]
		if item.prefix {
			list.AddPrefix(key)
		} else {
			list.Add(&item.content)
		}
	}
	return list, nil
}

func (b *blocks) HeadObject(ctx context.Context, bucket, key string) (*gofakes3.Object, error) {
	if e := b.validateKey(bucket, key); e != nil {
		return nil, e
	}
	info, e := b.backends[bucket].Stat(b.roots[bucket] + key)
	return describeObject(key, info, e)
}

func describeObject(key string, info os.FileInfo, e error) (*gofakes3.Object, error) {
	if missing(e) {
		return nil, gofakes3.KeyNotFound(key)
	}
	if e != nil {
		return nil, e
	}
	if info.IsDir() {
		return nil, gofakes3.KeyNotFound(key)
	}
	return &gofakes3.Object{Name: key, Size: info.Size(), Contents: io.NopCloser(strings.NewReader("")), Hash: etagHash(info), Metadata: map[string]string{"Last-Modified": info.ModTime().UTC().Format(http.TimeFormat)}}, nil
}

type section struct {
	io.Reader
	io.Closer
}

func (b *blocks) GetObject(ctx context.Context, bucket, key string, request *gofakes3.ObjectRangeRequest) (*gofakes3.Object, error) {
	if e := b.validateKey(bucket, key); e != nil {
		return nil, e
	}
	backend := b.backends[bucket]
	p := b.roots[bucket] + key
	open := func() (io.ReadCloser, error) { return backend.Cat(p) }
	var stat os.FileInfo
	var e error
	if d, ok := backend.(*driveRoot); ok {
		f, err := d.find(p)
		e = err
		if err == nil {
			stat = info(f)
			open = func() (io.ReadCloser, error) { return d.open(f) }
		}
	} else {
		stat, e = backend.Stat(p)
	}
	obj, e := describeObject(key, stat, e)
	if e != nil {
		return nil, e
	}
	rng, e := request.Range(obj.Size)
	if e != nil {
		return nil, e
	}
	stream, e := open()
	if e != nil {
		return nil, e
	}
	obj.Contents = stream
	if rng != nil {
		if _, e = io.CopyN(io.Discard, stream, rng.Start); e != nil {
			stream.Close()
			return nil, e
		}
		obj.Range = rng
		obj.Contents = section{io.LimitReader(stream, rng.Length), stream}
	}
	return obj, nil
}
func (b *blocks) PutObject(ctx context.Context, bucket, key string, _ map[string]string, body io.Reader, size int64) (result gofakes3.PutObjectResult, err error) {
	defer func() {
		if err == nil {
			return
		}
		// gofakes3 hides provider errors behind a generic response. Record the
		// status and reason without putting credentials or object paths in logs.
		block := sha256.Sum256([]byte(key))
		status, reason := 0, ""
		var provider *googleapi.Error
		if errors.As(err, &provider) {
			status = provider.Code
			if len(provider.Errors) > 0 {
				candidate := provider.Errors[0].Reason
				if ok, _ := regexp.MatchString("^[A-Za-z0-9_]{1,80}$", candidate); ok {
					reason = candidate
				}
			}
		}
		Log.Warning("vault object write failed operation=%x size=%d error_type=%T provider_status=%d provider_reason=%s already_exists=%t request_cancelled=%t",
			block[:8], size, err, status, reason, errors.Is(err, fs.ErrExist), ctx.Err() != nil)
	}()
	if e := b.validateKey(bucket, key); e != nil {
		return result, e
	}
	backend := b.backends[bucket]
	dest := b.roots[bucket] + key
	createParents := func() error { return ensureObjectParents(backend, b.roots[bucket], key) }
	var info os.FileInfo
	var e error
	if d, ok := backend.(*driveRoot); ok {
		info, e = d.putBlock(ctx, dest, body, size, createParents)
	} else {
		if e = createParents(); e != nil {
			return result, e
		}
		if e = backend.Save(dest, body); e == nil {
			info, e = backend.Stat(dest)
		}
	}
	if e != nil {
		return result, e
	}
	if size >= 0 && info.Size() != size {
		return result, gofakes3.ErrIncompleteBody
	}
	result.ETag = etag(info)
	return result, nil
}

func ensureObjectParents(backend IBackend, dir, key string) error {
	for _, component := range strings.Split(key, "/")[:strings.Count(key, "/")] {
		dir += component + "/"
		stat, e := backend.Stat(dir)
		if missing(e) {
			if e = backend.Mkdir(dir); e != nil && !errors.Is(e, fs.ErrExist) {
				return e
			}
		} else if e != nil {
			return e
		} else if !stat.IsDir() {
			return fs.ErrInvalid
		}
	}
	return nil
}

func (b *blocks) DeleteObject(_ context.Context, bucket, key string) (gofakes3.ObjectDeleteResult, error) {
	result := gofakes3.ObjectDeleteResult{}
	if err := b.validateKey(bucket, key); err != nil {
		return result, err
	}
	info, err := b.backends[bucket].Stat(b.roots[bucket] + key)
	if missing(err) {
		return result, nil
	}
	if err != nil {
		return result, err
	}
	if !info.Mode().IsRegular() {
		return result, gofakes3.ErrMethodNotAllowed
	}
	err = b.backends[bucket].Rm(b.roots[bucket] + key)
	if missing(err) {
		err = nil
	}
	return result, err
}

func (b *blocks) DeleteMulti(ctx context.Context, bucket string, keys ...string) (gofakes3.MultiDeleteResult, error) {
	result := gofakes3.MultiDeleteResult{}
	if b.backends[bucket] == nil {
		return result, gofakes3.BucketNotFound(bucket)
	}
	for _, key := range keys {
		if _, err := b.DeleteObject(ctx, bucket, key); err != nil {
			failure := gofakes3.ErrorResultFromError(err)
			failure.Key = key
			result.Error = append(result.Error, failure)
		} else {
			result.Deleted = append(result.Deleted, gofakes3.ObjectID{Key: key})
		}
	}
	return result, nil
}

func (b *blocks) CopyObject(_ context.Context, _, _, _, _ string, _ map[string]string) (gofakes3.CopyObjectResult, error) {
	return gofakes3.CopyObjectResult{}, gofakes3.ErrNotImplemented
}
