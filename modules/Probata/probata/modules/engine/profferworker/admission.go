package profferworker

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"os"
	"sync/atomic"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/interceptor"
	"go.temporal.io/sdk/worker"
	"golang.org/x/sync/semaphore"
)

// The Temporal poller reserves a slot before it knows the Activity type.
// Share this second, weighted limit across all handlers in this process.
type activityPolicy struct {
	Units       int64            `json:"units"`
	UnitMiB     int64            `json:"unit_mib"`
	WaitSeconds int              `json:"wait_seconds"`
	Weights     map[string]int64 `json:"weights"`
}

type admission struct {
	interceptor.WorkerInterceptorBase
	policy  activityPolicy
	slots   *semaphore.Weighted
	used    atomic.Int64
	windows atomic.Int64
}

func installBudget(options *worker.Options, path string) error {
	if path == "" {
		return nil
	}
	if path == "off" {
		options.MaxConcurrentActivityExecutionSize = 1
		return nil
	}
	f, err := os.Open(path)
	if err != nil {
		return fmt.Errorf("activity policy: %w", err)
	}
	defer f.Close()
	var p activityPolicy
	dec := json.NewDecoder(f)
	dec.DisallowUnknownFields()
	if err := dec.Decode(&p); err != nil {
		return fmt.Errorf("activity policy: %w", err)
	}
	if dec.Decode(new(any)) != io.EOF || p.Units < 1 || p.UnitMiB < 1 || p.WaitSeconds < 1 || p.WaitSeconds > 3600 || p.Weights == nil {
		return errors.New("invalid activity budget, deadline or weights")
	}
	for name, weight := range p.Weights {
		if name == "" || weight < 1 || weight > p.Units {
			return fmt.Errorf("invalid weight for activity %q", name)
		}
	}
	for _, step := range platformSteps() {
		minimum := 1 + (int64(step.MemoryMB)-1)/p.UnitMiB
		if minimum > p.Units {
			return fmt.Errorf("budget smaller than %s memory declaration", step.Name)
		}
		p.Weights[step.Name] = max(p.Weights[step.Name], minimum)
	}
	a := &admission{policy: p, slots: semaphore.NewWeighted(p.Units)}
	options.Interceptors = append(options.Interceptors, a)
	slog.Info("activity budget enabled", "units", p.Units, "unit_mib", p.UnitMiB, "slots", options.MaxConcurrentActivityExecutionSize)
	return nil
}

type weightedHandler struct {
	interceptor.ActivityInboundInterceptorBase
	budget *admission
}

func (a *admission) InterceptActivity(_ context.Context, next interceptor.ActivityInboundInterceptor) interceptor.ActivityInboundInterceptor {
	return &weightedHandler{ActivityInboundInterceptorBase: interceptor.ActivityInboundInterceptorBase{Next: next}, budget: a}
}

func (h *weightedHandler) ExecuteActivity(ctx context.Context, in *interceptor.ExecuteActivityInput) (any, error) {
	a := h.budget
	info := activity.GetInfo(ctx)
	name := info.ActivityType.Name
	weight, ok := a.policy.Weights[name]
	if !ok {
		weight = a.policy.Units
	}
	start := time.Now()
	if name == "process_chat_window" {
		if err := a.reserveWindow(ctx, weight); err != nil {
			return nil, err
		}
		defer a.windows.Add(-1)
	}
	fields := []any{"activity", name, "run", info.WorkflowExecution.RunID, "weight", weight, "capacity", a.policy.Units}
	if !a.slots.TryAcquire(weight) {
		// Bound the time spent waiting inside a polled task. Never replace a
		// handler's previous heartbeat checkpoint while waiting for capacity.
		wait := time.Duration(a.policy.WaitSeconds) * time.Second
		if deadline, ok := ctx.Deadline(); ok {
			wait = min(wait, time.Until(deadline)/4)
		}
		if info.HeartbeatTimeout > 0 {
			wait = min(wait, info.HeartbeatTimeout/2)
		}
		waiting, cancel := context.WithTimeout(ctx, wait)
		slog.Info("activity waiting", append(fields, "in_use", a.used.Load())...)
		err := a.slots.Acquire(waiting, weight)
		cancel()
		if err != nil {
			if ctx.Err() != nil {
				return nil, ctx.Err()
			}
			return nil, errors.New("activity capacity wait expired before execution")
		}
	}
	active := a.used.Add(weight)
	defer func() {
		remaining := a.used.Add(-weight)
		a.slots.Release(weight)
		slog.Info("activity released", append(fields, "in_use", remaining)...)
	}()
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	slog.Info("activity admitted", append(fields, "in_use", active, "wait_ms", time.Since(start).Milliseconds())...)
	return h.Next.ExecuteActivity(ctx, in)
}
