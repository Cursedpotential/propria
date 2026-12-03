package main

// Tool discovery and execution (the toolbox half of mcp-runtime).
//
// A tool is a folder under the tools root holding a tool.json manifest. The
// router finds tools by scanning that root; no tool name appears in Go code.
// A tool runs as a plain program: the request body goes to its stdin, named
// string parameters go to its environment as TOOL_PARAM_<NAME>, its stdout is
// the result. The working directory is the tool's own folder.

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"
)

const (
	// ToolsEnv names the tools root directory. Unset means ./tools.
	ToolsEnv = "MCP_RUNTIME_TOOLS"
	// ManifestFile is the file name that makes a folder a tool.
	ManifestFile = "tool.json"
	// ParamEnvPrefix prefixes the environment variable carrying each parameter.
	ParamEnvPrefix = "TOOL_PARAM_"

	// OutputJSON and OutputBytes are the two output kinds a tool declares.
	OutputJSON  = "json"
	OutputBytes = "bytes"

	stderrCap    = 64 << 10 // stderr kept per run: the first 64 KiB
	jsonOutCap   = 64 << 20 // a JSON result larger than this is refused
	defaultTools = "tools"
)

var (
	namePattern  = regexp.MustCompile(`^[a-z0-9][a-z0-9._-]*$`)
	paramPattern = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_]*$`)
)

// Param is one named string parameter a tool accepts.
type Param struct {
	Name        string `json:"name"`
	Description string `json:"description,omitempty"`
	Required    bool   `json:"required,omitempty"`
}

// Input declares what a tool reads.
type Input struct {
	// Stdin is true when the tool reads one streamed file on stdin.
	Stdin  bool    `json:"stdin"`
	Params []Param `json:"params,omitempty"`
}

// Tool is one discovered manifest plus the folder it lives in.
type Tool struct {
	Name        string   `json:"name"`
	Job         string   `json:"job"`
	Description string   `json:"description"`
	Command     string   `json:"command"`
	Args        []string `json:"args,omitempty"`
	// Env lists the NAMES of variables passed through from the router.
	Env    []string `json:"env,omitempty"`
	Input  Input    `json:"input"`
	Output string   `json:"output"` // OutputJSON or OutputBytes
	// ContentType of a bytes output (default application/octet-stream).
	ContentType string `json:"content_type,omitempty"`
	// Report: stderr of a successful run is kept and retrievable by run id.
	Report bool `json:"report,omitempty"`
	// TimeoutSeconds stops a run that takes longer; 0 means no limit.
	TimeoutSeconds int `json:"timeout_seconds,omitempty"`

	Dir string `json:"-"`
}

// Problem is a folder that looked like a tool but could not be used.
type Problem struct {
	Dir   string `json:"dir"`
	Error string `json:"error"`
}

// Registry holds the result of the last scan.
type Registry struct {
	Root     string
	Tools    map[string]Tool
	Problems []Problem
}

func (t Tool) validate() error {
	switch {
	case !namePattern.MatchString(t.Name):
		return fmt.Errorf("name %q must match %s", t.Name, namePattern)
	case !namePattern.MatchString(t.Job):
		return fmt.Errorf("job %q must match %s", t.Job, namePattern)
	case strings.TrimSpace(t.Command) == "":
		return errors.New("command is empty")
	case t.Output != OutputJSON && t.Output != OutputBytes:
		return fmt.Errorf("output %q must be %q or %q", t.Output, OutputJSON, OutputBytes)
	case t.TimeoutSeconds < 0:
		return errors.New("timeout_seconds is negative")
	}
	seen := map[string]bool{}
	for _, p := range t.Input.Params {
		if !paramPattern.MatchString(p.Name) {
			return fmt.Errorf("param name %q must match %s", p.Name, paramPattern)
		}
		key := strings.ToUpper(p.Name) // the environment name is upper case
		if seen[key] {
			return fmt.Errorf("param %q declared twice", p.Name)
		}
		seen[key] = true
	}
	return nil
}

// ToolsRoot returns the tools root from the environment.
func ToolsRoot() string {
	if v := os.Getenv(ToolsEnv); v != "" {
		return v
	}
	return defaultTools
}

// Scan reads every immediate subfolder of root that holds a manifest. A folder
// without a manifest is ignored; a bad manifest or a duplicate name is listed
// as a problem and does not stop the scan.
func Scan(root string) (*Registry, error) {
	entries, err := os.ReadDir(root)
	if err != nil {
		return nil, fmt.Errorf("read tools root: %w", err)
	}
	reg := &Registry{Root: root, Tools: map[string]Tool{}}
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		dir := filepath.Join(root, e.Name())
		raw, err := os.ReadFile(filepath.Join(dir, ManifestFile))
		if errors.Is(err, os.ErrNotExist) {
			continue
		}
		if err != nil {
			reg.Problems = append(reg.Problems, Problem{Dir: e.Name(), Error: err.Error()})
			continue
		}
		var t Tool
		dec := json.NewDecoder(bytes.NewReader(raw))
		dec.DisallowUnknownFields()
		if err := dec.Decode(&t); err != nil {
			reg.Problems = append(reg.Problems, Problem{Dir: e.Name(), Error: "manifest: " + err.Error()})
			continue
		}
		t.Dir = dir
		if err := t.validate(); err != nil {
			reg.Problems = append(reg.Problems, Problem{Dir: e.Name(), Error: "manifest: " + err.Error()})
			continue
		}
		if prior, dup := reg.Tools[t.Name]; dup {
			reg.Problems = append(reg.Problems, Problem{Dir: e.Name(), Error: fmt.Sprintf("name %q already used by %s", t.Name, filepath.Base(prior.Dir))})
			continue
		}
		reg.Tools[t.Name] = t
	}
	return reg, nil
}

// List returns the tools sorted by name, only those of job when job is set.
func (r *Registry) List(job string) []Tool {
	out := make([]Tool, 0, len(r.Tools))
	for _, t := range r.Tools {
		if job == "" || t.Job == job {
			out = append(out, t)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out
}

// Jobs returns the distinct job names, sorted.
func (r *Registry) Jobs() []string {
	set := map[string]bool{}
	for _, t := range r.Tools {
		set[t.Job] = true
	}
	out := make([]string, 0, len(set))
	for j := range set {
		out = append(out, j)
	}
	sort.Strings(out)
	return out
}

// RunResult describes one finished process.
type RunResult struct {
	ExitCode   int
	Stderr     string
	StdinBytes int64
	Duration   time.Duration
	// StartError is set when the process could not be started or was killed
	// by the context; ExitCode is -1 then.
	StartError string
}

// tailBuffer keeps the first cap bytes written and drops the rest.
type tailBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (b *tailBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if room := stderrCap - b.buf.Len(); room > 0 {
		b.buf.Write(p[:min(room, len(p))])
	}
	return len(p), nil
}

func (b *tailBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

type countingReader struct {
	r io.Reader
	n int64
}

func (c *countingReader) Read(p []byte) (int, error) {
	n, err := c.r.Read(p)
	c.n += int64(n)
	return n, err
}

// CheckParams rejects unknown names and missing required parameters.
func (t Tool) CheckParams(params map[string]string) error {
	declared := map[string]Param{}
	for _, p := range t.Input.Params {
		declared[p.Name] = p
	}
	for name := range params {
		if _, ok := declared[name]; !ok {
			return fmt.Errorf("tool %s has no parameter %q", t.Name, name)
		}
	}
	for _, p := range t.Input.Params {
		if _, ok := params[p.Name]; p.Required && !ok {
			return fmt.Errorf("tool %s needs parameter %q", t.Name, p.Name)
		}
	}
	return nil
}

// Run starts the tool with stdin (nil when the tool takes none), writes its
// stdout to stdout and returns once it exits. A non-zero exit is reported in
// the result, not as an error; the error is reserved for refused input.
func (t Tool) Run(ctx context.Context, stdin io.Reader, params map[string]string, stdout io.Writer) (RunResult, error) {
	if err := t.CheckParams(params); err != nil {
		return RunResult{}, err
	}
	if t.TimeoutSeconds > 0 {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, time.Duration(t.TimeoutSeconds)*time.Second)
		defer cancel()
	}
	cmd := exec.CommandContext(ctx, t.Command, t.Args...)
	cmd.Dir = t.Dir
	// Only PATH, HOME (and SYSTEMROOT, which Windows needs), the names the
	// manifest lists and the parameters reach the tool.
	cmd.Env = []string{"PATH=" + os.Getenv("PATH"), "HOME=" + os.Getenv("HOME")}
	if v := os.Getenv("SYSTEMROOT"); v != "" {
		cmd.Env = append(cmd.Env, "SYSTEMROOT="+v)
	}
	for _, name := range t.Env {
		cmd.Env = append(cmd.Env, name+"="+os.Getenv(name))
	}
	for name, value := range params {
		cmd.Env = append(cmd.Env, ParamEnvPrefix+strings.ToUpper(name)+"="+value)
	}
	counter := &countingReader{r: stdin}
	if t.Input.Stdin && stdin != nil {
		cmd.Stdin = counter
	}
	cmd.Stdout = stdout
	stderr := &tailBuffer{}
	cmd.Stderr = stderr

	start := time.Now()
	err := cmd.Run()
	res := RunResult{Duration: time.Since(start), StdinBytes: counter.n, Stderr: stderr.String()}
	var exit *exec.ExitError
	switch {
	case err == nil:
	case errors.As(err, &exit) && ctx.Err() == nil:
		res.ExitCode = exit.ExitCode()
	default:
		res.ExitCode = -1
		res.StartError = err.Error()
		if ctx.Err() != nil {
			res.StartError = ctx.Err().Error()
		}
	}
	return res, nil
}
