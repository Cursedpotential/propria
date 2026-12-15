"""Write the live definitions of one SurrealDB database as SurrealKit schema files.

Used 2026-12-02 to start this project from live analysis/main, and to check for drift: run it, then `git diff` this folder.
An empty diff means the files still match the database.

Inputs (environment, the same names SurrealKit reads): SURREALDB_HOST (http(s)://host:port), SURREALDB_NAMESPACE,
  SURREALDB_NAME, SURREALDB_USER, SURREALDB_PASSWORD. Argument: the output folder (default: database/schema beside this file).
Outputs: 00_types.surql (in dependency order), 01_analyzers.surql, 02_functions.surql, tables/<name>.surql (the table, its
  fields, indexes and events as the database reports them, each with OVERWRITE so a file re-applies).
Left out: database users (their definitions carry password hashes), buckets (one per cell, made at run time), SurrealKit's own
  `__` tables, and per-run raw tables (`run_<12 hex>` and `run_<12 hex>_import_*`).
Effects: reads the database with INFO statements; rewrites the output folder's files. Writes nothing to the database.
Byline: Claude Code · Fable 5.2 · 2026-12-02 (Stele TASK-299; Matt's storage-design answer Q14 B).
"""
import base64
import json
import os
import pathlib
import re
import sys
import urllib.request

DUMP = """LET $db = INFO FOR DB;
RETURN { tables: $db.tables, functions: $db.functions, analyzers: $db.analyzers, types: $db.types,
  per_table: $db.tables.keys().map(|$t| { LET $i = INFO FOR TABLE $t;
    RETURN { t: $t, fields: $i.fields, indexes: $i.indexes, events: $i.events } }) };"""
RUNTIME_TABLE = re.compile(r"^(__.*|run_[0-9a-f]{12}(_import_.*)?)$")


def dump() -> dict:
    """Return the database's definitions: tables, functions, analyzers, types and each table's fields, indexes and events."""
    env = os.environ
    auth = base64.b64encode(f"{env['SURREALDB_USER']}:{env['SURREALDB_PASSWORD']}".encode()).decode()
    request = urllib.request.Request(env["SURREALDB_HOST"].rstrip("/") + "/sql", data=DUMP.encode(), headers={
        "Accept": "application/json", "Authorization": "Basic " + auth,
        "Surreal-NS": env["SURREALDB_NAMESPACE"], "Surreal-DB": env["SURREALDB_NAME"]})
    with urllib.request.urlopen(request, timeout=120) as response:
        last = json.load(response)[-1]
    if last["status"] != "OK":
        raise SystemExit(f"INFO failed: {last['result']}")
    return last["result"]


def overwrite(statement: str) -> str:
    """Add OVERWRITE after DEFINE <KIND> and end the statement with a semicolon and newline."""
    return re.sub(r"^DEFINE (\w+) ", r"DEFINE \1 OVERWRITE ", statement.rstrip().rstrip(";"), count=1) + ";\n"


def types_in_order(types: dict) -> list:
    """Return the DEFINE TYPE statements so that each type comes after the types it names."""
    order, left = [], dict(types)
    while left:
        ready = [n for n, d in left.items()
                 if not any(re.search(rf"\b{o}\b", d.split(" AS ", 1)[1]) for o in left if o != n)]
        if not ready:
            raise SystemExit(f"type cycle: {sorted(left)}")
        order += [left.pop(n) for n in sorted(ready)]
    return order


def write_schema(info: dict, out: pathlib.Path) -> tuple[int, int]:
    """Mirror a catalog read to the working schema directory and return counts."""
    (out / "tables").mkdir(parents=True, exist_ok=True)

    def write(path: pathlib.Path, lines: list) -> int:
        path.write_text("".join(lines), encoding="utf-8", newline="\n")
        return len(lines)

    count = write(out / "00_types.surql", [overwrite(s) for s in types_in_order(info["types"])])
    count += write(out / "01_analyzers.surql", [overwrite(info["analyzers"][k]) for k in sorted(info["analyzers"])])
    count += write(out / "02_functions.surql", [overwrite(info["functions"][k]) + "\n" for k in sorted(info["functions"])])
    per_table = {p["t"]: p for p in info["per_table"]}
    kept = sorted(t for t in info["tables"] if not RUNTIME_TABLE.match(t))
    for stale in set(p.stem for p in (out / "tables").glob("*.surql")) - set(kept):
        (out / "tables" / f"{stale}.surql").unlink()
    for table in kept:
        p = per_table[table]
        lines = [info["tables"][table]] + [p[g][k] for g in ("fields", "indexes", "events") for k in sorted(p[g])]
        count += write(out / "tables" / f"{table}.surql", [overwrite(s) for s in lines])
    return len(kept), count


def main() -> None:
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).parent / "database" / "schema"
    tables, definitions = write_schema(dump(), out)
    print(f"{tables} tables, {definitions} definitions written to {out}")


if __name__ == "__main__":
    main()
