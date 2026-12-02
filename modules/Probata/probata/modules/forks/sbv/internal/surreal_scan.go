package internal

// surreal_scan.go — read-only thread summary of one source, through the same ImportSink seam as the raw copy.
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).

import (
	"bufio"
	"fmt"
	"io"
	"os"
	"sort"

	"github.com/lowcarbdev/sbv/pkg/smsaddress"
)

// ThreadSummary is one conversation of one source: its key, the addresses as SBV gives them, contact names, counts, dates.
type ThreadSummary struct {
	ThreadKey    string   `json:"thread_key"`
	Participants []string `json:"participants"`
	Names        []string `json:"names"`
	SMS          int      `json:"sms"`
	MMS          int      `json:"mms"`
	FirstDate    int64    `json:"first_date"`
	LastDate     int64    `json:"last_date"`
}

// ScanResult is every thread of a source, plus the element count the file claims.
type ScanResult struct {
	Format  string          `json:"format"`
	Claimed *int            `json:"claimed_count"`
	Threads []ThreadSummary `json:"threads"`
}

type scanSink struct {
	root    string // scratch for the importer's MMS spools; removed when the scan ends
	own     []string
	claimed *int
	threads map[string]*ThreadSummary
	parts   map[string]map[string]bool
	names   map[string]map[string]bool
}

func (s *scanSink) ImportID() int64                                          { return 0 }
func (s *scanSink) ArtifactDir() (string, error)                             { return s.root, nil }
func (s *scanSink) DiscardAttachmentPayloads() bool                          { return true }
func (s *scanSink) Reject(string, string, []byte, bool) error                { return nil }
func (s *scanSink) RejectHashed(string, string, string, string, int64) error { return nil }
func (s *scanSink) Claim(n int) {
	if s.claimed == nil {
		s.claimed = new(int)
	}
	*s.claimed += n
}

func (s *scanSink) Record(rec *SourceRecord) error {
	m := rec.LegacyMessage
	if m == nil {
		return nil
	}
	key := smsaddress.ConversationKey(m.Address, m.Addresses, s.own)
	t := s.threads[key]
	if t == nil {
		t = &ThreadSummary{ThreadKey: key, FirstDate: m.Date.Unix()}
		s.threads[key] = t
		s.parts[key] = map[string]bool{}
		s.names[key] = map[string]bool{}
	}
	if m.ContentType != "" {
		t.MMS++
	} else {
		t.SMS++
	}
	d := m.Date.Unix()
	if d < t.FirstDate {
		t.FirstDate = d
	}
	if d > t.LastDate {
		t.LastDate = d
	}
	s.parts[key][m.Address] = true
	if m.ContactName != "" && m.ContactName != "(Unknown)" {
		s.names[key][m.ContactName] = true
	}
	return nil
}

// ScanThreads parses one source and returns its threads, largest first. Nothing is written anywhere.
func ScanThreads(r io.Reader, filename string, own []string) (*ScanResult, error) {
	br := bufio.NewReaderSize(r, 64<<10)
	head, _ := br.Peek(detectPeekBytes)
	imp := DetectImporter(head, filename)
	if imp == nil {
		return nil, fmt.Errorf("unable to detect import format for %q", filename)
	}
	// Large MMS records stream through spool files even when payloads are discarded, so the scan needs scratch space.
	root, err := os.MkdirTemp("", "sbv-scan-")
	if err != nil {
		return nil, err
	}
	defer os.RemoveAll(root)
	s := &scanSink{root: root, own: own, threads: map[string]*ThreadSummary{}, parts: map[string]map[string]bool{}, names: map[string]map[string]bool{}}
	if err := imp.Run(s, br); err != nil {
		return nil, err
	}
	out := &ScanResult{Format: imp.Format(), Claimed: s.claimed}
	for key, t := range s.threads {
		for p := range s.parts[key] {
			t.Participants = append(t.Participants, p)
		}
		for n := range s.names[key] {
			t.Names = append(t.Names, n)
		}
		sort.Strings(t.Participants)
		sort.Strings(t.Names)
		out.Threads = append(out.Threads, *t)
	}
	sort.Slice(out.Threads, func(i, j int) bool {
		a, b := out.Threads[i], out.Threads[j]
		if a.SMS+a.MMS != b.SMS+b.MMS {
			return a.SMS+a.MMS > b.SMS+b.MMS
		}
		return a.ThreadKey < b.ThreadKey
	})
	return out, nil
}
