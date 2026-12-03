package main

// The run record: one JSON line per run, appended under the runs directory on
// the persistent volume. It holds sizes, codes and names, never file contents.

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sync"
	"time"
)

const (
	// RunsEnv names the directory holding the run log and the kept reports.
	// Unset means a "runs" folder next to servers.json.
	RunsEnv = "MCP_RUNTIME_RUNS"

	runLogFile = "runs.jsonl"
	reportsDir = "reports"
)

var runIDPattern = regexp.MustCompile(`^[0-9a-f]{16}$`)

// RunRecord is one line of runs.jsonl.
type RunRecord struct {
	ID         string    `json:"id"`
	Time       time.Time `json:"time"`
	Tool       string    `json:"tool"`
	Job        string    `json:"job"`
	Caller     string    `json:"caller,omitempty"`
	Mode       string    `json:"mode"` // "single" or "job"
	InputBytes int64     `json:"input_bytes"`
	ExitCode   int       `json:"exit_code"`
	DurationMS int64     `json:"duration_ms"`
	Error      string    `json:"error,omitempty"`
}

// RunStore appends run records and keeps tool reports.
type RunStore struct {
	dir string
	mu  sync.Mutex
}

// NewRunStore creates the runs directory.
func NewRunStore(dir string) (*RunStore, error) {
	if err := os.MkdirAll(filepath.Join(dir, reportsDir), 0o755); err != nil {
		return nil, fmt.Errorf("create runs directory: %w", err)
	}
	return &RunStore{dir: dir}, nil
}

// RunsDir returns the runs directory: the environment value, else a "runs"
// folder beside the servers config file.
func RunsDir(configPath string) string {
	if v := os.Getenv(RunsEnv); v != "" {
		return v
	}
	return filepath.Join(filepath.Dir(configPath), "runs")
}

// NewRunID returns a fresh random run id.
func NewRunID() string {
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

// Append writes one record.
func (s *RunStore) Append(rec RunRecord) error {
	line, err := json.Marshal(rec)
	if err != nil {
		return err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	f, err := os.OpenFile(filepath.Join(s.dir, runLogFile), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return err
	}
	defer func() { _ = f.Close() }()
	_, err = f.Write(append(line, '\n'))
	return err
}

// SaveReport keeps the stderr of a run whose tool declares a report.
func (s *RunStore) SaveReport(id, stderr string) error {
	return os.WriteFile(filepath.Join(s.dir, reportsDir, id+".txt"), []byte(stderr), 0o644)
}

// Report returns a kept report, or os.ErrNotExist.
func (s *RunStore) Report(id string) ([]byte, error) {
	if !runIDPattern.MatchString(id) {
		return nil, os.ErrNotExist
	}
	return os.ReadFile(filepath.Join(s.dir, reportsDir, id+".txt"))
}
