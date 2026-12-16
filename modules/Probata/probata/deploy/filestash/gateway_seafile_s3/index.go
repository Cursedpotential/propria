package plg_gateway_seafile_s3

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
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

	. "github.com/mickael-kerjean/filestash/server/common"
)

var bucketName = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$`)

const tempPrefix = ".filestash-upload-"

func init() {
	Hooks.Register.HttpEndpoint(register)
}

func register(router *mux.Router) error {
	rootPath := os.Getenv("FILESTASH_SEAFILE_S3_ROOT")
	bucket := os.Getenv("FILESTASH_SEAFILE_S3_BUCKET")
	user := os.Getenv("FILESTASH_SEAFILE_S3_ACCESS_KEY_ID")
	secret := os.Getenv("FILESTASH_SEAFILE_S3_SECRET_ACCESS_KEY")
	if rootPath == "" && bucket == "" && user == "" && secret == "" {
		return nil
	}
	if !path.IsAbs(rootPath) || path.Clean(rootPath) == "/" || !bucketName.MatchString(bucket) || user == "" || secret == "" {
		return errors.New("incomplete or invalid Seafile S3 gateway configuration")
	}
	root, err := os.OpenRoot(rootPath)
	if err != nil {
		return fmt.Errorf("open Seafile S3 bucket directory: %w", err)
	}
	storage := &blocks{root: root, bucket: bucket}
	server := gofakes3.New(storage, gofakes3.WithV4Auth(map[string]string{user: secret}))
	router.MatcherFunc(func(request *http.Request, _ *mux.RouteMatch) bool {
		return strings.HasPrefix(request.Header.Get("Authorization"), "AWS4-HMAC-SHA256 ")
	}).Handler(server.Server())
	return nil
}

type blocks struct {
	root   *os.Root
	bucket string
}

var _ gofakes3.Backend = (*blocks)(nil)

func validPath(key string) bool {
	if !fs.ValidPath(key) || key == "." || strings.ContainsAny(key, "\\\x00") {
		return false
	}
	for _, component := range strings.Split(key, "/") {
		if strings.HasPrefix(component, tempPrefix) {
			return false
		}
	}
	return true
}

func etagHash(info fs.FileInfo) []byte {
	digest := sha256.Sum256([]byte(fmt.Sprintf("%d:%d", info.Size(), info.ModTime().UnixNano())))
	return digest[:16]
}

func etag(info fs.FileInfo) string {
	return fmt.Sprintf("%q", hex.EncodeToString(etagHash(info)))
}

func (b *blocks) ListBuckets(context.Context) ([]gofakes3.BucketInfo, error) {
	info, err := b.root.Stat(".")
	if err != nil {
		return nil, err
	}
	return []gofakes3.BucketInfo{{Name: b.bucket, CreationDate: gofakes3.NewContentTime(info.ModTime())}}, nil
}

func (b *blocks) BucketExists(_ context.Context, name string) (bool, error) {
	return name == b.bucket, nil
}

func (b *blocks) CreateBucket(context.Context, string) error {
	return gofakes3.ErrMethodNotAllowed
}

func (b *blocks) DeleteBucket(context.Context, string) error {
	return gofakes3.ErrMethodNotAllowed
}

func (b *blocks) validateKey(bucket, key string) error {
	if bucket != b.bucket {
		return gofakes3.BucketNotFound(bucket)
	}
	if !validPath(key) {
		return gofakes3.ErrInvalidArgument
	}
	return nil
}

func (b *blocks) ListBucket(ctx context.Context, name string, prefix *gofakes3.Prefix, page gofakes3.ListBucketPage) (*gofakes3.ObjectList, error) {
	if name != b.bucket {
		return nil, gofakes3.BucketNotFound(name)
	}
	if prefix == nil {
		prefix = &gofakes3.Prefix{}
	}
	files := b.root.FS()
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
	err := fs.WalkDir(files, start, func(key string, child fs.DirEntry, walkErr error) error {
		if errors.Is(walkErr, fs.ErrNotExist) {
			return nil
		}
		if walkErr != nil {
			return walkErr
		}
		if err := ctx.Err(); err != nil {
			return err
		}
		if child.IsDir() {
			if key == "." {
				return nil
			}
			if !validPath(key) || (!strings.HasPrefix(key+"/", prefix.Prefix) && !strings.HasPrefix(prefix.Prefix, key+"/")) {
				return fs.SkipDir
			}
			return nil
		}
		if !child.Type().IsRegular() || !validPath(key) {
			return nil
		}
		var match gofakes3.PrefixMatch
		if !prefix.Match(key, &match) {
			return nil
		}
		if match.CommonPrefix {
			results[match.AsCommonPrefix().Prefix] = entry{prefix: true}
			return nil
		}
		info, err := child.Info()
		if errors.Is(err, fs.ErrNotExist) {
			return nil
		}
		if err != nil {
			return err
		}
		results[key] = entry{content: gofakes3.Content{
			Key: key, ETag: etag(info), Size: info.Size(),
			LastModified: gofakes3.NewContentTime(info.ModTime()),
		}}
		return nil
	})
	if err != nil {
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
	object, err := b.GetObject(ctx, bucket, key, nil)
	if err != nil {
		return nil, err
	}
	if err = object.Contents.Close(); err != nil {
		return nil, err
	}
	object.Contents = io.NopCloser(strings.NewReader(""))
	return object, nil
}

type section struct {
	*io.SectionReader
	io.Closer
}

func (b *blocks) GetObject(_ context.Context, bucket, key string, request *gofakes3.ObjectRangeRequest) (*gofakes3.Object, error) {
	if err := b.validateKey(bucket, key); err != nil {
		return nil, err
	}
	file, err := b.root.Open(key)
	if errors.Is(err, fs.ErrNotExist) {
		return nil, gofakes3.KeyNotFound(key)
	}
	if err != nil {
		return nil, err
	}
	info, err := file.Stat()
	if err != nil || !info.Mode().IsRegular() {
		file.Close()
		if err != nil {
			return nil, err
		}
		return nil, gofakes3.KeyNotFound(key)
	}
	rangeToRead, err := request.Range(info.Size())
	if err != nil {
		file.Close()
		return nil, err
	}
	var body io.ReadCloser = file
	if rangeToRead != nil {
		body = section{io.NewSectionReader(file, rangeToRead.Start, rangeToRead.Length), file}
	}
	return &gofakes3.Object{
		Name: key, Size: info.Size(), Range: rangeToRead, Contents: body, Hash: etagHash(info),
		Metadata: map[string]string{"Last-Modified": info.ModTime().UTC().Format(http.TimeFormat)},
	}, nil
}

func (b *blocks) PutObject(_ context.Context, bucket, key string, _ map[string]string, body io.Reader, size int64) (gofakes3.PutObjectResult, error) {
	var result gofakes3.PutObjectResult
	if err := b.validateKey(bucket, key); err != nil {
		return result, err
	}
	directory := path.Dir(key)
	if err := b.root.MkdirAll(directory, 0750); err != nil {
		return result, err
	}
	temp := path.Join(directory, tempPrefix+rand.Text())
	file, err := b.root.OpenFile(temp, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0640)
	if err != nil {
		return result, err
	}
	defer b.root.Remove(temp)
	written, writeErr := io.Copy(file, body)
	closeErr := file.Close()
	if err := errors.Join(writeErr, closeErr); err != nil {
		return result, err
	}
	if size >= 0 && written != size {
		return result, gofakes3.ErrIncompleteBody
	}
	if err := b.root.Rename(temp, key); err != nil {
		return result, err
	}
	info, err := b.root.Stat(key)
	if err != nil {
		return result, err
	}
	result.ETag = etag(info)
	return result, nil
}

func (b *blocks) DeleteObject(_ context.Context, bucket, key string) (gofakes3.ObjectDeleteResult, error) {
	result := gofakes3.ObjectDeleteResult{}
	if err := b.validateKey(bucket, key); err != nil {
		return result, err
	}
	info, err := b.root.Lstat(key)
	if errors.Is(err, fs.ErrNotExist) {
		return result, nil
	}
	if err != nil {
		return result, err
	}
	if !info.Mode().IsRegular() {
		return result, gofakes3.ErrMethodNotAllowed
	}
	err = b.root.Remove(key)
	if errors.Is(err, fs.ErrNotExist) {
		err = nil
	}
	return result, err
}

func (b *blocks) DeleteMulti(ctx context.Context, bucket string, keys ...string) (gofakes3.MultiDeleteResult, error) {
	result := gofakes3.MultiDeleteResult{}
	if bucket != b.bucket {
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
