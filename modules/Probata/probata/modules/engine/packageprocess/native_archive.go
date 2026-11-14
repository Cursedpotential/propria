package packageprocess

import (
	"archive/zip"
	"context"
	"errors"
	"io"
	"math"
	"path"
	"strings"

	"github.com/Cursedpotential/probata/engine/archiveio"
	"github.com/Cursedpotential/probata/engine/humancontext"
)

const archiveReadBlock = int64(64 << 10)
const archiveCachedBlocks = 8

// pinnedArchiveReaderAt adapts the existing verified range opener to archive/zip.
// Inputs: exact original version and byte length. Output: bounded ReaderAt reads.
// Effects: pinned GETs only, with at most eight 64 KiB cached blocks; no disk.
// The cache follows the existing contacts ZIP reader's bounded-block pattern.
type pinnedArchiveReaderAt struct {
	ctx    context.Context
	opener RangeOpener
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

// detectPinned reuses byte detection and opens a native ZIP payload through ranges.
// Inputs: exact source pins and display path. Output: the existing JSON detection
// plus its ZIP-member locator when confirmed. Effects: bounded provider reads only.
// Membership stays the whole export; unsupported archives retain their own route.
func (a *Activities) detectPinned(ctx context.Context, source humancontext.Source, name string) (Detection, error) {
	head, err := a.readPrefix(ctx, source)
	if err != nil {
		return Detection{}, err
	}
	detected := DetectMember(head, name)
	if detected.DetectedFormat != "archive" || source.ByteLength <= 0 || len(head) < 4 || string(head[:4]) != "PK\x03\x04" {
		return detected, nil
	}
	reader := &pinnedArchiveReaderAt{ctx: ctx, opener: a.Opener, source: source}
	nested, found, err := detectNativeZIP(ctx, reader, source.ByteLength)
	if err != nil {
		return Detection{}, err
	}
	if found {
		return nested, nil
	}
	return detected, nil
}

// detectNativeZIP classifies the native JSON payload without unpacking an archive.
// Inputs: a ReaderAt and exact size. Output: existing ChatGPT/Claude JSON route,
// member path/size and whether one was found. Effects: reads only. Reuses the
// engine's ZIP structural check and DetectMember; it creates no second parser.
func detectNativeZIP(ctx context.Context, reader io.ReaderAt, size int64) (Detection, bool, error) {
	if err := archiveio.CheckZIPCentralDirectory(ctx, reader, size, archiveio.DefaultMaxDirectoryBytes); err != nil {
		return Detection{}, false, err
	}
	archive, err := zip.NewReader(reader, size)
	if err != nil {
		return Detection{}, false, err
	}
	var selected Detection
	found := false
	for _, member := range archive.File {
		if member.FileInfo().IsDir() || !strings.EqualFold(path.Base(member.Name), "conversations.json") {
			continue
		}
		if path.IsAbs(member.Name) || path.Clean(member.Name) != member.Name || strings.ContainsAny(member.Name, "\\\x00:") || member.Name == ".." || strings.HasPrefix(member.Name, "../") {
			return Detection{}, false, errors.New("native archive member path is not canonical")
		}
		if member.UncompressedSize64 > math.MaxInt64 {
			return Detection{}, false, errors.New("native archive member size is invalid")
		}
		content, err := member.Open()
		if err != nil {
			return Detection{}, false, errors.New("native archive member cannot be opened")
		}
		head, readErr := readUpTo(content, PrefixBytes)
		closeErr := content.Close()
		if readErr != nil || closeErr != nil {
			return Detection{}, false, errors.New("native archive member prefix is unreadable")
		}
		candidate := DetectMember(head, member.Name)
		if candidate.DetectedFormat != "chatgpt_official_json" && candidate.DetectedFormat != "claude_ai_export_json" {
			continue
		}
		if found {
			return Detection{}, false, errors.New("archive has multiple native exports; select an explicit payload before processing")
		}
		candidate.Signature = "zip_member_native_v1/" + candidate.Signature
		candidate.ArchiveMember = member.Name
		candidate.ArchiveMemberBytes = int64(member.UncompressedSize64)
		selected, found = candidate, true
	}
	return selected, found, nil
}
