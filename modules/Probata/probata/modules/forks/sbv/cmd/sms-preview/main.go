// sms-preview reads a completed SBV cache without opening the backup or writing RAW.
package main

import (
	"context"
	"encoding/json"
	"log"
	"os"
	"time"

	"github.com/lowcarbdev/sbv/internal"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

func main() {
	if len(os.Args) == 3 && os.Args[1] == "--jsonl" {
		encoder := json.NewEncoder(os.Stdout)
		encoder.SetEscapeHTML(false)
		if err := parse(os.Args[2], func(_ context.Context, record parseonly.Record) error {
			return encoder.Encode(record)
		}); err != nil {
			log.Fatal(err)
		}
		return
	}
	if len(os.Args) == 3 && os.Args[1] == "--format" {
		if err := summarize(os.Args[2]); err != nil {
			log.Fatal(err)
		}
		return
	}
	if len(os.Args) != 2 {
		log.Fatal("expected an SBV cache path")
	}
	threads := map[string][]string{}
	seen := map[string]bool{}
	err := internal.WalkSMSIdentities(os.Args[1], func(key, id, _, _, _ string) {
		if !seen[id] {
			threads[key] = append(threads[key], id)
			seen[id] = true
		}
	})
	if err != nil {
		log.Fatal(err)
	}
	if err := json.NewEncoder(os.Stdout).Encode(threads); err != nil {
		log.Fatal(err)
	}
}

func parse(format string, emit func(context.Context, parseonly.Record) error) error {
	parser, err := parseonly.New(format)
	if err != nil {
		return err
	}
	return parser.Parse(context.Background(), os.Stdin, emit)
}

// summarize reports counts only. --jsonl emits complete records, including rejects.
func summarize(format string) error {
	var counts struct {
		Parsed, Rejected, Undated, AttachmentReferences int
		First, Last                                     *time.Time
	}
	err := parse(format, func(_ context.Context, r parseonly.Record) error {
		if r.Status != parseonly.StatusParsed {
			counts.Rejected++
			return nil
		}
		counts.Parsed++
		counts.AttachmentReferences += len(r.AttachmentReferences)
		if t := r.OccurredAt; t == nil {
			counts.Undated++
		} else {
			if counts.First == nil || t.Before(*counts.First) {
				counts.First = t
			}
			if counts.Last == nil || t.After(*counts.Last) {
				counts.Last = t
			}
		}
		return nil
	})
	if err != nil {
		return err
	}
	return json.NewEncoder(os.Stdout).Encode(counts)
}
