package agent

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/studioproposal"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/client"
)

// TestPackageWorkflowIDMatchesIntake checks the ID against vectors computed by the Intake starter's own Python
// (casebible_index.investigation.package_process.workflow_id) on the devbox, 2026-11-20.
func TestPackageWorkflowIDMatchesIntake(t *testing.T) {
	for _, vector := range pythonVectors {
		got, err := PackageWorkflowID(vector.packageID, vector.requestKey)
		if err != nil || got != vector.want {
			t.Fatalf("PackageWorkflowID(%q, %q) = %q, %v; Python gives %q", vector.packageID, vector.requestKey, got, err, vector.want)
		}
	}
	if _, err := PackageWorkflowID("pkg_a", "line sep"); err == nil {
		t.Fatal("U+2028 accepted although Go and Python encode it differently")
	}
	if _, err := PackageWorkflowID("pkg_a", string([]byte{0xff})); err == nil {
		t.Fatal("invalid UTF-8 accepted")
	}
}

// pythonVectors were printed by Intake's workflow_id (with its identity and canonical) run on the devbox.
var pythonVectors = []struct{ packageID, requestKey, want string }{
	{"pkg_b0acbecdf0d6dcf6ec5f3edd", "e1-first-run-chatgpt-20261116", "package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421"},
	{"pkg_a<b>&c", "kéy \"q\" \\ \n\t\u0001\u007f", "package-process-5cefc7e421cdb1071106f1df6ea68df3b003a78e738f7a22ee8c7e57ed33a016"},
	{"pkg_中文", "\U0001F600", "package-process-5af50557faeff74d440cde71ae346767c02107bba08008fb99a8b545fe2edb62"},
}

// TestNoDecisionPath is the must-not rule in code: nothing in this package can send an Update (Matt's decisions),
// name a decision Update, or reach membership, container creation or commit.
func TestNoDecisionPath(t *testing.T) {
	forbidden := []string{
		"UpdateWorkflow", "UpdateWithStart",
		`"` + packageprocess.MetadataDecisionUpdate + `"`, `"` + packageprocess.ChunkDecisionUpdate + `"`,
		`"` + packageprocess.CandidateDecisionUpdate + `"`, `"` + packageprocess.CommitDecisionUpdate + `"`,
		"packageprocess.MetadataDecisionUpdate", "packageprocess.ChunkDecisionUpdate",
		"packageprocess.CandidateDecisionUpdate", "packageprocess.CommitDecisionUpdate", "packageprocess.RestartStageUpdate",
	}
	files, err := filepath.Glob("*.go")
	if err != nil {
		t.Fatal(err)
	}
	for _, file := range files {
		if strings.HasSuffix(file, "_test.go") {
			continue
		}
		source, err := os.ReadFile(file)
		if err != nil {
			t.Fatal(err)
		}
		for _, word := range forbidden {
			if strings.Contains(string(source), word) {
				t.Fatalf("%s contains %s: the agent never sends a decision", file, word)
			}
		}
	}
	api := reflect.TypeOf((*TemporalAPI)(nil)).Elem()
	for i := 0; i < api.NumMethod(); i++ {
		if strings.Contains(api.Method(i).Name, "Update") {
			t.Fatalf("TemporalAPI has %s: the agent never sends an Update", api.Method(i).Name)
		}
	}
	allowedActivities := map[string]bool{
		superindex.SBVExtractContextActivityName: true,
		BrainReadActivityName:                    true,
		studioproposal.MembershipReadActivity:    true,
		studioproposal.SplitChatExportActivity:   true,
		studioproposal.RecoverChatWorksActivity:  true,
	}
	for name := range toolActivities {
		if !allowedActivities[name] {
			t.Fatalf("tool workflow unexpectedly allows %s", name)
		}
	}
	for _, tool := range (&Tools{}).All() {
		lower := strings.ToLower(tool.Name())
		for _, verb := range []string{"decide", "decision", "approve", "commit", "adopt", "member", "create_container", "select"} {
			if strings.Contains(lower, verb) && tool.Name() != "sbv_parse_member" {
				t.Fatalf("tool %s looks like a decision or membership tool", tool.Name())
			}
		}
		if tool.Description() == "" || !strings.Contains(tool.Description(), "Input:") || !strings.Contains(tool.Description(), "Effects:") {
			t.Fatalf("tool %s lacks a full description (one sentence, input, output, effects, when)", tool.Name())
		}
	}
}

