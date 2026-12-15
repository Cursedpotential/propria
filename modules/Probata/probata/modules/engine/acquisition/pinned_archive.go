package acquisition

import (
	"archive/zip"
	"context"
	"errors"
	"io"

	"github.com/Cursedpotential/probata/engine/archiveio"
	"github.com/Cursedpotential/probata/engine/humancontext"
)

// PinnedRangeOpener reads exact ranges of a registered original version.
type PinnedRangeOpener interface {
	OpenRange(context.Context, humancontext.Source, int64, int64) (io.ReadCloser, error)
}

// NewPinnedArchiveReaderAt serves bounded reads from the original version.
func NewPinnedArchiveReaderAt(ctx context.Context, opener PinnedRangeOpener, source humancontext.Source) io.ReaderAt {
	return &pinnedArchiveReaderAt{ctx: ctx, opener: opener, source: source}
}

// OpenNativeZIP validates the directory budget and structure before opening the ZIP.
func OpenNativeZIP(ctx context.Context, reader io.ReaderAt, size int64) (*zip.Reader, error) {
	if err := archiveio.CheckZIPCentralDirectory(ctx, reader, size, archiveio.DefaultMaxDirectoryBytes); err != nil {
		return nil, err
	}
	return zip.NewReader(reader, size)
}

// OpenPinnedZIPMember opens the single exact registered member from the unchanged original ZIP.
func OpenPinnedZIPMember(ctx context.Context, opener PinnedRangeOpener, source humancontext.Source, name string, size int64) (io.ReadCloser, error) {
	if source.ByteLength <= 0 || source.ProviderVersionID == "" || name == "" || size <= 0 {
		return nil, errors.New("exact ZIP member and original version pins required")
	}
	archive, err := OpenNativeZIP(ctx, NewPinnedArchiveReaderAt(ctx, opener, source), source.ByteLength)
	if err != nil {
		return nil, err
	}
	var selected *zip.File
	for _, entry := range archive.File {
		if entry.Name != name {
			continue
		}
		if selected != nil {
			return nil, errors.New("registered ZIP member name is duplicated")
		}
		selected = entry
	}
	if selected == nil || !selected.Mode().IsRegular() || selected.UncompressedSize64 != uint64(size) {
		return nil, errors.New("registered ZIP member is missing or its size differs")
	}
	return selected.Open()
}

const archiveReadBlock = int64(64 << 10)
const archiveCachedBlocks = 8

// pinnedArchiveReaderAt adapts the existing verified range opener to archive/zip.
// Inputs: exact original version and byte length. Output: bounded ReaderAt reads.
// Effects: pinned GETs only, with at most eight 64 KiB cached blocks; no disk.
// The cache follows the existing contacts ZIP reader's bounded-block pattern.
type pinnedArchiveReaderAt struct {
	ctx    context.Context
	opener PinnedRangeOpener
	source humancontext.Source
	blocks map[int64][]byte
	order  []int64
}

func (r *pinnedArchiveReaderAt) block(index int64) ([]byte, error) {
	if data, ok := r.blocks[index]; ok {
		return data, nil
	}
	start := index * archiveReadBlock
	end := min(r.source.ByteLength, start+archiveReadBlock)
	if start >= end {
		return nil, io.EOF
	}
	body, err := r.opener.OpenRange(r.ctx, r.source, start, end)
	if err != nil {
		return nil, errors.New("pinned archive range unavailable")
	}
	defer body.Close()
	data, err := io.ReadAll(io.LimitReader(body, end-start+1))
	if err != nil || int64(len(data)) != end-start {
		return nil, errors.New("pinned archive range length differs")
	}
	if r.blocks == nil {
		r.blocks = make(map[int64][]byte)
	}
	r.blocks[index] = data
	r.order = append(r.order, index)
	if len(r.order) > archiveCachedBlocks {
		delete(r.blocks, r.order[0])
		r.order = r.order[1:]
	}
	return data, nil
}

func (r *pinnedArchiveReaderAt) ReadAt(buffer []byte, offset int64) (int, error) {
	if len(buffer) == 0 {
		return 0, nil
	}
	if offset < 0 {
		return 0, errors.New("negative archive offset")
	}
	copied := 0
	for copied < len(buffer) {
		if err := r.ctx.Err(); err != nil {
			return copied, err
		}
		position := offset + int64(copied)
		if position >= r.source.ByteLength {
			return copied, io.EOF
		}
		data, err := r.block(position / archiveReadBlock)
		if err != nil {
			return copied, err
		}
		n := copy(buffer[copied:], data[position%archiveReadBlock:])
		if n == 0 {
			return copied, io.ErrUnexpectedEOF
		}
		copied += n
	}
	return copied, nil
}
