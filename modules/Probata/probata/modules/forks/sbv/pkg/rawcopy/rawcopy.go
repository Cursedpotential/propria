// Package rawcopy exposes SBV's raw copy to SurrealDB (analysis/raw) and its read-only thread scan to the platform engine.
// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).
package rawcopy

import (
	"io"

	"github.com/lowcarbdev/sbv/internal"
)

type (
	// Target is the SurrealDB database the raw tables live in.
	Target = internal.SurrealTarget
	// Options describes one copy run.
	Options = internal.SurrealRunOptions
	// Summary is what a finished run reports.
	Summary = internal.SurrealRunSummary
	// ScanResult lists the threads of one source.
	ScanResult = internal.ScanResult
	// ThreadSummary is one thread of a source.
	ThreadSummary = internal.ThreadSummary
)

// Run copies the selected threads of one source into the run's own tables and writes the run row.
func Run(r io.Reader, t Target, o Options) (*Summary, error) {
	return internal.RunImportToSurreal(r, t, o)
}

// ScanThreads lists every thread of one source with counts and dates; nothing is written.
func ScanThreads(r io.Reader, filename string, own []string) (*ScanResult, error) {
	return internal.ScanThreads(r, filename, own)
}
