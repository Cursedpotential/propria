package profferworker

import (
	"context"
	"log/slog"
	"os"
	"strconv"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
)

// Use the smaller available host and cgroup headroom. If neither is
// available the configured shared activity budget still applies.
func availableMiB() int64 {
	var free int64 = -1
	if b, err := os.ReadFile("/proc/meminfo"); err == nil {
		for _, line := range strings.Split(string(b), "\n") {
			f := strings.Fields(line)
			if len(f) >= 2 && f[0] == "MemAvailable:" {
				if n, err := strconv.ParseInt(f[1], 10, 64); err == nil {
					free = n / 1024
				}
				break
			}
		}
	}
	read := func(file string) (int64, error) {
		b, err := os.ReadFile("/sys/fs/cgroup/memory." + file)
		if err != nil {
			return 0, err
		}
		return strconv.ParseInt(strings.TrimSpace(string(b)), 10, 64)
	}
	if limit, err := read("max"); err == nil {
		if used, err := read("current"); err == nil {
			left := max(int64(0), limit-used) >> 20
			if free < 0 || left < free {
				free = left
			}
		}
	}
	return free
}

// Reduce new starts under pressure without preempting active work.
// Keep one window moving. The namespace-wide Temporal slots remain authoritative.
func (a *admission) reserveWindow(ctx context.Context, weight int64) error {
	for {
		free := availableMiB()
		limit := a.policy.Units / weight
		if free >= 0 {
			limit = min(limit, max(int64(1), free/a.policy.UnitMiB-weight))
		}
		n := a.windows.Load()
		if n < limit {
			if !a.windows.CompareAndSwap(n, n+1) {
				continue
			}
			slog.Info("window admitted", "headroom_mib", free, "limit", limit, "reserved", n+1)
			return nil
		}
		activity.RecordHeartbeat(ctx, "waiting for window headroom")
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Second):
		}
	}
}
