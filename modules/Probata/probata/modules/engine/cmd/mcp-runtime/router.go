package main

// The Huma face of the toolbox: routes generated from the tools found by a
// scan. Every scan builds a complete new API (so /openapi.json always matches
// what was found) and swaps it in; requests already running keep their tool.

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/url"
	"os"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/danielgtaylor/huma/v2"
	"github.com/danielgtaylor/huma/v2/adapters/humago"
)

const (
	// callerHeader is stamped by tsnetlisten.Identity from the tailnet.
	callerHeader = "Tailscale-User-Login"
	// inlineCap is the most output bytes of one tool embedded in a job-run
	// answer; a larger output is reported by size only.
	inlineCap = 8 << 20
)

// Router serves the toolbox API and rescans on demand.
type Router struct {
	root    string
	runs    *RunStore
	current atomic.Pointer[http.Handler]
	scanMu  sync.Mutex
}

// NewRouter scans root once and builds the API.
func NewRouter(root string, runs *RunStore) (*Router, error) {
	r := &Router{root: root, runs: runs}
	if _, err := r.Rescan(); err != nil {
		return nil, err
	}
	return r, nil
}

func (r *Router) ServeHTTP(w http.ResponseWriter, req *http.Request) {
	(*r.current.Load()).ServeHTTP(w, req)
}

// Rescan rereads the tools root and replaces the API. On a scan error the
// previous API stays in place.
func (r *Router) Rescan() (*Registry, error) {
	r.scanMu.Lock()
	defer r.scanMu.Unlock()
	reg, err := Scan(r.root)
	if err != nil {
		return nil, err
	}
	h := http.Handler(r.build(reg))
	r.current.Store(&h)
	slog.Info("tools scanned", "root", reg.Root, "tools", len(reg.Tools), "problems", len(reg.Problems))
	return reg, nil
}

// ListBody is the answer of list and rescan.
type ListBody struct {
	Tools    []Tool    `json:"tools"`
	Jobs     []string  `json:"jobs"`
	Problems []Problem `json:"problems"`
}

func listBody(reg *Registry, job string) *ListBody {
	b := &ListBody{Tools: reg.List(job), Jobs: reg.Jobs(), Problems: reg.Problems}
	if b.Problems == nil {
		b.Problems = []Problem{}
	}
	return b
}

// JobResult is one tool's labelled result inside a job run.
type JobResult struct {
	Tool       string `json:"tool"`
	RunID      string `json:"run_id,omitempty"`
	OK         bool   `json:"ok"`
	ExitCode   int    `json:"exit_code"`
	DurationMS int64  `json:"duration_ms"`
	// Output is the tool's JSON result (output kind json).
	Output json.RawMessage `json:"output,omitempty"`
	// OutputBase64 is a bytes result up to the inline cap; OutputBytes is its
	// full size, and OutputOmitted says the cap was exceeded.
	OutputBase64  string `json:"output_base64,omitempty"`
	OutputBytes   int64  `json:"output_bytes,omitempty"`
	OutputOmitted bool   `json:"output_omitted,omitempty"`
	Stderr        string `json:"stderr,omitempty"`
	Error         string `json:"error,omitempty"`
}

// JobBody is the answer of a job run.
type JobBody struct {
	Job        string      `json:"job"`
	InputBytes int64       `json:"input_bytes"`
	Results    []JobResult `json:"results"`
}

