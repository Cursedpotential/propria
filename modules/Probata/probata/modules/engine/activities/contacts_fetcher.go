// Byline: Claude Code · Sonnet · 2026-10-02
package activities

import (
	"archive/zip"
	"context"
	"crypto/sha1" //nolint:gosec // matches the catalog's sha1 column; a content identity check, not a security control
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/url"
	"strings"
	"sync"

	"github.com/Cursedpotential/probata/engine/contacts"
	"github.com/Cursedpotential/probata/engine/humancontext"
)

// NativeContactsFetcher reads cataloged objects through the shared native source reader.
type NativeContactsFetcher struct {
	Source interface {
		humancontext.SourceOpener
		OpenRange(context.Context, humancontext.Source, int64, int64) (io.ReadCloser, error)
	}
}

const (
	// zipBlockSize is the read-ahead block of the ranged ZIP reader; the central directory of a large archive
	// is read in a few such blocks instead of thousands of tiny requests.
	zipBlockSize = 4 << 20
	// zipBlockCache is how many blocks one ZIP reader keeps.
	zipBlockCache = 6
)

func contactSource(src contacts.Source, size int64) (humancontext.Source, error) {
	if src.Provider == "" || src.Bucket == "" || src.Key == "" {
		return humancontext.Source{}, errors.New("contact source lacks cataloged provider, bucket or key")
	}
	locator := url.URL{Scheme: src.Provider, Host: src.Bucket, Path: "/" + src.Key}
	return humancontext.Source{
		SourceRef: locator.String(), ProviderVersionID: src.VersionID, ETag: src.ETag, ByteLength: size,
	}, nil
}

// Fetch copies and hashes one object through the configured provider.
func (f NativeContactsFetcher) Fetch(ctx context.Context, src contacts.Source, w io.Writer) (int64, string, string, error) {
	ref, err := contactSource(src, 0)
	if err != nil {
		return 0, "", "", err
	}
	body, pinned, err := f.Source.Open(ctx, ref)
	if err != nil {
		return 0, "", "", fmt.Errorf("%s/%s: %w", src.Provider, src.Bucket, err)
	}
	defer body.Close()
	one, two := sha1.New(), sha256.New() //nolint:gosec
	n, err := io.Copy(io.MultiWriter(w, one, two), body)
	if err != nil {
		return n, "", "", fmt.Errorf("%s/%s: object stream failed", src.Provider, src.Bucket)
	}
	if n != pinned.ByteLength {
		return n, "", "", fmt.Errorf("%s/%s: object length changed", src.Provider, src.Bucket)
	}
	return n, hex.EncodeToString(one.Sum(nil)), hex.EncodeToString(two.Sum(nil)), nil
}

// blockReaderAt is an io.ReaderAt over an object that reads it in large ranged blocks and keeps the last few,
// which is what makes archive/zip affordable on a 10 GB archive: its directory is read in a handful of
// requests. It is safe for the sequential use archive/zip makes of it.
type blockReaderAt struct {
	ctx    context.Context
	size   int64
	fetch  func(ctx context.Context, start, end int64) ([]byte, error)
	mu     sync.Mutex
	blocks map[int64][]byte
	order  []int64
}

// ReadAt implements io.ReaderAt.
func (b *blockReaderAt) ReadAt(p []byte, off int64) (int, error) {
	if off < 0 {
		return 0, errors.New("negative offset")
	}
	n := 0
	for n < len(p) {
		if off >= b.size {
			return n, io.EOF
		}
		index := off / zipBlockSize
		block, err := b.block(index)
		if err != nil {
			return n, err
		}
		within := off - index*zipBlockSize
		copied := copy(p[n:], block[within:])
		n += copied
		off += int64(copied)
	}
	return n, nil
}

// block returns block number index, fetching it with one ranged request when it is not cached.
func (b *blockReaderAt) block(index int64) ([]byte, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if data, ok := b.blocks[index]; ok {
		return data, nil
	}
	start := index * zipBlockSize
	end := min(start+zipBlockSize, b.size) - 1
	data, err := b.fetch(b.ctx, start, end)
	if err != nil {
		return nil, err
	}
	if b.blocks == nil {
		b.blocks = map[int64][]byte{}
	}
	b.blocks[index] = data
	b.order = append(b.order, index)
	if len(b.order) > zipBlockCache {
		delete(b.blocks, b.order[0])
		b.order = b.order[1:]
	}
	return data, nil
}

