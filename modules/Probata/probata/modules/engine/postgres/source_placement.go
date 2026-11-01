// Byline: Codex · GPT-6.1 · 2026-10-11. Ordinary-source Case Bible placement; no automatic DDL.
// Contract: G01-G07 frozen 2026-10-11, Case Vault v1.1.1 ZIP SHA-256 0600edd27011cdf8b878b198ddba2fa376c9e88754f430f315a7905684c8f518.
package postgres

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

const sourcePlacementPayloadLimit = 4 << 20

// SourcePlacementDB provides a dedicated least-privilege Case Bible transaction connection.
// Inputs: context and transaction policy. Outputs: transaction. Effects: connection I/O.
// Choose instead of widening the existing read-only CatalogDB pool.
type SourcePlacementDB interface {
	BeginTx(context.Context, pgx.TxOptions) (pgx.Tx, error)
}

// SourcePlacementCatalog persists ordinary-source declarations and placement journals in raw_duck.
// Inputs: a dedicated source_placement_writer connection. Outputs: placement.Catalog methods.
// Effects: restricted database function calls only; choose for Sources, Intake and agents alike.
type SourcePlacementCatalog struct{ db SourcePlacementDB }

var _ placement.Catalog = (*SourcePlacementCatalog)(nil)

// NewSourcePlacementCatalog injects the dedicated writer without opening connections or applying SQL.
// Inputs: transaction provider. Outputs: repository or unavailable error. Effects: none.
// Choose after explicit connection construction; admission is rechecked in every transaction.
func NewSourcePlacementCatalog(db SourcePlacementDB) (*SourcePlacementCatalog, error) {
	if db == nil {
		return nil, fmt.Errorf("%w: dedicated placement connection required", placement.ErrUnavailable)
	}
	return &SourcePlacementCatalog{db: db}, nil
}

// sourcePlacementError maps confirmed absence/conflict separately from dependency and commit uncertainty.
// Inputs: database error. Outputs: sanitized classified error. Effects: none.
// Choose instead of leaking SQL, payloads or connection secrets into client errors.
func sourcePlacementError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, context.Canceled) || errors.Is(err, context.DeadlineExceeded) {
		return err
	}
	var pe *pgconn.PgError
	if errors.As(err, &pe) {
		switch pe.Code {
		case "P0002":
			return placement.ErrNotFound
		case "23505", "40001", "40P01", "22023", "23514":
			return placement.ErrConflict
		}
	}
	return placement.ErrUnavailable
}

// callSourcePlacement executes one admitted, bounded API call in its own transaction.
// Inputs: trusted static function name, read policy and scalar/JSON arguments. Outputs: strict decoded result.
// Effects: one transactional catalog action; choose independent calls for post-commit readback.
func (s *SourcePlacementCatalog) callSourcePlacement(ctx context.Context, name string, read bool, out any, args ...any) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	opts := pgx.TxOptions{IsoLevel: pgx.Serializable}
	if read {
		opts = pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly}
	}
	tx, err := s.db.BeginTx(ctx, opts)
	if err != nil {
		return sourcePlacementError(err)
	}
	defer tx.Rollback(ctx)
	var admitted bool
	err = tx.QueryRow(ctx, `SELECT pg_has_role(current_user,'source_placement_writer','USAGE') AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolreplication
 AND has_schema_privilege(current_user,'source_placement_api','USAGE')
 AND NOT EXISTS(SELECT 1 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='raw_duck' AND c.relkind IN ('r','p') AND c.relname LIKE 'source_placement_%' AND has_table_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER'))
 AND has_function_privilege(current_user,'source_placement_api.read_unit(text)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.register_unit(jsonb)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.edit_unit(jsonb)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.create_operation(jsonb)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.read_operation(text)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.update_operation(jsonb,bigint)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.finalize(text,bigint)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.read_receipt(text)','EXECUTE') AND has_function_privilege(current_user,'source_placement_api.claim_write_attempt(jsonb)','EXECUTE') FROM pg_catalog.pg_roles WHERE rolname=current_user`).Scan(&admitted)
	if err != nil || !admitted {
		return placement.ErrUnavailable
	}
	var query string
	switch name {
	case "read_unit", "read_operation", "read_receipt":
		query = "SELECT source_placement_api." + name + "($1::text)"
	case "register_unit", "edit_unit", "create_operation", "claim_write_attempt", "resolve_source":
		query = "SELECT source_placement_api." + name + "($1::jsonb)"
	case "update_operation":
		query = "SELECT source_placement_api.update_operation($1::jsonb,$2::bigint)"
	case "finalize":
		query = "SELECT source_placement_api.finalize($1::text,$2::bigint)"
	default:
		return placement.ErrUnavailable
	}
	var raw []byte
	if err = tx.QueryRow(ctx, query, args...).Scan(&raw); err != nil {
		return sourcePlacementError(err)
	}
	if len(raw) == 0 || len(raw) > sourcePlacementPayloadLimit {
		return placement.ErrUnavailable
	}
	if err = decodeToolkitRecoveryJSON(raw, out); err != nil {
		return placement.ErrUnavailable
	}
	if err = tx.Commit(ctx); err != nil {
		return sourcePlacementError(err)
	}
	return nil
}

