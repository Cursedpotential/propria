// Package georaw sequences the reference-only original-file to raw-row workflow.
// Original bytes, row payloads and parser cursors stay in their durable stores.
package georaw

import (
	"encoding/hex"
	"errors"
	"strconv"
	"strings"
)

const (
	ContractVersion  = "geo-raw-v1"
	WorkflowName     = "GeoRawFlattenWorkflow"
	WorkflowIDPrefix = "geo-raw-"
	ProgressQuery    = "progress"

	ResolveSourceActivity   = "geo_raw_resolve_source_activity"
	HashOriginalActivity    = "geo_raw_hash_original_activity"
	InspectSourceActivity   = "geo_raw_inspect_source_activity"
	ParseBatchActivity      = "geo_raw_parse_batch_activity"
	PersistBatchActivity    = "geo_raw_persist_batch_activity"
	VerifyBatchActivity     = "geo_raw_verify_batch_activity"
	CompleteReceiptActivity = "geo_raw_complete_receipt_activity"

	ModeInspect = "inspect"
	ModeIngest  = "ingest"
)

// Input selects one existing numeric receipt and its server-authorized command.
// Inputs: receipt, contract, explicit mode and durable command reference.
// Outputs: reference-only workflow input. Effects: none; no source adoption or payload.
type Input struct {
	IngestID        int64  `json:"ingest_id"`
	ContractVersion string `json:"contract_version"`
	Mode            string `json:"mode"`
	CommandRef      string `json:"command_ref"`
	// ActivityTaskQueue comes from trusted server configuration, never a browser override.
	ActivityTaskQueue string `json:"activity_task_queue"`
}

// WorkflowID returns the stable Temporal identity of a numeric receipt.
// Inputs: validated positive receipt number. Output: geo-raw-<number>. Effects: none.
func WorkflowID(ingestID int64) string {
	return WorkflowIDPrefix + strconv.FormatInt(ingestID, 10)
}

// Validate rejects an unbound or implicit processing command.
// Effects: none. Choose before scheduling any Activity or starting a workflow.
func (in Input) Validate() error {
	if in.IngestID <= 0 || in.ContractVersion != ContractVersion ||
		(in.Mode != ModeInspect && in.Mode != ModeIngest) || !boundedRef(in.CommandRef) {
		return errors.New("positive ingest_id, geo-raw-v1, explicit inspect/ingest mode and command_ref required")
	}
	if !boundedRef(in.ActivityTaskQueue) {
		return errors.New("activity_task_queue must be a bounded trusted server queue name")
	}
	return nil
}

func boundedRef(value string) bool {
	return value != "" && len(value) <= 2048 && strings.TrimSpace(value) == value &&
		!strings.ContainsAny(value, "\x00\r\n")
}

func sha256Hex(value string) bool {
	raw, err := hex.DecodeString(value)
	return err == nil && len(raw) == 32 && value == strings.ToLower(value)
}

// ActivityRequest carries an authorized receipt command and opaque fenced lease.
// Inputs never contain source JSON, row arrays, parser cursors or credentials.
// Python adapters validate actual Temporal workflow/run identity independently.
type ActivityRequest struct {
	Input
	LeaseRef string `json:"lease_ref"`
}

// BatchRef identifies one immutable B2 parser artifact without its row payload.
// Artifact identity and ingest/batch coordinates must be conserved on every retry.
type BatchRef struct {
	IngestID        int64  `json:"ingest_id"`
	BatchID         int64  `json:"batch_id"`
	ArtifactKey     string `json:"artifact_key"`
	ArtifactVersion string `json:"artifact_version"`
	ArtifactSHA256  string `json:"artifact_sha256"`
	RowCount        int64  `json:"row_count"`
	Done            bool   `json:"done"`
}

func (batch BatchRef) validate(ingestID int64) error {
	if batch.IngestID != ingestID || batch.BatchID <= 0 || batch.RowCount < 0 ||
		!boundedRef(batch.ArtifactKey) || !boundedRef(batch.ArtifactVersion) ||
		!sha256Hex(batch.ArtifactSHA256) {
		return errors.New("batch changed receipt identity or lacks immutable artifact pins")
	}
	return nil
}

// BatchRequest identifies one parse artifact for persistence or independent readback.
type BatchRequest struct {
	ActivityRequest
	Batch BatchRef `json:"batch"`
}

// ResolveResult reconstructs only durable verified progress and pending work.
// A pending batch has rows stored but its verified cursor has not advanced.
type ResolveResult struct {
	IngestID        int64     `json:"ingest_id"`
	ContractVersion string    `json:"contract_version"`
	Status          string    `json:"status"`
	LeaseRef        string    `json:"lease_ref"`
	PendingBatch    *BatchRef `json:"pending_batch"`
	Rows            int64     `json:"rows"`
	Batches         int64     `json:"batches"`
	ScannedBytes    int64     `json:"scanned_bytes"`
	SizeBytes       int64     `json:"size_bytes"`
	RowsTotal       *int64    `json:"rows_total,omitempty"`
	InspectionRef   string    `json:"inspection_ref,omitempty"`
}

// HashResult reports the complete logical original's digest and byte size.
// An already_hashed result still represents the same pinned source and receipt.
type HashResult struct {
	IngestID      int64  `json:"ingest_id"`
	SHA256        string `json:"sha256"`
	SizeBytes     int64  `json:"size_bytes"`
	AlreadyHashed bool   `json:"already_hashed"`
}

