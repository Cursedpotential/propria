// Run the existing SBV workflows only on the private file host.
package main

import (
	"context"
	"fmt"
	"github.com/Cursedpotential/probata/engine/smsraw"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"
	"log"
	"os"
	"strings"
	"time"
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
	w := worker.New(c, queue, worker.Options{MaxConcurrentActivityExecutionSize: 1, MaxConcurrentWorkflowTaskExecutionSize: 2})
	smsraw.RegisterVault(w, cfg)
	if err := w.Run(worker.InterruptCh()); err != nil {
		log.Fatal(err)
	}
}
