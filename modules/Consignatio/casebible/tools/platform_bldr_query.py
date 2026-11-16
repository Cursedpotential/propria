"""Ask the platform code index (Unity `platform_bldr.code.*`) what exists for a topic, or who calls a name.

Owner 2026-11-16 09:44 (Matt), hard rule: "before working on any function or schema or code or feature you pull the
index first." This is the command-line way to pull it; the Platform API serves the same query as
/v1/search?scope=code. Both use one function, app/service/search_code.py in the workbench API (loaded here by path,
so there is one copy of the query).

Inputs: a topic (words; every word must match name, path, kind or first docstring line), or --callers NAME /
  --callees NAME; --kind to narrow (temporal_workflow, temporal_activity, route, mcp_tool, module, function, class,
  method, file, skill, plugin, deploy_app, compose_service, db_table, registry, cli, ...); --limit; --json.
Outputs: the indexed commit and age first, then one line per hit: kind, name, repo:path:line, queue/route, first
  docstring line; and "N more not shown" when the limit cut rows.
Side effects: reads Unity (table locations) and the Delta tables on B2; writes nothing.
Run (ovh-files, as ubuntu, from the index checkout):
  ssh -i ~/.ssh/ovh root@100.91.190.107 "sudo -u ubuntu -H /home/ubuntu/.local/bin/uvx --with deltalake==0.22.3 \
    --with pyarrow==18.1.0 python /home/ubuntu/platform-bldr/repos/propria/modules/Consignatio/casebible/tools/\
platform_bldr_query.py 'container proposal'"
Byline: Claude Code · Opus 5.5 · 2026-11-16
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UNITY = "http://100.91.190.107:8078/api/2.1/unity-catalog"
SEARCH_CODE = (Path(__file__).resolve().parents[3] /
               "Probata/probata/modules/workbench/api/app/service/search_code.py")


def location(table: str) -> str:
    """Return the storage_location Unity has for platform_bldr.code.<table>."""
    with urllib.request.urlopen(f"{UNITY}/tables/platform_bldr.code.{table}", timeout=30) as r:
        return json.load(r)["storage_location"]


def storage_options() -> dict:
    """Return S3 options for B2 from the host rclone remote `b2:`; values are never printed."""
    conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True,
                                     check=True).stdout)["b2"]
    return {"AWS_ACCESS_KEY_ID": conf["account"], "AWS_SECRET_ACCESS_KEY": conf["key"],
            "AWS_ENDPOINT_URL": "https://s3.us-west-004.backblazeb2.com", "AWS_REGION": "us-west-004"}


def main() -> None:
    """Print the indexed commit, then the matching entries or call edges."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("topic", nargs="*")
    ap.add_argument("--kind")
    ap.add_argument("--callers")
    ap.add_argument("--callees")
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    started = time.monotonic()
    spec = importlib.util.spec_from_file_location("search_code", SEARCH_CODE)
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    opts = storage_options()
    run = sc.latest_run_sync(location("runs"), opts)
    if run:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(run["indexed_at"])
        print(f"# platform_bldr index: propria {run['propria_commit'][:9]}, propria-plugins "
              f"{run['plugins_commit'][:9]}, indexed {run['indexed_at']} ({age.days}d {age.seconds // 3600}h ago), "
              f"{run['entries_rows']} entries, {run['calls_rows']} call edges")
    else:
        print("# platform_bldr index is EMPTY: search the code instead and say so")
    if a.callers or a.callees:
        name = a.callers or a.callees
        rows = sc.call_rows_sync(name, a.limit, location("calls"), opts, "callers" if a.callers else "callees")
        if a.json:
            print(json.dumps(rows, indent=1, default=str))
            return
        for r in rows:
            print(f"{r['resolution']:<19} {r['caller_name']} ({r['repo']}:{r['caller_path']}:{r['call_line']}) -> "
                  f"{r['callee_name']}" + (f"  [{r['callee_matches']} symbols share this name]"
                                           if r["resolution"] == "name_match" else ""))
    else:
        rows = sc.code_rows_sync(" ".join(a.topic), a.limit, location("entries"), opts, a.kind)
        if a.json:
            print(json.dumps(rows, indent=1, default=str))
            return
        for r in rows:
            where = f"{r['repo']}:{r['path']}:{r['line']}"
            what = r["task_queue"] and f" queue={r['task_queue']}" or r["route_path"] and f" {r['http_method']} " \
                f"{r['route_path']}" or ""
            label = f" [{r['path_label']}]" if r["path_label"] else ""
            print(f"{r['kind']:<17} {r['name']}  {where}{what}{label}\n{'':17} {r['summary'] or '(no docstring)'}")
    shown = len(rows)
    total = rows[0]["match_count"] if rows else 0
    print(f"# {total} matches" + (f", {total - shown} more not shown (raise --limit or add --kind)" if total > shown
                                   else "") + f" ({time.monotonic() - started:.1f} s)")


if __name__ == "__main__":
    code = 1
    try:
        main()
        code = 0
    finally:
        # deltalake 0.22.3's tokio worker threads keep the interpreter from exiting after a filtered pyarrow read
        # (seen on ovh-files 2026-11-16: the answer printed, then the process hung); leave once output is flushed,
        # also after an error (its traceback is printed first).
        if code:
            import traceback
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
