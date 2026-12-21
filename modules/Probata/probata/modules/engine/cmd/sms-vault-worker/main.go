// Run the existing SBV workflows only on the private file host.
package main

import (
	"context"
	"fmt"
	"log"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/smsraw"
	"github.com/Cursedpotential/probata/engine/sourcepreview"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

func setting(k string) string {
	v := strings.TrimSpace(os.Getenv(k))
	if v == "" {
		log.Fatal("missing ", k)
	}
	return v
}

func main() {
	password, err := os.ReadFile(setting("SMSRAW_SURREAL_PASSWORD_FILE"))
	if err != nil || len(password) == 0 {
		log.Fatal("missing analysis credential")
	}
	cfg := smsraw.Config{CacheRoot: setting("SMSRAW_CACHE_ROOT"), Surreal: rawcopy.Target{URL: setting("SMSRAW_SURREAL_URL"), Namespace: setting("SMSRAW_SURREAL_NS"), Database: setting("SMSRAW_SURREAL_DB"), User: setting("SMSRAW_SURREAL_USER"), Pass: strings.TrimSpace(string(password))}}
	for _, key := range []string{"TMPDIR", "SMSRAW_CACHE_ROOT", "PROPRIA_VAULT_JOURNAL"} {
		st, err := os.Stat(setting(key))
		if err != nil || !st.IsDir() {
			log.Fatal("missing worker mount for ", key)
		}
	}
	queue := setting("PROPRIA_VAULT_WORKER_QUEUE")
	c, err := client.Dial(client.Options{HostPort: setting("TEMPORAL_HOST_PORT"), Namespace: setting("TEMPORAL_NAMESPACE")})
	if err != nil {
		log.Fatal(err)
	}
	defer c.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()
	info, err := smsraw.CheckVault(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("Verified library", string(info))
	slots, err := strconv.Atoi(setting("PROPRIA_VAULT_ACTIVITY_SLOTS"))
	if err != nil || slots < 1 {
		log.Fatal("PROPRIA_VAULT_ACTIVITY_SLOTS must be a positive integer")
	}
	w := worker.New(c, queue, worker.Options{MaxConcurrentActivityExecutionSize: slots, MaxConcurrentWorkflowTaskExecutionSize: 2})
	closeSession := smsraw.RegisterVault(w, cfg)
	defer closeSession()
	if err := registerVaultMessenger(w); err != nil {
		log.Fatal(err)
	}
	if origin := strings.TrimSpace(os.Getenv("PROPRIA_FILESTASH_ORIGIN")); origin != "" {
		token, err := os.ReadFile(setting("PROPRIA_VAULT_WORKER_TOKEN_FILE"))
		if err != nil || strings.TrimSpace(string(token)) == "" {
			log.Fatal("missing vault worker token")
		}
		preview, err := sourcepreview.NewFileStashPreview(
			setting("PROPRIA_WORKER_PLATFORM_URL"), origin, strings.TrimSpace(string(token)),
			setting("FILESTASH_SEAFILE_S3_ACCESS_KEY_ID"), setting("FILESTASH_SEAFILE_S3_SECRET_ACCESS_KEY"),
		)
		if err != nil {
			log.Fatal(err)
		}
		w.RegisterWorkflowWithOptions(sourcepreview.Workflow, workflow.RegisterOptions{Name: sourcepreview.WorkflowName})
		w.RegisterActivityWithOptions(preview.Read, activity.RegisterOptions{Name: sourcepreview.ActivityName})
		w.RegisterWorkflowWithOptions(sourcepreview.HoldingsRangeWorkflow, workflow.RegisterOptions{Name: sourcepreview.HoldingsRangeWorkflowName})
		w.RegisterActivityWithOptions(preview.ReadHoldingsRange, activity.RegisterOptions{Name: sourcepreview.HoldingsRangeActivityName})
	}
	if err := w.Run(worker.InterruptCh()); err != nil {
		log.Fatal(err)
	}
}
