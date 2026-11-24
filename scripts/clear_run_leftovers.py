"""Clear everything old processing runs wrote, so processing starts fresh (Matt, 2026-11-24 17:29).

Inputs: none; the server address and login come from ~/.secrets/surreal-analysis-admin.env.
Output: the row counts left in each cleared table (all 0 on success).
Effects: deletes run output in propria/platform (context_record, context_generation,
context_stream_receipt, package_chunk_plan, intermediate_publication, intermediate_revision) and
takes every package off the queue in container_studio/workspace. Containers, packages, adoptions and
source files are not touched.
"""
import base64
import json
import pathlib
import re
import urllib.request

RUN_TABLES = (
    "context_record", "context_generation", "context_stream_receipt",
    "package_chunk_plan", "intermediate_publication", "intermediate_revision",
)
env = dict(re.findall(r"^([A-Z_]+)=(.*)$", (pathlib.Path.home() / ".secrets/surreal-analysis-admin.env").read_text(), re.M))
base = re.sub(r"^ws", "http", env["SURREAL_ANALYSIS_URL"].strip()).removesuffix("/rpc").rstrip("/")
login = base64.b64encode(f'{env["SURREAL_ANALYSIS_ADMIN_USER"].strip()}:{env["SURREAL_ANALYSIS_ADMIN_PASS"].strip()}'.encode()).decode()


def run(namespace: str, database: str, sql: str) -> list:
    request = urllib.request.Request(f"{base}/sql", data=sql.encode(), headers={
        "Accept": "application/json", "Authorization": f"Basic {login}",
        "surreal-ns": namespace, "surreal-db": database})
    answer = json.load(urllib.request.urlopen(request, timeout=120))
    bad = [part for part in answer if part.get("status") != "OK"]
    if bad:
        raise SystemExit(f"{namespace}/{database} failed: {bad}")
    return answer


run("propria", "platform", "".join(f"DELETE {table};" for table in RUN_TABLES))
left = run("propria", "platform", "".join(f"SELECT count() FROM {table} GROUP ALL;" for table in RUN_TABLES))
for table, part in zip(RUN_TABLES, left):
    print(f"{table}: {(part['result'] or [{'count': 0}])[0]['count']} left")
run("container_studio", "workspace",
    "UPDATE package SET processing_queued_by = NONE, processing_queue_order = NONE, processing_queued_at = NONE "
    "WHERE processing_queued_at != NONE RETURN NONE;")
queued = run("container_studio", "workspace", "SELECT count() FROM package WHERE processing_queued_at != NONE GROUP ALL;")
print(f"packages still on the queue: {(queued[0]['result'] or [{'count': 0}])[0]['count']}")
