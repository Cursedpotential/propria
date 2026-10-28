// Command pivot-workspace-proof composes the real placement API and workers in a bounded retained fixture.
// Inputs: explicit fixture-only DSN, roots, credentials and queues. Outputs: loopback API and durable receipts.
// Effects: fixture catalog/provider/workspace operations only; this command never applies DDL or changes production registration.
package main

import (
	"context"
	"errors"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"github.com/Cursedpotential/probata/engine/sourceplacementconfig"
	"github.com/Cursedpotential/probata/engine/superindex"
	"github.com/jackc/pgx/v5/pgxpool"
	enums "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

const queue = "pivot-surrealfs-proof-20261028-689b-go"
const privateRoot = "/data/probata/secrets/workspace-placement-test-20261028/"

// main starts only this command's bounded workers/listener and preserves all fixture state on exit.
// Inputs: explicit fixture environment. Outputs: sanitized readiness/error. Effects: owned processes only.
func main() {
	var err error
	if len(os.Args) == 2 && os.Args[1] == "seed" {
		err = seed()
	} else if len(os.Args) == 1 {
		err = run()
	} else {
		err = errors.New("unknown fixture action")
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "fixture harness failed; retained state requires review")
		os.Exit(1)
	}
}

// run refuses production coordinates before opening any client or listener.
// Inputs: fixture configuration. Outputs: bounded serve completion. Effects: real configured service calls.
// Choose for isolated integration proof; deployment still uses the parent-owned consolidated starter/worker.
func run() error {
	if os.Getenv("SOURCE_PLACEMENT_DATABASE_URL_FILE") != privateRoot+"writer-dsn" ||
		os.Getenv("SOURCE_PLACEMENT_BUCKET") != "salem-data" ||
		os.Getenv("SOURCE_PLACEMENT_PREFIX") != "validation/propria-pivot-20261028/SourceCorpus" ||
		os.Getenv("SOURCE_OBJECT_DIR") != "/var/tmp/propria-pivot-20261028/coexistence/uploads" ||
		os.Getenv("SOURCE_PLACEMENT_SCRATCH_ROOT") != "/var/tmp/propria-pivot-20261028/coexistence/scratch" ||
		os.Getenv("TEMPORAL_ADDRESS") != "100.91.190.107:7233" ||
		os.Getenv("SOURCE_PLACEMENT_MAX_BYTES") != "1048576" {
		return errors.New("fixture coordinates required")
	}
	raw, err := os.ReadFile(privateRoot + "writer-dsn")
	if err != nil {
		return err
	}
	cfg, err := pgxpool.ParseConfig(strings.TrimSpace(string(raw)))
	if err != nil || cfg.ConnConfig.Database != "probata_placement_test_20261011_01a12983" || cfg.ConnConfig.User != "placement_fixture_writer_20261028" {
		return errors.New("fixture principal required")
	}
	key, err := os.ReadFile(privateRoot + "fixture-acquisition-key")
	if err != nil || len(key) != 32 {
		return errors.New("fixture key required")
	}
	ctx, cancel := signal.NotifyContext(context.Background(), syscall.SIGTERM, syscall.SIGINT)
	defer cancel()
	ctx, deadline := context.WithTimeout(ctx, 15*time.Minute)
	defer deadline()
	service, closeService, err := sourceplacementconfig.ConfigureSourcePlacement(ctx)
	if err != nil || service == nil {
		return errors.New("fixture service unavailable")
	}
	defer closeService()
	temporal, err := client.DialContext(ctx, client.Options{HostPort: os.Getenv("TEMPORAL_ADDRESS"), Namespace: "default"})
	if err != nil {
		return err
	}
	defer temporal.Close()
	w := worker.New(temporal, queue, worker.Options{MaxConcurrentActivityExecutionSize: 2, MaxConcurrentWorkflowTaskExecutionSize: 2})
	placement.Register(w, service)
	w.RegisterWorkflowWithOptions(superindex.PrepareUnitWorkspaceWorkflow, workflow.RegisterOptions{Name: superindex.WorkspaceWorkflowName})
	execute := func(ctx context.Context, id string) error {
		_, err := temporal.ExecuteWorkflow(ctx, client.StartWorkflowOptions{
			ID: "pivot-fixture-placement-" + id, TaskQueue: queue,
			WorkflowExecutionTimeout: 4 * time.Minute,
			WorkflowIDReusePolicy:    enums.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE_FAILED_ONLY,
			WorkflowIDConflictPolicy: enums.WORKFLOW_ID_CONFLICT_POLICY_USE_EXISTING,
		}, placement.WorkflowName, placement.OperationRef{OperationID: id})
		return err
	}
	h, err := runtimeapi.NewSourcePlacementHTTPHandler(service, privateRoot+"fixture-placement-token", key, execute)
	if err != nil {
		return err
	}
	listener, err := net.Listen("tcp", "100.91.190.107:18791")
	if err != nil {
		return errors.New("fixture port unavailable")
	}
	defer listener.Close()
	if err = w.Start(); err != nil {
		return err
	}
	defer w.Stop()
	server := &http.Server{Handler: h.Routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second, IdleTimeout: 30 * time.Second}
	result := make(chan error, 1)
	go func() { result <- server.Serve(listener) }()
	fmt.Println("fixture placement API ready on 100.91.190.107:18791; private queue active")
	select {
	case err = <-result:
	case <-ctx.Done():
		err = nil
	}
	shutdown, closeShutdown := context.WithTimeout(context.Background(), 10*time.Second)
	defer closeShutdown()
	_ = server.Shutdown(shutdown)
	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}
	return err
}