func (r *Router) build(reg *Registry) http.Handler {
	mux := http.NewServeMux()
	cfg := huma.DefaultConfig("mcp-runtime toolbox", "1.0.0")
	cfg.Info.Description = "Small tools discovered from the tools root. Each is callable on its own; a job runs several tools of one kind on the same input."
	cfg.DocsPath = "" // back end only: no rendered documentation page
	api := humago.New(mux, cfg)

	huma.Register(api, huma.Operation{
		OperationID: "list-tools", Method: http.MethodGet, Path: "/tools",
		Summary: "List the discovered tools, optionally of one job",
	}, func(_ context.Context, in *struct {
		Job string `query:"job" doc:"Only tools of this job"`
	}) (*struct{ Body *ListBody }, error) {
		return &struct{ Body *ListBody }{listBody(reg, in.Job)}, nil
	})

	huma.Register(api, huma.Operation{
		OperationID: "describe-tool", Method: http.MethodGet, Path: "/tools/{name}",
		Summary: "Describe one tool: job, inputs, output kind",
	}, func(_ context.Context, in *struct {
		Name string `path:"name"`
	}) (*struct{ Body Tool }, error) {
		t, ok := reg.Tools[in.Name]
		if !ok {
			return nil, huma.Error404NotFound("no tool named " + in.Name)
		}
		return &struct{ Body Tool }{t}, nil
	})

	huma.Register(api, huma.Operation{
		OperationID: "rescan-tools", Method: http.MethodPost, Path: "/rescan",
		Summary: "Rescan the tools root and rebuild the routes",
	}, func(_ context.Context, _ *struct{}) (*struct{ Body *ListBody }, error) {
		fresh, err := r.Rescan()
		if err != nil {
			return nil, huma.Error500InternalServerError(err.Error())
		}
		return &struct{ Body *ListBody }{listBody(fresh, "")}, nil
	})

	huma.Register(api, huma.Operation{
		OperationID: "get-run-report", Method: http.MethodGet, Path: "/runs/{id}/report",
		Summary: "The stderr kept for a run of a tool that declares a report (for example the problems a repair tool got past)",
	}, func(_ context.Context, in *struct {
		ID string `path:"id"`
	}) (*struct {
		ContentType string `header:"Content-Type"`
		Body        []byte
	}, error) {
		data, err := r.runs.Report(in.ID)
		if err != nil {
			return nil, huma.Error404NotFound("no report for run " + in.ID)
		}
		return &struct {
			ContentType string `header:"Content-Type"`
			Body        []byte
		}{"text/plain; charset=utf-8", data}, nil
	})

	for _, t := range reg.List("") {
		r.registerToolRun(api, t)
	}
	for _, job := range reg.Jobs() {
		r.registerJobRun(api, reg, job)
	}
	return mux
}

func queryParam(name, doc string, required bool) *huma.Param {
	return &huma.Param{Name: name, In: "query", Description: doc, Required: required, Schema: &huma.Schema{Type: "string"}}
}

var (
	binaryBody = map[string]*huma.MediaType{"application/octet-stream": {Schema: &huma.Schema{Type: "string", Format: "binary"}}}
	problemDoc = map[string]*huma.Response{"default": {Description: "Problem; a failed tool run carries its stderr", Content: map[string]*huma.MediaType{"application/problem+json": {Schema: &huma.Schema{Type: "object"}}}}}
)

func (r *Router) registerToolRun(api huma.API, t Tool) {
	op := huma.Operation{
		OperationID: "run-" + t.Name, Method: http.MethodPost, Path: "/tools/" + t.Name + "/run",
		Summary: t.Description, Tags: []string{t.Job},
		Responses: map[string]*huma.Response{},
	}
	for _, p := range t.Input.Params {
		op.Parameters = append(op.Parameters, queryParam(p.Name, p.Description, p.Required))
	}
	if t.Input.Stdin {
		op.RequestBody = &huma.RequestBody{Required: true, Description: "The file the tool reads, streamed to its stdin", Content: binaryBody}
	}
	contentType := "application/json"
	schema := &huma.Schema{Type: "object"}
	if t.Output == OutputBytes {
		contentType = t.ContentType
		if contentType == "" {
			contentType = "application/octet-stream"
		}
		schema = &huma.Schema{Type: "string", Format: "binary"}
	}
	op.Responses["200"] = &huma.Response{Description: "The tool's stdout", Content: map[string]*huma.MediaType{contentType: {Schema: schema}}}
	for k, v := range problemDoc {
		op.Responses[k] = v
	}
	api.OpenAPI().AddOperation(&op)
	api.Adapter().Handle(&op, func(ctx huma.Context) { r.runOne(api, ctx, t, contentType) })
}

// queryValues returns the query string of the request.
func queryValues(ctx huma.Context) url.Values {
	u := ctx.URL()
	return u.Query()
}

