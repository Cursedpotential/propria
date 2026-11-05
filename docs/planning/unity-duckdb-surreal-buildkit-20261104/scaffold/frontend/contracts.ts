/** Draft operation values. Reconcile with contracts/run-status.schema.json in F0. */
export interface RunStatus {
  contract_version: "0.1";
  run_id: string;
  state: "queued" | "running" | "completed" | "failed";
  stage: "discovery" | "normalization" | "projection" | "readback";
  source_scope: { root_id: string; subpath: string };
  membership_revision: string | null;
  batch_id: string | null;
  projection_state: "pending" | "running" | "completed" | "failed";
  placement_state: "unplanned" | "planned" | "running" | "verified" | "failed";
  counts: {
    source_occurrences: number;
    conversation_packages: number;
    logical_messages: number;
    message_occurrences: number;
  };
  findings_count: number;
  updated_at: string;
  error: {
    code: string;
    message: string;
    retryable: boolean;
    stage: string;
    run_id: string | null;
    source_occurrence_id: string | null;
    expected_revision: string | null;
    observed_revision: string | null;
  } | null;
}
