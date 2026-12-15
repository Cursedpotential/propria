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

// summarize checks an export with the registered SBV decoder. No message
// bodies or contact details are written to the terminal.
func summarize(format string) error {
	parser, err := parseonly.New(format)
	if err != nil {
		return err
	}
	var counts struct {
		Parsed, Rejected, Undated, AttachmentReferences int
		First, Last                                     *time.Time
	}
	err = parser.Parse(context.Background(), os.Stdin, func(_ context.Context, r parseonly.Record) error {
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
