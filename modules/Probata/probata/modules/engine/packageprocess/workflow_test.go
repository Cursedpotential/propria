package packageprocess

import (
	"context"
	"errors"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/superindex"
	"github.com/stretchr/testify/mock"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

func workflowOptions(name string) workflow.RegisterOptions {
	return workflow.RegisterOptions{Name: name}
}

func request() ProcessRequest {
	return ProcessRequest{Subject: "owner", MatterID: "matter", RequestKey: "k", PackageID: "pkg"}
}

func member(name string) Member {
	return Member{Path: "export/" + name, MemberID: name, OccurrenceID: "occ-" + name, VersionID: "ver-" + name, B2Version: "b2-" + name, SourceKind: "human_messaging"}
}

// pipeline registers stand-ins for every Activity the workflows call, with injectable failures.
type pipeline struct {
	mu        sync.Mutex
	members   []Member
	detect    map[string]Detection
	failOn    map[string]string // occurrence -> activity name that fails
	sbvStatus string
	calls     []string
	// detected and registered capture what a container member sent to the detect and register Activities.
	detected   []DetectRequest
	registered map[string]RegisterSourceRequest
	// enriched captures every catalog-enrichment request, in call order.
	enriched []superindex.SynapseRequest
}

// containerMember is a member as the resolve Activity returns it for a package marked in a container: pins only,
// not registered as a source yet.
func containerMember(name string) Member {
	return Member{Path: "export/" + name, MemberID: "export/" + name, B2Version: "b2-" + name, SourceRef: "b2://bucket/export/" + name, ByteLength: int64(100 + len(name))}
}

// key names a member in the stand-in Activities: its occurrence once registered, otherwise its path.
func key(occurrence, path string) string {
	if occurrence != "" {
		return occurrence
	}
	return "path:" + path
}

func (p *pipeline) record(name, occurrence string) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.calls = append(p.calls, name+":"+occurrence)
}

func (p *pipeline) register(env *testsuite.TestWorkflowEnvironment) {
	fail := func(name, occurrence string) error {
		if p.failOn[occurrence] == name {
			return temporal.NewNonRetryableApplicationError("boom in "+name, "x", errors.New("inner"))
		}
		return nil
	}
	env.RegisterActivityWithOptions(func(_ context.Context, in ResolveRequest) (ResolveResult, error) {
		return ResolveResult{PackageID: in.PackageID, Members: p.members}, nil
	}, activity.RegisterOptions{Name: ResolveMembersActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in DetectRequest) (Detection, error) {
		id := key(in.OccurrenceID, in.Path)
		p.mu.Lock()
		p.detected = append(p.detected, in)
		p.mu.Unlock()
		p.record(DetectActivityName, id)
		if err := fail(DetectActivityName, id); err != nil {
			return Detection{}, err
		}
		return p.detect[id], nil
	}, activity.RegisterOptions{Name: DetectActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in RegisterSourceRequest) (RegisterSourceResult, error) {
		p.record("register", "path:"+in.Path)
		if err := fail("register", "path:"+in.Path); err != nil {
			return RegisterSourceResult{}, err
		}
		p.mu.Lock()
		defer p.mu.Unlock()
		if p.registered == nil {
			p.registered = map[string]RegisterSourceRequest{}
		}
		p.registered[in.Path] = in
		return RegisterSourceResult{OccurrenceID: "occ:" + in.Path, VersionID: in.B2Version}, nil
	}, activity.RegisterOptions{Name: RegisterMemberSourceActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in superindex.SynapseRequest) (superindex.SBVContextReceipt, error) {
		p.record("sbv_extract", in.OccurrenceID)
		if err := fail("sbv_extract", in.OccurrenceID); err != nil {
			return superindex.SBVContextReceipt{}, err
		}
		return superindex.SBVContextReceipt{Status: "extracted", GenerationKey: in.GenerationID, RecordCount: 40, SHA256: "s"}, nil
	}, activity.RegisterOptions{Name: superindex.SBVExtractContextActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in superindex.SynapseRequest) (map[string]any, error) {
		p.record("sbv_verify", in.OccurrenceID)
		status := "verified"
		if p.sbvStatus != "" {
			status = p.sbvStatus
		}
		return map[string]any{"status": status, "record_count": 40, "sha256": "s", "attachment_failures": 2, "rejected_records": 1}, nil
	}, activity.RegisterOptions{Name: SBVVerifyActivityName})
	env.RegisterActivityWithOptions(func(_ context.Context, in superindex.SynapseRequest) (map[string]any, error) {
		p.record("enrich", in.OccurrenceID)
		p.mu.Lock()
		p.enriched = append(p.enriched, in)
		p.mu.Unlock()
		if err := fail("enrich", in.OccurrenceID); err != nil {
			return nil, err
		}
		return map[string]any{"unit_id": in.UnitID, "metadata_state": "enriched_from_retained_generation"}, nil
	}, activity.RegisterOptions{Name: EnrichUnitMetadataActivityName})
	receipt := func(in superindex.DuckDBContextRequest) superindex.DuckDBContextReceipt {
		return superindex.DuckDBContextReceipt{Status: "verified", GenerationKey: in.GenerationID, RecordCount: 7, SHA256: "d", DuckDBVersion: "2.0.0"}
	}
	env.RegisterActivityWithOptions(func(_ context.Context, in superindex.DuckDBContextRequest) (superindex.DuckDBContextReceipt, error) {
		p.record("duckdb_extract:"+in.Format, in.OccurrenceID)
		if err := fail("duckdb_extract", in.OccurrenceID); err != nil {
			return superindex.DuckDBContextReceipt{}, err
		}
		return receipt(in), nil
	}, activity.RegisterOptions{Name: DuckDBExtractActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in superindex.DuckDBContextRequest) (superindex.DuckDBContextReceipt, error) {
		p.record("duckdb_verify", in.OccurrenceID)
		return receipt(in), nil
	}, activity.RegisterOptions{Name: DuckDBVerifyActivity})
}

