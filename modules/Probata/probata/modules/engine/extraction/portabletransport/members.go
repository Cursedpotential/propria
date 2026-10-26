package portabletransport

import (
	"archive/zip"
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

// ReadPolicy fixes ordinal pagination and decompressed byte limits for a whole read.
// Inputs/outputs: explicit bounded limits. Effects: none; never raises U03's closure/member limits.
type ReadPolicy struct {
	PageEntries   int   `json:"page_entries"`
	PageBytes     int64 `json:"page_bytes"`
	MemberBytes   int64 `json:"member_bytes"`
	TotalBytes    int64 `json:"total_bytes"`
	RetainedBytes int64 `json:"retained_bytes"`
}

// Cursor binds member continuation to the source version, operation and immutable read policy.
// Inputs/outputs: binding digest and next physical ZIP ordinal. Effects: none.
// Choose within trusted workflow state; this is a continuation coordinate, not an authorization token.
type Cursor struct {
	Binding string `json:"binding"`
	Next    int    `json:"next"`
}

// Member preserves one physical ZIP entry without extracting its name onto the filesystem.
// Inputs/outputs: ordinal, native header and bytes or explicit read issue. Effects: none as data.
// Choose only inside the worker; never return Data through workflow history.
type Member struct {
	Ordinal int            `json:"ordinal"`
	Header  zip.FileHeader `json:"header"`
	Data    []byte         `json:"data,omitempty"`
	Issue   string         `json:"issue,omitempty"`
}

// MemberPage retains physical ordinal coverage separately from successful byte coverage.
// Inputs/outputs: cursor interval, archive comment, entries and completion. Effects: none.
// EnumerationDone does not imply that every member was readable or semantically processed.
type MemberPage struct {
	Start           Cursor   `json:"start"`
	Next            Cursor   `json:"next"`
	Comment         string   `json:"comment"`
	Members         []Member `json:"members"`
	EnumerationDone bool     `json:"enumeration_done"`
	HasIssues       bool     `json:"has_issues"`
}

// ReadPage opens physical entries by ordinal under a stable source/version/policy binding.
// Inputs: spool lease, policy and optional continuation. Outputs: worker-local bounded member page.
// Effects: verified local reads; no name extraction, parsing, catalog writes or source hashes required.
func (s Spool) ReadPage(ctx context.Context, l Lease, p ReadPolicy, c Cursor) (MemberPage, error) {
	if err := p.Validate(); err != nil {
		return MemberPage{}, err
	}
	raw, _ := json.Marshal(struct {
		Lease  Lease
		Policy ReadPolicy
	}{l, p})
	binding := sum(raw)
	if c == (Cursor{}) {
		c = Cursor{Binding: binding}
	}
	if c.Binding != binding || c.Next < 0 {
		return MemberPage{}, errors.New("member continuation binding differs")
	}
	f, err := s.Open(ctx, l)
	if err != nil {
		return MemberPage{}, err
	}
	defer f.Close()
	if err = boundedDirectory(f, l.Source.Bytes); err != nil {
		return MemberPage{}, err
	}
	z, err := zip.NewReader(f, l.Source.Bytes)
	if err != nil {
		return MemberPage{}, errors.New("ZIP central directory unavailable")
	}
	// The current portable adapter has a bounded closure, not an unbounded bulk decoder.
	if len(z.File) > 1024 || c.Next > len(z.File) {
		return MemberPage{}, errors.New("ZIP enumeration or cursor exceeds bounds")
	}
	var prior uint64
	for _, entry := range z.File[:c.Next] {
		if entry.UncompressedSize64 <= uint64(p.MemberBytes) && entry.UncompressedSize64 <= uint64(p.TotalBytes)-prior {
			prior += entry.UncompressedSize64
		}
	}
	out := MemberPage{Start: c, Next: c, Comment: z.Comment, Members: []Member{}}
	if c.Next != 0 {
		out.Comment = ""
	}
	var pageBytes uint64
	for i := c.Next; i < len(z.File) && len(out.Members) < p.PageEntries; i++ {
		if err := ctx.Err(); err != nil {
			return MemberPage{}, err
		}
		entry := z.File[i]
		m := Member{Ordinal: i, Header: entry.FileHeader}
		size := entry.UncompressedSize64
		if size > uint64(p.MemberBytes) || size > uint64(p.TotalBytes)-prior {
			m.Issue = "member exceeds retained read budget"
		} else {
			if size > uint64(p.PageBytes)-pageBytes {
				break
			}
			prior += size
			pageBytes += size
			stream, e := entry.Open()
			if e != nil {
				m.Issue = "member compression or header unavailable"
			} else {
				m.Data, e = io.ReadAll(io.LimitReader(stream, int64(size)+1))
				closeErr := stream.Close()
				if e != nil || closeErr != nil || uint64(len(m.Data)) != size {
					m.Data = nil
					m.Issue = "member bytes or CRC unavailable"
				}
			}
		}
		out.HasIssues = out.HasIssues || m.Issue != ""
		out.Members = append(out.Members, m)
		out.Next.Next = i + 1
	}
	out.EnumerationDone = out.Next.Next == len(z.File)
	return out, nil
}

// Validate checks the same explicit read limits before workflow dispatch and member I/O.
// Inputs: policy; output: error; effects: none. Choose instead of implicit default limits.
func (p ReadPolicy) Validate() error {
	if p.PageEntries < 1 || p.PageEntries > 32 || p.PageBytes < 1 || p.PageBytes > 16<<20 || p.MemberBytes < 1 || p.MemberBytes > 16<<20 || p.TotalBytes < 1 || p.TotalBytes > 64<<20 || p.MemberBytes > p.PageBytes || p.RetainedBytes < 1 || p.RetainedBytes > 1<<30 {
		return errors.New("invalid portable ZIP read policy")
	}
	return nil
}

// PageReceipt passes only retained-page coordinates and coverage through Temporal history.
// Inputs/outputs: immutable JSON path/hash and ordinal interval. Effects: none.
type PageReceipt struct {
	Path            string `json:"path"`
	SHA256          string `json:"sha256"`
	Start           Cursor `json:"start"`
	Next            Cursor `json:"next"`
	Members         int    `json:"members"`
	EnumerationDone bool   `json:"enumeration_done"`
	HasIssues       bool   `json:"has_issues"`
}

// RetainPage saves one bounded worker-local ZIP page and returns a compact receipt.
// Inputs: source lease, read policy and cursor. Outputs: reference-only page receipt.
// Effects: local reads and immutable derived JSON writes; choose at the Activity boundary.
func (s Spool) RetainPage(ctx context.Context, l Lease, p ReadPolicy, c Cursor) (PageReceipt, error) {
	page, err := s.ReadPage(ctx, l, p, c)
	if err != nil {
		return PageReceipt{}, err
	}
	dir := s.directory(l.Operation)
	policyRaw, _ := json.Marshal(p)
	if err = retain(filepath.Join(dir, "read-policy.json"), policyRaw); err != nil {
		return PageReceipt{}, err
	}
	if page.Start.Next != 0 {
		pin, e := readRegular(filepath.Join(dir, fmt.Sprintf("cursor-%d.json", page.Start.Next)), 16384)
		expected, _ := json.Marshal(page.Start)
		if e != nil || string(pin) != string(expected) {
			return PageReceipt{}, errors.New("continuation has no committed predecessor page")
		}
	}
	raw, err := json.Marshal(page)
	if err != nil {
		return PageReceipt{}, err
	}
	if err = reservePage(dir, page.Start.Next, int64(len(raw))*3+4096, p.RetainedBytes); err != nil {
		return PageReceipt{}, err
	}
	name := filepath.Join(dir, fmt.Sprintf("page-%s-%d.json", page.Start.Binding, page.Start.Next))
	if err = retain(name, raw); err != nil {
		return PageReceipt{}, err
	}
	if !page.EnumerationDone {
		cursorRaw, _ := json.Marshal(page.Next)
		if err = retain(filepath.Join(dir, fmt.Sprintf("cursor-%d.json", page.Next.Next)), cursorRaw); err != nil {
			return PageReceipt{}, err
		}
	}
	return PageReceipt{Path: name, SHA256: sum(raw), Start: page.Start, Next: page.Next, Members: len(page.Members), EnumerationDone: page.EnumerationDone, HasIssues: page.HasIssues}, nil
}

// reservePage budgets all three possible pending writes before publishing a sequential page.
// Inputs: operation directory/ordinal/cost/ceiling. Outputs: error. Effects: immutable reservation.
// Only committed predecessor cursors permit later ordinals, preventing concurrent distinct reservations.
func reservePage(dir string, ordinal int, cost, ceiling int64) error {
	name := filepath.Join(dir, fmt.Sprintf("reserve-%d.json", ordinal))
	raw, _ := json.Marshal(cost)
	if prior, e := readRegular(name, 64); e == nil {
		if string(prior) != string(raw) {
			return errors.New("page reservation differs")
		}
		return nil
	} else if !os.IsNotExist(e) {
		return e
	}
	entries, e := os.ReadDir(dir)
	if e != nil {
		return e
	}
	var used int64
	count := 0
	for _, entry := range entries {
		if strings.HasPrefix(entry.Name(), "reserve-") && strings.HasSuffix(entry.Name(), ".json") {
			count++
			if count > 1024 {
				return errors.New("page reservation count exceeds bound")
			}
			b, e := readRegular(filepath.Join(dir, entry.Name()), 64)
			var v int64
			if e != nil || json.Unmarshal(b, &v) != nil || v < 0 || v > ceiling {
				return errors.New("invalid retained reservation")
			}
			used += v
		}
	}
	if cost > ceiling-used {
		return errors.New("retained page budget exhausted")
	}
	return retain(name, raw)
}

// boundedDirectory counts actual classic ZIP headers before archive/zip allocates entry objects.
// Inputs: seekable source and bytes. Outputs: error. Effects: bounded small reads.
// ZIP64/multi-disk need a separate bounded adapter; rejection does not remove retained context.
func boundedDirectory(f io.ReaderAt, size int64) error {
	if size < 22 {
		return errors.New("ZIP directory missing")
	}
	n := int64(65557)
	if n > size {
		n = size
	}
	tail := make([]byte, n)
	if _, e := f.ReadAt(tail, size-n); e != nil {
		return e
	}
	at := -1
	for i := len(tail) - 22; i >= 0; i-- {
		if binary.LittleEndian.Uint32(tail[i:]) == 0x06054b50 && i+22+int(binary.LittleEndian.Uint16(tail[i+20:])) == len(tail) {
			at = i
			break
		}
	}
	if at < 0 {
		return errors.New("ZIP directory missing")
	}
	end := tail[at:]
	declared := int(binary.LittleEndian.Uint16(end[10:]))
	length := int64(binary.LittleEndian.Uint32(end[12:]))
	offset := int64(binary.LittleEndian.Uint32(end[16:]))
	if binary.LittleEndian.Uint16(end[4:]) != 0 || binary.LittleEndian.Uint16(end[6:]) != 0 || int(binary.LittleEndian.Uint16(end[8:])) != declared || declared > 1024 || length == 0xffffffff || offset == 0xffffffff || offset+length != size-n+int64(at) {
		return errors.New("unsupported or over-budget ZIP directory")
	}
	stop := offset + length
	count := 0
	var h [46]byte
	for offset < stop {
		count++
		if count > 1024 || stop-offset < 46 {
			return errors.New("ZIP directory exceeds entry budget")
		}
		if _, e := f.ReadAt(h[:], offset); e != nil {
			return e
		}
		if binary.LittleEndian.Uint32(h[:]) != 0x02014b50 {
			return errors.New("ZIP directory header invalid")
		}
		offset += 46 + int64(binary.LittleEndian.Uint16(h[28:])) + int64(binary.LittleEndian.Uint16(h[30:])) + int64(binary.LittleEndian.Uint16(h[32:]))
	}
	if offset != stop || count != declared {
		return errors.New("ZIP directory count differs")
	}
	return nil
}
