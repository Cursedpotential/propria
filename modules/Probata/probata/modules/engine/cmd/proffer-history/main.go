package main

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"strings"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"go.temporal.io/sdk/client"

	"github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
	"github.com/Cursedpotential/probata/engine/temporal"
)

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 16*time.Second)
	defer cancel()
	if err := run(ctx, os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(ctx context.Context, args []string) error {
	if len(args) != 1 {
		return errors.New("expected one import history request")
	}
	path, err := url.ParseRequestURI(args[0])
	const operations = "/reference-import/operations"
	if err != nil || (path.Path != operations && !strings.HasPrefix(path.Path, operations+"/") &&
		!strings.HasPrefix(path.Path, "/reference-import/batches/")) {
		return errors.New("invalid import history request")
	}
	secret, err := os.ReadFile(os.Getenv("PLATFORM_DATABASE_URL_FILE"))
	if err != nil {
		return errors.New("could not read the Platform database credential")
	}
	dsn := strings.TrimSpace(string(secret))
	db, err := pgxpool.New(ctx, dsn)
	if err != nil {
		return errors.New("could not open the Platform database")
	}
	defer db.Close()
	store, err := postgres.NewProfferPreviewStore(db, nil)
	if err != nil {
		return err
	}
	address := os.Getenv("TEMPORAL_ADDRESS")
	if address == "" {
		return errors.New("Temporal address is not configured")
	}
	tc, err := client.NewLazyClient(client.Options{
		HostPort:  address,
		Namespace: os.Getenv("TEMPORAL_NAMESPACE"),
		Logger:    quietLogger{},
	})
	if err != nil {
		return errors.New("could not connect to Temporal")
	}
	defer tc.Close()
	queue := os.Getenv("TEMPORAL_TASK_QUEUE")
	workflow, err := temporal.NewWorkflowStarter(tc, queue)
	if err != nil {
		return err
	}
	batch, err := temporal.NewBatchStarter(tc, queue)
	if err != nil {
		return err
	}
	key := sha256.Sum256([]byte("proffer-history-cursor-v1\x00" + dsn))
	handler, err := runtimeapi.NewImportHistoryHandler(workflow, store, batch, key[:])
	if err != nil {
		return err
	}
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, path.String(), nil).WithContext(ctx))
	return json.NewEncoder(os.Stdout).Encode(struct {
		Status  int             `json:"status"`
		Payload json.RawMessage `json:"payload"`
	}{recorder.Code, recorder.Body.Bytes()})
}

// The adapter reserves stdout for its single JSON response.
type quietLogger struct{}

func (quietLogger) Debug(string, ...interface{}) {}
func (quietLogger) Info(string, ...interface{})  {}
func (quietLogger) Warn(string, ...interface{})  {}
func (quietLogger) Error(string, ...interface{}) {}