var nativeSMS = 41

func mixedPipeline() *pipeline {
	return &pipeline{
		members: []Member{member("sms"), member("chat"), member("photo"), member("report")},
		detect: map[string]Detection{
			"occ-sms":    {DetectedFormat: "smsbackuprestore_xml", Route: RouteSBV, NativeCount: &nativeSMS},
			"occ-chat":   {DetectedFormat: "chatgpt_official_json", Route: RouteDuckDB, Template: "chatgpt_json_array"},
			"occ-photo":  {DetectedFormat: "media_image", Route: RouteDeferred, Reason: "image bytes; the embedded-material Activity is not built yet"},
			"occ-report": {DetectedFormat: "pdf", Route: RouteNeedsParser, Reason: "document parser (Docling) is not routed here yet"},
		},
	}
}

func run(t *testing.T, p *pipeline, in ProcessRequest) (Progress, error, *testsuite.TestWorkflowEnvironment) {
	t.Helper()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterWorkflowWithOptions(MemberExtractWorkflow, workflowOptions(MemberExtractWorkflowName))
	p.register(env)
	env.ExecuteWorkflow(PackageProcessWorkflow, in)
	var out Progress
	if err := env.GetWorkflowError(); err != nil {
		return out, err, env
	}
	if err := env.GetWorkflowResult(&out); err != nil {
		t.Fatal(err)
	}
	return out, nil, env
}

// TestPackageProcessRoutesEveryMemberAndReportsVisibleStatuses runs one member down each route.
func TestPackageProcessRoutesEveryMemberAndReportsVisibleStatuses(t *testing.T) {
	p := mixedPipeline()
	out, err, _ := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	if out.PackageID != "pkg" || out.State != StateCompletedWithIssues || len(out.Members) != 4 {
		t.Fatalf("unexpected package result %+v", out)
	}
	byPath := map[string]MemberProgress{}
	for _, m := range out.Members {
		byPath[m.Path] = m
	}
	sms, chat, photo, report := byPath["export/sms"], byPath["export/chat"], byPath["export/photo"], byPath["export/report"]
	if sms.OccurrenceID != "occ-sms" || sms.VersionID != "ver-sms" {
		t.Fatalf("reader pins not carried into progress: %+v", sms)
	}
	if sms.Step != StepVerified || sms.Route != RouteSBV || sms.DetectedFormat != "smsbackuprestore_xml" || sms.RecordCount == nil || *sms.RecordCount != 40 || sms.GenerationID == "" || sms.B2Version != "b2-sms" || sms.NativeCount == nil || *sms.NativeCount != 41 {
		t.Fatalf("sbv member: %+v", sms)
	}
	if chat.NativeCount != nil {
		t.Fatalf("a format with no declared count must omit native_count: %+v", chat)
	}
	if chat.Step != StepVerified || chat.Route != RouteDuckDB || chat.RecordCount == nil || *chat.RecordCount != 7 || chat.Error != "" {
		t.Fatalf("duckdb member: %+v", chat)
	}
	if photo.Step != StepDeferred || photo.Route != RouteDeferred || photo.RecordCount != nil || photo.Error == "" {
		t.Fatalf("deferred member must stay visible, never faked: %+v", photo)
	}
	if report.Step != StepNeedsParser || report.Route != RouteNeedsParser || report.Error == "" {
		t.Fatalf("needs_parser member: %+v", report)
	}
	for _, call := range p.calls {
		if call == "duckdb_extract:chatgpt_json_array:occ-photo" || call == "duckdb_extract:chatgpt_json_array:occ-report" {
			t.Fatalf("a deferred or needs_parser member reached an extractor: %v", p.calls)
		}
	}
}