// InspectResult references a durable source shape/count inspection, never raw rows.
type InspectResult struct {
	IngestID      int64  `json:"ingest_id"`
	InspectionRef string `json:"inspection_ref"`
	Status        string `json:"status"`
	SizeBytes     int64  `json:"size_bytes"`
	RowsTotal     *int64 `json:"rows_total,omitempty"`
}

// ParseResult reports one bounded artifact or a durably established EOF.
type ParseResult struct {
	IngestID int64     `json:"ingest_id"`
	Batch    *BatchRef `json:"batch"`
	Done     bool      `json:"done"`
}

// PersistResult acknowledges pending rows/cursor without claiming verification.
type PersistResult struct {
	IngestID         int64    `json:"ingest_id"`
	Batch            BatchRef `json:"batch"`
	AlreadyPersisted bool     `json:"already_persisted"`
}

// VerifyResult is the independently read-back batch and committed cursor receipt.
// Counts refer only to verified raw rows. A null total remains unknown.
type VerifyResult struct {
	IngestID     int64  `json:"ingest_id"`
	BatchID      int64  `json:"batch_id"`
	Verified     bool   `json:"verified"`
	Done         bool   `json:"done"`
	Rows         int64  `json:"rows"`
	Batches      int64  `json:"batches"`
	ScannedBytes int64  `json:"scanned_bytes"`
	SizeBytes    int64  `json:"size_bytes"`
	RowsTotal    *int64 `json:"rows_total,omitempty"`
}

// CompleteRequest finalizes inspected, verified raw, or resumable failed state.
// It never authorizes a derived stage, source removal or a Verified assignment.
type CompleteRequest struct {
	ActivityRequest
	Outcome     string `json:"outcome"`
	FailureCode string `json:"failure_code,omitempty"`
}

// CompleteResult describes only the durable Stage 1 receipt state.
type CompleteResult struct {
	IngestID int64  `json:"ingest_id"`
	Status   string `json:"status"`
	Rows     int64  `json:"rows"`
	Batches  int64  `json:"batches"`
}

// Progress is a small immutable query/result snapshot for the first raw stage.
// Byte progress and row progress are separate; unknown totals are never invented.
type Progress struct {
	IngestID      int64  `json:"ingest_id"`
	Mode          string `json:"mode"`
	State         string `json:"state"`
	Stage         string `json:"stage"`
	Rows          int64  `json:"rows"`
	Batches       int64  `json:"batches"`
	ScannedBytes  int64  `json:"scanned_bytes"`
	SizeBytes     int64  `json:"size_bytes"`
	RowsTotal     *int64 `json:"rows_total,omitempty"`
	SHA256        string `json:"sha256,omitempty"`
	InspectionRef string `json:"inspection_ref,omitempty"`
	LastBatchID   int64  `json:"last_batch_id,omitempty"`
	FailureCode   string `json:"failure_code,omitempty"`
}

func (progress Progress) snapshot() Progress {
	if progress.RowsTotal != nil {
		value := *progress.RowsTotal
		progress.RowsTotal = &value
	}
	return progress
}

func validCounts(rows, batches, scanned, size int64, total *int64) bool {
	return rows >= 0 && batches >= 0 && scanned >= 0 && size >= 0 && scanned <= size &&
		(total == nil || (*total >= rows && *total >= 0))
}

func validateResolved(in Input, result ResolveResult) error {
	if result.IngestID != in.IngestID || result.ContractVersion != ContractVersion ||
		(result.Status != "ready" && result.Status != "complete") ||
		!validCounts(result.Rows, result.Batches, result.ScannedBytes, result.SizeBytes, result.RowsTotal) {
		return errors.New("source resolution changed receipt or durable progress")
	}
	if result.Status == "ready" && !boundedRef(result.LeaseRef) {
		return errors.New("ready receipt lacks a fenced lease")
	}
	if result.PendingBatch != nil {
		if in.Mode != ModeIngest || result.Status != "ready" {
			return errors.New("pending raw batch is incompatible with requested mode/state")
		}
		return result.PendingBatch.validate(in.IngestID)
	}
	return nil
}

func validateVerified(in Input, batch BatchRef, before Progress, result VerifyResult) error {
	if result.IngestID != in.IngestID || result.BatchID != batch.BatchID ||
		!result.Verified || result.Done != batch.Done || result.SizeBytes != before.SizeBytes ||
		!validCounts(result.Rows, result.Batches, result.ScannedBytes, result.SizeBytes, result.RowsTotal) ||
		result.Rows != before.Rows+batch.RowCount || result.Batches != before.Batches+1 ||
		result.ScannedBytes < before.ScannedBytes {
		return errors.New("independent verification changed batch, counts or source coverage")
	}
	if before.RowsTotal != nil && result.RowsTotal != nil && *before.RowsTotal != *result.RowsTotal {
		return errors.New("independent verification changed the inspected row total")
	}
	if result.Done && (result.ScannedBytes != result.SizeBytes ||
		(result.RowsTotal != nil && result.Rows != *result.RowsTotal)) {
		return errors.New("EOF verified coverage or row count differs from the complete source")
	}
	return nil
}