func (r *Router) runOne(api huma.API, ctx huma.Context, t Tool, contentType string) {
	q := queryValues(ctx)
	params := map[string]string{}
	for name := range q {
		params[name] = q.Get(name)
	}
	// Run rejects unknown and missing parameters before starting anything.
	if err := t.CheckParams(params); err != nil {
		_ = huma.WriteErr(api, ctx, http.StatusUnprocessableEntity, err.Error())
		return
	}
	out, err := os.CreateTemp("", "mcp-runtime-out-*")
	if err != nil {
		_ = huma.WriteErr(api, ctx, http.StatusInternalServerError, err.Error())
		return
	}
	defer func() { _ = out.Close(); _ = os.Remove(out.Name()) }()

	id := NewRunID()
	var stdin io.Reader
	if t.Input.Stdin {
		stdin = ctx.BodyReader()
	}
	res, _ := t.Run(ctx.Context(), stdin, params, out)
	r.record(RunRecord{ID: id, Tool: t.Name, Job: t.Job, Caller: ctx.Header(callerHeader), Mode: "single"}, res)
	ctx.SetHeader("X-Run-Id", id)
	if t.Report {
		if err := r.runs.SaveReport(id, res.Stderr); err == nil {
			ctx.SetHeader("X-Run-Report", "/runs/"+id+"/report")
		}
	}
	if res.ExitCode != 0 {
		detail := res.Stderr
		if res.StartError != "" {
			detail = res.StartError + "\n" + detail
		}
		_ = huma.WriteErr(api, ctx, http.StatusInternalServerError,
			fmt.Sprintf("tool %s exited with code %d", t.Name, res.ExitCode), errors.New(strings.TrimSpace(detail)))
		return
	}
	if _, err := out.Seek(0, io.SeekStart); err != nil {
		_ = huma.WriteErr(api, ctx, http.StatusInternalServerError, err.Error())
		return
	}
	if t.Output == OutputJSON {
		info, _ := out.Stat()
		if info.Size() > jsonOutCap {
			_ = huma.WriteErr(api, ctx, http.StatusInternalServerError, fmt.Sprintf("tool %s wrote a JSON result over %d bytes", t.Name, jsonOutCap))
			return
		}
		data, _ := io.ReadAll(out)
		if !json.Valid(data) {
			_ = huma.WriteErr(api, ctx, http.StatusInternalServerError, fmt.Sprintf("tool %s declares JSON output but wrote something else", t.Name), errors.New(strings.TrimSpace(res.Stderr)))
			return
		}
		ctx.SetHeader("Content-Type", contentType)
		ctx.SetStatus(http.StatusOK)
		_, _ = ctx.BodyWriter().Write(data)
		return
	}
	ctx.SetHeader("Content-Type", contentType)
	ctx.SetStatus(http.StatusOK)
	_, _ = io.Copy(ctx.BodyWriter(), out)
}

// record appends the run line; a failing log is reported, not fatal.
func (r *Router) record(rec RunRecord, res RunResult) {
	rec.Time = time.Now().UTC()
	rec.InputBytes = res.StdinBytes
	rec.ExitCode = res.ExitCode
	rec.DurationMS = res.Duration.Milliseconds()
	rec.Error = res.StartError
	if err := r.runs.Append(rec); err != nil {
		slog.Error("run log write failed", "error", err.Error())
	}
}

func (r *Router) registerJobRun(api huma.API, reg *Registry, job string) {
	members := reg.List(job)
	op := huma.Operation{
		OperationID: "run-job-" + job, Method: http.MethodPost, Path: "/jobs/" + job + "/run",
		Summary:   "Run every tool of job " + job + " (or those named in tools) on the same input; each result is labelled with its tool",
		Tags:      []string{job},
		Responses: map[string]*huma.Response{"200": {Description: "One labelled result per tool", Content: map[string]*huma.MediaType{"application/json": {Schema: &huma.Schema{Type: "object"}}}}},
	}
	op.Parameters = append(op.Parameters, queryParam("tools", "Comma-separated tool names to run; default every tool of the job", false))
	stdin := false
	seen := map[string]bool{}
	for _, t := range members {
		stdin = stdin || t.Input.Stdin
		for _, p := range t.Input.Params {
			if !seen[p.Name] {
				seen[p.Name] = true
				op.Parameters = append(op.Parameters, queryParam(p.Name, p.Description+" (passed to the tools that declare it)", false))
			}
		}
	}
	if stdin {
		op.RequestBody = &huma.RequestBody{Required: true, Description: "The file every tool reads", Content: binaryBody}
	}
	for k, v := range problemDoc {
		op.Responses[k] = v
	}
	api.OpenAPI().AddOperation(&op)
	api.Adapter().Handle(&op, func(ctx huma.Context) { r.runJob(api, ctx, members, job) })
}

