"""Regenerate references/tables.md, functions.md and parameters.md of the vestigia-geo-data skill from a schema dump.

Byline: Claude Code · Fable 5.2 · 2026-11-10
Inputs: argv[1] = a text dump with lines `T|name|kind|comment`, `F|signature|comment`, `P|id|value|description`
  (written on ovh-files by ops/dump_geo_schema.sh from INFO FOR DB and geo_parameter). Output: the three reference
  files beside this script, rewritten. Side effects: none beyond those files. Run after any schema change so the skill
  matches the live database.
Usage: python regenerate_references.py /path/to/geo_schema.txt
"""

import sys
from datetime import date
from pathlib import Path

RAW = {"geo_source", "geo_visit", "geo_activity", "geo_path", "geo_point", "geo_exception"}
DERIVED = {"geo_event", "geo_gap", "geo_location_stats", "geo_next", "geo_within", "geo_review", "geo_leg", "geo_trip"}
ENRICH = {"geo_place", "geo_radar", "geo_radar_cell", "geo_radar_copy", "geo_radar_stage", "geo_home_base", "geo_enrichment_source"}


def role(name: str) -> str:
    """The part a table plays: raw, time lookup, derived cache, enrichment or settings."""
    if name in RAW:
        return "raw (as loaded from the export; never edited)"
    if name.endswith("_t"):
        return "time-keyed lookup (range reads by time)"
    if name.endswith("_d") or name in DERIVED:
        return "derived (a cache rebuilt by functions)"
    if name in ENRICH:
        return "enrichment (kept apart from raw)"
    return "settings" if name == "geo_parameter" else "other"


def main() -> None:
    tables, functions, params = [], [], []
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        parts = line.split("|")
        if parts[0] == "T":
            tables.append((parts[1], parts[2], " / ".join(parts[3:])))
        elif parts[0] == "F":
            functions.append((parts[1], " / ".join(parts[2:])))
        elif parts[0] == "P":
            params.append((parts[1], parts[2], " / ".join(parts[3:])))
    out = Path(__file__).with_name("references")
    head = f"> _Generated from the live database (INFO FOR DB) on {date.today().isoformat()} by regenerate_references.py. The database is the authority._\n\n"
    rows = "".join(f"| `{n}` | {k} | {role(n) if k == 'table' else 'view'} | {c} |\n" for n, k, c in tables)
    (out / "tables.md").write_bytes(("# Tables and views in `analysis/geo`\n\n" + head + "| Name | Kind | Role | Comment in the database |\n|---|---|---|---|\n" + rows).encode())
    rows = "".join(f"| `{sig}` | {c} |\n" for sig, c in functions)
    (out / "functions.md").write_bytes(("# Stored functions in `analysis/geo`\n\n" + head + "Call a function with `RETURN fn::name(args);`. A source argument is `type::record('geo_source', '<sha256>')`.\n\n| Function | What it does (its comment in the database) |\n|---|---|\n" + rows).encode())
    rows = "".join(f"| `{i}` | `{v}` | {d} |\n" for i, v, d in params)
    (out / "parameters.md").write_bytes(("# Adjustable settings (`geo_parameter`)\n\n" + head + "Every threshold the rules use is a row here. Change one with `UPDATE geo_parameter:<id> SET value = …;` and then refresh the caches (see SKILL.md, \"After changing a setting\"), or pass the value to a `_where` function to try it without changing anything.\n\n| Setting | Value | What it controls |\n|---|---|---|\n" + rows).encode())
    print(len(tables), "tables and views,", len(functions), "functions,", len(params), "settings")


if __name__ == "__main__":
    main()
