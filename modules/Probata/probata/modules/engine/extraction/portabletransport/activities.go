package portabletransport

import (
	"context"
	"errors"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

const MaterializeActivity = "portable_master_spool_activity_v1"
const ReadMembersActivity = "portable_master_members_activity_v1"
const PublishGenerationActivity = "portable_master_generation_cas_activity_v1"
const PublishHeadsActivity = "portable_master_heads_cas_activity_v1"

// Activities holds explicit transport bindings without changing existing worker dispatch.
// Inputs: native store/spool policy and optional G12 authority. Outputs: named Activity methods.
// Effects: none until invoked; parent integration owns production registration and destination binding.
type Activities struct {
	Spool       Spool
	Generations GenerationCAS
	Heads       HeadsCAS
}

// HeadsInput requests an atomic prepared U03 transition with explicit operating mode.
// Inputs/outputs: retained references only; effects: none. Choose for split/forward undo.
type HeadsInput struct {
	Publication   HeadsPublication `json:"publication"`
	OperatingMode string           `json:"operating_mode"`
}

// PublishHeads commits one verified atomic head set as an independent Activity.
// Inputs: staged reference request; outputs: immutable operation receipt. Effects: bound G12 calls only.
func (a *Activities) PublishHeads(ctx context.Context, in HeadsInput) (HeadsPublication, error) {
	if e := mode(in.OperatingMode); e != nil {
		return HeadsPublication{}, e
	}
	if a.Heads == nil {
		return HeadsPublication{}, temporal.NewNonRetryableApplicationError("portable multi-head CAS authority is unbound", "PortableHeadsUnbound", nil)
	}
	r, e := PublishHeads(ctx, a.Heads, in.Publication)
	return r, safeError(e)
}

// MaterializeInput carries source coordinates and policy without source bytes.
// Inputs/outputs: operation, exact provider version and Live/Dev policy; effects: none.
type MaterializeInput struct {
	Operation     string `json:"operation"`
	Source        Source `json:"source"`
	OperatingMode string `json:"operating_mode"`
}

// MembersInput carries a completed spool lease and bounded member continuation.
// Inputs/outputs: references/policy only; effects: none. Choose for one separately retryable page.
type MembersInput struct {
	Lease         Lease      `json:"lease"`
	Policy        ReadPolicy `json:"policy"`
	Cursor        Cursor     `json:"cursor"`
	OperatingMode string     `json:"operating_mode"`
}

// GenerationInput carries only exact publication references and expected predecessor.
// Inputs/outputs: generation metadata and operating policy; effects: none as data.
type GenerationInput struct {
	Expected      *Generation `json:"expected"`
	Next          Generation  `json:"next"`
	OperatingMode string      `json:"operating_mode"`
}

// mode rejects unsupported operating modes before dispatching scratch or authority writes.
// Inputs: explicit mode; outputs: nonretryable error when isolated Dev is unavailable; effects: none.
func mode(value string) error {
	if e := caseidentity.RequireCanonicalWrite(caseidentity.Mode(value)); e != nil {
		return temporal.NewNonRetryableApplicationError("portable transport operating policy rejected", "PortableTransportPolicy", nil)
	}
	return nil
}

// safeError prevents storage/provider error bodies from entering workflow history.
// Inputs: internal error; output: sanitized error; effects: none. Choose at Activity boundaries.
func safeError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, context.Canceled) || errors.Is(err, context.DeadlineExceeded) {
		return err
	}
	return errors.New("portable transport operation failed; retained attempts remain available")
}

// Materialize performs only exact-version disk spooling as one Activity.
// Inputs: reference request; outputs: verified seekable lease. Effects: bounded GET/scratch writes.
func (a *Activities) Materialize(ctx context.Context, in MaterializeInput) (Lease, error) {
	if e := mode(in.OperatingMode); e != nil {
		return Lease{}, e
	}
	l, e := a.Spool.Materialize(ctx, in.Operation, in.Source)
	return l, safeError(e)
}

// ReadMembers performs only one physical ZIP-member page read as one Activity.
// Inputs: lease/policy/cursor; outputs: retained-page receipt. Effects: local read and derived write.
func (a *Activities) ReadMembers(ctx context.Context, in MembersInput) (PageReceipt, error) {
	if e := mode(in.OperatingMode); e != nil {
		return PageReceipt{}, e
	}
	r, e := a.Spool.RetainPage(ctx, in.Lease, in.Policy, in.Cursor)
	return r, safeError(e)
}

// Publish performs only portable-generation CAS and independent readback as one Activity.
// Inputs: expected/next refs; outputs: confirmed generation. Effects: bound G12 adapter calls.
func (a *Activities) Publish(ctx context.Context, in GenerationInput) (Generation, error) {
	if e := mode(in.OperatingMode); e != nil {
		return Generation{}, e
	}
	if a.Generations == nil {
		return Generation{}, temporal.NewNonRetryableApplicationError("portable generation CAS authority is unbound", "PortableGenerationUnbound", nil)
	}
	r, e := PublishGeneration(ctx, a.Generations, in.Expected, in.Next)
	return r, safeError(e)
}

// ActivityRegistry is the narrow registration surface shared by real and SDK test workers.
// Inputs: function/name; output: registration; effects: registry mutation only.
type ActivityRegistry interface {
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// Register installs four independent reference-only Activities on a caller-supplied worker.
// Inputs: parent-owned registry and explicit bindings. Outputs: none. Effects: registration only.
// Choose when integration supplies authorized root, native resolver and G12 adapter; no boot-time probes.
func (a *Activities) Register(w ActivityRegistry) {
	w.RegisterActivityWithOptions(a.Materialize, activity.RegisterOptions{Name: MaterializeActivity})
	w.RegisterActivityWithOptions(a.ReadMembers, activity.RegisterOptions{Name: ReadMembersActivity})
	w.RegisterActivityWithOptions(a.Publish, activity.RegisterOptions{Name: PublishGenerationActivity})
	w.RegisterActivityWithOptions(a.PublishHeads, activity.RegisterOptions{Name: PublishHeadsActivity})
}
