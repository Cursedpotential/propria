//go:build linux

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove).

package steprunner

import (
	"bufio"
	"os"
	"strconv"
	"strings"
	"syscall"
)

// peakRSSKB returns a finished child's peak resident set size in KiB (getrusage ru_maxrss).
// Inputs: the process state. Outputs: KiB, or 0 when unknown. Effects: none.
func peakRSSKB(ps *os.ProcessState) int64 {
	if ps == nil {
		return 0
	}
	if ru, ok := ps.SysUsage().(*syscall.Rusage); ok {
		return ru.Maxrss
	}
	return 0
}

// sampleRSSKB returns a running child's current resident set size in KiB from /proc/<pid>/status (VmRSS).
// Inputs: the PID. Outputs: KiB, or 0 when the process is gone. Effects: one procfs read.
func sampleRSSKB(pid int) int64 {
	f, err := os.Open("/proc/" + strconv.Itoa(pid) + "/status")
	if err != nil {
		return 0
	}
	defer f.Close()
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		if rest, ok := strings.CutPrefix(scanner.Text(), "VmRSS:"); ok {
			fields := strings.Fields(rest)
			if len(fields) > 0 {
				n, _ := strconv.ParseInt(fields[0], 10, 64)
				return n
			}
		}
	}
	return 0
}

// exitSignal reports whether the child was ended by a signal, and which.
// Inputs: the process state. Outputs: the signal's name and true, or "" and false. Effects: none.
func exitSignal(ps *os.ProcessState) (string, bool) {
	if ps == nil {
		return "", false
	}
	if ws, ok := ps.Sys().(syscall.WaitStatus); ok && ws.Signaled() {
		return ws.Signal().String(), true
	}
	return "", false
}
