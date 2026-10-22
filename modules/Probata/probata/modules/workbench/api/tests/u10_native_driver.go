// U10 synthetic verification bridge to the retained native metadata writer.
// Inputs: one JSON envelope on stdin and a private isolated-database DSN file.
// Output: native receipt/error JSON. Effects: one existing writer transaction.
// Build inside the pinned engine module; this is not a production HTTP server.
package main

import (
 "context"
 "encoding/json"
 "errors"
 "fmt"
 "os"
 "strings"

 "github.com/Cursedpotential/probata/engine/postgres"
 "github.com/Cursedpotential/probata/engine/sourcemeta"
 "github.com/jackc/pgx/v5/pgxpool"
)

func main() {
 ctx := context.Background()
 raw, err := os.ReadFile(os.Getenv("U10_DSN_FILE"))
 if err != nil { panic("private test DSN unavailable") }
 pool, err := pgxpool.New(ctx, strings.TrimSpace(string(raw)))
 if err != nil { panic("test connection unavailable") }
 defer pool.Close()
 var database string
 if err = pool.QueryRow(ctx,"SELECT current_database()").Scan(&database); err != nil || !strings.HasPrefix(database,"wb_u10_20261021_") { panic("refusing non-U10 test database") }
 var input struct { Spec postgres.PackageReviewSpec `json:"spec"`; UID string `json:"uid"`; User string `json:"user"`; Key string `json:"key"` }
 if err = json.NewDecoder(os.Stdin).Decode(&input); err != nil { panic("invalid test request") }
 input.Spec.ActorSubjectUID, input.Spec.ActorUsername, input.Spec.IdempotencyKey = input.UID,input.User,input.Key
 store, err := postgres.NewSourceMetadataStore(pool)
 if err != nil { panic("test store unavailable") }
 receipt, err := store.PersistPackageReview(ctx,input.Spec)
 result := map[string]any{"status":201,"receipt":receipt}
 if err != nil {
  status := 500
  if errors.Is(err,sourcemeta.ErrStaleRevision) || errors.Is(err,sourcemeta.ErrIdempotencyConflict) { status = 409 }
  result = map[string]any{"status":status,"error":fmt.Sprint(err)}
 }
 _ = json.NewEncoder(os.Stdout).Encode(result)
}