// TestPackageProcessAllVerifiedIsCompleted needs every member verified without a note.
func TestPackageProcessAllVerifiedIsCompleted(t *testing.T) {
	p := mixedPipeline()
	p.members = p.members[:2]
	out, err, _ := run(t, p, request())
	if err != nil || out.State != StateCompleted {
		t.Fatalf("state %v err %v: %+v", out.State, err, out)
	}
}

// TestPackageProcessPartialSBVDecodeKeepsTheNoteAndIsAnIssue keeps decode failures visible.
func TestPackageProcessPartialSBVDecodeKeepsTheNoteAndIsAnIssue(t *testing.T) {
	p := mixedPipeline()
	p.members = p.members[:1]
	p.sbvStatus = "partial"
	out, err, _ := run(t, p, request())
	if err != nil || out.State != StateCompletedWithIssues || out.Members[0].Step != StepVerified || out.Members[0].Error == "" {
		t.Fatalf("partial decode: %v %+v", err, out)
	}
}

// TestPackageProcessOneFailingMemberDoesNotStopTheRest records the failure and continues.
func TestPackageProcessOneFailingMemberDoesNotStopTheRest(t *testing.T) {
	p := mixedPipeline()
	p.failOn = map[string]string{"occ-chat": "duckdb_extract"}
	out, err, _ := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	for _, m := range out.Members {
		switch m.Path {
		case "export/chat":
			if m.Step != StepFailed || m.Error == "" {
				t.Fatalf("failing member: %+v", m)
			}
		case "export/sms":
			if m.Step != StepVerified {
				t.Fatalf("a failure stopped a sibling: %+v", m)
			}
		}
	}
	if out.State != StateCompletedWithIssues {
		t.Fatalf("state %s", out.State)
	}
}

// TestPackageProcessEveryMemberFailingIsFailed and a failed detection are failures, not skips.
func TestPackageProcessEveryMemberFailingIsFailed(t *testing.T) {
	p := mixedPipeline()
	p.members = p.members[:2]
	p.failOn = map[string]string{"occ-sms": DetectActivityName, "occ-chat": DetectActivityName}
	out, err, _ := run(t, p, request())
	if err != nil || out.State != StateFailed {
		t.Fatalf("state %s err %v", out.State, err)
	}
	for _, m := range out.Members {
		if m.Step != StepFailed || m.Error == "" {
			t.Fatalf("member %+v", m)
		}
	}
}

// TestPackageProcessRefusesBadInputAndEmptyPackages checks the two workflow-level failures.
func TestPackageProcessRefusesBadInputAndEmptyPackages(t *testing.T) {
	bad := request()
	bad.PackageID = ""
	if _, err, _ := run(t, mixedPipeline(), bad); err == nil {
		t.Fatal("a command without a package accepted")
	}
	empty := mixedPipeline()
	empty.members = nil
	if _, err, _ := run(t, empty, request()); err == nil {
		t.Fatal("an empty package completed")
	}
}

// TestPackageProgressQueryServesTheContractShape reads the progress query of the finished workflow.
func TestPackageProgressQueryServesTheContractShape(t *testing.T) {
	p := mixedPipeline()
	_, err, env := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	encoded, err := env.QueryWorkflow(ProgressQuery)
	if err != nil {
		t.Fatal(err)
	}
	var q Progress
	if err := encoded.Get(&q); err != nil || q.State != StateCompletedWithIssues || len(q.Members) != 4 {
		t.Fatalf("query: %v %+v", err, q)
	}
}