// TestToolInputRefusals checks that malformed input is refused before any Temporal call (Temporal is nil here, so a
// call would panic).
func TestToolInputRefusals(t *testing.T) {
	set := &Tools{Settings: Settings{TaskQueue: "q", Subject: "agent", MatterID: "m", MaxIterations: 3}}
	byName := map[string]Tool{}
	for _, tool := range set.All() {
		byName[tool.Name()] = tool
	}
	cases := []struct{ tool, input, want string }{
		{"start_package", `not json`, "JSON object"},
		{"start_package", `{"package_id": "pkg_a"}`, "request_key"},
		{"start_package", `{"package_id": "pkg_a", "request_key": "k", "format": "x"}`, "unknown field"},
		{"package_progress", `{"workflow_id": "studio-proposal-1"}`, "package run ID"},
		{"pending_reviews", `{"workflow_id": "package-process-abc"}`, "package run ID"},
		{"request_cancel", `{"workflow_id": "package-process-` + strings.Repeat("a", 64) + `"}`, "reason"},
		{"run_container", `{"container_id": "c", "package_ids": ["pkg_a", "pkg_a"], "request_key": "k"}`, "distinct"},
		{"run_container", `{"container_id": "c", "package_ids": [], "request_key": "k"}`, "1-500"},
		{"container_run_progress", `{"workflow_id": "package-process-x"}`, "run_container"},
		{"tool_run_result", `{"workflow_id": "package-process-x"}`, "agent tool"},
		{"brain_search", `{"query": ""}`, "query"},
		{"brain_facts", `{"id": "a/b"}`, "fact or entity id"},
		{"brain_facts", `{"id": "f1", "kind": "search"}`, "fixed"},
		{"sbv_parse_member", `{"workflow_id": "x", "path": "p"}`, "package run ID"},
		{"propose_container_studio_sms", `{}`, "root_id"},
		{"propose_container_studio_sms", `{"root_id": "r", "folder": "f", "create": true}`, "unknown field"},
		{"rescan_candidates", `{"apply": true}`, "unknown field"},
		{"studio_detection_status", `{"workflow_id": "package-process-x"}`, "detection run"},
		{"list_queue", `{"package_id": "pkg_a"}`, "unknown field"},
		{"queue_status", `{"enable": true}`, "unknown field"},
		{"run_queue_now", `{"order": 1}`, "unknown field"},
		{"run_queue_now", `{}`, "not wired"},
	}
	for _, c := range cases {
		answer, err := byName[c.tool].Call(context.Background(), c.input)
		if err != nil || !strings.Contains(answer, c.want) || !strings.Contains(answer, `"error"`) {
			t.Fatalf("%s(%s) = %s, %v; want an error mentioning %q", c.tool, c.input, answer, err, c.want)
		}
	}
}

// TestSBVSelection checks the SBV tool builds the same selection the package run sends, and refuses the rest.
func TestSBVSelection(t *testing.T) {
	settings := Settings{Subject: "agent", MatterID: "matter"}
	progress := packageprocess.Progress{PackageID: "pkg_1", Members: []packageprocess.MemberProgress{
		{Path: "sms.xml", DetectedFormat: "smsbackuprestore_sms_xml", Route: packageprocess.RouteSBV, OccurrenceID: "occ", VersionID: "ver", Step: packageprocess.StepFailed},
		{Path: "chat.json", Route: packageprocess.RouteDuckDB, OccurrenceID: "o", VersionID: "v", Step: packageprocess.StepFailed},
		{Path: "new.xml", Route: packageprocess.RouteSBV, Step: packageprocess.StepFailed},
		{Path: "draft.xml", Route: packageprocess.RouteSBV, OccurrenceID: "o2", VersionID: "v2", Step: packageprocess.StepVerified},
		{Path: "done.xml", Route: packageprocess.RouteSBV, OccurrenceID: "o3", VersionID: "v3", Step: packageprocess.StepFailed, OutputState: "current"},
	}}
	selection, err := sbvSelection(progress, "sms.xml", settings)
	if err != nil {
		t.Fatal(err)
	}
	want := packageprocess.GenerationID("pkg_1", "occ", "ver", sbvadapter.StreamingParserIdentity("smsbackuprestore_sms_xml"))
	if selection.GenerationID != want || selection.UnitID != "pkg_1" || selection.Subject != "agent" || selection.MatterID != "matter" ||
		selection.Format != "smsbackuprestore_sms_xml" || selection.ParserID != "sbv_streaming:smsbackuprestore_sms_xml" {
		t.Fatalf("selection differs from the package run's: %+v", selection)
	}
	for _, path := range []string{"chat.json", "new.xml", "draft.xml", "done.xml", "missing.xml"} {
		if _, err := sbvSelection(progress, path, settings); err == nil {
			t.Fatalf("member %s accepted", path)
		}
	}
}

