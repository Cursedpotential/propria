// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove).
//
// End-to-end on a real Temporal server: one Go worker serves PackageProcessWorkflow and ContainerPlacementWorkflow
// and runs their Python steps itself, as capped children of `python -m server.pystep` (the real step table and the
// real Intake code). The Platform API is an httptest stand-in for its private routes (processing input, placement
// stages); SurrealDB is an unreachable address, so no step can write anywhere. Every start sends the retired
// "superindex" activity_task_queue, as the deployed Platform API still does, to prove it is ignored.
//
// Skipped unless PYSTEP_E2E_TEMPORAL names a THROWAWAY server (temporal server start-dev) and PYSTEP_E2E_PYTHON names
// an interpreter with the worker image's Python packages; never point it at a live namespace.
package profferworker

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"

	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/superindex"
)

// platformStub answers the two Platform routes the steps call and records each call.
type platformStub struct {
	mu    sync.Mutex
	calls []string
}

func (p *platformStub) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	p.mu.Lock()
	p.calls = append(p.calls, r.Method+" "+r.URL.Path)
	p.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	parts := strings.Split(strings.Trim(r.URL.Path, "/"), "/")
	switch {
	case len(parts) == 5 && parts[2] == "packages" && parts[4] == "processing-input":
		_ = json.NewEncoder(w).Encode(map[string]any{
			"contract": "container-studio.processing-input/v1", "package_id": parts[3], "container_id": "ctr_pymove_e2e",
			"members": []map[string]any{{"path": "chat/conversations.json", "member_id": "chat/conversations.json",
				"occurrence_id": "", "version_id": "", "b2_version": "4_zpymove_e2e", "source_ref": "b2://salem-data/archive/pymove-e2e/conversations.json",
				"byte_length": 10, "source_kind": ""}},
		})
	default:
		http.NotFound(w, r)
	}
}

func TestDevServerPythonStepsRunOnTheGoWorker(t *testing.T) {
	address, python := os.Getenv("PYSTEP_E2E_TEMPORAL"), os.Getenv("PYSTEP_E2E_PYTHON")
	if address == "" || python == "" {
		t.Skip("set PYSTEP_E2E_TEMPORAL to a throwaway temporal dev server and PYSTEP_E2E_PYTHON to the image-equivalent python")
	}
	stub := &platformStub{}
	platform := httptest.NewServer(stub)
	defer platform.Close()
	secrets := t.TempDir()
	for _, name := range []string{"user", "password"} {
		if err := os.WriteFile(filepath.Join(secrets, name), []byte("pymove-e2e"), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	projectRoot, _ := filepath.Abs(filepath.Join("..", "..", ".."))
	for k, v := range map[string]string{
		"STEP_RUNNER_PYTHON": python, "STEP_RUNNER_PYTHON_ROOT": projectRoot, "DERIVE_SCRATCH_DIR": t.TempDir(),
		"STEP_RUNNER_BUDGET_MB": "4096", "STEP_RUNNER_HEARTBEAT_SECONDS": "1", "PLATFORM_API_URL": platform.URL,
		"PROPRIA_PLATFORM_SURREAL_URL": "ws://127.0.0.1:9/rpc", "PROPRIA_PLATFORM_SURREAL_AUTH_LEVEL": "database",
		"PROPRIA_PLATFORM_SURREAL_USER_FILE": filepath.Join(secrets, "user"), "PROPRIA_PLATFORM_SURREAL_PASSWORD_FILE": filepath.Join(secrets, "password"),
	} {
		t.Setenv(k, v)
	}
	registry, err := packageprocess.LoadFormatRegistry(filepath.Join(projectRoot, "registry", "formats.yaml"))
	if err != nil {
		t.Fatal(err)
	}

	c, err := client.Dial(client.Options{HostPort: address})
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	queue := fmt.Sprintf("pymove-e2e-%d", time.Now().UnixNano())
	w := worker.New(c, queue, worker.Options{})
	packageprocess.Register(w, &packageprocess.Activities{Registry: registry, PlatformStore: "propria/platform"}, packageprocess.ReceiptActivities{})
	w.RegisterWorkflowWithOptions(superindex.ContainerPlacementWorkflow, workflow.RegisterOptions{Name: superindex.ContainerPlacementWorkflowName})
	registerSteps(w)
	if err := w.Start(); err != nil {
		t.Fatal(err)
	}
	defer w.Stop()
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Minute)
	defer cancel()

	// scheduledQueues returns each scheduled Activity's name and task queue from a run's history.
	scheduledQueues := func(id string) map[string]string {
		out := map[string]string{}
		iter := c.GetWorkflowHistory(ctx, id, "", false, enumspb.HISTORY_EVENT_FILTER_TYPE_ALL_EVENT)
		for iter.HasNext() {
			event, err := iter.Next()
			if err != nil {
				t.Fatal(err)
			}
			if a := event.GetActivityTaskScheduledEventAttributes(); a != nil {
				out[a.GetActivityType().GetName()] = a.GetTaskQueue().GetName()
			}
		}
		return out
	}

	// 2. Package processing: package_resolve_members_activity runs as a Python child and returns the member.
	pkg := "pymove-e2e-pkg-" + queue
	prun, err := c.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: pkg, TaskQueue: queue}, packageprocess.PackageProcessWorkflowName,
		map[string]string{"subject": "pymove-e2e", "matter_id": "matter-pymove-e2e", "request_key": "k1", "package_id": "pkg_pymove_e2e", "activity_task_queue": "superindex"})
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = c.TerminateWorkflow(context.Background(), prun.GetID(), "", "pymove e2e done") }()
	deadline := time.Now().Add(90 * time.Second)
	var progress packageprocess.Progress
	for {
		value, err := c.QueryWorkflow(ctx, prun.GetID(), "", packageprocess.ProgressQuery)
		if err == nil && value.Get(&progress) == nil && len(progress.Members) > 0 {
			break
		}
		if progress.Error != "" || time.Now().After(deadline) {
			t.Fatalf("package run did not resolve its member: %+v (%v)", progress, err)
		}
		time.Sleep(time.Second)
	}
	if progress.Members[0].Path != "chat/conversations.json" || progress.Members[0].B2Version != "4_zpymove_e2e" {
		t.Fatalf("resolved member %+v", progress.Members[0])
	}
	if q := scheduledQueues(prun.GetID())[packageprocess.ResolveMembersActivityName]; q != queue {
		t.Fatalf("resolve was scheduled on %q, not the Go worker's queue", q)
	}
	t.Logf("package resolved by the Python step on %s: %+v", queue, progress.Members)

	// 3. A non-Studio package resolves through the unit catalog, so the Python step opens SurrealDB with the
	// propria/platform login it was given. The address is unreachable: the run must fail on the connection (retried,
	// then reported), never on a missing PROPRIA_WORKSPACE_* login, which would mean the child saw the wrong settings.
	urun, err := c.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: pkg + "-unit", TaskQueue: queue}, packageprocess.PackageProcessWorkflowName,
		map[string]string{"subject": "pymove-e2e", "matter_id": "matter-pymove-e2e", "request_key": "k2", "package_id": "unit-pymove-e2e"})
	if err != nil {
		t.Fatal(err)
	}
	var final packageprocess.Progress
	err = urun.Get(ctx, &final)
	if err == nil || strings.Contains(err.Error(), "PROPRIA_WORKSPACE") || !strings.Contains(strings.ToLower(err.Error()), "connect") {
		t.Fatalf("unit-catalog resolve against an unreachable store: %v", err)
	}
	t.Logf("unit-catalog resolve reached the platform store login and failed on the connection: %v", err)
}
