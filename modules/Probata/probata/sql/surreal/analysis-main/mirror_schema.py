"""Write the live definitions of one SurrealDB database as SurrealKit schema files (used once, 2026-12-02, to start this project).

Inputs: the INFO dump (main_info.json), the DEFINE TYPE dump (main_types.json), an output folder.
Outputs: 00_types.surql (in dependency order), 01_analyzers.surql, 02_functions.surql, tables/<name>.surql (table, fields,
indexes, events, as the database reports them, each with OVERWRITE so a file re-applies). Users and buckets are left out.
Effects: writes files only.
"""
import json, re, sys, pathlib
info, types, out = sys.argv[1], json.load(open(sys.argv[2])), pathlib.Path(sys.argv[3])
r = json.load(open(info))[-1]["result"]
(out / "tables").mkdir(parents=True, exist_ok=True)

def ow(s):
    """Add OVERWRITE after DEFINE <KIND> and end the statement with a semicolon."""
    return re.sub(r"^DEFINE (\w+) ", r"DEFINE \1 OVERWRITE ", s.rstrip().rstrip(";"), count=1) + ";\n"

order, left = [], dict(types)
while left:
    ready = [n for n, d in left.items() if not any(re.search(rf"\b{o}\b", d.split(" AS ", 1)[1]) for o in left if o != n)]
    if not ready:
        raise SystemExit(f"type cycle: {sorted(left)}")
    for n in sorted(ready):
        order.append(left.pop(n))
write = lambda p, lines: p.write_text("".join(lines), encoding="utf-8", newline="\n")
write(out / "00_types.surql", [ow(s) for s in order])
write(out / "01_analyzers.surql", [ow(r["analyzers"][k]) for k in sorted(r["analyzers"])])
write(out / "02_functions.surql", [ow(r["functions"][k]) + "\n" for k in sorted(r["functions"])])
n = len(order) + len(r["analyzers"]) + len(r["functions"])
per = {p["t"]: p for p in r["per_table"]}
for t in sorted(r["tables"]):
    p = per[t]
    lines = [r["tables"][t]] + [p[g][k] for g in ("fields", "indexes", "events") for k in sorted(p[g])]
    write(out / "tables" / f"{t}.surql", [ow(s) for s in lines])
    n += len(lines)
print("statements written:", n)
