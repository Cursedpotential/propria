package agent

import (
	"errors"
	"fmt"
	"net"
	"os"
	"path/filepath"
	"strings"

	"github.com/Cursedpotential/probata/engine/caseidentity"
)

// Environment names. The agent's HTTP listener is OFF unless ListenEnv is set.
const (
	// ListenEnv is the bind address of the agent endpoint (for example ":8471", published on the tailnet IP only).
	// Empty: no listener.
	ListenEnv = "PROFFER_AGENT_LISTEN"
	// TokenFileEnv is an absolute path to a file holding the bearer token every agent request must carry.
	TokenFileEnv = "PROFFER_AGENT_TOKEN_FILE"
	// SubjectEnv is the agent's own subject, recorded as the starter of the runs it starts. Never Matt's.
	SubjectEnv = "PROFFER_AGENT_SUBJECT"
	// MaxIterationsEnv caps the tool-calling loop of one request (default DefaultMaxIterations).
	MaxIterationsEnv = "PROFFER_AGENT_MAX_ITERATIONS"
	// BrainBaseURLEnv and BrainKeyFileEnv address the Brain's HTTP reads; unset, the Brain tools say so.
	BrainBaseURLEnv = "BRAIN_BASE_URL"
	BrainKeyFileEnv = "BRAIN_API_KEY_FILE"
)

// DefaultMaxIterations bounds one request's loop when MaxIterationsEnv is unset.
const DefaultMaxIterations = 12

// ContextProductsVersion is the stage metadata the Intake starter sends on every package start; the agent sends the
// same value so its runs are the same runs.
const ContextProductsVersion = "retained-context-products/v1"

// Settings is everything the agent's tools need besides the Temporal client.
// Inputs: the worker's task queue and the environment. Outputs: validated settings. Effects: none.
type Settings struct {
	// TaskQueue is the worker's own queue (TEMPORAL_TASK_QUEUE), where PackageProcessWorkflow and the agent's
	// workflows run. The Intake starter uses the same queue (PROPRIA_WORKSPACE_WORKFLOW_QUEUE=proffer-desktop-v1).
	TaskQueue string
	// Subject is the agent's own identity; MatterID is the one approved case identity.
	Subject  string
	MatterID string
	// MaxIterations bounds one request's tool loop.
	MaxIterations int
}

// Validate refuses settings a start could not carry.
// Inputs: none. Outputs: an error naming the missing field. Effects: none.
func (s Settings) Validate() error {
	if strings.TrimSpace(s.TaskQueue) == "" {
		return errors.New("agent: task queue required")
	}
	if strings.TrimSpace(s.Subject) == "" {
		return fmt.Errorf("agent: %s required (the agent's own subject, never Matt's)", SubjectEnv)
	}
	if strings.TrimSpace(s.MatterID) == "" {
		return errors.New("agent: matter required")
	}
	if s.MaxIterations < 1 || s.MaxIterations > 50 {
		return errors.New("agent: max iterations must be 1-50")
	}
	return nil
}

// SettingsFromEnv reads the agent's settings for the worker's task queue.
// Inputs: the task queue and an environment getter. Outputs: validated settings. Effects: none.
// The matter is always caseidentity.AuthoritativeMatterID, the one approved case identity.
func SettingsFromEnv(taskQueue string, getenv func(string) string) (Settings, error) {
	settings := Settings{
		TaskQueue:     strings.TrimSpace(taskQueue),
		Subject:       strings.TrimSpace(getenv(SubjectEnv)),
		MatterID:      caseidentity.AuthoritativeMatterID,
		MaxIterations: DefaultMaxIterations,
	}
	if raw := strings.TrimSpace(getenv(MaxIterationsEnv)); raw != "" {
		var value int
		if _, err := fmt.Sscanf(raw, "%d", &value); err != nil {
			return Settings{}, fmt.Errorf("agent: %s must be an integer", MaxIterationsEnv)
		}
		settings.MaxIterations = value
	}
	return settings, settings.Validate()
}

// ListenAddress returns the agent endpoint's bind address, or "" when the listener is off.
// Inputs: an environment getter. Outputs: a host:port (":8471" inside the bridge-network container), or an error.
// Effects: none. proffer-worker runs on a Docker bridge network (deploy/proffer-worker.yaml), where the node's
// tailnet address cannot be bound, so the container binds its own interface and the compose file publishes the port
// on the node's tailnet address only. Every request is still refused unless its peer is a tailnet address and it
// carries the bearer token (Handler).
func ListenAddress(getenv func(string) string) (string, error) {
	raw := strings.TrimSpace(getenv(ListenEnv))
	if raw == "" {
		return "", nil
	}
	if _, _, err := net.SplitHostPort(raw); err != nil {
		return "", fmt.Errorf("agent: %s must be host:port", ListenEnv)
	}
	return raw, nil
}

// readSecretFile reads one token or key from an absolute, regular file of 8-4096 bytes.
// Inputs: the env name (for messages) and the path. Outputs: the trimmed secret. Effects: one file read.
func readSecretFile(name, path string) (string, error) {
	path = strings.TrimSpace(path)
	if path == "" {
		return "", fmt.Errorf("%s is not set", name)
	}
	if !filepath.IsAbs(path) {
		return "", fmt.Errorf("%s must be an absolute path", name)
	}
	info, err := os.Lstat(path)
	if err != nil {
		return "", fmt.Errorf("%s unreadable: %w", name, err)
	}
	if !info.Mode().IsRegular() || info.Size() < 8 || info.Size() > 4096 {
		return "", fmt.Errorf("%s must be a regular file of 8-4096 bytes", name)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return "", fmt.Errorf("%s unreadable: %w", name, err)
	}
	secret := strings.TrimSpace(string(raw))
	if secret == "" || strings.ContainsAny(secret, " \t\r\n") {
		return "", fmt.Errorf("%s does not hold a single token", name)
	}
	return secret, nil
}
