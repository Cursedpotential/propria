#!/usr/bin/env python3
"""Load Reference dictionary YAMLs (and matter-scoped entity terms) into SurrealDB lexicon_pack / lexicon_entry.

Zero hardcoding: database target comes from SURREAL_URL, SURREAL_NS, SURREAL_DB,
SURREAL_USER, SURREAL_PASS (required only with --apply). Pass --dry-run to inspect
exact records without connecting to a database.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

import yaml


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "item"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_records(rules_dir: Path, matter_id: str | None, matter_terms: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build lexicon_pack headers and lexicon_entry rows from a rules directory."""
    packs: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []

    def add_pack(pack_id: str, description: str, source_file: Path, scope: str, origin: str = "reference_library") -> list[dict[str, Any]]:
        bucket: list[dict[str, Any]] = []
        packs.append({
            "pack_id": pack_id,
            "pack_version": "1",
            "origin": origin,
            "source_url": None,
            "dataset_revision": None,
            "description": description,
            "scope": scope,
            "status": "active",
            "sha256": _sha256_file(source_file),
            "entry_count": 0,  # populated below
            "_bucket": bucket,
        })
        return bucket

    def add_entry(bucket: list[dict[str, Any]], pack_id: str, scope: str, kind: str, term: str, **extra: Any) -> None:
        row = {
            "pack_id": pack_id,
            "pack_version": "1",
            "scope": scope,
            "origin": extra.get("origin", "reference_library"),
            "kind": kind,
            "term": term,
            "canonical": extra.get("canonical"),
            "category": extra.get("category"),
            "priority": extra.get("priority"),
            "weight": extra.get("weight"),
            "match_mode": extra.get("match_mode", "case_insensitive"),
            "uses": extra.get("uses", ["parser", "langextract", "discourse"]),
            "notes": extra.get("notes"),
            "source_url": None,
            "dataset_revision": None,
            "status": "active",
        }
        bucket.append(row)
        entries.append(row)

    severity_map: dict[str, str] = {}
    sev_file = rules_dir / "severity.yaml"
    if sev_file.exists():
        sev_data = yaml.safe_load(sev_file.read_text(encoding="utf-8")) or {}
        for level, cats in sev_data.items():
            for cat in cats or []:
                severity_map[str(cat)] = str(level)

    beh_file = rules_dir / "behaviors.yaml"
    if beh_file.exists():
        beh_data = yaml.safe_load(beh_file.read_text(encoding="utf-8")) or {}
        bucket = add_pack("conflict-behaviors", "Core behavior phrase dictionaries (global Reference)", beh_file, "global")
        for category, items in beh_data.items():
            prio = severity_map.get(str(category))
            for item in items or []:
                if isinstance(item, dict):
                    pat = str(item.get("pattern", "")).strip()
                    is_rx = bool(item.get("regex", False))
                    if pat:
                        add_entry(
                            bucket, "conflict-behaviors", "global",
                            "regex" if is_rx else "phrase", pat,
                            category=str(category), priority=prio,
                            match_mode="regex" if is_rx else "case_insensitive",
                            uses=["parser", "langextract", "discourse", "sentiment_pass1"],
                        )
                else:
                    term = str(item).strip()
                    if term:
                        kind = "phrase" if " " in term else "keyword"
                        add_entry(
                            bucket, "conflict-behaviors", "global", kind, term,
                            category=str(category), priority=prio,
                            uses=["parser", "langextract", "discourse", "sentiment_pass1"],
                        )

    seq_file = rules_dir / "sequences.yaml"
    if seq_file.exists():
        seq_data = yaml.safe_load(seq_file.read_text(encoding="utf-8")) or {}
        bucket = add_pack("conflict-sequences", "Multi-message sequence pattern rules (global Reference)", seq_file, "global")
        for name, spec in seq_data.items():
            add_entry(
                bucket, "conflict-sequences", "global", "sequence_rule", str(name),
                category=str(name),
                weight=float(spec["score"]) if isinstance(spec, dict) and spec.get("score") is not None else None,
                match_mode="exact",
                notes=json.dumps(spec, ensure_ascii=False, sort_keys=True),
                uses=["discourse", "sentiment_pass1"],
            )

    sw_file = rules_dir / "stopwords_custom.yaml"
    if sw_file.exists():
        sw_data = yaml.safe_load(sw_file.read_text(encoding="utf-8")) or []
        bucket = add_pack("conflict-stopwords", "False-positive dampener stopwords (global Reference)", sw_file, "global")
        for term in sw_data:
            t = str(term).strip()
            if t:
                add_entry(bucket, "conflict-stopwords", "global", "stopword", t, uses=["parser", "discourse", "sentiment_pass1"])

    var_file = rules_dir / "spelling_variants.yaml"
    if var_file.exists():
        var_data = yaml.safe_load(var_file.read_text(encoding="utf-8")) or {}
        g_bucket = add_pack("conflict-variants", "Canonical spelling variants (global Reference)", var_file, "global")
        m_scope = f"matter:{matter_id}" if matter_id else None
        m_bucket = add_pack("matter-variants", "Case-scoped place/term variants", var_file, m_scope, origin="owner_custom") if m_scope else None
        for canonical, variants in var_data.items():
            canon_s = str(canonical).strip()
            is_matter = canon_s.lower() in matter_terms
            if is_matter and m_bucket is None:
                continue
            target_bucket, target_scope, target_pack = (
                (m_bucket, m_scope, "matter-variants") if is_matter else (g_bucket, "global", "conflict-variants")
            )
            for v in variants or []:
                vs = str(v).strip()
                if vs:
                    add_entry(
                        target_bucket, target_pack, target_scope, "variant", vs,
                        canonical=canon_s, origin="owner_custom" if is_matter else "reference_library",
                        uses=["parser", "search_expand"],
                    )

    if matter_id:
        m_scope = f"matter:{matter_id}"
        for fname, pid, desc in (
            ("entities.yaml", "matter-entities", "Case-scoped entity/place/platform/substance dictionary"),
            ("parties.yaml", "matter-parties", "Case-scoped party role seed notes"),
        ):
            fpath = rules_dir / fname
            if not fpath.exists():
                continue
            raw = yaml.safe_load(fpath.read_text(encoding="utf-8")) or {}
            bucket = add_pack(pid, desc, fpath, m_scope, origin="owner_custom")
            if fname == "entities.yaml":
                for p in raw.get("people") or []:
                    if isinstance(p, dict) and p.get("name"):
                        for alias in p.get("aliases") or []:
                            add_entry(bucket, pid, m_scope, "variant", str(alias), canonical=str(p["name"]), category="person", origin="owner_custom", uses=["parser", "search_expand"])
                for pl in raw.get("places") or []:
                    if isinstance(pl, dict) and pl.get("name"):
                        for alias in pl.get("aliases") or []:
                            add_entry(bucket, pid, m_scope, "variant", str(alias), canonical=str(pl["name"]), category="place", origin="owner_custom", uses=["parser", "search_expand", "geo_context"])
                for plat in raw.get("platforms") or []:
                    add_entry(bucket, pid, m_scope, "keyword", str(plat), category="platform", origin="owner_custom", uses=["parser"])
                for sub_cat, terms in (raw.get("substances") or {}).items():
                    for t in terms or []:
                        add_entry(bucket, pid, m_scope, "keyword", str(t), category=f"substance:{sub_cat}", origin="owner_custom", uses=["parser", "search_expand"])
            elif fname == "parties.yaml":
                for role, info in (raw.get("roles") or {}).items():
                    if isinstance(info, dict):
                        for nm in info.get("names") or []:
                            add_entry(bucket, pid, m_scope, "variant", str(nm), canonical=str(role), category="party_role", origin="owner_custom", notes=info.get("notes"), uses=["parser"])

    clean_packs: list[dict[str, Any]] = []
    for p in packs:
        bucket = p.pop("_bucket")
        if bucket:
            p["entry_count"] = len(bucket)
            clean_packs.append(p)
    return clean_packs, entries


