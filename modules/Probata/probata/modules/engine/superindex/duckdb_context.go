package superindex

import (
	"fmt"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
	"time"
)

// DuckDBContextRequest selects the existing extraction format and exact original refs.
// Inputs: trusted actor/source selection and explicit generation. Output: Activity refs;
// effects: none. Choose dedicated DuckDB ELT, preserving the existing parser templates.
type DuckDBContextRequest struct {
	SynapseRequest
	Format string `json:"format"`
}

// DuckDBContextReceipt identifies native rows independently reopened from hosted SurrealDB.
// Inputs: actual database readback. Output: bounded generation/count/digest reference.
// Effects: none; never interpret it as evidence promotion or full parser migration.
type DuckDBContextReceipt struct {
	Status        string `json:"status"`
	GenerationKey string `json:"generation_key"`
	RecordCount   int    `json:"record_count"`
	SHA256        string `json:"sha256"`
	DuckDBVersion string `json:"duckdb_version"`
}

// DuckDBContextWorkflow runs dedicated extraction then independent Surreal verification.
// Inputs: exact original refs and retained format. Outputs: verified native-row receipt.
// Effects: two existing-worker Activities; no PG execution, sidecars or parser rewrite.
func DuckDBContextWorkflow(ctx workflow.Context, in DuckDBContextRequest) (DuckDBContextReceipt, error) {
	var empty, published, verified DuckDBContextReceipt
	if in.Mode != "LIVE" || in.Subject == "" || in.MatterID == "" || in.UnitID == "" || in.OccurrenceID == "" || in.VersionID == "" || in.GenerationID == "" || in.Format == "" {
		return empty, temporal.NewNonRetryableApplicationError("Exact LIVE extraction selection required", "DuckDBSelection", nil)
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{TaskQueue: TaskQueue, StartToCloseTimeout: 5 * time.Minute, ScheduleToCloseTimeout: 12 * time.Minute, RetryPolicy: &temporal.RetryPolicy{InitialInterval: time.Second, MaximumInterval: 10 * time.Second, MaximumAttempts: 3}})
	if err := workflow.ExecuteActivity(ctx, "duckdb_extract_context_activity", in).Get(ctx, &published); err != nil {
		return empty, err
	}
	if err := workflow.ExecuteActivity(ctx, "duckdb_verify_context_activity", in).Get(ctx, &verified); err != nil {
		return empty, err
	}
	if published != verified || verified.Status != "verified" || verified.DuckDBVersion != "2.0.0" {
		return empty, fmt.Errorf("dedicated extraction/Surreal readback differs")
	}
	return verified, nil
}