// TestDetectionIDsMatchPlatform checks the detection workflow IDs against server/studio/detection.py's own functions
// (run on the devbox, 2026-11-20), so the agent and the page join the same runs.
func TestDetectionIDsMatchPlatform(t *testing.T) {
	for got, want := range map[string]string{
		smsProposeWorkflowID("vault", "SMS/K Kinzel"):      "container-studio-sms-propose-179e05f1d8a4e95e10ab660e3740db48",
		smsProposeWorkflowID("vault", ""):                  "container-studio-sms-propose-8b4010b39a8635ff5cdfe9d487143f74",
		rescanWorkflowID(nil, false):                       "container-studio-candidates-rescan-3e333ae0032d0893f56cc0de849850dc",
		rescanWorkflowID([]string{"ctr_b", "ctr_a"}, true): "container-studio-candidates-rescan-68d0c495b90cd810315badbbf4484067",
	} {
		if got != want {
			t.Fatalf("got %s, Platform gives %s", got, want)
		}
	}
}

// recordingTemporal records workflow starts and refuses them, so a test can read exactly what a tool would send
// without any run happening.
type recordingTemporal struct {
	TemporalAPI
	name string
	args []interface{}
}

func (r *recordingTemporal) ExecuteWorkflow(_ context.Context, _ client.StartWorkflowOptions, workflow interface{}, args ...interface{}) (client.WorkflowRun, error) {
	r.name, _ = workflow.(string)
	r.args = args
	return nil, errors.New("recorded, not started")
}

// TestRescanIsAlwaysADryRun checks the agent's rescan sends apply=false, whatever it is asked.
func TestRescanIsAlwaysADryRun(t *testing.T) {
	recorder := &recordingTemporal{}
	set := &Tools{Temporal: recorder, Settings: Settings{TaskQueue: "q", Subject: "agent", MatterID: "m", MaxIterations: 3}}
	for _, tool := range set.All() {
		if tool.Name() == "rescan_candidates" {
			_, _ = tool.Call(context.Background(), `{"container_ids": ["ctr_a"]}`)
		}
	}
	request, ok := recorder.args[0].(studioproposal.RescanRequest)
	if recorder.name != studioproposal.RescanWorkflowName || !ok || request.Apply == nil || *request.Apply {
		t.Fatalf("rescan start was %s %+v; want the rescan workflow with apply=false", recorder.name, recorder.args)
	}
}

// TestTakeoutLockIsSurfaced checks a skipped_takeout_locked row reaches the model flagged.
func TestTakeoutLockIsSurfaced(t *testing.T) {
	answer, err := (&Tools{}).detectionAnswer(json.RawMessage(`{"rows":[{"status":"skipped_takeout_locked"}]}`), nil)
	flagged, ok := answer.(map[string]any)
	if err != nil || !ok || flagged["takeout_locked"] == nil {
		t.Fatalf("takeout lock not surfaced: %#v %v", answer, err)
	}
}

