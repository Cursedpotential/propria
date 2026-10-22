#!/usr/bin/env python3
"""Generate a reviewed, compare-and-set repair for the October 2026 Case Bible registry.

Inputs: the immutable live-row digests and evidence manifest below.
Outputs: a JSON review manifest with --manifest, otherwise proposed PostgreSQL SQL on stdout.
Side effects: stdout only; this tool never connects to a database or writes files.
Choose this over catalog_registry_build.py for a bounded classification repair because the builder
drops and recreates the registry and relocates relations.

Byline: Codex · GPT-6 · 2026-10-06; owner-authorized bounded classification repair.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


BATCH_ID = "catalog-registry-classify-20261006-v2"
AS_OF = "2026-10-06"


@dataclass(frozen=True)
class Classification:
    """Describe one reviewed registry row and its live-snapshot compare-and-set guard."""

    object_schema: str
    object_name: str
    expected_md5: str
    kind: str
    status: str
    covers: str
    made_by: str
    evidence: str
    superseded_by: str = ""


CLASSIFICATIONS = (
    Classification(
        "duckdb", "extensions", "7638bb0e126df37f6ec0ffe479346549",
        "other", "current", "pg_duckdb-owned extension metadata; live row count 0.",
        "pg_duckdb extension",
        "Live relation comment identifies extension ownership; pg_duckdb 1.1.0 is installed in the target Case Bible database and modules/Probata/probata/scripts/duckdb_install_extensions.sql reads duckdb.extensions. Empty metadata is not evidence that the extension relation is retired.",
    ),
    Classification(
        "duckdb", "tables", "62841fe511764c00d4991f24bcdcef5f",
        "other", "current", "pg_duckdb-owned table metadata; live row count 0.",
        "pg_duckdb extension",
        "Live relation comment identifies extension ownership; pg_duckdb 1.1.0 is installed in the target Case Bible database and owns this extension catalog relation. Live row count is 0. This is not a Case Bible payload inventory.",
    ),
    Classification(
        "inventory", "atomic_candidate_relation", "abac3de12b73d94150839e036f17f748",
        "analysis", "intermediate", "Proposed relationships among detected package candidates; live row count 0.",
        "modules/Consignatio/casebible/detect_atomic_units_v2.sql",
        "Live row count 0; schema_atomic_units.sql defines the relationship and detect_atomic_units_v2.sql can populate it, but no completed detection run is recorded. Keep as an intermediate workflow relation.",
    ),
    Classification(
        "inventory", "atomic_copy", "d55e7e05d83fb59552a128e4a9351d25",
        "analysis", "intermediate", "Package-copy assessment records; live row count 0.",
        "modules/Consignatio/casebible/schema_atomic_units.sql",
        "Live row count 0; DDL defines package-copy assessment fields, while current detection has no completed run or copy rows. No retirement evidence found.",
    ),
    Classification(
        "inventory", "atomic_detection_run", "257ba80cbf8a5b8a1d85d5ec0637f226",
        "analysis", "intermediate", "Run ledger for atomic-unit detection; live row count 0.",
        "modules/Consignatio/casebible/detect_atomic_units_v2.sql",
        "Live row count 0; the detector inserts and updates this run ledger, but no run is recorded. The table is an unfinished/intermediate workflow surface, not a historical completed result.",
    ),
    Classification(
        "inventory", "atomic_group", "47034074dc3d905c3f4d2f8f191d142c",
        "analysis", "intermediate", "Reviewed logical package groups; live row count 0.",
        "modules/Consignatio/casebible/schema_atomic_units.sql",
        "Live row count 0; DDL defines review, reconstruction, and placement states. No group results or superseding relation are recorded.",
    ),
    Classification(
        "inventory", "atomic_group_copy", "8038f775cf07b6a902decfea0e072fd2",
        "analysis", "intermediate", "Membership of package copies in logical groups; live row count 0.",
        "modules/Consignatio/casebible/schema_atomic_units.sql",
        "Live row count 0; DDL defines the group-to-copy association. No completed package-grouping result is recorded.",
    ),
    Classification(
        "inventory", "atomic_identity_evidence", "b974d3c22ea876ad2248816574bcaa38",
        "analysis", "intermediate", "Evidence linking package candidates to subject-account identities; live row count 0.",
        "modules/Consignatio/casebible/detect_atomic_units_v2.sql",
        "Live row count 0; DDL and detector define evidence-based identity observations, but no detections are recorded. Folder hints are not treated as identity proof.",
    ),
    Classification(
        "inventory", "atomic_member", "466a98ad360ef20b4cfddc1e8bb068fa",
        "analysis", "intermediate", "Members retained within package-copy boundaries; live row count 0.",
        "modules/Consignatio/casebible/schema_atomic_units.sql",
        "Live row count 0; DDL defines package membership and per-member hashes. No completed copy/member records are present.",
    ),
    Classification(
        "inventory", "atomic_path_index", "423965cdeb1cc3aa13772c1dd594cf63",
        "analysis", "intermediate", "Staged provider path and metadata variants for atomic-unit detection; 639,659 rows indexed only on 2026-09-12.",
        "modules/Consignatio/casebible/stage_atomic_paths.sql",
        "The 639,659 live rows have indexed_at values only from 2026-09-12 13:30:53 through 13:33:45 UTC. stage_atomic_paths.sql defines a writer and the exporter/legacy probe query this relation, but no deployed writer, refresh after that window, or current canonical-index owner was established. Detection result tables and run ledger are empty; classify as an intermediate staged workflow input, not current/fresh.",
    ),
    Classification(
        "inventory", "atomic_unit_candidate", "347cdd7ebc3266c51725dc32bdc2a4c5",
        "analysis", "intermediate", "Structurally detected package-root candidates; live row count 0.",
        "modules/Consignatio/casebible/detect_atomic_units_v2.sql",
        "Live row count 0; the detector defines candidate population, but the run ledger is empty. Relation size alone is not evidence of completed results.",
    ),
    Classification(
        "inventory", "takeout_archive_part", "503d92f02511bd55273e00de2c05a8ce",
        "analysis", "intermediate", "Google Takeout archive-part observations; live row count 0.",
        "modules/Consignatio/casebible/detect_atomic_units_v2.sql",
        "Live row count 0; the detector defines export-series and part tracking, but no detection run or archive-part records are present.",
    ),
    Classification(
        "inventory", "takeout_subject_account", "f27a0f352ff1a3d86077b5ec99009c08",
        "analysis", "intermediate", "Six seeded subject-account reference rows for the incomplete Takeout detection workflow; live row count 6.",
        "modules/Consignatio/casebible/schema_atomic_units.sql",
        "Live row count 6 and schema_atomic_units.sql contains seed statements; detect_atomic_units_v2.sql joins the rows, but the run ledger and detection outputs are empty and no deployed/current reader was established. Seed provenance supports purpose, not current operational status.",
    ),
    Classification(
        "llm_eval", "custom_provider", "ebe3c7ec474f3d7d5299ebe69665385d",
        "other", "historical", "Custom-provider configuration in the 2026-08-27 Case Bible database snapshot; live row count 0.",
        "AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible",
        "ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target's current contents/refresh are unverified.",
    ),
    Classification(
        "llm_eval", "playground_run", "7b9cd8a9fd7c3c59f64b47d0325a43f2",
        "other", "historical", "LLM playground execution records copied into the 2026-08-27 Case Bible database snapshot; live row count 86.",
        "AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible",
        "ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target's 86 rows are the retained migration snapshot; current target refresh is unverified.",
    ),
    Classification(
        "llm_eval", "probe_result", "ac6473fd4728e4b581144879577ef309",
        "other", "historical", "LLM probe results copied into the 2026-08-27 Case Bible database snapshot; live row count 821.",
        "AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible",
        "ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target's 821 rows are the retained migration snapshot; current target refresh is unverified.",
    ),
    Classification(
        "llm_eval", "probe_run", "b3f42a9bbb677bac92edd13c6e04d95c",
        "other", "historical", "LLM probe-run records copied into the 2026-08-27 Case Bible database snapshot; live row count 8.",
        "AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible",
        "ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target's 8 rows are the retained migration snapshot; current target refresh is unverified.",
    ),
    Classification(
        "llm_eval", "tracked_model", "c5f8b726f02984ff0e7caf0b0322e284",
        "other", "historical", "Tracked-model rows in the 2026-08-27 Case Bible database snapshot; live row count 0.",
        "AgentOS Case Bible snapshot migration, 2026-08-27; live llm-probe writes to probata-db.casebible",
        "ops.migration_log records this relation copied from agentos-db.casebible on 2026-08-27. Live Coolify llm-probe points to probata-db.casebible at host 100.91.190.107:5432; Docker maps that endpoint to probata-db, not this separate casebible-pg container. This target's row count is 0; current target refresh is unverified.",
    ),
    Classification(
        "working", "context_record", "6e8f494bbcfd5dba2738700b86a76557",
        "working", "historical",
        "1,741 legacy context rows retained in the 2026-08-27 Case Bible migration snapshot; this does not assert a row-for-row replacement.",
        "AI/AgentOS Case Bible snapshot migration, 2026-08-25 and 2026-08-27",
        "ops.migration_log records count/hash-verified copies on 2026-08-25 and 2026-08-27. Later Probata decisions/ADR-0053 and 2026-08-23 ingestion readiness move new chat ingestion to the chat schema. Live probata-db.platform has context_record=0, chat_conversation=0, chat_message=0, and context_record_event=0. Older drain code still references this relation, so it is not proven safe to retire and no row-level replacement is asserted. These 1,741 rows are the verified older migration snapshot, not proof of current ingest.",
    ),
)


FOLLOWUP_CLASSIFICATIONS = (
    Classification(
        "knowledge", "evidence_contents", "0ef2070b66321441eb936f24933e273b",
        "other", "historical", "Evidence knowledge-content rows retained in the 2026-08-27 Case Bible snapshot; 24-row source set, latest row updated_at 2026-06-25 UTC.",
        "AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform",
        "ops.migration_log documents the 24-row AgentOS Case Bible source copy on 2026-08-27. The live row max(updated_at) is 2026-06-25 18:57:23 UTC. Probata's 2026-09-06 live-change register records knowledge.* in platform and the 2026-09-07 rebuild record preserves its count. Whole-monorepo code search found no current direct reader of this relation. This labels the retained migration snapshot; timestamps may not be maintained by every writer.",
    ),
    Classification(
        "knowledge", "legal_contents", "54ae6ef28ed81bcee76e4f050dc82c2b",
        "other", "historical", "Legal knowledge-content rows retained in the 2026-08-27 Case Bible snapshot; 2-row source set, latest row updated_at 2026-08-11 UTC.",
        "AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform",
        "ops.migration_log records the 2-row AgentOS Case Bible source copy on 2026-08-27; live row max(updated_at) is 2026-08-11 07:57:31 UTC. Probata's 2026-09-06 live-change register records knowledge.* in platform. Whole-monorepo source search found no current direct reader of this relation. This describes the retained snapshot, not authority or current refresh; timestamps may not be maintained by every writer.",
    ),
    Classification(
        "knowledge", "personal_history_contents", "7fb78f00842a60cb95794c2222a20845",
        "other", "historical", "Personal-history knowledge-content row retained in the 2026-08-27 Case Bible snapshot; updated_at 2026-08-11 UTC.",
        "AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform",
        "ops.migration_log records the one-row AgentOS Case Bible source copy on 2026-08-27; row updated_at is 2026-08-11 07:57:38 UTC. Probata's 2026-09-06 live-change register records knowledge.* in platform. Whole-monorepo code search found no current direct reader of this relation. This describes the retained snapshot, not authority or current refresh; timestamps may not be maintained by every writer.",
    ),
    Classification(
        "knowledge", "relationship_timeline_contents", "e5f68cedfb1bbdfdb2f34c7b75ebe21a",
        "other", "historical", "Relationship-timeline knowledge-content row retained in the 2026-08-27 Case Bible snapshot.",
        "AgentOS Case Bible migration, 2026-08-27; later copied to Probata platform",
        "ops.migration_log records the one-row AgentOS Case Bible source copy on 2026-08-27; row updated_at is 2026-08-11 07:57:46 UTC. Probata's 2026-09-06 live-change register records knowledge.* in platform. Whole-monorepo source search found no current direct reader of this relation. This describes the retained snapshot, not authority or current refresh; timestamps may not be maintained by every writer.",
    ),
    Classification(
        "media", "enrichment", "657ebc0be7b8357836d76328eeacb223",
        "other", "historical", "15,252 model-derived media metadata rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-25 UTC.",
        "PG16-origin/AgentOS Case Bible migration; later copied to Probata platform",
        "ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-25 15:24:58 UTC. Probata's 2026-09-06 live-change register includes media.enrichment in platform, and D-152 records count preservation through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found. Historical snapshot status does not establish validity or freshness; ts may not be maintained by all writers.",
    ),
    Classification(
        "media", "faces", "9782722ba314eaa3aa121f8885cf15dc",
        "other", "historical", "6,911 derived face rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-19 UTC.",
        "PG16-origin/AgentOS Case Bible migration; later copied to Probata platform",
        "ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-19 15:26:16 UTC. Probata's 2026-09-06 live-change register includes media.faces in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. Whole-monorepo source search found no current direct reader of this relation. Current refresh and derived-row accuracy are unverified; ts may not be maintained by all writers.",
    ),
    Classification(
        "media", "faces_scanned", "3d2b86fffe4b2360ff5c76b8ad864803",
        "other", "historical", "7,121 face-scan tracking rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-19 UTC.",
        "PG16-origin/AgentOS Case Bible migration; later copied to Probata platform",
        "ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-19 15:26:17 UTC. Probata's 2026-09-06 live-change register includes media.faces_scanned in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found; scan completeness is unverified and ts may not be maintained by all writers.",
    ),
    Classification(
        "media", "photos", "93882993aae89d0c17a009ae7f5a45f4",
        "other", "historical", "7,121 photo metadata rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-19 UTC.",
        "PG16-origin/AgentOS Case Bible migration; later copied to Probata platform",
        "ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-19 10:55:32 UTC. Probata's 2026-09-06 live-change register includes media.photos in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found. This does not establish whole-library coverage or source-object availability; ts may not be maintained by all writers.",
    ),
    Classification(
        "media", "screenshots", "d597e5acbaceceeeb4982c3736efe7fc",
        "other", "historical", "3,113 screenshot metadata rows retained in the 2026-08-27 Case Bible snapshot; latest row ts 2026-06-20 UTC.",
        "PG16-origin/AgentOS Case Bible migration; later copied to Probata platform",
        "ops.migration_log records the 2026-08-27 source copy; max(ts) is 2026-06-20 07:12:11 UTC. Probata's 2026-09-06 live-change register includes media.screenshots in platform, and D-152 records the media keep-set through the 2026-09-07 rebuild. The Case Bible exporter queries this table, but no deployed/current refresh writer was found. This does not establish whole-library coverage or source-object availability; ts may not be maintained by all writers.",
    ),
)


FINAL_CLASSIFICATIONS = (
    Classification(
        "analysis", "human_label_gold", "e9bbe5959c41037e4eedd0f6f6c3500c",
        "reference", "historical",
        "1,918 label rows preserved in the migrated Case Bible snapshot; label accuracy and canonical ground-truth authority are unverified.",
        "ops.migration_log: count+md5_row_hash copy from ai on 2026-08-25 and consolidation from agentos-db:5432/casebible on 2026-08-27",
        "Live ops.migration_log verifies 1,918 rows by count+md5_row_hash from ai on 2026-08-25 (note: 'labels empty; not ground truth') and the owner-directed 2026-08-27 consolidation. The live relation comment conflicts by calling these owner ground-truth labels. D-152's 2026-09-07 keep-set establishes preservation only. Classify this relation as a historical migrated snapshot; do not infer label accuracy, canonical status, or that the labels are actually ground truth.",
    ),
    Classification(
        "ops", "secret_access", "48c0c5064c9235b5aa0a885f4d72870e",
        "audit", "unverified",
        "Three rows in the relation described by its table comment as a secret-access log; origin, active writer, and operational meaning beyond that comment are unverified.",
        "Live ops.secret_access relation comment and DDL; migration provenance not found",
        "Read-only DDL inspection found columns id, name, by_role, at, and app; the relation comment says 'secret access log (3)'. No migration_log row proves this relation was copied, and no whole-monorepo application writer/caller was found. Row values were not read. Classify the evidenced audit-log shape while retaining uncertainty about origin, event semantics, and current writers.",
    ),
    Classification(
        "r2", "nexus", "4f86ac747b867037ea0f7df6cb5d391e",
        "storage", "current",
        "Whole-bucket inventory metadata: complete R2 listing recorded 2026-10-06 local time with 14 listed objects; no object content or ownership claim.",
        "raw_duck.bucket_inventory_current_receipts generation d399ba745da56c7b45a3f0637b8f64d2b2a2e4c317979ab8b0f7f752535a8b97",
        "The live whole_bucket receipt is complete, generation d399ba745da56c7b45a3f0637b8f64d2b2a2e4c317979ab8b0f7f752535a8b97, listed 2026-10-07 00:23:36 UTC (2026-10-06 20:23 EDT), with 14 objects. This classifies current inventory metadata only, not bytes, contents, access, or ownership.",
    ),
    Classification(
        "r2", "photos", "868ba49803ed07152ce2c8d4915552a8",
        "storage", "current",
        "Whole-bucket inventory metadata: complete R2 listing recorded 2026-10-06 local time with 49 listed objects; no object content or ownership claim.",
        "raw_duck.bucket_inventory_current_receipts generation f136ac8a84b6b22dd174c19b2f254c4923445904cf91df35f978757070ca76b0",
        "The live whole_bucket receipt is complete, generation f136ac8a84b6b22dd174c19b2f254c4923445904cf91df35f978757070ca76b0, listed 2026-10-07 00:23:36 UTC (2026-10-06 20:23 EDT), with 49 objects. This classifies current inventory metadata only, not bytes, contents, access, or ownership.",
    ),
    Classification(
        "r2", "r2-explorer-bucket", "abab22f136cb5c806148d4ed802fe927",
        "storage", "current",
        "Whole-bucket inventory metadata: complete empty R2 listing recorded 2026-10-06 local time; zero listed objects in this generation, no content or ownership claim.",
        "raw_duck.bucket_inventory_current_receipts generation 0e31363be115e96987623cb195554947b557bddd81f9f25d054f069bd89fb622",
        "The live whole_bucket receipt is empty, generation 0e31363be115e96987623cb195554947b557bddd81f9f25d054f069bd89fb622, listed 2026-10-07 00:23:37 UTC (2026-10-06 20:23 EDT), with zero objects. This classifies the current empty inventory observation only, not bucket ownership or contents outside the completed listing scope.",
    ),
)

UNCLASSIFIABLE: dict[str, str] = {}


def sql_literal(value: str) -> str:
    """Quote one text value as a PostgreSQL string literal for generated SQL."""
    return "'" + value.replace("'", "''") + "'"


def render_manifest() -> dict[str, object]:
    """Return the reviewable proposed classifications and explicit remaining unknowns."""
    return {
        "batch_id": BATCH_ID,
        "as_of": AS_OF,
        "live_unknown_count": 33,
        "proposed_updates": [asdict(item) for item in CLASSIFICATIONS],
        "final_classifications": [asdict(item) for item in FINAL_CLASSIFICATIONS],
        "unclassified_count": len(UNCLASSIFIABLE),
        "unclassified": UNCLASSIFIABLE,
        "source_checkout": "origin/main at f1fc2f5986f0835d (worktree codex/registry-classify-20261006); correction supersedes 0ab9aa96",
        "live_database": "casebible.raw_duck.catalog_registry on casebible-pg at ovh-files, read-only inspection 2026-10-06",
        "followup_classifications": [asdict(item) for item in FOLLOWUP_CLASSIFICATIONS],
        "remaining_unknown_after_first_batch": 14,
        "remaining_unknown_after_all_batches": 0,
    }


def render_sql(
    classifications: tuple[Classification, ...] = CLASSIFICATIONS,
    batch_id: str = BATCH_ID,
    batch_label: str = "first-19",
    source_file: str = "catalog_registry_classify_20261006.sql",
    set_timeouts: bool = False,
) -> str:
    """Render one exact-digest SQL transaction and preserve each prior row in the audit relation.

    Inputs: immutable classification records, unique batch ID, label, provenance path, and optional local timeout settings.
    Outputs: compare-and-set PostgreSQL SQL for one batch only.
    Side effects: none while rendering; execution creates the audit relation if absent and updates only guarded registry rows.
    Choose this over catalog_registry_build.py because that builder drops and recreates the registry and relocates relations.
    """
    values = []
    for item in classifications:
        values.append(
            "    ("
            + ", ".join(
                sql_literal(value)
                for value in (
                    item.object_schema,
                    item.object_name,
                    item.expected_md5,
                    item.kind,
                    item.status,
                    item.covers,
                    item.made_by,
                    item.evidence,
                    item.superseded_by,
                )
            )
            + ")"
        )
    manifest_values = ",\n".join(values)
    if batch_id == BATCH_ID:
        scope_comments = """-- It snapshots complete prior rows and applies only the 19 exact reviewed row digests from the first 20.