// openZip acquires a source pin before ranging over an archive.
func (f NativeContactsFetcher) openZip(ctx context.Context, src contacts.Source, size int64) (*zip.Reader, humancontext.Source, error) {
	ref, err := contactSource(src, size)
	if err != nil {
		return nil, humancontext.Source{}, err
	}
	if size <= 0 || (ref.ProviderVersionID == "" && ref.ETag == "") {
		body, pinned, err := f.Source.Open(ctx, ref)
		if err != nil {
			return nil, humancontext.Source{}, fmt.Errorf("%s/%s: %w", src.Provider, src.Bucket, err)
		}
		if err := body.Close(); err != nil {
			return nil, humancontext.Source{}, fmt.Errorf("%s/%s: object stream failed", src.Provider, src.Bucket)
		}
		ref = pinned
	}
	reader := &blockReaderAt{ctx: ctx, size: ref.ByteLength, fetch: func(ctx context.Context, start, end int64) ([]byte, error) {
		body, err := f.Source.OpenRange(ctx, ref, start, end+1)
		if err != nil {
			return nil, err
		}
		defer body.Close()
		data, err := io.ReadAll(io.LimitReader(body, end-start+2))
		if err == nil && int64(len(data)) != end-start+1 {
			err = errors.New("archive range length changed")
		}
		return data, err
	}}
	archive, err := zip.NewReader(reader, ref.ByteLength)
	if err != nil {
		return nil, humancontext.Source{}, fmt.Errorf("%s/%s: not a readable ZIP (%w)", src.Provider, src.Bucket, err)
	}
	return archive, ref, nil
}

// ListZipMembers implements ContactsFetcher: the members of the archive, from its central directory.
func (f NativeContactsFetcher) ListZipMembers(ctx context.Context, src contacts.Source, size int64) ([]ZipMember, error) {
	archive, pinned, err := f.openZip(ctx, src, size)
	if err != nil {
		return nil, err
	}
	members := make([]ZipMember, 0, len(archive.File))
	for _, file := range archive.File {
		if strings.HasSuffix(file.Name, "/") {
			continue
		}
		members = append(members, ZipMember{Name: file.Name, Size: int64(file.UncompressedSize64), VersionID: pinned.ProviderVersionID, ETag: pinned.ETag})
	}
	return members, nil
}

// FetchZipMember implements ContactsFetcher: copy one member of the archive into w with ranged reads, hashing it.
// The ZIP reader checks the member's own CRC-32 while reading.
func (f NativeContactsFetcher) FetchZipMember(ctx context.Context, src contacts.Source, size int64, member string, w io.Writer) (int64, string, error) {
	archive, _, err := f.openZip(ctx, src, size)
	if err != nil {
		return 0, "", err
	}
	for _, file := range archive.File {
		if file.Name != member {
			continue
		}
		if file.UncompressedSize64 > contactMemberMaxBytes {
			return 0, "", fmt.Errorf("%s/%s: member larger than %d bytes", src.Provider, src.Bucket, contactMemberMaxBytes)
		}
		rc, err := file.Open()
		if err != nil {
			return 0, "", fmt.Errorf("%s/%s: member unreadable (%v)", src.Provider, src.Bucket, err)
		}
		defer rc.Close()
		sum := sha1.New() //nolint:gosec
		n, err := io.Copy(io.MultiWriter(w, sum), io.LimitReader(rc, contactMemberMaxBytes+1))
		if err != nil {
			return n, "", fmt.Errorf("%s/%s: member read failed (%v)", src.Provider, src.Bucket, err)
		}
		return n, hex.EncodeToString(sum.Sum(nil)), nil
	}
	return 0, "", fmt.Errorf("%s/%s: member %q is not in the archive", src.Provider, src.Bucket, member)
}
