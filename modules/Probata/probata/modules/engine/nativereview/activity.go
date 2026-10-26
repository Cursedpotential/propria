package nativereview

import (
	"context"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/worker"
	"reflect"
	"time"
)

// Enrollment composes existing source authority and real file inspection before one metadata transaction.
// Inputs: configured existing services. Outputs: optional review revisions. Effects: read-only source calls then atomic insert.
type Enrollment struct {
	Workflows StatusReader
	Store     Store
	Inspector Inspector
}

// Enroll verifies all selected originals before any write and preserves exact contribution cardinality.
// Inputs: server-authenticated request. Outputs: independent native review UnitID/revision. Effects: metadata only.
func (a *Enrollment) Enroll(ctx context.Context, in Request) (Snapshot, error) {
	var zero Snapshot
	if a.Workflows == nil || a.Store == nil || a.Inspector == nil {
		return zero, collectionreview.ErrUnavailable
	}
	if collectionreview.ValidateScope(in.Scope) != nil || ValidatePin(in.Pin) != nil || !Bounded(in.IdempotencyKey, 200) || in.ExpectedRevision < 0 || len(in.Sources) < 1 || len(in.Sources) > 64 {
		return zero, ErrInvalid
	}
	if e := caseidentity.RequireCanonicalWrite(in.Scope.OperatingMode); e != nil {
		return zero, e
	}
	ctx, cancel := context.WithTimeout(ctx, 2*time.Minute)
	defer cancel()
	originals := make([]Original, 0, len(in.Sources))
	seen := map[string]bool{}
	for _, s := range in.Sources {
		if !Bounded(s.SourceLabel, 300) || !Bounded(s.WorkflowID, 512) || seen[s.SourceLabel] {
			return zero, ErrInvalid
		}
		seen[s.SourceLabel] = true
		progress, e := a.Workflows.Status(ctx, s.WorkflowID)
		if e != nil {
			return zero, Dependency("original_workflow_unavailable")
		}
		if progress.ActorSubjectUID != in.Scope.ActorSubjectUID {
			return zero, Dependency("original_not_owned")
		}
		original, e := a.Store.ResolveOriginal(ctx, in.Scope, s.SourceLabel, s.WorkflowID, progress)
		if e != nil {
			return zero, e
		}
		originals = append(originals, original)
	}
	observed, e := a.Inspector.Inspect(ctx, in.Pin, originals)
	if e != nil {
		return zero, e
	}
	if observed.Pin != in.Pin || !reflect.DeepEqual(observed.Originals, originals) || ValidateObservation(observed) != nil {
		return zero, Dependency("native_inspection_binding_changed")
	}
	return a.Store.Enroll(ctx, in.Scope, observed, in.ExpectedRevision, in.IdempotencyKey)
}

// Register installs optional native enrollment in an existing configured worker; no startup I/O.
// Inputs: worker registry. Outputs: registration. Effects: one Activity registration, no source processing.
func (a *Enrollment) Register(w worker.ActivityRegistry) {
	w.RegisterActivityWithOptions(a.Enroll, activity.RegisterOptions{Name: "context_native_review_enroll_v1"})
}