// TestSBVParserIdentityMatchesWorkflow checks the agent and the package run hash the same parser identity: both call
// sbvadapter.StreamingParserIdentity, and workflow.go holds no SBV identity literal of its own (task sbvroutes,
// Claude Code · Opus 5.5 · 2026-11-21; the exact string is pinned in adapters/sbv streaming_identity_test.go).
func TestSBVParserIdentityMatchesWorkflow(t *testing.T) {
	source, err := os.ReadFile(filepath.Join("..", "packageprocess", "workflow.go"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(source), "sbvadapter.StreamingParserIdentity(detection.DetectedFormat)") || strings.Contains(string(source), `"sbv_streaming`) {
		t.Fatal("packageprocess/workflow.go must hash sbvadapter.StreamingParserIdentity for SBV generations, with no literal of its own")
	}
}

// TestHandlerRefusesOutsidersAndMissingToken checks the endpoint's two refusals; the runner is never reached.
func TestHandlerRefusesOutsidersAndMissingToken(t *testing.T) {
	handler := &Handler{Token: "secret-token"}
	for _, c := range []struct {
		remote, auth string
		want         int
	}{
		{"203.0.113.9:5000", "Bearer secret-token", http.StatusForbidden},
		{"172.17.0.1:5000", "Bearer secret-token", http.StatusForbidden},
		{"100.72.169.40:5000", "", http.StatusUnauthorized},
		{"100.72.169.40:5000", "Bearer wrong", http.StatusUnauthorized},
	} {
		request := httptest.NewRequest(http.MethodPost, RunRoute, strings.NewReader(`{"instruction":"x"}`))
		request.RemoteAddr = c.remote
		if c.auth != "" {
			request.Header.Set("Authorization", c.auth)
		}
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, request)
		if recorder.Code != c.want {
			t.Fatalf("%s %q: got %d, want %d", c.remote, c.auth, recorder.Code, c.want)
		}
	}
	request := httptest.NewRequest(http.MethodGet, OpenAPIRoute, nil)
	request.RemoteAddr = "100.72.169.40:5000"
	request.Header.Set("Authorization", "Bearer secret-token")
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, request)
	if recorder.Code != http.StatusOK || !strings.Contains(recorder.Body.String(), `"openapi"`) {
		t.Fatalf("openapi document not served: %d", recorder.Code)
	}
}

// TestSettingsAndListen checks the listener is off by default and refuses an all-interfaces bind.
func TestSettingsAndListen(t *testing.T) {
	env := func(values map[string]string) func(string) string {
		return func(name string) string { return values[name] }
	}
	if address, err := ListenAddress(env(nil)); address != "" || err != nil {
		t.Fatal("listener must be off when PROFFER_AGENT_LISTEN is unset")
	}
	if _, err := ListenAddress(env(map[string]string{ListenEnv: "nonsense"})); err == nil {
		t.Fatal("bind without a port accepted")
	}
	if address, err := ListenAddress(env(map[string]string{ListenEnv: ":8471"})); err != nil || address != ":8471" {
		t.Fatalf("container bind refused: %q %v", address, err)
	}
	if _, err := SettingsFromEnv("q", env(nil)); err == nil {
		t.Fatal("settings without the agent's own subject accepted")
	}
	settings, err := SettingsFromEnv("q", env(map[string]string{SubjectEnv: "proffer-agent"}))
	if err != nil || settings.MaxIterations != DefaultMaxIterations || settings.MatterID == "" {
		t.Fatalf("settings: %+v %v", settings, err)
	}
}

// TestBrainRoutes checks each read kind maps to its existing Brain read route.
func TestBrainRoutes(t *testing.T) {
	for _, c := range []struct {
		request      BrainReadRequest
		method, path string
	}{
		{BrainReadRequest{Kind: BrainFact, ID: "f 1"}, http.MethodGet, "/v1/facts/f%201"},
		{BrainReadRequest{Kind: BrainProvenance, ID: "f1"}, http.MethodGet, "/v1/facts/f1/provenance"},
		{BrainReadRequest{Kind: BrainTimeline, ID: "e1", Since: "2025-01-01"}, http.MethodGet, "/v1/entities/e1/timeline?since=2025-01-01"},
		{BrainReadRequest{Kind: BrainConnections, ID: "e1"}, http.MethodGet, "/v1/entities/e1/connections"},
		{BrainReadRequest{Kind: BrainSearch, Query: "q"}, http.MethodPost, "/v1/search"},
	} {
		if err := c.request.Validate(); err != nil {
			t.Fatal(err)
		}
		method, path, _ := brainRoute(c.request)
		if method != c.method || path != c.path {
			t.Fatalf("%s → %s %s, want %s %s", c.request.Kind, method, path, c.method, c.path)
		}
	}
	if _, err := (*BrainReader)(nil).Read(context.Background(), BrainReadRequest{Kind: BrainFact, ID: "f"}); err == nil || !strings.Contains(err.Error(), BrainBaseURLEnv) {
		t.Fatalf("unconfigured Brain read did not name the setting: %v", err)
	}
}
