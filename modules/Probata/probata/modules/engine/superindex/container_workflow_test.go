package superindex

import (
	"context"
	"encoding/json"
	"errors"
	"testing"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/converter"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

func containerCommand() ContainerCommand {
	return ContainerCommand{Kind: ContainerKindContainer, Subject: "owner", MatterID: "m", RequestKey: "k",
		ContainerID: "c1", Root: "b2-vault", Path: "Exports/FB.zip", Base: "Exports/FB", PathKind: "archive", Label: "FB"}
}

func packageCommand() ContainerCommand {
	c := containerCommand()
	c.Kind, c.PackageID, c.PackageName = ContainerKindPackage, "p1", "Chats"
	c.Members = json.RawMessage(`[{"path":"Exports/FB/"}]`)
	return c
}

type containerStubs struct {
	order     []string
	inputs    map[string]containerStepInput
	archive   interface{}
	manifest  map[string]interface{}
	failOn    string
	failError error
}

// register installs stand-ins for the Python Activities and records the order and inputs they receive.
func (s *containerStubs) register(env *testsuite.TestWorkflowEnvironment) {
	s.inputs = map[string]containerStepInput{}
	stub := func(name string, result func() map[string]interface{}) {
		env.RegisterActivityWithOptions(func(_ context.Context, in containerStepInput) (map[string]interface{}, error) {
			s.order = append(s.order, name)
			s.inputs[name] = in
			if s.failOn == name {
				return nil, s.failError
			}
			return result(), nil
		}, activity.RegisterOptions{Name: name})
	}
	stub(containerMembersActivity, func() map[string]interface{} {
		return map[string]interface{}{"target_revision": 1, "archive": s.archive, "member_count": 3, "detail": "3 members pinned"}
	})
	stub(containerInventoryActivity, func() map[string]interface{} {
		return map[string]interface{}{"entries": 3, "detail": "3 entries, 1 matched, 2 mismatches"}
	})
	stub(containerManifestActivity, func() map[string]interface{} { return s.manifest })
	stub(containerMarkActivity, func() map[string]interface{} {
		return map[string]interface{}{"revision": 1, "detail": "revision 1 recorded"}
	})
	stub(packageMembersActivity, func() map[string]interface{} {
		return map[string]interface{}{"member_count": 7, "detail": "7 members referenced"}
	})
	stub(packageMarkActivity, func() map[string]interface{} {
		return map[string]interface{}{"revision": 1, "detail": "package recorded"}
	})
}

func runContainer(t *testing.T, command ContainerCommand, s *containerStubs) (ContainerProgress, error) {
	t.Helper()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	s.register(env)
	env.ExecuteWorkflow(ContainerWorkflow, command)
	var out ContainerProgress
	if err := env.GetWorkflowError(); err != nil {
		return out, err
	}
	if err := env.GetWorkflowResult(&out); err != nil {
		t.Fatal(err)
	}
	return out, nil
}

func stepStates(p ContainerProgress) map[string]string {
	out := map[string]string{}
	for _, s := range p.Steps {
		out[s.Name] = s.State
	}
	return out
}

// TestContainerWithArchiveRunsEveryStepInOrderAndPassesResultsForward pins the inventory -> manifest -> mark order.
func TestContainerWithArchiveRunsEveryStepInOrderAndPassesResultsForward(t *testing.T) {
	s := &containerStubs{archive: map[string]interface{}{"key": "Exports/FB.zip"}, manifest: map[string]interface{}{"status": "written", "path": "Exports/FB.propria.json", "detail": "written as B2 version v2"}}
	out, err := runContainer(t, containerCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	want := []string{containerMembersActivity, containerInventoryActivity, containerManifestActivity, containerMarkActivity}
	if len(s.order) != 4 || s.order[0] != want[0] || s.order[1] != want[1] || s.order[2] != want[2] || s.order[3] != want[3] {
		t.Fatalf("order %v, want %v", s.order, want)
	}
	if out.State != ContainerStateCompleted || out.ContainerID != "c1" {
		t.Fatalf("unexpected result %+v", out)
	}
	for _, step := range out.Steps {
		if step.State != ContainerStepCompleted || step.Detail == "" {
			t.Fatalf("step not completed with detail: %+v", step)
		}
	}
	mark := s.inputs[containerMarkActivity]
	if mark.Manifest["status"] != "written" || mark.Members["member_count"] != float64(3) || mark.Inventory["entries"] != float64(3) {
		t.Fatalf("mark did not receive earlier results: %+v", mark)
	}
	if mark.MarkedAt == "" || mark.WorkflowID == "" || mark.Command.Base != "Exports/FB" {
		t.Fatalf("mark input incomplete: %+v", mark)
	}
	if string(mustJSON(t, s.inputs[containerMembersActivity].Command)) != string(mustJSON(t, containerCommand())) {
		t.Fatal("command must reach the first Activity unchanged")
	}
}

func mustJSON(t *testing.T, v interface{}) []byte {
	t.Helper()
	b, err := json.Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

// TestFolderWithoutArchiveSkipsInventory records the skip explicitly.
func TestFolderWithoutArchiveSkipsInventory(t *testing.T) {
	s := &containerStubs{manifest: map[string]interface{}{"status": "written"}}
	out, err := runContainer(t, containerCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	if got := stepStates(out)["archive_inventory"]; got != ContainerStepSkipped {
		t.Fatalf("inventory state %s, want skipped", got)
	}
	for _, name := range s.order {
		if name == containerInventoryActivity {
			t.Fatal("inventory Activity must not run without an archive")
		}
	}
}

// TestMissingWriteCredentialIsABlockedStepThatStillRecordsTheMark: loud, not silent, not a failure.
func TestMissingWriteCredentialIsABlockedStepThatStillRecordsTheMark(t *testing.T) {
	detail := "manifest write credential not configured"
	s := &containerStubs{archive: map[string]interface{}{"key": "k"}, manifest: map[string]interface{}{"status": "credential_missing", "detail": detail}}
	out, err := runContainer(t, containerCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	states := stepStates(out)
	if states["write_manifest"] != ContainerStepBlocked || states["mark_catalog"] != ContainerStepCompleted {
		t.Fatalf("states %v", states)
	}
	if out.State != ContainerStateCompletedWithWarning {
		t.Fatalf("state %s", out.State)
	}
	for _, step := range out.Steps {
		if step.Name == "write_manifest" && step.Detail != detail {
			t.Fatalf("blocked step must carry the reason, got %q", step.Detail)
		}
	}
	if s.inputs[containerMarkActivity].Manifest["status"] != "credential_missing" {
		t.Fatal("the mark must record that the manifest is pending the credential")
	}
}

// TestRefusedManifestIsAFailedStepButTheRunStillMarks keeps the owner's selection.
func TestRefusedManifestIsAFailedStepButTheRunStillMarks(t *testing.T) {
	s := &containerStubs{manifest: map[string]interface{}{"status": "failed", "detail": "exists and is not a Propria manifest"}}
	out, err := runContainer(t, containerCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	if stepStates(out)["write_manifest"] != ContainerStepFailed || out.State != ContainerStateCompletedWithWarning {
		t.Fatalf("unexpected %+v", out)
	}
}

// TestActivityFailureStopsLaterStepsAndFailsTheRun records the failed step and runs nothing after it.
func TestActivityFailureStopsLaterStepsAndFailsTheRun(t *testing.T) {
	s := &containerStubs{archive: map[string]interface{}{"key": "k"}, manifest: map[string]interface{}{"status": "written"},
		failOn: containerInventoryActivity, failError: temporal.NewNonRetryableApplicationError("archive read failed", "x", errors.New("boom"))}
	_, err := runContainer(t, containerCommand(), s)
	if err == nil {
		t.Fatal("expected the workflow to fail")
	}
	for _, name := range s.order {
		if name == containerManifestActivity || name == containerMarkActivity {
			t.Fatalf("%s ran after a failed step", name)
		}
	}
}

// TestPackageRunsResolveManifestMark uses the package Activities and never the container ones.
func TestPackageRunsResolveManifestMark(t *testing.T) {
	s := &containerStubs{manifest: map[string]interface{}{"status": "written", "path": "Exports/FB.packages/Chats.propria.json"}}
	out, err := runContainer(t, packageCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	want := []string{packageMembersActivity, containerManifestActivity, packageMarkActivity}
	if len(s.order) != 3 || s.order[0] != want[0] || s.order[1] != want[1] || s.order[2] != want[2] {
		t.Fatalf("order %v, want %v", s.order, want)
	}
	if out.PackageID != "p1" || out.State != ContainerStateCompleted || len(out.Steps) != 3 {
		t.Fatalf("unexpected %+v", out)
	}
	if s.inputs[packageMarkActivity].Members["member_count"] != float64(7) || s.inputs[packageMarkActivity].Manifest["status"] != "written" {
		t.Fatalf("package mark input: %+v", s.inputs[packageMarkActivity])
	}
	if string(s.inputs[packageMembersActivity].Command.Members) != `[{"path":"Exports/FB/"}]` {
		t.Fatal("member selectors must reach the Activity untouched")
	}
}

func packageManifestCommand() ContainerCommand {
	c := packageCommand()
	c.Kind, c.Members = ContainerKindPackageManifest, nil
	return c
}

// TestPackageManifestRepublishWritesAndMarksWithoutResolvingMembers keeps the pinned members: no resolve step runs.
func TestPackageManifestRepublishWritesAndMarksWithoutResolvingMembers(t *testing.T) {
	s := &containerStubs{manifest: map[string]interface{}{"status": "written", "path": "Exports/FB.packages/Chats.propria.json"}}
	out, err := runContainer(t, packageManifestCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	if len(s.order) != 2 || s.order[0] != containerManifestActivity || s.order[1] != packageMarkActivity {
		t.Fatalf("order %v, want manifest then package mark", s.order)
	}
	if out.PackageID != "p1" || out.State != ContainerStateCompleted || len(out.Steps) != 2 ||
		out.Steps[0].Name != "write_manifest" || out.Steps[1].Name != "mark_catalog" {
		t.Fatalf("unexpected %+v", out)
	}
	if s.inputs[containerManifestActivity].Members != nil || s.inputs[packageMarkActivity].Manifest["status"] != "written" {
		t.Fatalf("republish inputs: %+v", s.inputs)
	}
}

// TestPackageManifestRepublishStillWarnsWhenTheCredentialIsMissing keeps the blocked step loud.
func TestPackageManifestRepublishStillWarnsWhenTheCredentialIsMissing(t *testing.T) {
	s := &containerStubs{manifest: map[string]interface{}{"status": "credential_missing", "detail": "set INTAKE_MANIFEST_WRITE_CREDENTIALS"}}
	out, err := runContainer(t, packageManifestCommand(), s)
	if err != nil {
		t.Fatal(err)
	}
	if out.State != ContainerStateCompletedWithWarning || stepStates(out)["write_manifest"] != ContainerStepBlocked {
		t.Fatalf("unexpected %+v", out)
	}
}

// TestInvalidCommandsFailBeforeAnyActivity covers the guards.
func TestInvalidCommandsFailBeforeAnyActivity(t *testing.T) {
	bad := map[string]func(*ContainerCommand){
		"blank subject":   func(c *ContainerCommand) { c.Subject = " " },
		"blank container": func(c *ContainerCommand) { c.ContainerID = "" },
		"bad kind":        func(c *ContainerCommand) { c.Kind = "dataset" },
		"bad path kind":   func(c *ContainerCommand) { c.PathKind = "file" },
	}
	for name, mutate := range bad {
		command := containerCommand()
		mutate(&command)
		s := &containerStubs{manifest: map[string]interface{}{"status": "written"}}
		if _, err := runContainer(t, command, s); err == nil || len(s.order) != 0 {
			t.Fatalf("%s: err=%v ran=%v", name, err, s.order)
		}
	}
	noMembers := packageCommand()
	noMembers.Members = nil
	s := &containerStubs{}
	if _, err := runContainer(t, noMembers, s); err == nil || len(s.order) != 0 {
		t.Fatalf("package without selectors: err=%v ran=%v", err, s.order)
	}
	withSelectors := packageManifestCommand()
	withSelectors.Members = json.RawMessage(`[{"path":"Exports/FB/"}]`)
	s = &containerStubs{}
	if _, err := runContainer(t, withSelectors, s); err == nil || len(s.order) != 0 {
		t.Fatalf("republish with selectors: err=%v ran=%v", err, s.order)
	}
}

// TestProgressQueryServesLiveSteps reads the query while the manifest step is still running.
func TestProgressQueryServesLiveSteps(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	s := &containerStubs{archive: map[string]interface{}{"key": "k"}, manifest: map[string]interface{}{"status": "written"}}
	s.register(env)
	var seen ContainerProgress
	env.SetOnActivityStartedListener(func(info *activity.Info, _ context.Context, _ converter.EncodedValues) {
		if info.ActivityType.Name != containerMarkActivity {
			return
		}
		value, err := env.QueryWorkflow(ContainerProgressQuery)
		if err != nil {
			t.Error(err)
			return
		}
		if err := value.Get(&seen); err != nil {
			t.Error(err)
		}
	})
	env.ExecuteWorkflow(ContainerWorkflow, containerCommand())
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	states := stepStates(seen)
	if seen.State != ContainerStateRunning || states["write_manifest"] != ContainerStepCompleted || states["mark_catalog"] != ContainerStepRunning {
		t.Fatalf("live progress %+v", seen)
	}
}