// sourcePlacementJSON bounds a typed request before crossing the restricted database seam.
// Inputs: metadata only. Outputs: canonical JSON or conflict. Effects: none.
// Choose instead of passing file bytes or unbounded member sets into PostgreSQL/Temporal.
func sourcePlacementJSON(v any) (string, error) {
	b, err := json.Marshal(v)
	if err != nil || len(b) > sourcePlacementPayloadLimit {
		return "", placement.ErrConflict
	}
	return string(b), nil
}

// ReadUnit independently retrieves one durable source identity and exact current membership.
// Inputs: stable unit ID. Outputs: unit/confirmed absence. Effects: read-only transaction.
// Choose before edits, planning, admission or post-finalization proof.
func (s *SourcePlacementCatalog) ReadUnit(ctx context.Context, id string) (placement.Unit, error) {
	var v placement.Unit
	err := s.callSourcePlacement(ctx, "read_unit", true, &v, id)
	return v, err
}

// ResolveSource reads existing finalized occurrences of one exact provider version.
// Inputs: retained locator. Outputs: bounded candidate pins. Effects: read-only transaction.
// Choose for optional workspace selection; it never registers, promotes or moves a source.
func (s *SourcePlacementCatalog) ResolveSource(ctx context.Context, pin placement.Location) (placement.SourceSelections, error) {
	var out placement.SourceSelections
	b, err := sourcePlacementJSON(pin)
	if err != nil {
		return out, err
	}
	err = s.callSourcePlacement(ctx, "resolve_source", true, &out, b)
	return out, err
}

// RegisterUnit admits a new acquisition or catalog-validated legacy identity without merging equal bytes.
// Inputs: explicit provenance and immutable members. Outputs: registered unit or exact replay/conflict.
// Effects: additive catalog identity/member/location rows; choose before declaration or placement.
// The trusted ingress authenticates upload receipt signatures before this writer call; SQL retains opaque proof and validates legacy mappings.
func (s *SourcePlacementCatalog) RegisterUnit(ctx context.Context, v placement.Unit) (placement.Unit, error) {
	var out placement.Unit
	b, err := sourcePlacementJSON(v)
	if err != nil {
		return out, err
	}
	err = s.callSourcePlacement(ctx, "register_unit", false, &out, b)
	return out, err
}

// EditUnit saves independently selected declarations and immutable membership revisions with CAS.
// Inputs: expected unit revision and explicit edits. Outputs: new unit revision or conflict.
// Effects: append-only declaration/member history plus current pointer; choose without relocating final bytes.
func (s *SourcePlacementCatalog) EditUnit(ctx context.Context, v placement.UnitEdit) (placement.Unit, error) {
	var out placement.Unit
	b, err := sourcePlacementJSON(v)
	if err != nil {
		return out, err
	}
	err = s.callSourcePlacement(ctx, "edit_unit", false, &out, b)
	return out, err
}