-- analysis.human_label_gold is held unresolved; the other 13 rows are investigated in --manifest only.
-- It preserves every target row's existing as_of value; this review date is not a data-freshness assertion.
-- After this batch, 14 original unknowns remain: nine follow-up candidates plus five unresolved rows."""
    else:
        scope_comments = (
            f"-- It snapshots complete prior rows and applies only {len(classifications)} exact reviewed row digests.\n"
            "-- It preserves every target row's existing as_of value; review date is not a data-freshness assertion."
        )
    timeout_settings = "\nSET LOCAL lock_timeout = '15s';\nSET LOCAL statement_timeout = '120s';" if set_timeouts else ""
    title = "Case Bible catalog-registry classification repair." if batch_id == BATCH_ID else f"Case Bible catalog-registry classification repair ({batch_label})."
    return f"""-- {title}
-- Byline: Codex · GPT-6 · 2026-10-06; owner-authorized bounded repair.
-- Read-only evidence source: live casebible.raw_duck.catalog_registry on ovh-files, 2026-10-06.
-- This proposed SQL is for the parent-owned Temporal Activity; it has not been applied.
{scope_comments}

BEGIN;{timeout_settings}

CREATE TEMP TABLE registry_classification_20261006 (
    object_schema text NOT NULL,
    object_name text NOT NULL,
    expected_md5 text NOT NULL,
    kind text NOT NULL,
    target_status text NOT NULL,
    covers text NOT NULL,
    made_by text NOT NULL,
    evidence text NOT NULL,
    superseded_by text NOT NULL,
    PRIMARY KEY (object_schema, object_name)
) ON COMMIT DROP;

