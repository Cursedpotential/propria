// Byline: Codex · GPT-5 · 2026-12-17. Read-only recovery of selected SBV parts.
package internal

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"strings"
)

// RetainedElement names one native XML element. A merged message can supply several.
type RetainedElement struct {
	RecordHash string         `json:"record_hash"`
	Parts      []RetainedPart `json:"parts"`
}

type RetainedPart struct {
	Slot    int    `json:"slot"`
	MIME    string `json:"mime"`
	Bytes   int64  `json:"bytes"`
	SHA256  string `json:"sha256"`
	Missing bool   `json:"missing,omitempty"`
}

type RetainedSummary struct {
	Records int   `json:"records"`
	Matched int   `json:"matched"`
	Decoded int   `json:"decoded"`
	Empty   int   `json:"empty"`
	Bytes   int64 `json:"bytes"`
}

// RetainedSink consumes a previously verified part synchronously. It must not retain the reader.
type RetainedSink func(seq int, part RetainedPart, content io.Reader) error

// ScanRetained reads the original once. It never opens a cache, publishes a row or
// creates a file. The caller checks the source version and entire XML hash before
// accepting a completed set. Only exact, independently pinned parts may be emitted.
func ScanRetained(input io.Reader, wanted map[int]RetainedElement, emit RetainedSink) (RetainedSummary, error) {
	var summary RetainedSummary
	for seq, rec := range wanted {
		if seq < 1 || !validDigest(rec.RecordHash) || len(rec.Parts) == 0 {
			return summary, errors.New("invalid retained element")
		}
		seen := make(map[int]bool)
		for _, part := range rec.Parts {
			if part.Slot < 0 || seen[part.Slot] || part.MIME == "" {
				return summary, fmt.Errorf("invalid slot in element %d", seq)
			}
			seen[part.Slot] = true
			if part.Missing {
				if part.Bytes != 0 || part.SHA256 != "" {
					return summary, errors.New("conflicting missing part")
				}
			} else if part.Bytes <= 0 || !validDigest(part.SHA256) {
				return summary, errors.New("missing part pin")
			}
		}
	}
	r := bufio.NewReaderSize(input, 128*1024)
	var offset int64
	for {
		name, prefix, err := nextXMLRecordStart(r, &offset)
		if err == io.EOF {
			break
		}
		if err != nil {
			return summary, err
		}
		if name == "smses" || name == "calls" {
			continue
		}
		summary.Records++
		seq := summary.Records
		rec, ok := wanted[seq]
		if !ok {
			continue
		}
		if name != "mms" {
			return summary, fmt.Errorf("element %d is not MMS", seq)
		}
		raw, err := retainedXML(r, prefix)
		if err != nil {
			return summary, fmt.Errorf("element %d: %w", seq, err)
		}
		offset += int64(len(raw) - len(prefix))
		if fmt.Sprintf("%x", sha256.Sum256(raw)) != rec.RecordHash {
			return summary, fmt.Errorf("element %d hash mismatch", seq)
		}
		if err := retainedParts(raw, seq, rec, emit, &summary); err != nil {
			return summary, fmt.Errorf("element %d: %w", seq, err)
		}
		summary.Matched++
	}
	if summary.Matched != len(wanted) {
		return summary, errors.New("retained element missing from source")
	}
	return summary, nil
}

func validDigest(s string) bool {
	if len(s) != sha256.Size*2 || strings.ToLower(s) != s {
		return false
	}
	_, err := hex.DecodeString(s)
	return err == nil
}

// At most one selected record is held at a time. The limit bounds malformed
// input and covers the large video elements in the retained backup set.
func retainedXML(r *bufio.Reader, prefix []byte) ([]byte, error) {
	const limit = 96 << 20
	raw := prefix
	for {
		chunk, err := r.ReadSlice('>')
		if err != nil && err != bufio.ErrBufferFull {
			return nil, errors.New("incomplete MMS")
		}
		if len(raw)+len(chunk) > limit {
			return nil, errors.New("MMS exceeds recovery buffer")
		}
		raw = append(raw, chunk...)
		if bytes.HasSuffix(raw, []byte("</mms>")) {
			return raw, nil
		}
	}
}

// Use the importer's own marker grammar and decoder. Keep the original bytes
// so part slots refer to the native <parts> order, even after SBV merges rows.
func retainedParts(raw []byte, seq int, rec RetainedElement, emit RetainedSink, sum *RetainedSummary) error {
	r := bufio.NewReaderSize(bytes.NewReader(raw), mmsStreamBufferBytes)
	var clean bytes.Buffer
	var size int64
	slots := make(map[string]streamedAttachment)
	count := func(b []byte) error { size += int64(len(b)); return nil }
	both := func(b []byte) error { size += int64(len(b)); _, err := clean.Write(b); return err }
	var quote byte
	inTag := false
	for {
		b, err := r.ReadByte()
		if err == io.EOF {
			break
		}
		if err != nil {
			return err
		}
		clean.WriteByte(b)
		size++
		if quote != 0 {
			if b == quote {
				quote = 0
			}
			continue
		}
		if b == '<' {
			inTag = true
			continue
		}
		if b == '>' {
			inTag = false
			continue
		}
		if !inTag {
			continue
		}
		if b == '"' || b == '\'' {
			quote = b
			continue
		}
		if !isXMLSpace(b) {
			continue
		}
		if peek, _ := r.Peek(4); string(peek) != "data" {
			continue
		}
		d, ok, err := captureMMSDataAttribute(r, both, count, &clean, noHash{}, io.Discard, &size, "", len(slots), true)
		if err != nil {
			return err
		}
		if ok {
			slots[d.marker] = d
		}
	}
	var entry MMSEntry
	if size != int64(len(raw)) || xml.Unmarshal(clean.Bytes(), &entry) != nil {
		return errors.New("invalid MMS")
	}
	for _, p := range rec.Parts {
		if p.Slot >= len(entry.Parts) || !strings.EqualFold(entry.Parts[p.Slot].ContentType, p.MIME) {
			return fmt.Errorf("slot %d type or index mismatch", p.Slot)
		}
		marker := entry.Parts[p.Slot].Data
		d, ok := slots[marker]
		if marker != "" && !ok {
			return errors.New("unknown or repeated part marker")
		}
		delete(slots, marker)
		if p.Missing {
			if d.encoded != 0 {
				return errors.New("unexpected unpinned payload")
			}
			sum.Empty++
			continue
		}
		if d.encoded <= 0 || d.offset < 0 || d.offset+d.encoded > size {
			return fmt.Errorf("slot %d missing data", p.Slot)
		}
		encoded := raw[d.offset : d.offset+d.encoded]
		decode := func() io.Reader { return base64.NewDecoder(base64.StdEncoding, bytes.NewReader(encoded)) }
		h := sha256.New()
		n, err := io.Copy(h, decode())
		if err != nil || n != p.Bytes || hex.EncodeToString(h.Sum(nil)) != p.SHA256 {
			return fmt.Errorf("slot %d checksum mismatch", p.Slot)
		}
		if emit != nil {
			if err := emit(seq, p, decode()); err != nil {
				return err
			}
		}
		sum.Decoded++
		sum.Bytes += n
	}
	return nil
}
