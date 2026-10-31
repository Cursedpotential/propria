package humancontext

import (
	"context"
	"errors"
	"go.temporal.io/sdk/activity"
	"time"
)

// Activities exposes framing and semantic extraction as independently retryable units.
// Inputs: configured native bundles. Outputs: compact external-reference receipts.
// Effects: each method performs its named unit only, with cancellable reference-only heartbeats.
type Activities struct {
	Bundles *Bundles
}

// Frame measures native original syntax after registration, without a legacy handler or custody gate.
// Inputs: registered source references. Outputs: framed bundle result. Effects: original reads/derivative metadata.
func (a *Activities) Frame(ctx context.Context, req Request) (Result, error) {
	if a.Bundles == nil {
		return Result{}, errors.New("human bundles unavailable")
	}
	defer heartbeat(ctx, req, FrameActivity)()
	return a.Bundles.Frame(ctx, req)
}

// Extract maps one native lexical record at a time through DuckDB, independently of indexing.
// Inputs: framed manifest reference. Outputs: extracted native bundle. Effects: derivative files/metadata only.
func (a *Activities) Extract(ctx context.Context, req Request) (Result, error) {
	if a.Bundles == nil {
		return Result{}, errors.New("human bundles unavailable")
	}
	defer heartbeat(ctx, req, ExtractActivity)()
	return a.Bundles.Extract(ctx, req)
}

// heartbeat records compact stage/source references while a long-running atomic unit is active.
// Inputs: Activity context and references. Outputs: a joined stop function. Effects: Temporal heartbeats only.
// Direct callers require no Temporal runtime and get a no-op stop function.
func heartbeat(ctx context.Context, req Request, stage string) func() {
	if !activity.IsActivity(ctx) {
		return func() {}
	}
	beat := func() {
		activity.RecordHeartbeat(ctx, map[string]string{"stage": stage, "source_version_ref": req.Source.SourceVersionRef, "manifest_ref": req.ManifestRef})
	}
	beat()
	done, joined := make(chan struct{}), make(chan struct{})
	go func() {
		defer close(joined)
		timer := time.NewTicker(15 * time.Second)
		defer timer.Stop()
		for {
			select {
			case <-done:
				return
			case <-ctx.Done():
				return
			case <-timer.C:
				beat()
			}
		}
	}()
	return func() { close(done); <-joined }
}
