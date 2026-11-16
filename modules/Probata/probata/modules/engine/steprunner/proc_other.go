//go:build !linux

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). The runner runs on Linux (prlimit); these keep the
// package compiling elsewhere and report no usage.

package steprunner

import "os"

// peakRSSKB is unknown off Linux. Inputs: process state. Outputs: 0. Effects: none.
func peakRSSKB(*os.ProcessState) int64 { return 0 }

// sampleRSSKB is unknown off Linux. Inputs: PID. Outputs: 0. Effects: none.
func sampleRSSKB(int) int64 { return 0 }

// exitSignal is unknown off Linux. Inputs: process state. Outputs: "" and false. Effects: none.
func exitSignal(*os.ProcessState) (string, bool) { return "", false }
