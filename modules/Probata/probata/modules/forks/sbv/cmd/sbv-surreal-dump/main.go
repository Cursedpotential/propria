// sbv-surreal-dump copies the selected threads of one source file into SurrealDB analysis/raw (SBV's own table
// shapes, record id <run_id>.<index>) and writes one run row. Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (TASK-21).
//
//	sbv-surreal-dump -file F -b2 ADDR -threads +1810...,... -own +1810... [-run ID]
//
// Surreal target and credentials come from SURREAL_URL, SURREAL_USER, SURREAL_PASS (http://host:port).
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"

	"github.com/google/uuid"
	"github.com/lowcarbdev/sbv/internal"
)

func main() {
	file := flag.String("file", "", "source file")
	b2 := flag.String("b2", "", "B2 address of the source file")
	threads := flag.String("threads", "", "comma-separated conversation keys to copy")
	own := flag.String("own", "", "comma-separated own lines of the phone, normalized")
	runID := flag.String("run", "", "run id (default: generated)")
	attach := flag.String("attachments", "", "bucket backend URL for attachments, e.g. s3://s3.us-west-004.backblazeb2.com/salem-data?region=us-west-004&prefix=<package>%2Fattachments%2F%RUN%; %RUN% is replaced by the run id")
	flag.Parse()
	if *file == "" || *threads == "" {
		fmt.Fprintln(os.Stderr, "-file and -threads are required")
		os.Exit(2)
	}
	id := *runID
	if id == "" {
		id = "run_" + strings.ReplaceAll(uuid.NewString(), "-", "")[:12]
	}
	f, err := os.Open(*file)
	check(err)
	defer f.Close()
	st, err := f.Stat()
	check(err)
	head := make([]byte, 65536)
	n, _ := io.ReadFull(f, head)
	head = head[:n]
	if i := regexp.MustCompile(`<(sms|mms|call) `).FindIndex(head); i != nil {
		head = head[:i[0]]
	}
	_, err = f.Seek(0, 0)
	check(err)
	split := func(s string) []string {
		var out []string
		for _, p := range strings.Split(s, ",") {
			if p = strings.TrimSpace(p); p != "" {
				out = append(out, p)
			}
		}
		return out
	}
	sum, err := internal.RunImportToSurreal(f, internal.SurrealTarget{
		URL: os.Getenv("SURREAL_URL"), Namespace: "analysis", Database: "raw",
		User: os.Getenv("SURREAL_USER"), Pass: os.Getenv("SURREAL_PASS"),
	}, internal.SurrealRunOptions{
		RunID: id, Filename: filepath.Base(*file), B2Address: *b2, FileSize: st.Size(), SourceHead: string(head),
		Threads: split(*threads), Own: split(*own),
		AttachmentBackend: strings.ReplaceAll(*attach, "%RUN%", id),
	})
	out, _ := json.MarshalIndent(sum, "", "  ")
	fmt.Println(string(out))
	check(err)
}

func check(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
}