INSERT INTO registry_classification_20261006 VALUES
{manifest_values};

CREATE TABLE IF NOT EXISTS raw_duck.catalog_registry_classification_audit_20261006 (
    batch_id text NOT NULL,
    object_schema text NOT NULL,
    object_name text NOT NULL,
    prior_payload jsonb NOT NULL,
    proposed_payload jsonb NOT NULL,
    source_evidence text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id, object_schema, object_name)
);

INSERT INTO raw_duck.catalog_registry (
    object_schema, object_name, object_type, kind, covers, as_of, status,
    superseded_by, made_by, evidence, est_rows, size, moved_from
)
SELECT
    'raw_duck', 'catalog_registry_classification_audit_20261006', 'table', 'audit',
    'Before/after JSON snapshots and source evidence for the 2026-10-06 registry-classification repair.',
    '{AS_OF}', 'current', '',
    'modules/Consignatio/casebible/tools/{source_file}',
    'Created by the guarded registry-classification repair; no rows are written outside its reviewed batch.',
    0, NULL, ''
WHERE NOT EXISTS (
    SELECT 1 FROM raw_duck.catalog_registry
    WHERE object_schema='raw_duck' AND object_name='catalog_registry_classification_audit_20261006'
);

DO $$
DECLARE
    bad_rows integer;
