"""Cutover step: per-table counts and full exports of every surreal-case database being moved (runs on ovh-files as root).

Byline: Claude Code · Opus 5.5 · 2026-11-13. Owner: "Run it now", "Migrate it too".
Reads admin creds from /root/.secrets/surreal-cutover-admin.json (never printed). Writes
/data/probata/exchange/surreal-docs/final-20261113/{<ns>__<db>.surql, counts.json, sha256.txt}.
"""
import base64, hashlib, json, os, sys, urllib.request

OUT = "/data/probata/exchange/surreal-docs/final-20261113"
DBS = [("brain", "brain_system"), ("brain", "brain_tenant_context"), ("consignatio", "intake"),
       ("container_studio", "workspace"), ("court_filing_system", "documents"), ("intake", "context"),
       ("probata", "docs"), ("probata_memory", "memory"), ("propria", "platform"), ("propria", "index")]
creds = json.load(open("/root/.secrets/surreal-cutover-admin.json"))[sys.argv[1] if len(sys.argv) > 1 else "case"]
BASE = sys.argv[2] if len(sys.argv) > 2 else "http://100.91.190.107:8471"
AUTH = "Basic " + base64.b64encode(f"{creds['user']}:{creds['pass']}".encode()).decode()


def sql(ns, db, q):
    req = urllib.request.Request(BASE + "/sql", data=q.encode(), method="POST",
                                 headers={"Authorization": AUTH, "Accept": "application/json", "surreal-ns": ns, "surreal-db": db})
    return json.load(urllib.request.urlopen(req, timeout=1800))


def counts():
    out = {}
    for ns, db in DBS:
        tables = sorted((sql(ns, db, "INFO FOR DB;")[0]["result"].get("tables") or {}).keys())
        q = "".join(f"SELECT count() AS n FROM `{t}` GROUP ALL;" for t in tables)
        res = sql(ns, db, q) if tables else []
        out[f"{ns}/{db}"] = {t: ((r.get("result") or [{}])[0].get("n", 0) if r.get("status") == "OK" else "ERR")
                             for t, r in zip(tables, res)}
        print(f"counts {ns}/{db}: {len(tables)} tables, {sum(v for v in out[f'{ns}/{db}'].values() if isinstance(v, int))} rows", flush=True)
    return out


def export(ns, db):
    path = f"{OUT}/{ns}__{db}.surql"
    req = urllib.request.Request(BASE + "/export", method="GET",
                                 headers={"Authorization": AUTH, "Accept": "application/octet-stream", "surreal-ns": ns, "surreal-db": db})
    h = hashlib.sha256(); size = 0
    with urllib.request.urlopen(req, timeout=7200) as r, open(path, "wb") as f:
        while chunk := r.read(8 << 20):
            f.write(chunk); h.update(chunk); size += len(chunk)
    print(f"export {ns}/{db}: {size} bytes sha256 {h.hexdigest()}", flush=True)
    return path, size, h.hexdigest()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    json.dump(counts(), open(f"{OUT}/counts.json", "w"), indent=1)
    with open(f"{OUT}/sha256.txt", "w") as s:
        for ns, db in DBS:
            path, size, digest = export(ns, db)
            s.write(f"{digest}  {os.path.basename(path)}  {size}\n"); s.flush()
    print("done", flush=True)