func (r *Router) runJob(api huma.API, ctx huma.Context, members []Tool, job string) {
	q := queryValues(ctx)
	chosen := members
	if names := q.Get("tools"); names != "" {
		byName := map[string]Tool{}
		for _, t := range members {
			byName[t.Name] = t
		}
		chosen = nil
		for _, n := range strings.Split(names, ",") {
			t, ok := byName[strings.TrimSpace(n)]
			if !ok {
				_ = huma.WriteErr(api, ctx, http.StatusUnprocessableEntity, fmt.Sprintf("job %s has no tool %q", job, n))
				return
			}
			chosen = append(chosen, t)
		}
	}
	declared := map[string]bool{"tools": true}
	for _, t := range chosen {
		for _, p := range t.Input.Params {
			declared[p.Name] = true
		}
	}
	for name := range q {
		if !declared[name] {
			_ = huma.WriteErr(api, ctx, http.StatusUnprocessableEntity, fmt.Sprintf("no tool of job %s takes parameter %q", job, name))
			return
		}
	}

	// Spool the body once so every tool reads the same bytes from the start.
	spool, err := os.CreateTemp("", "mcp-runtime-in-*")
	if err != nil {
		_ = huma.WriteErr(api, ctx, http.StatusInternalServerError, err.Error())
		return
	}
	defer func() { _ = spool.Close(); _ = os.Remove(spool.Name()) }()
	size, err := io.Copy(spool, ctx.BodyReader())
	if err != nil {
		_ = huma.WriteErr(api, ctx, http.StatusBadRequest, "reading the request body: "+err.Error())
		return
	}

	caller := ctx.Header(callerHeader)
	results := make([]JobResult, len(chosen))
	var wg sync.WaitGroup
	for i, t := range chosen {
		wg.Add(1)
		go func() {
			defer wg.Done()
			results[i] = r.runJobMember(ctx.Context(), t, q, spool.Name(), caller)
		}()
	}
	wg.Wait()
	sort.SliceStable(results, func(i, j int) bool { return results[i].Tool < results[j].Tool })

	ctx.SetHeader("Content-Type", "application/json")
	ctx.SetStatus(http.StatusOK)
	_ = json.NewEncoder(ctx.BodyWriter()).Encode(JobBody{Job: job, InputBytes: size, Results: results})
}

// capWriter keeps the first inlineCap bytes and counts the rest.
type capWriter struct {
	buf   bytes.Buffer
	total int64
}

func (c *capWriter) Write(p []byte) (int, error) {
	if room := inlineCap - c.buf.Len(); room > 0 {
		c.buf.Write(p[:min(room, len(p))])
	}
	c.total += int64(len(p))
	return len(p), nil
}

func (r *Router) runJobMember(ctx context.Context, t Tool, q url.Values, spoolPath, caller string) JobResult {
	out := JobResult{Tool: t.Name, RunID: NewRunID()}
	params := map[string]string{}
	for _, p := range t.Input.Params {
		if vals, ok := q[p.Name]; ok {
			params[p.Name] = vals[0]
		}
	}
	var stdin io.Reader
	if t.Input.Stdin {
		f, err := os.Open(spoolPath)
		if err != nil {
			out.Error = err.Error()
			return out
		}
		defer func() { _ = f.Close() }()
		stdin = f
	}
	sink := &capWriter{}
	res, err := t.Run(ctx, stdin, params, sink)
	if err != nil {
		out.Error = err.Error() // refused before starting: nothing to record
		out.ExitCode = -1
		return out
	}
	r.record(RunRecord{ID: out.RunID, Tool: t.Name, Job: t.Job, Caller: caller, Mode: "job"}, res)
	out.ExitCode, out.DurationMS, out.Stderr = res.ExitCode, res.Duration.Milliseconds(), res.Stderr
	if t.Report {
		_ = r.runs.SaveReport(out.RunID, res.Stderr)
	}
	switch {
	case res.ExitCode != 0:
		out.Error = fmt.Sprintf("exited with code %d", res.ExitCode)
		if res.StartError != "" {
			out.Error = res.StartError
		}
		return out
	case t.Output == OutputJSON:
		if !json.Valid(sink.buf.Bytes()) || sink.total > int64(sink.buf.Len()) {
			out.Error = "tool declares JSON output but the result is not complete valid JSON"
			return out
		}
		out.Output = json.RawMessage(bytes.TrimSpace(sink.buf.Bytes()))
	default:
		out.OutputBytes = sink.total
		if sink.total > int64(sink.buf.Len()) {
			out.OutputOmitted = true
		} else {
			out.OutputBase64 = base64.StdEncoding.EncodeToString(sink.buf.Bytes())
		}
	}
	out.OK = true
	return out
}
