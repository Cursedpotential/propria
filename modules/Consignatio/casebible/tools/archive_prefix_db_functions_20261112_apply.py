"""Apply archive_prefix_db_functions_20261112.sql to casebible in ONE transaction, with readback and test calls.

Inputs: env PGDSN (casebible, a role that owns or may replace the functions); argv[1] the migration SQL file;
  --apply to COMMIT (default: dry run, everything rolled back).
Outputs: one line per check (counts and pass/fail only, never row values) and the final COMMIT/ROLLBACK.
Effects: CREATE OR REPLACE of five functions. Every test call runs in a savepoint that is rolled back, so test
  rows never persist. Any failed check rolls the whole transaction back.
Owner ruling 2026-11-12 10:54 EST ("archive = consignatio"), 12:48 ("finish the re-point").
Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import psycopg

ARCH = "archive/casevault/KnowledgeBase/ai-chats/_Incoming/context-"
LEGACY = "consignatio/casevault/KnowledgeBase/ai-chats/_Incoming/context-"
FUNCTIONS = {
    "source_occurrence_api.validate_ai_context_package": ("archive/", "consignatio/"),
    "source_occurrence_api.read_ai_context_package": ("archive/", "consignatio/"),
    "source_occurrence_api.register_ai_context_package": ("archive/", None),
    "source_occurrence_api.register_ai_workproduct": ("archive/", None),
    "library_catalog.register_toolkit_working": ("archive/", None),
}
HEX = "ab" * 32


def canonical(value: dict) -> tuple[str, str]:
    """Return payload text and its SHA-256, the pin every API function checks."""
    text = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return text, hashlib.sha256(text.encode()).hexdigest()


def context_payload(
    root: str, manifest_sha: str, *, member_root: str | None = None
) -> tuple[str, str]:
    """Build a synthetic native package whose members all sit under one root (or a stray one for negatives)."""
    names = [
        "prepared.json",
        "work_products.json",
        "package-manifest.json",
        "original.json",
    ]
    members = []
    for name in names:
        base = member_root if (member_root and name == "prepared.json") else root
        sha = manifest_sha if name == "package-manifest.json" else HEX
        members.append(
            {
                "path": name,
                "source_ref": ""
                if name == "package-manifest.json"
                else "file:///archive-test/" + name,
                "object_ref": f"b2://salem-data/{base}{manifest_sha}/{name}?versionId=v1",
                "version_id": "v1",
                "sha256": sha,
                "bytes": 10,
            }
        )
    body = {
        "contract": "ai-context-catalog/v1",
        "operation": "context-" + manifest_sha,
        "source_ref": "b2://salem-data/archive/casevault/archive-test/source.json",
        "provider_version_id": "pv1",
        "source_version_id": "sv1",
        "source_format": "chatgpt_json",
        "package_ref": "archive-test",
        "original_sha256": HEX,
        "manifest_ref": f"b2://salem-data/{root}{manifest_sha}/package-manifest.json?versionId=v1",
        "manifest_sha256": manifest_sha,
        "receipt_ref": "file:///archive-test/receipt.json",
        "receipt_sha256": HEX,
        "members": members,
    }
    return canonical(body)


def workproduct_payload(prefix: str) -> tuple[str, str]:
    """Build a synthetic one-row AI work-product batch under the given key prefix."""
    unit, path = "archivetest20261112", "archive-migration-test-20261112.md"
    key = f"{prefix}casevault/KnowledgeBase/ai-chats/_derived/misc/{unit}/{path}"
    request = {
        "operation": "archivemigrationtest20261112",
        "readback_ref": "file:///archive-test/readback.json",
        "readback_sha256": HEX,
        "metadata_ref": "file:///archive-test/metadata.json",
    }
    meta = {
        "schema": "ai-workproduct-source-occurrences/v1",
        "operation": request["operation"],
        "original_path": "F:/Users/matts/Downloads/" + path,
        "observed_mtime_ns": 1,
        "transport_observed_at": "2026-11-12T18:00:00Z",
        "original_unchanged_size_mtime": True,
        "event_date_status": "unknown",
        "provider": "test",
        "source_unit": unit,
        "source_ref": "file:///archive-test/source.md",
        "transport_server_path": "/archive-test/source.md",
        "provenance_ref": "file:///archive-test/provenance.json",
        "provenance_sha256": HEX,
        "placement_manifest_ref": "file:///archive-test/manifest.json",
        "placement_manifest_sha256": HEX,
        "readback_ref": request["readback_ref"],
        "readback_sha256": HEX,
        "object_ref": f"b2://salem-data/{key}?versionId=v1",
        "version_id": "v1",
        "sha256": HEX,
    }
    row = {
        "source": "local/F-Downloads",
        "scope": "F:/Users/matts/Downloads",
        "path": path,
        "source_id": "",
        "size": 10,
        "disposition": "copied",
        "b2_key": key,
        "metadata": meta,
    }
    return canonical(
        {
            "schema": "ai-workproduct-source-occurrences/v1",
            "request": request,
            "rows": [row],
        }
    )


def toolkit_payload(conn, prefix: str) -> tuple[str, str]:
    """Rebuild the one registered working operation under a new test id, with keys under the given prefix."""
    op, payload = conn.execute(
        "SELECT operation_id, payload FROM library_catalog.toolkit_working_operation"
    ).fetchone()
    objects = [
        r[0]
        for r in conn.execute(
            "SELECT payload FROM library_catalog.toolkit_working_object WHERE operation_id=%s ORDER BY object_key",
            (op,),
        )
    ]
    for item in objects:
        place = item["placement"]
        tail = place["object_key"].split("/", 1)[
            1
        ]  # drop the stored top folder (consignatio)
        place["object_key"] = prefix + tail
        place["object_ref"] = (
            "b2://salem-data/" + prefix + place["object_ref"].split("/", 4)[4]
        )
    payload["request"]["operation_id"] = (
        "archive-migration-test-20261112-" + prefix.strip("/")
    )
    payload["objects"] = objects
    return canonical(payload)


class Checks:
    """Run each test call in a savepoint that is always rolled back; record pass/fail."""

    def __init__(self, conn):
        self.conn, self.failed = conn, 0

    def call(
        self, label: str, sql: str, args: tuple, expect_ok: bool, match: str = ""
    ) -> None:
        sp = "t" + hashlib.sha1(label.encode()).hexdigest()[:8]
        self.conn.execute(f"SAVEPOINT {sp}")
        try:
            self.conn.execute(sql, args).fetchone()
            ok, why = True, ""
        except psycopg.Error as exc:
            ok, why = False, (exc.diag.message_primary or type(exc).__name__)
        self.conn.execute(f"ROLLBACK TO SAVEPOINT {sp}")
        passed = ok == expect_ok and (ok or not match or match in why)
        self.failed += not passed
        print(
            f"{'PASS' if passed else 'FAIL'} {label}: {'ok' if ok else 'raised: ' + why}"
        )


def main() -> int:
    apply = "--apply" in sys.argv
    sql = Path(sys.argv[1]).read_text(encoding="utf-8")
    body = sql.split("BEGIN;", 1)[1].rsplit("COMMIT;", 1)[0]
    with psycopg.connect(os.environ["PGDSN"], autocommit=False) as conn:
        conn.execute("SET LOCAL statement_timeout = '300s'")
        conn.execute("SET LOCAL lock_timeout = '30s'")
        conn.execute(body)
        checks = Checks(conn)
        for name, (must, legacy) in FUNCTIONS.items():
            schema, fn = name.split(".")
            text = conn.execute(
                "SELECT pg_get_functiondef(p.oid) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname=%s AND p.proname=%s",
                (schema, fn),
            ).fetchone()[0]
            ok = must in text and (
                (legacy in text) if legacy else "consignatio/" not in text
            )
            checks.failed += not ok
            print(f"{'PASS' if ok else 'FAIL'} readback {name}")
        # validate: archive and legacy roots both validate; a stray member root does not.
        for label, root, stray, expect in (
            ("validate archive", ARCH, None, True),
            ("validate legacy", LEGACY, None, True),
            ("validate stray member root (negative)", ARCH, LEGACY, False),
        ):
            text, sha = context_payload(root, "cd" * 32, member_root=stray)
            checks.call(
                label,
                "SELECT source_occurrence_api.validate_ai_context_package(%s,%s)",
                (text, sha),
                expect,
            )
        # read: a stored (legacy) package still reads back; an unknown operation does not.
        stored = conn.execute(
            "SELECT s.metadata->>'operation', s.metadata->>'catalog_payload_sha256' FROM si.si_source_occurrences s "
            "WHERE s.source='b2/salem-data' AND s.path='package-manifest.json' AND s.metadata->>'schema'='ai-context-catalog/v1' "
            "ORDER BY 1 LIMIT 1"
        ).fetchone()
        print(f"stored AI context packages found: {'yes' if stored else 'no'}")
        if stored:
            checks.call(
                "read stored package",
                "SELECT source_occurrence_api.read_ai_context_package(%s,%s)",
                stored,
                True,
            )
        checks.call(
            "read unknown package (negative)",
            "SELECT source_occurrence_api.read_ai_context_package(%s,%s)",
            ("context-" + "ef" * 32, "ef" * 32),
            False,
        )
        # register context package: archive admitted, legacy refused.
        text, sha = context_payload(ARCH, "ce" * 32)
        checks.call(
            "register context archive",
            "SELECT source_occurrence_api.register_ai_context_package(%s,%s)",
            (text, sha),
            True,
        )
        text, sha = context_payload(LEGACY, "cf" * 32)
        checks.call(
            "register context legacy (negative)",
            "SELECT source_occurrence_api.register_ai_context_package(%s,%s)",
            (text, sha),
            False,
            "archive/ only",
        )
        # register work product: archive admitted, legacy refused.
        for label, prefix, expect in (
            ("register workproduct archive", "archive/", True),
            ("register workproduct legacy (negative)", "consignatio/", False),
        ):
            text, sha = workproduct_payload(prefix)
            checks.call(
                label,
                "SELECT source_occurrence_api.register_ai_workproduct(%s,%s)",
                (text, sha),
                expect,
            )
        # register toolkit working: archive admitted, legacy refused (both under fresh test operation ids).
        for label, prefix, expect in (
            ("register toolkit working archive", "archive/", True),
            ("register toolkit working legacy (negative)", "consignatio/", False),
        ):
            text, sha = toolkit_payload(conn, prefix)
            checks.call(
                label,
                "SELECT library_catalog.register_toolkit_working(%s,%s)",
                (text, sha),
                expect,
            )
        if checks.failed or not apply:
            conn.rollback()
            print(
                f"ROLLBACK ({checks.failed} failed checks{'; dry run' if not apply else ''})"
            )
            return 1 if checks.failed else 0
        conn.commit()
        print("COMMIT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
