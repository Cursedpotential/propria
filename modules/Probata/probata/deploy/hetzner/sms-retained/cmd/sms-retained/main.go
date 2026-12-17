// Command sms-retained checks saved MMS parts without opening an import or cache.
// Stdin is a single JSON line keyed by XML sequence, then the exact XML.
// With -emit each JSON part header is followed by exactly "bytes" binary bytes.
// The last line contains the summary. Require a clean exit AND the source pin.
// Byline: Codex · GPT-5 · 2026-12-17.
package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"

	"github.com/lowcarbdev/sbv/internal"
)

func main() {
	emit := flag.Bool("emit", false, "stream verified retained parts before the summary")
	flag.Parse()
	if err := run(os.Stdin, os.Stdout, *emit); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(src io.Reader, dst io.Writer, emit bool) error {
	input := bufio.NewReaderSize(src, 4<<20)
	line, err := input.ReadSlice('\n')
	if err != nil {
		return errors.New("expected a single metadata line up to 4 MiB")
	}
	var wanted map[int]internal.RetainedElement
	dec := json.NewDecoder(bytes.NewReader(line))
	dec.DisallowUnknownFields()
	if dec.Decode(&wanted) != nil || wanted == nil || dec.Decode(new(any)) != io.EOF {
		return errors.New("invalid retained part selection")
	}
	enc := json.NewEncoder(dst)
	var sink internal.RetainedSink
	if emit {
		sink = func(seq int, p internal.RetainedPart, content io.Reader) error {
			if err := enc.Encode(map[string]any{"kind": "part", "seq": seq, "slot": p.Slot, "bytes": p.Bytes, "sha256": p.SHA256}); err != nil {
				return err
			}
			_, err := io.CopyN(dst, content, p.Bytes)
			return err
		}
	}
	result, err := internal.ScanRetained(input, wanted, sink)
	if err != nil {
		return err
	}
	return enc.Encode(struct {
		Kind string `json:"kind"`
		internal.RetainedSummary
	}{"summary", result})
}
