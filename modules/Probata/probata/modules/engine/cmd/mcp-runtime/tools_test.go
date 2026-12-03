package main

// Tests run the real tool scripts through the real router over real HTTP. No
// tool is faked. Cases that need Python (or lxml) skip with a message when it
// is missing, so a skip is never a silent pass.

import (
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

const (
	// shippedTools is the folder the image copies in; the tests run those very scripts.
	shippedTools = "../../../../deploy/docker/mcp-runtime/tools"

	goodXML   = `<smses count="2"><sms body="first"/><sms body="second"/></smses>`
	brokenXML = `<smses count="2"><sms body="a & b"/><sms body="after"/></smses>`
)

// findPython returns a python that can run the scripts, and whether it has lxml.
func findPython(t *testing.T) (string, bool) {
	t.Helper()
	for _, name := range []string{"python3", "python"} {
		path, err := exec.LookPath(name)
		if err != nil {
			continue
		}
		if exec.Command(path, "-c", "import sys").Run() != nil {
			continue // for example the Windows Store stub
		}
		return path, exec.Command(path, "-c", "import lxml").Run() == nil
	}
	t.Skip("no working python on PATH: tool-running cases cannot run here")
	return "", false
}

func needLxml(t *testing.T) string {
	t.Helper()
	py, ok := findPython(t)
	if !ok {
		t.Skip("python has no lxml: lint and repair cases cannot run here")
	}
	return py
}

// installShipped copies one shipped tool folder into root, pointing its command at python.
func installShipped(t *testing.T, root, name, python string) {
	t.Helper()
	src := filepath.Join(shippedTools, name)
	dst := filepath.Join(root, name)
	if err := os.MkdirAll(dst, 0o755); err != nil {
		t.Fatal(err)
	}
	entries, err := os.ReadDir(src)
	if err != nil {
		t.Fatal(err)
	}
	for _, e := range entries {
		data, err := os.ReadFile(filepath.Join(src, e.Name()))
		if err != nil {
			t.Fatal(err)
		}
		if e.Name() == ManifestFile {
			var m map[string]any
			if err := json.Unmarshal(data, &m); err != nil {
				t.Fatal(err)
			}
			m["command"] = python
			if data, err = json.Marshal(m); err != nil {
				t.Fatal(err)
			}
		}
		if err := os.WriteFile(filepath.Join(dst, e.Name()), data, 0o644); err != nil {
			t.Fatal(err)
		}
	}
}

// writeTool creates a small tool folder with a manifest and one script.
func writeTool(t *testing.T, root, folder, manifest, script string) {
	t.Helper()
	dir := filepath.Join(root, folder)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, ManifestFile), []byte(manifest), 0o644); err != nil {
		t.Fatal(err)
	}
	if script != "" {
		if err := os.WriteFile(filepath.Join(dir, "tool.py"), []byte(script), 0o644); err != nil {
			t.Fatal(err)
		}
	}
}

// secondLinter is a deliberately different, tiny lint tool, to prove a job can hold several.
func secondLinter(t *testing.T, root, python string) {
	manifest, _ := json.Marshal(map[string]any{
		"name": "length-lint", "job": "lint", "description": "Counts the bytes it was given",
		"command": python, "args": []string{"tool.py"},
		"input": map[string]any{"stdin": true}, "output": "json",
	})
	writeTool(t, root, "length-lint", string(manifest),
		"import json, sys\njson.dump({'ok': True, 'bytes': len(sys.stdin.buffer.read())}, sys.stdout)\n")
}

type harness struct {
	url    string
	runs   string
	router *Router
}

func newHarness(t *testing.T, root string) *harness {
	t.Helper()
	runs := filepath.Join(t.TempDir(), "runs")
	store, err := NewRunStore(runs)
	if err != nil {
		t.Fatal(err)
	}
	router, err := NewRouter(root, store)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(router)
	t.Cleanup(srv.Close)
	return &harness{url: srv.URL, runs: runs, router: router}
}