// TestMemberExtractReportsEveryStepToItsParent checks the live step signals on one member.
func TestMemberExtractReportsEveryStepToItsParent(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	p := mixedPipeline()
	p.register(env)
	var mu sync.Mutex
	var steps []string
	env.OnSignalExternalWorkflow(mock.Anything, "parent-1", mock.Anything, MemberStepSignal, mock.Anything).Return(func(_, _, _, _ string, arg interface{}) error {
		mu.Lock()
		defer mu.Unlock()
		steps = append(steps, arg.(MemberUpdate).Step)
		return nil
	})
	env.ExecuteWorkflow(MemberExtractWorkflow, MemberRequest{Subject: "owner", MatterID: "matter", PackageID: "pkg", Index: 1, Member: member("chat"), ParentWorkflowID: "parent-1", ActivityTaskQueue: "superindex"})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	want := []string{StepDetecting, StepExtracting, StepVerifying, StepVerified}
	if len(steps) != len(want) {
		t.Fatalf("steps %v, want %v", steps, want)
	}
	for i := range want {
		if steps[i] != want[i] {
			t.Fatalf("steps %v, want %v", steps, want)
		}
	}
}

// TestParentProgressIsLiveWhileAMemberRuns reads the parent's query from inside a running member Activity.
func TestParentProgressIsLiveWhileAMemberRuns(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterWorkflowWithOptions(MemberExtractWorkflow, workflowOptions(MemberExtractWorkflowName))
	p := mixedPipeline()
	p.members = p.members[1:2]
	p.register(env)
	var seen Progress
	env.SetOnActivityStartedListener(func(info *activity.Info, _ context.Context, _ converter.EncodedValues) {
		if info.ActivityType.Name != DuckDBVerifyActivity {
			return
		}
		encoded, err := env.QueryWorkflow(ProgressQuery)
		if err == nil {
			_ = encoded.Get(&seen)
		}
	})
	env.ExecuteWorkflow(PackageProcessWorkflow, request())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if seen.State != StateRunning || len(seen.Members) != 1 || seen.Members[0].Step != StepVerifying || seen.Members[0].DetectedFormat != "chatgpt_official_json" || seen.Members[0].Route != RouteDuckDB {
		t.Fatalf("live progress while verifying: %+v", seen)
	}
}

// containerPipeline resolves a package marked in a container: five unregistered members, one per kind of outcome.
func containerPipeline() *pipeline {
	return &pipeline{
		members: []Member{containerMember("sms"), containerMember("chat"), containerMember("photo"), containerMember("report"), containerMember("notes")},
		detect: map[string]Detection{
			"path:export/sms":    {DetectedFormat: "smsbackuprestore_xml", Route: RouteSBV, NativeCount: &nativeSMS},
			"path:export/chat":   {DetectedFormat: "chatgpt_official_json", Route: RouteDuckDB, Template: "chatgpt_json_array"},
			"path:export/photo":  {DetectedFormat: "media_image", Route: RouteDeferred, Reason: "image bytes; the embedded-material Activity is not built yet"},
			"path:export/report": {DetectedFormat: "pdf", Route: RouteNeedsParser, Reason: "document parser (Docling) is not routed here yet"},
			"path:export/notes":  {DetectedFormat: "text", Route: RouteDuckDB, Template: "plain_text_document"},
		},
	}
}

