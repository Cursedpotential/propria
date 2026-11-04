// STUB: native-metadata read work recovered 2026-11-04 from the 2026-10-26 worktrees; it does not
// build against main (SourcePlacementDB redeclared, beginScopedCollectionTx and
// resolveNativeResultVersionTx missing). Excluded until finished; see URGENT-TODO.md.
//go:build propria_wip_native_metadata

package postgres

import (
	"context"

	"github.com/jackc/pgx/v5"
)

// SourcePlacementDB provides a least-privilege transaction connection for context metadata.
// Inputs: context and transaction policy. Outputs: transaction. Effects: connection I/O.
// Choose for the existing metadata adapters without importing the placement subsystem.
// A later placement integration must share this declaration rather than redeclare it.
type SourcePlacementDB interface {
	BeginTx(context.Context, pgx.TxOptions) (pgx.Tx, error)
}
