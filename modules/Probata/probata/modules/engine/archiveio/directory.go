// Package archiveio reuses the engine's bounded archive metadata validation.
// Original byte reads remain with the existing version-pinned provider opener.
package archiveio

import (
	"context"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
)

// DefaultMaxDirectoryBytes retains the existing ZIP metadata memory budget.
const DefaultMaxDirectoryBytes int64 = 64 << 20

// CheckZIPCentralDirectory checks structure before archive/zip allocates entry records.
// Inputs: an exact-version ReaderAt, object size and metadata memory budget. Output:
// a structural error or nil. Effects: bounded reads only. This is the existing
// runtimeapi algorithm, shared with processing; it adds no context/evidence gate.
// Also accept single-disk ZIP64 offsets with a matching classic directory.
func CheckZIPCentralDirectory(ctx context.Context, source io.ReaderAt, size int64, maxDirectoryBytes int64) error {
	const endLength = 22
	const headerLength = 46
	const endSignature = 0x06054b50
	const headerSignature = 0x02014b50
	if size < endLength {
		return errors.New("missing ZIP end of central directory")
	}
	tailSize := int64(endLength + 65535)
	if size < tailSize {
		tailSize = size
	}
	tail := make([]byte, int(tailSize))
	if _, err := source.ReadAt(tail, size-tailSize); err != nil {
		return fmt.Errorf("read ZIP end of central directory: %w", err)
	}
	endAt := -1
	for i := len(tail) - endLength; i >= 0; i-- {
		if binary.LittleEndian.Uint32(tail[i:]) == endSignature {
			commentEnd := i + endLength + int(binary.LittleEndian.Uint16(tail[i+20:]))
			if commentEnd > len(tail) {
				return errors.New("truncated ZIP end of central directory comment")
			}
			if commentEnd != len(tail) {
				return errors.New("trailing bytes after ZIP end of central directory")
			}
			endAt = i
			break
		}
	}
	if endAt < 0 {
		return errors.New("missing or truncated ZIP end of central directory")
	}
	end := tail[endAt:]
	if binary.LittleEndian.Uint16(end[4:]) != 0 || binary.LittleEndian.Uint16(end[6:]) != 0 {
		return errors.New("multi-disk ZIP is unsupported")
	}
	recordsOnDisk := binary.LittleEndian.Uint16(end[8:])
	records := binary.LittleEndian.Uint16(end[10:])
	directoryBytes := binary.LittleEndian.Uint32(end[12:])
	directoryOffset := binary.LittleEndian.Uint32(end[16:])
	if records == 0xffff || directoryBytes == 0xffffffff || directoryOffset == 0xffffffff {
		return errors.New("ZIP64 central directory is unsupported")
	}
	if recordsOnDisk != records {
		return errors.New("ZIP central directory record counts disagree")
	}
	if int64(directoryBytes) > maxDirectoryBytes {
		return fmt.Errorf("ZIP central directory byte limit exceeded: %d", directoryBytes)
	}
	endOffset := size - tailSize + int64(endAt)
	// Some exporters emit the ZIP64 footer even when the directory still
	// fits in the classic fields. Require both representations to agree.
	const footer = 56 + 20
	if endOffset-int64(directoryOffset)-int64(directoryBytes) == footer {
		var buf [footer]byte
		if _, err := source.ReadAt(buf[:], endOffset-footer); err != nil {
			return fmt.Errorf("read ZIP64 footer: %w", err)
		}
		u32, u64 := binary.LittleEndian.Uint32, binary.LittleEndian.Uint64
		if u32(buf[:]) != 0x06064b50 || u64(buf[4:]) != 44 || u64(buf[16:]) != 0 ||
			u64(buf[24:]) != uint64(records) || u64(buf[32:]) != uint64(records) ||
			u64(buf[40:]) != uint64(directoryBytes) || u64(buf[48:]) != uint64(directoryOffset) ||
			u32(buf[56:]) != 0x07064b50 || u32(buf[60:]) != 0 ||
			u64(buf[64:]) != uint64(endOffset-footer) || u32(buf[72:]) != 1 {
			return errors.New("inconsistent ZIP64 directory or locator")
		}
		endOffset -= footer
	}
	if int64(directoryOffset)+int64(directoryBytes) != endOffset {
		return errors.New("ZIP central directory extent does not match end record")
	}
	position := int64(directoryOffset)
	count := 0
	var header [headerLength]byte
	var extra [65535]byte
	for position < endOffset {
		if err := ctx.Err(); err != nil {
			return err
		}
		if endOffset-position < headerLength {
			return errors.New("truncated ZIP central directory header")
		}
		if _, err := source.ReadAt(header[:], position); err != nil {
			return fmt.Errorf("read ZIP central directory header: %w", err)
		}
		if binary.LittleEndian.Uint32(header[:]) != headerSignature {
			return errors.New("invalid ZIP central directory header")
		}
		if binary.LittleEndian.Uint16(header[34:]) != 0 {
			return errors.New("multi-disk ZIP central directory entry is unsupported")
		}
		needsOffset := binary.LittleEndian.Uint32(header[42:]) == 0xffffffff
		if binary.LittleEndian.Uint32(header[20:]) == 0xffffffff ||
			binary.LittleEndian.Uint32(header[24:]) == 0xffffffff {
			return errors.New("ZIP64 central directory entry is unsupported")
		}
		nameBytes := int64(binary.LittleEndian.Uint16(header[28:]))
		extraBytes := int64(binary.LittleEndian.Uint16(header[30:]))
		entryBytes := int64(headerLength) + nameBytes + extraBytes + int64(binary.LittleEndian.Uint16(header[32:]))
		if entryBytes > endOffset-position {
			return errors.New("truncated ZIP central directory entry")
		}
		if extraBytes > 0 {
			field := extra[:int(extraBytes)]
			if _, err := source.ReadAt(field, position+headerLength+nameBytes); err != nil {
				return fmt.Errorf("read ZIP central directory extra fields: %w", err)
			}
			for len(field) > 0 {
				if len(field) < 4 {
					return errors.New("malformed ZIP central directory extra field")
				}
				fieldBytes := int(binary.LittleEndian.Uint16(field[2:4]))
				if fieldBytes > len(field)-4 {
					return errors.New("malformed ZIP central directory extra field extent")
				}
				if binary.LittleEndian.Uint16(field[:2]) == 0x0001 {
					if !needsOffset || fieldBytes != 8 || binary.LittleEndian.Uint64(field[4:]) >= uint64(directoryOffset) {
						return errors.New("invalid ZIP64 local header offset")
					}
					needsOffset = false
				}
				field = field[4+fieldBytes:]
			}
		}
		if needsOffset {
			return errors.New("missing ZIP64 local header offset")
		}
		count++
		position += entryBytes
	}
	if count != int(records) {
		return fmt.Errorf("ZIP central directory count mismatch: declared %d, found %d", records, count)
	}
	return nil
}