BEGIN
    SELECT count(*) INTO bad_rows
    FROM registry_classification_20261006 d
    LEFT JOIN raw_duck.catalog_registry g
      ON g.object_schema=d.object_schema AND g.object_name=d.object_name
    WHERE g.object_name IS NULL
       OR NOT (
            (g.status='unknown' AND md5(to_jsonb(g)::text)=d.expected_md5)
            OR EXISTS (
                SELECT 1
                FROM raw_duck.catalog_registry_classification_audit_20261006 a
                WHERE a.batch_id='{batch_id}'
                  AND a.object_schema=d.object_schema
                  AND a.object_name=d.object_name
                  AND a.proposed_payload=to_jsonb(g)
            )
       );
    IF bad_rows <> 0 THEN
        RAISE EXCEPTION 'registry classification precondition failed for % reviewed rows; no repair applied', bad_rows;
    END IF;
END
$$;

WITH locked_rows AS MATERIALIZED (
    SELECT g.ctid AS row_tid, to_jsonb(g) AS prior_payload, d.*
    FROM raw_duck.catalog_registry g
    JOIN registry_classification_20261006 d
      ON d.object_schema=g.object_schema AND d.object_name=g.object_name
    WHERE g.status='unknown'
      AND md5(to_jsonb(g)::text)=d.expected_md5
    FOR UPDATE OF g
), saved AS (
    INSERT INTO raw_duck.catalog_registry_classification_audit_20261006 (
        batch_id, object_schema, object_name, prior_payload, proposed_payload, source_evidence
    )
    SELECT
        '{batch_id}', object_schema, object_name, prior_payload,
        prior_payload || jsonb_build_object(
            'kind', kind, 'status', target_status,
            'covers', covers, 'made_by', made_by, 'evidence', evidence,
            'superseded_by', superseded_by
        ), evidence
    FROM locked_rows
    ON CONFLICT (batch_id, object_schema, object_name) DO NOTHING
    RETURNING object_schema, object_name, prior_payload
)
UPDATE raw_duck.catalog_registry g
SET kind=d.kind,
    status=d.target_status,
    covers=d.covers,
    made_by=d.made_by,
    evidence=d.evidence,
    superseded_by=d.superseded_by
