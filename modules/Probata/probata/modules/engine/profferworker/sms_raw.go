// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C; moved here from the deleted starter).

package profferworker

import "github.com/Cursedpotential/probata/engine/smsraw"

// The control worker must still answer queued activities so stale requests
// terminate without retrying. Only a vault worker can supply ResolveStore.
// Neither an upload nor a primary-store pin proves a completed Package move.
func registerSMSRaw(registrar smsraw.Registrar) {
	smsraw.Register(registrar, smsraw.Activities{})
}
