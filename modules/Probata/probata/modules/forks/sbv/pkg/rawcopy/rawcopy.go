// Package rawcopy exposes SBV's raw copy to SurrealDB (analysis/raw) to the platform engine. The thread list is DuckDB's
// (duckdb-elt template sms_xml_threads), not SBV's.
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
)

// Run copies the selected threads of one source into the run's own tables and writes the run row.
func Run(r io.Reader, t Target, o Options) (*Summary, error) {
	return internal.RunImportToSurreal(r, t, o)
}