// TestContainerMembersAreDetectedThenRegisteredThenExtracted runs unregistered container members end to end: each is
// detected from its pins, registered with the kind its format implies, then extracted with the registered IDs.
func TestContainerMembersAreDetectedThenRegisteredThenExtracted(t *testing.T) {
	p := containerPipeline()
	out, err, _ := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	if out.State != StateCompletedWithIssues || len(out.Members) != 5 {
		t.Fatalf("unexpected package result %+v", out)
	}
	byPath := map[string]MemberProgress{}
	for _, m := range out.Members {
		byPath[m.Path] = m
	}
	for path, m := range byPath {
		if m.OccurrenceID != "occ:"+path || m.VersionID != m.B2Version || m.B2Version == "" {
			t.Fatalf("reader pins missing for a container member: %+v", m)
		}
	}
	sms, chat, photo, report, notes := byPath["export/sms"], byPath["export/chat"], byPath["export/photo"], byPath["export/report"], byPath["export/notes"]
	if sms.Step != StepVerified || sms.Route != RouteSBV || sms.RecordCount == nil || *sms.RecordCount != 40 {
		t.Fatalf("SMS must reach SBV once its derived kind is human_messaging, not needs_parser: %+v", sms)
	}
	if chat.Step != StepVerified || chat.Route != RouteDuckDB || notes.Step != StepVerified || notes.Route != RouteDuckDB {
		t.Fatalf("duckdb members: %+v %+v", chat, notes)
	}
	if photo.Step != StepDeferred || photo.Error == "" || report.Step != StepNeedsParser || report.Error == "" {
		t.Fatalf("deferred and needs_parser members must keep their visible status: %+v %+v", photo, report)
	}
	want := map[string]string{"export/sms": "human_messaging", "export/chat": "ai_conversation", "export/photo": "image", "export/report": "document", "export/notes": "document"}
	if len(p.registered) != len(want) {
		t.Fatalf("every member, including deferred and needs_parser ones, must be registered: %v", p.registered)
	}
	for path, kind := range want {
		got := p.registered[path]
		member := byPath[path]
		if got.SourceKind != kind || got.B2Version != member.B2Version || got.SourceRef != "b2://bucket/"+path || got.ByteLength == 0 || got.PackageID != "pkg" || got.Subject != "owner" || got.MatterID != "matter" {
			t.Fatalf("registration of %s: %+v", path, got)
		}
	}
	for _, d := range p.detected {
		if d.OccurrenceID != "" || d.VersionID != "" || d.SourceRef == "" || d.ProviderVersionID == "" || d.ByteLength == 0 {
			t.Fatalf("a container member must be detected through its pins, not a registered source: %+v", d)
		}
	}
	order := map[string]int{}
	for i, call := range p.calls {
		order[call] = i
	}
	detect, register, extract := order[DetectActivityName+":path:export/sms"], order["register:path:export/sms"], order["sbv_extract:occ:export/sms"]
	if _, ok := order["sbv_extract:occ:export/sms"]; !ok || !(detect < register && register < extract) {
		t.Fatalf("expected detect, then register, then extract for the SMS member: %v", p.calls)
	}
	for _, call := range p.calls {
		if call == "sbv_extract:occ:export/report" || call == "duckdb_extract:occ:export/photo" {
			t.Fatalf("a deferred or needs_parser member reached an extractor: %v", p.calls)
		}
	}
}

// TestContainerMemberRegistrationFailureIsAVisibleFailureAndNothingIsExtracted records the failure on the member.
func TestContainerMemberRegistrationFailureIsAVisibleFailureAndNothingIsExtracted(t *testing.T) {
	p := containerPipeline()
	p.members = p.members[:2]
	p.failOn = map[string]string{"path:export/sms": "register"}
	out, err, _ := run(t, p, request())
	if err != nil {
		t.Fatal(err)
	}
	for _, m := range out.Members {
		switch m.Path {
		case "export/sms":
			if m.Step != StepFailed || m.Error == "" || m.OccurrenceID != "" {
				t.Fatalf("registration failure: %+v", m)
			}
		case "export/chat":
			if m.Step != StepVerified {
				t.Fatalf("a failure stopped a sibling: %+v", m)
			}
		}
	}
	for _, call := range p.calls {
		if call == "sbv_extract:occ:export/sms" {
			t.Fatalf("an unregistered member was extracted: %v", p.calls)
		}
	}
}

// TestRegisteredMembersSkipRegistration keeps the direct-unit path unchanged: no register Activity is called.
func TestRegisteredMembersSkipRegistration(t *testing.T) {
	p := mixedPipeline()
	if _, err, _ := run(t, p, request()); err != nil {
		t.Fatal(err)
	}
	if len(p.registered) != 0 {
		t.Fatalf("a registered member was registered again: %v", p.registered)
	}
	for _, d := range p.detected {
		if d.OccurrenceID == "" {
			t.Fatalf("a registered member lost its pins: %+v", d)
		}
	}
}

// TestGenerationIDIsDeterministicPerMemberAndParser pins the retry-safe identity.
func TestGenerationIDIsDeterministicPerMemberAndParser(t *testing.T) {
	a := GenerationID("p", "o", "v", "duckdb:csv")
	if a != GenerationID("p", "o", "v", "duckdb:csv") || a == GenerationID("p", "o", "v", "duckdb:ndjson") || a == GenerationID("p", "o2", "v", "duckdb:csv") {
		t.Fatal("generation identity is not a function of package, member and parser")
	}
	if len(a) != 64 {
		t.Fatalf("expected a hex SHA-256, got %q", a)
	}
}