func (h *harness) do(t *testing.T, method, path, body string, headers ...string) (*http.Response, string) {
	t.Helper()
	req, err := http.NewRequest(method, h.url+path, strings.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	for i := 0; i+1 < len(headers); i += 2 {
		req.Header.Set(headers[i], headers[i+1])
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = resp.Body.Close() }()
	data, _ := io.ReadAll(resp.Body)
	return resp, string(data)
}

func TestDiscoveryFindsFoldersAndReportsProblems(t *testing.T) {
	root := t.TempDir()
	good, _ := json.Marshal(map[string]any{"name": "alpha", "job": "convert", "description": "d", "command": "x", "output": "bytes", "input": map[string]any{"stdin": true}})
	writeTool(t, root, "alpha", string(good), "")
	writeTool(t, root, "alpha-copy", string(good), "")                                                                                         // duplicate name
	writeTool(t, root, "bad-field", `{"name":"b","job":"j","command":"x","output":"json","surprise":1}`, "")                                   // unknown field
	writeTool(t, root, "bad-output", `{"name":"c","job":"j","command":"x","output":"xml"}`, "")                                                // invalid kind
	writeTool(t, root, "dup-param", `{"name":"d","job":"j","command":"x","output":"json","input":{"params":[{"name":"a"},{"name":"A"}]}}`, "") // params collide in the environment
	if err := os.MkdirAll(filepath.Join(root, "no-manifest"), 0o755); err != nil {
		t.Fatal(err)
	}

	reg, err := Scan(root)
	if err != nil {
		t.Fatal(err)
	}
	if len(reg.Tools) != 1 || reg.Tools["alpha"].Job != "convert" {
		t.Fatalf("want only alpha, got %+v", reg.Tools)
	}
	if len(reg.Problems) != 4 {
		t.Fatalf("want 4 problems (duplicate, unknown field, bad output, param clash), got %+v", reg.Problems)
	}
	for _, p := range reg.Problems {
		if p.Dir == "no-manifest" {
			t.Fatalf("a folder without a manifest is not a problem: %+v", p)
		}
	}
}

func TestShippedToolsAreDiscovered(t *testing.T) {
	reg, err := Scan(shippedTools)
	if err != nil {
		t.Fatal(err)
	}
	if len(reg.Problems) != 0 {
		t.Fatalf("shipped tools have problems: %+v", reg.Problems)
	}
	jobs := strings.Join(reg.Jobs(), ",")
	for _, want := range []string{"lint", "repair", "run"} {
		if !strings.Contains(jobs, want) {
			t.Fatalf("shipped jobs %q lack %q", jobs, want)
		}
	}
}

func TestListDescribeAndOpenAPIFollowTheFolders(t *testing.T) {
	py, _ := findPython(t)
	root := t.TempDir()
	secondLinter(t, root, py)
	h := newHarness(t, root)

	_, body := h.do(t, "GET", "/tools?job=lint", "")
	var list ListBody
	if err := json.Unmarshal([]byte(body), &list); err != nil || len(list.Tools) != 1 || list.Tools[0].Name != "length-lint" {
		t.Fatalf("list: %v %s", err, body)
	}
	if resp, _ := h.do(t, "GET", "/tools/length-lint", ""); resp.StatusCode != 200 {
		t.Fatalf("describe status %d", resp.StatusCode)
	}
	if resp, _ := h.do(t, "GET", "/tools/nothing", ""); resp.StatusCode != 404 {
		t.Fatalf("unknown tool status %d", resp.StatusCode)
	}
	_, spec := h.do(t, "GET", "/openapi.json", "")
	if !strings.Contains(spec, "/tools/length-lint/run") || !strings.Contains(spec, "/jobs/lint/run") {
		t.Fatalf("openapi lacks generated routes: %.400s", spec)
	}
	if resp, _ := h.do(t, "GET", "/docs", ""); resp.StatusCode == 200 {
		t.Fatal("no documentation page should be served (back end only)")
	}
}

func TestRescanAddsAToolWithoutRestart(t *testing.T) {
	py, _ := findPython(t)
	root := t.TempDir()
	secondLinter(t, root, py)
	h := newHarness(t, root)

	manifest, _ := json.Marshal(map[string]any{"name": "late", "job": "convert", "description": "d", "command": py, "args": []string{"tool.py"}, "input": map[string]any{"stdin": true}, "output": "bytes"})
	writeTool(t, root, "late", string(manifest), "import sys\nsys.stdout.buffer.write(sys.stdin.buffer.read()[::-1])\n")

	if resp, _ := h.do(t, "POST", "/tools/late/run", "abc"); resp.StatusCode == 200 {
		t.Fatal("tool answered before a rescan")
	}
	if resp, _ := h.do(t, "POST", "/rescan", ""); resp.StatusCode != 200 {
		t.Fatalf("rescan status %d", resp.StatusCode)
	}
	resp, out := h.do(t, "POST", "/tools/late/run", "abc")
	if resp.StatusCode != 200 || out != "cba" {
		t.Fatalf("after rescan: %d %q", resp.StatusCode, out)
	}
}

func TestLintGoodAndBrokenXML(t *testing.T) {
	py := needLxml(t)
	root := t.TempDir()
	installShipped(t, root, "xml-lint-lxml", py)
	h := newHarness(t, root)

	resp, body := h.do(t, "POST", "/tools/xml-lint-lxml/run", goodXML)
	var good struct {
		OK       bool           `json:"ok"`
		Children map[string]int `json:"children"`
	}
	if err := json.Unmarshal([]byte(body), &good); err != nil || resp.StatusCode != 200 || !good.OK || good.Children["sms"] != 2 {
		t.Fatalf("good: %d %s", resp.StatusCode, body)
	}

	resp, body = h.do(t, "POST", "/tools/xml-lint-lxml/run", brokenXML)
	var bad struct {
		OK    bool `json:"ok"`
		Error struct {
			Message string `json:"message"`
			Line    int    `json:"line"`
			Column  int    `json:"column"`
		} `json:"error"`
	}
	if err := json.Unmarshal([]byte(body), &bad); err != nil || resp.StatusCode != 200 || bad.OK || bad.Error.Message == "" || bad.Error.Line != 1 || bad.Error.Column == 0 {
		t.Fatalf("broken: %d %s", resp.StatusCode, body)
	}
}

func TestRepairStreamsRecoveredXMLAndKeepsTheReport(t *testing.T) {
	py := needLxml(t)
	root := t.TempDir()
	installShipped(t, root, "xml-repair-lxml", py)
	installShipped(t, root, "xml-lint-lxml", py)
	h := newHarness(t, root)

	resp, repaired := h.do(t, "POST", "/tools/xml-repair-lxml/run", brokenXML)
	if resp.StatusCode != 200 || !strings.Contains(repaired, "<sms") || !strings.Contains(repaired, `body="after"`) {
		t.Fatalf("repair: %d %s", resp.StatusCode, repaired)
	}
	// The repaired copy now passes the strict check.
	_, lint := h.do(t, "POST", "/tools/xml-lint-lxml/run", repaired)
	if !strings.Contains(lint, `"ok": true`) {
		t.Fatalf("repaired copy still fails lint: %s", lint)
	}
	// The problems it got past are retrievable by run id.
	reportURL := resp.Header.Get("X-Run-Report")
	if reportURL == "" {
		t.Fatal("no X-Run-Report header")
	}
	_, report := h.do(t, "GET", reportURL, "")
	var first struct {
		Line    int    `json:"line"`
		Message string `json:"message"`
	}
	if err := json.Unmarshal([]byte(strings.SplitN(report, "\n", 2)[0]), &first); err != nil || first.Line != 1 || first.Message == "" {
		t.Fatalf("report is not JSON lines of problems: %q", report)
	}
	// Good input repairs with an empty report.
	good, _ := h.do(t, "POST", "/tools/xml-repair-lxml/run", goodXML)
	_, empty := h.do(t, "GET", good.Header.Get("X-Run-Report"), "")
	if empty != "" {
		t.Fatalf("good input produced problems: %q", empty)
	}
}

func TestRunToolPassesStdinAndReportsFailure(t *testing.T) {
	py, _ := findPython(t)
	root := t.TempDir()
	installShipped(t, root, "run", py)
	h := newHarness(t, root)

	args := `["-c","import sys; sys.stdout.write(sys.stdin.read().upper())"]`
	path := "/tools/run/run?command=" + queryEscape(py) + "&args=" + queryEscape(args)
	resp, out := h.do(t, "POST", path, "shout")
	if resp.StatusCode != 200 || out != "SHOUT" {
		t.Fatalf("run: %d %q", resp.StatusCode, out)
	}

	fail := `["-c","import sys; sys.stderr.write('boom'); sys.exit(3)"]`
	resp, out = h.do(t, "POST", "/tools/run/run?command="+queryEscape(py)+"&args="+queryEscape(fail), "")
	if resp.StatusCode != 500 || !strings.Contains(out, "boom") || !strings.Contains(out, "code 3") || !strings.Contains(resp.Header.Get("Content-Type"), "problem+json") {
		t.Fatalf("failure: %d %s", resp.StatusCode, out)
	}

	if resp, _ = h.do(t, "POST", "/tools/run/run", ""); resp.StatusCode != 422 {
		t.Fatalf("missing required parameter: status %d", resp.StatusCode)
	}
	if resp, _ = h.do(t, "POST", "/tools/run/run?command="+queryEscape(py)+"&nope=1", ""); resp.StatusCode != 422 {
		t.Fatalf("unknown parameter: status %d", resp.StatusCode)
	}
}

func TestJobRunsSeveralToolsOnTheSameInput(t *testing.T) {
	py := needLxml(t)
	root := t.TempDir()
	installShipped(t, root, "xml-lint-lxml", py)
	secondLinter(t, root, py)
	h := newHarness(t, root)

	resp, body := h.do(t, "POST", "/jobs/lint/run", brokenXML)
	var got JobBody
	if err := json.Unmarshal([]byte(body), &got); err != nil || resp.StatusCode != 200 {
		t.Fatalf("job: %d %s", resp.StatusCode, body)
	}
	if got.Job != "lint" || got.InputBytes != int64(len(brokenXML)) || len(got.Results) != 2 {
		t.Fatalf("job body: %s", body)
	}
	byTool := map[string]JobResult{}
	for _, r := range got.Results {
		byTool[r.Tool] = r
	}
	if !strings.Contains(string(byTool["xml-lint-lxml"].Output), `"ok":false`) {
		t.Fatalf("lxml result: %s", byTool["xml-lint-lxml"].Output)
	}
	if !strings.Contains(string(byTool["length-lint"].Output), `"bytes":`) || !byTool["length-lint"].OK {
		t.Fatalf("second tool did not see the same input: %+v", byTool["length-lint"])
	}

	// A subset on request.
	_, body = h.do(t, "POST", "/jobs/lint/run?tools=length-lint", goodXML)
	got = JobBody{}
	if err := json.Unmarshal([]byte(body), &got); err != nil || len(got.Results) != 1 || got.Results[0].Tool != "length-lint" {
		t.Fatalf("subset: %s", body)
	}
	if resp, _ = h.do(t, "POST", "/jobs/lint/run?tools=ghost", goodXML); resp.StatusCode != 422 {
		t.Fatalf("unknown tool in job: status %d", resp.StatusCode)
	}
}

func TestEveryRunIsRecordedWithoutContents(t *testing.T) {
	py := needLxml(t)
	root := t.TempDir()
	installShipped(t, root, "xml-lint-lxml", py)
	installShipped(t, root, "run", py)
	h := newHarness(t, root)

	secret := "do-not-log-this-body"
	h.do(t, "POST", "/tools/xml-lint-lxml/run", "<a>"+secret+"</a>", callerHeader, "matt@example.test")
	h.do(t, "POST", "/jobs/lint/run", goodXML)
	h.do(t, "POST", "/tools/run/run?command="+queryEscape(py)+"&args="+queryEscape(`["-c","import sys; sys.exit(4)"]`), "x")

	raw, err := os.ReadFile(filepath.Join(h.runs, runLogFile))
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(raw), secret) {
		t.Fatal("file contents reached the run log")
	}
	lines := strings.Split(strings.TrimSpace(string(raw)), "\n")
	if len(lines) != 3 {
		t.Fatalf("want 3 recorded runs, got %d:\n%s", len(lines), raw)
	}
	var first, last RunRecord
	if err := json.Unmarshal([]byte(lines[0]), &first); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte(lines[2]), &last); err != nil {
		t.Fatal(err)
	}
	if first.Tool != "xml-lint-lxml" || first.Job != "lint" || first.Caller != "matt@example.test" || first.InputBytes != int64(len("<a>"+secret+"</a>")) || first.ExitCode != 0 || first.Time.IsZero() {
		t.Fatalf("first record: %+v", first)
	}
	if last.Tool != "run" || last.ExitCode != 4 || last.Mode != "single" {
		t.Fatalf("failed run not recorded with its exit code: %+v", last)
	}
}

func queryEscape(s string) string { return url.QueryEscape(s) }