FROM registry_classification_20261006 d
JOIN saved s USING (object_schema, object_name)
WHERE g.object_schema=d.object_schema
  AND g.object_name=d.object_name
  AND to_jsonb(g)=s.prior_payload;

DO $$
DECLARE
    missing_audit integer;
BEGIN
    SELECT count(*) INTO missing_audit
    FROM registry_classification_20261006 d
    LEFT JOIN raw_duck.catalog_registry_classification_audit_20261006 a
      ON a.batch_id='{batch_id}'
     AND a.object_schema=d.object_schema
     AND a.object_name=d.object_name
    LEFT JOIN raw_duck.catalog_registry g
      ON g.object_schema=d.object_schema
     AND g.object_name=d.object_name
    WHERE a.object_name IS NULL
       OR g.object_name IS NULL
       OR a.proposed_payload<>to_jsonb(g);
    IF missing_audit <> 0 THEN
        RAISE EXCEPTION 'registry classification audit is incomplete for % rows; transaction rolled back', missing_audit;
    END IF;
END
$$;

SELECT status, count(*) AS registry_rows
FROM raw_duck.catalog_registry
GROUP BY status
ORDER BY status;

COMMIT;
"""


def main(argv: list[str] | None = None) -> int:
    """Print the review manifest or proposed SQL without connecting to PostgreSQL or writing files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", action="store_true", help="print JSON review manifest instead of SQL")
    parser.add_argument("--followup", action="store_true", help="print guarded SQL for the nine historical-snapshot rows")
    parser.add_argument("--final", action="store_true", help="print guarded SQL for the five final rows")
    args = parser.parse_args(argv)
    if sum((args.manifest, args.followup, args.final)) > 1:
        parser.error("choose only one output mode")
    output = json.dumps(render_manifest(), indent=2) if args.manifest else (
        render_sql(FOLLOWUP_CLASSIFICATIONS, "catalog-registry-classify-20261006-followup-v1", "nine-historical-snapshots", "catalog_registry_classify_20261006_followup.sql", True)
        if args.followup else
        render_sql(FINAL_CLASSIFICATIONS, "catalog-registry-classify-20261006-final-v1", "five-scope-and-audit", "catalog_registry_classify_20261006_final.sql", True)
        if args.final else render_sql()
    )
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