def apply_surreal(packs: list[dict[str, Any]], entries: list[dict[str, Any]]) -> None:
    url = os.environ["SURREAL_URL"]
    ns = os.environ["SURREAL_NS"]
    db = os.environ["SURREAL_DB"]
    auth = base64.b64encode(f"{os.environ['SURREAL_USER']}:{os.environ['SURREAL_PASS']}".encode()).decode()

    stmts: list[str] = []
    for p in packs:
        pid = _slug(p["pack_id"]) + "_" + _slug(p["scope"]) + "_" + _slug(p["pack_version"])
        stmts.append(f"UPSERT lexicon_pack:`{pid}` CONTENT {json.dumps(p, ensure_ascii=False)};")
    for e in entries:
        digest = hashlib.sha256(
            f"{e['pack_id']}|{e['pack_version']}|{e['scope']}|{e['kind']}|{e['term']}|{e.get('category') or ''}".encode("utf-8")
        ).hexdigest()[:24]
        stmts.append(f"UPSERT lexicon_entry:`{digest}` CONTENT {json.dumps(e, ensure_ascii=False)};")

    req = urllib.request.Request(
        url,
        data="\n".join(stmts).encode("utf-8"),
        headers={"Authorization": f"Basic {auth}", "surreal-ns": ns, "surreal-db": db, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        result = json.load(resp)
    bad = [r for r in result if r.get("status") != "OK"]
    if bad:
        raise RuntimeError(f"SurrealDB errors: {bad[:3]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rules-dir", type=Path, required=True, help="Directory holding Reference YAML dictionaries")
    ap.add_argument("--matter-id", default=None, help="Optional matter ID for case-scoped entries (parties/entities/variants)")
    ap.add_argument("--matter-term", action="append", default=[], help="Canonical spelling variant term to place in matter scope (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="Print summary and counts without connecting to SurrealDB")
    ap.add_argument("--apply", action="store_true", help="Write packs and entries to SurrealDB from SURREAL_* env vars")
    args = ap.parse_args()

    packs, entries = build_records(args.rules_dir, args.matter_id, {t.lower() for t in args.matter_term})
    print(json.dumps({"packs": len(packs), "entries": len(entries), "pack_ids": [(p["pack_id"], p["scope"], p["entry_count"]) for p in packs]}, indent=2))
    if args.apply:
        apply_surreal(packs, entries)
        print("APPLIED to SurrealDB.")
    elif not args.dry_run:
        print("Pass --dry-run or --apply.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