// CreateOperation atomically freezes a plan and reserves every destination by source/content/member identity.
// Inputs: immutable plan/fingerprint. Outputs: initial or identical replay operation; changed plans conflict.
// Effects: operation, journal and reservation inserts; choose before any provider write.
func (s *SourcePlacementCatalog) CreateOperation(ctx context.Context, v placement.Plan) (placement.Operation, error) {
	var out placement.Operation
	b, err := sourcePlacementJSON(v)
	if err != nil {
		return out, err
	}
	err = s.callSourcePlacement(ctx, "create_operation", false, &out, b)
	return out, err
}

// ReadOperation independently retrieves one shared resumable placement journal.
// Inputs: operation ID. Outputs: durable state or confirmed absence. Effects: read-only transaction.
// Choose for reloads, cross-client recovery and lost-response reconciliation.
func (s *SourcePlacementCatalog) ReadOperation(ctx context.Context, id string) (placement.Operation, error) {
	var v placement.Operation
	err := s.callSourcePlacement(ctx, "read_operation", true, &v, id)
	return v, err
}

// UpdateOperation appends a compare-and-swap journal revision without replacing the frozen plan.
// Inputs: proposed operation and expected revision. Outputs: durable next revision/conflict.
// Effects: current journal update and immutable attempt/member-result history; choose after bounded provider steps.
func (s *SourcePlacementCatalog) UpdateOperation(ctx context.Context, v placement.Operation, expected uint64) (placement.Operation, error) {
	var out placement.Operation
	b, err := sourcePlacementJSON(v)
	if err != nil {
		return out, err
	}
	if expected > uint64(^uint64(0)>>1) {
		return out, placement.ErrConflict
	}
	err = s.callSourcePlacement(ctx, "update_operation", false, &out, b, int64(expected))
	return out, err
}

// Finalize atomically verifies the pinned required membership and records receipt plus exact location lineage.
// Inputs: operation ID and expected journal revision. Outputs: immutable receipt/idempotent replay.
// Effects: catalog-only finalization; choose after provider readback, then independently reread all proof.
func (s *SourcePlacementCatalog) Finalize(ctx context.Context, id string, expected uint64) (placement.Receipt, error) {
	var v placement.Receipt
	if expected > uint64(^uint64(0)>>1) {
		return v, placement.ErrConflict
	}
	err := s.callSourcePlacement(ctx, "finalize", false, &v, id, int64(expected))
	return v, err
}

// ReadReceipt independently retrieves one immutable exact-version placement proof.
// Inputs: receipt ID. Outputs: receipt/confirmed absence. Effects: read-only transaction.
// Choose for explicit application-processing admission and post-commit verification.
func (s *SourcePlacementCatalog) ReadReceipt(ctx context.Context, id string) (placement.Receipt, error) {
	var v placement.Receipt
	err := s.callSourcePlacement(ctx, "read_receipt", true, &v, id)
	return v, err
}

// ClaimWriteAttempt durably claims the sole physical PUT attempt for a reserved destination before issuing that write.
// Inputs: operation/member token, unwritten B2 destination, exact digest and byte length. Outputs: true only on first committed claim; identical replay returns false.
// Effects: append-only restricted catalog intent; choose after source spooling/verification and before PUT, never retry a missing uncertain destination as a new write.
// An unavailable commit outcome must block PUT until the identical claim is reconciled; tokens and destinations cannot be reassigned.
func (s *SourcePlacementCatalog) ClaimWriteAttempt(ctx context.Context, token string, dest placement.Location, digest string, size int64) (bool, error) {
	request := struct {
		Token       string             `json:"token"`
		Destination placement.Location `json:"destination"`
		SHA256      string             `json:"sha256"`
		Bytes       int64              `json:"bytes"`
	}{token, dest, digest, size}
	b, err := sourcePlacementJSON(request)
	if err != nil {
		return false, err
	}
	var result struct {
		First bool `json:"first"`
	}
	if err = s.callSourcePlacement(ctx, "claim_write_attempt", false, &result, b); err != nil {
		return false, err
	}
	return result.First, nil
}
