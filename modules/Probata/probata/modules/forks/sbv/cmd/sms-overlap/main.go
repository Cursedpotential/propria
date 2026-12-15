// sms-overlap reads one JSON line (Files with Name, Size, MD5, plus Own,
// Keep and Focus thread keys), then exactly two concatenated XML streams.
// Set IncludeFocusIDs for a RAW lookup of left-only hashes. No publication.
package main

import (
	"bufio"
	"crypto/md5"
	"encoding/json"
	"fmt"
	"github.com/lowcarbdev/sbv/internal"
	"io"
	"os"
	"path/filepath"
	"slices"
	"sort"
	"strings"
)

type source struct {
	Name string
	Size int64
	MD5  string
}
type request struct {
	IncludeFocusIDs  bool
	Files            []source
	Own, Keep, Focus []string
}
type item struct {
	date, element string
	hashes        []string
}
type index map[string]*item
type report struct {
	Left, Right, Shared, LeftOnly, RightOnly, ChangedSMS, ChangedMMS int
	First, Last                                                      [2]string
}

func compare(a, b index) report {
	r := report{Left: len(a), Right: len(b)}
	for n, idx := range []index{a, b} {
		for _, m := range idx {
			if r.First[n] == "" || m.date < r.First[n] {
				r.First[n] = m.date
			}
			if m.date > r.Last[n] {
				r.Last[n] = m.date
			}
		}
	}
	for k, x := range a {
		if y := b[k]; y != nil {
			r.Shared++
			sort.Strings(x.hashes)
			sort.Strings(y.hashes)
			if !slices.Equal(x.hashes, y.hashes) {
				if x.element == "mms" {
					r.ChangedMMS++
				} else {
					r.ChangedSMS++
				}
			}
		}
	}
	r.LeftOnly = r.Left - r.Shared
	r.RightOnly = r.Right - r.Shared
	return r
}
func run() (err error) {
	in := bufio.NewReader(os.Stdin)
	line, err := in.ReadBytes('\n')
	if err != nil {
		return err
	}
	var q request
	if err = json.Unmarshal(line, &q); err != nil {
		return err
	}
	if len(q.Files) != 2 {
		return fmt.Errorf("two sources required")
	}
	tmp, err := os.MkdirTemp("", "sbv-overlap-")
	if err != nil {
		return err
	}
	defer func() {
		if e := os.RemoveAll(tmp); err == nil {
			err = e
		}
	}()
	var stats [2][3]int
	var sets [2]struct{ All, Keep, Focus index }
	for i, f := range q.Files {
		if f.Size <= 0 || f.MD5 == "" {
			return fmt.Errorf("missing source fingerprint")
		}
		h := md5.New() // Verify the supplied Drive checksum, not message identity.
		stream := &io.LimitedReader{R: in, N: f.Size}
		path := filepath.Join(tmp, "compare.sqlite")
		s, e := internal.BuildSMSCache(io.TeeReader(stream, h), path, internal.SMSCacheOptions{Filename: f.Name, Own: q.Own, Source: f.MD5})
		if e != nil {
			return fmt.Errorf("source %d: %w", i+1, e)
		}
		if stream.N != 0 || !strings.EqualFold(fmt.Sprintf("%x", h.Sum(nil)), f.MD5) {
			return fmt.Errorf("source %d size or checksum changed", i+1)
		}
		sets[i].All = index{}
		sets[i].Keep = index{}
		sets[i].Focus = index{}
		count := 0
		e = internal.WalkSMSIdentities(path, func(key, id, element, date, hash string) {
			count++
			m := sets[i].All[id]
			if m == nil {
				m = &item{date: date, element: element}
				sets[i].All[id] = m
			}
			m.hashes = append(m.hashes, hash)
			if slices.Contains(q.Keep, key) {
				sets[i].Keep[id] = m
			}
			if slices.Contains(q.Focus, key) {
				sets[i].Focus[id] = m
			}
		})
		if e != nil {
			return e
		}
		if count != s.Encountered {
			return fmt.Errorf("source %d incomplete: encountered %d indexed %d", i+1, s.Encountered, count)
		}
		if s.Claimed != nil && *s.Claimed != count {
			return fmt.Errorf("source %d incomplete: claimed %d indexed %d", i+1, *s.Claimed, count)
		}
		stats[i] = [3]int{count, s.Threads, len(sets[i].All)}
		if err = os.Remove(path); err != nil {
			return err
		}
		fmt.Fprintf(os.Stderr, "source %d verified: %d records\n", i+1, count)
	}
	if _, err := in.ReadByte(); err != io.EOF {
		return fmt.Errorf("unexpected trailing input or read failure")
	}
	result := map[string]any{"records_threads_ids": stats, "all": compare(sets[0].All, sets[1].All), "keep": compare(sets[0].Keep, sets[1].Keep), "focus": compare(sets[0].Focus, sets[1].Focus)}
	if q.IncludeFocusIDs {
		ids := []string{}
		for id := range sets[0].Focus {
			if sets[1].Focus[id] == nil {
				ids = append(ids, id)
			}
		}
		sort.Strings(ids)
		result["focus_left_only_ids"] = ids
	}
	return json.NewEncoder(os.Stdout).Encode(result)
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
