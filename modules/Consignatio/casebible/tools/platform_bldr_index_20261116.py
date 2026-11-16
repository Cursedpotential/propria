"""Build the Unity code index `platform_bldr.code.*` (what exists in the platform's code, where, and who calls it).

Owner 2026-11-16 09:41-09:44 (Matt): Unity also catalogs "functions and modules and plugins and things like that",
in the catalog he named "platform_bldr"; hard rule: "before working on any function or schema or code or feature you
pull the index first."

Inputs: --repo (a checkout of Cursedpotential/propria at the main commit to index), --plugins (a checkout of
  Cursedpotential/propria-plugins), --coolify (the sanitized Coolify dump written by `--coolify-dump`, optional).
  Nothing is parsed by new parsers where one already exists: symbols and imports come from smart-explore's
  tree-sitter walker (`plugins/search/smart_explore.py` in the plugins checkout); Python Temporal Activities and
  Workflows, MCP tools, CLIs and plugin skills/commands/agents/MCP servers come from the wiki inventory generator
  (`generate_wiki_inventory.py`, this folder). This file adds what neither covers: docstrings for every symbol, Go
  Temporal registrations with their constant names resolved, task queues, API routes, TS/Go MCP tools, database
  tables, registries, compose services, Coolify apps, and call edges.
Outputs: three external Delta tables on B2, registered in Unity (schema `platform_bldr.code`, created if missing):
  entries  s3://salem-data/propria/unity/platform_bldr/entries  one row per thing (overwrite each run)
  calls    s3://salem-data/propria/unity/platform_bldr/calls    one row per call site to an indexed name (overwrite)
  runs     s3://salem-data/propria/unity/platform_bldr/runs     one row per run: commits, counts (append)
  Every row records the commit it was built from. Columns are STRING or LONG only (Unity's sibling mapping).
Side effects: three Delta commits and, the first time, Unity POST /schemas and POST /tables. One writer per table
  (B2 refuses Delta's conditional PUT; two writers lose commits): run only through platform_bldr_refresh_20261116.sh.
  `--dry-run` prints counts and writes nothing. `--coolify-dump OUT` (run as root, stdlib only) reads the Coolify API
  with /data/probata/secrets/coolify-api.env and writes app/service fields without secrets, plus only the
  TEMPORAL_TASK_QUEUE values of app environments.
Run: see platform_bldr_refresh_20261116.sh (ovh-files; git fetch as root, the index as ubuntu, like
  unity_files_refresh_b2.py).
Byline: Claude Code · Opus 5.5 · 2026-11-16
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
UNITY = "http://100.91.190.107:8078/api/2.1/unity-catalog"
CATALOG, SCHEMA_NAME = "platform_bldr", "code"
BASE = "s3://salem-data/propria/unity/platform_bldr"
COOLIFY = "http://100.98.98.38:8000/api/v1"
DOC_MAX = 4000

ENTRY_COLUMNS = [
    ("entry_id", "string"), ("kind", "string"), ("name", "string"), ("qualified_name", "string"),
    ("repo", "string"), ("path", "string"), ("line", "long"), ("end_line", "long"), ("language", "string"),
    ("module", "string"), ("summary", "string"), ("doc", "string"), ("signature", "string"),
    ("task_queue", "string"), ("queue_source", "string"), ("http_method", "string"), ("route_path", "string"),
    ("extra_json", "string"), ("path_label", "string"), ("search_text", "string"), ("commit", "string"),
    ("indexed_at", "string"),
]
CALL_COLUMNS = [
    ("repo", "string"), ("caller_path", "string"), ("caller_name", "string"), ("caller_line", "long"),
    ("callee_name", "string"), ("call_line", "long"), ("resolution", "string"), ("callee_matches", "long"),
    ("commit", "string"),
]
RUN_COLUMNS = [
    ("run_id", "string"), ("indexed_at", "string"), ("propria_commit", "string"), ("plugins_commit", "string"),
    ("entries_rows", "long"), ("calls_rows", "long"), ("counts_json", "string"),
]
TABLE_COMMENTS = {
    "entries": "Platform code index: modules, files, functions, classes, Temporal workflows/Activities with queues, "
               "API routes, MCP tools, plugins/skills, compose services, Coolify apps, DB tables, registries; "
               "path:line, first docstring line, commit (platform_bldr_index_20261116.py)",
    "calls": "Call sites to indexed names: caller path:line -> callee name; resolution temporal_name (Temporal "
             "Execute*/execute_* target) or name_match (lexical; callee_matches = indexed symbols with that name)",
    "runs": "One row per platform_bldr index run: commits indexed, row counts, docstring completeness by kind",
}
TEMPORAL_CALLS = {  # callee -> index of the argument that names the target, per language
    "go": {"ExecuteActivity": 1, "ExecuteLocalActivity": 1, "ExecuteChildWorkflow": 1, "ExecuteWorkflow": 2,
           "SignalWithStartWorkflow": 5},
    "python": {"execute_activity": 0, "execute_local_activity": 0, "start_activity": 0, "execute_child_workflow": 0,
               "start_child_workflow": 0, "execute_workflow": 0, "start_workflow": 0},
}


# ---------------------------------------------------------------- helpers


def sh(*cmd: str, cwd: Path | None = None) -> str:
    """Run a command and return stdout; raise on a non-zero exit."""
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True).stdout


def load(name: str, path: Path):
    """Import a Python file by path (reuses existing extractors without copying them)."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def path_label(path: str) -> str:
    """Label (never filter) forks, retired/archived copies and tests by path; the row stays in the index."""
    p = "/" + path.lower()
    labels = []
    if "/forks/" in p or "/vendored/" in p or "/xplorer-copilot/" in p:
        labels.append("fork")
    if re.search(r"/(to_be_deleted|_retired|_stale|_superseded|archive|archives|parked|retired)[^/]*/", p):
        labels.append("retired_or_archive")
    if re.search(r"(/tests?/|_test\.go$|/test_[^/]*\.py$|\.test\.[jt]sx?$|\.spec\.[jt]sx?$)", p):
        labels.append("test")
    return ",".join(labels)


def module_of(repo: str, path: str) -> str:
    """Name the owning module: modules/<A>/<B> in the monorepo, plugins/<name> in the plugins repo."""
    parts = path.split("/")
    if repo == "propria-plugins":
        return "/".join(parts[:2]) if parts[0] in ("plugins", "forks") and len(parts) > 2 else parts[0]
    if parts[0] == "modules" and len(parts) > 3:
        return "/".join(parts[:3])
    return "/".join(parts[:2]) if len(parts) > 2 else parts[0]


def clean_doc(lines: list[str]) -> str:
    """Strip comment markers from a comment block and return the text."""
    out = []
    for line in lines:
        s = line.strip()
        s = re.sub(r"^(///?|--|#!?|/\*\*?|\*/|\*)\s?", "", s)
        s = re.sub(r"\s*\*/$", "", s)
        out.append(s)
    return "\n".join(out).strip()


def comment_above(lines: list[str], start: int) -> str:
    """Return the comment block directly above 1-based line *start*, skipping decorators/attributes."""
    i = start - 2
    while i >= 0 and re.match(r"^\s*(@|#\[)", lines[i]):
        i -= 1
    block = []
    if i >= 0 and lines[i].strip().endswith("*/"):
        while i >= 0:
            block.append(lines[i])
            if lines[i].strip().startswith("/*"):
                break
            i -= 1
    else:
        while i >= 0 and re.match(r"^\s*(//|--|#(?![!\[]))", lines[i]):
            block.append(lines[i])
            i -= 1
    return clean_doc(list(reversed(block)))


def first_line(text: str) -> str:
    """Return the first non-empty line of *text*, trimmed to 300 characters."""
    return next((s.strip() for s in (text or "").splitlines() if s.strip()), "")[:300]


def split_args(text: str) -> list[str]:
    """Split a call's argument text at top-level commas (text excludes the outer parentheses)."""
    out, depth, cur, quote = [], 0, [], None
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


def balanced(text: str, open_at: int) -> str:
    """Return the text inside the parenthesis that opens at *open_at*."""
    depth, quote = 0, None
    for j in range(open_at, len(text)):
        ch = text[j]
        if quote:
            if ch == "\\":
                continue
            if ch == quote:
                quote = None
            continue
        if ch in "\"`'" and depth:
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[open_at + 1:j]
    return text[open_at + 1:open_at + 2000]


def line_at(text: str, offset: int) -> int:
    """1-based line number of character *offset* in *text*."""
    return text.count("\n", 0, offset) + 1


# ---------------------------------------------------------------- Coolify dump (root, stdlib only)

SAFE_APP_FIELDS = ("uuid", "name", "description", "git_repository", "git_branch", "git_commit_sha", "base_directory",
                   "docker_compose_location", "build_pack", "status", "fqdn", "server_status", "watch_paths",
                   "last_online_at")


def coolify_dump(out: Path) -> None:
    """Write Coolify applications and services (no secret fields) plus TEMPORAL_TASK_QUEUE values to *out*."""
    token = re.search(r"^COOLIFY_API_TOKEN=(.+)$", Path("/data/probata/secrets/coolify-api.env").read_text(),
                      re.M).group(1).strip()

    def get(path):
        req = urllib.request.Request(COOLIFY + path, headers={"Authorization": "Bearer " + token})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)

    apps = []
    for a in get("/applications"):
        row = {k: a.get(k) for k in SAFE_APP_FIELDS}
        dest = a.get("destination") or {}
        row["server"] = (dest.get("server") or {}).get("name") if isinstance(dest, dict) else None
        try:
            envs = get(f"/applications/{a['uuid']}/envs")
            queue = [e for e in envs if e.get("key") == "TEMPORAL_TASK_QUEUE"]
            row["temporal_task_queue"] = sorted({e.get("value") for e in queue if not e.get("is_preview")} - {None})
            row["temporal_task_queue_preview"] = sorted({e.get("value") for e in queue if e.get("is_preview")} - {None})
        except (urllib.error.URLError, ValueError) as exc:
            row["temporal_task_queue_error"] = type(exc).__name__
        apps.append(row)
    services = []
    for s in get("/services"):
        services.append({k: s.get(k) for k in ("uuid", "name", "description", "status", "service_type")}
                        | {"server": ((s.get("server") or {}).get("name") if isinstance(s.get("server"), dict) else None)})
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"fetched_at": datetime.now(timezone.utc).isoformat(), "applications": apps,
                               "services": services}, indent=1))
    os.chmod(out, 0o644)
    print(f"coolify dump: {len(apps)} applications, {len(services)} services -> {out}")


# ---------------------------------------------------------------- the index


class Index:
    """Collect entries and call edges for one repo checkout."""

    def __init__(self, se, wiki, now: str):
        """Keep the reused extractor modules (smart_explore, generate_wiki_inventory) and the run timestamp."""
        self.se, self.wiki, self.now = se, wiki, now
        self.entries: list[dict] = []
        self.calls: list[tuple] = []  # (repo, path, caller_name, caller_line, callee, call_line, resolution)
        self.errors: list[str] = []
        self.symbols_by_dir: dict[tuple, dict[str, list[dict]]] = {}
        self.py_fn_to_name: dict[str, str] = {}  # Python Temporal function/class name -> registered name
        self.go_consts: dict = {}
        self.go_imports: dict = {}
        self.compose_services: list[dict] = []  # where, queue (TEMPORAL_TASK_QUEUE default), apps, text
        self.roots: dict[str, Path] = {}
        self._py_consts: dict[tuple, dict] = {}

    def py_constants(self, repo: str, rel: str) -> dict:
        """Module-level literal constants of one Python file (cached; parsed, never imported)."""
        key = (repo, rel)
        if key not in self._py_consts:
            try:
                tree = ast.parse((self.roots[repo] / rel).read_text("utf8", "replace"))
                self._py_consts[key] = self.wiki._literal_constants(tree)
            except (SyntaxError, KeyError, OSError):
                self._py_consts[key] = {}
        return self._py_consts[key]

    def services_running(self, markers: list[str]) -> tuple[bool, list[dict]]:
        """Compose services whose Dockerfile/command/entrypoint mention a marker (a Go `cmd/<name>` or a Python
        module path); when none match, every service that sets TEMPORAL_TASK_QUEUE, flagged as not matched."""
        hits = []
        for s in self.compose_services:
            if not any(m in s["text"] for m in markers):
                continue
            # a supervisord program that runs the worker with its own TEMPORAL_TASK_QUEUE wins over the container's
            override = next((p for p in s["programs"] if any(m in p["command"] for m in markers) and p["queue"]), None)
            hits.append(s if override is None else
                        {**s, "queue": override["queue"], "apps": [], "where": f"{s['where']} {override['where']}"})
        if hits:
            return True, hits
        return False, [s for s in self.compose_services if s["queue"] is not None]

    def add(self, repo, commit, kind, name, path, line, **kw) -> dict:
        """Append one entries row; fills the common columns and the search text."""
        lang = kw.pop("language", None) or self.se.EXT_LANG.get(os.path.splitext(path)[1].lower(), "")
        doc = (kw.pop("doc", "") or "")[:DOC_MAX]
        if doc.strip() in ("Missing docstring.", "Missing module docstring.", "Description not supplied."):
            doc = ""  # the reused generators' placeholders count as no docstring
        summary = kw.pop("summary", None) or first_line(doc)
        extra = kw.pop("extra", None)
        row = {c: None for c, _ in ENTRY_COLUMNS}
        row.update(kind=kind, name=str(name), qualified_name=kw.pop("qualified_name", None) or str(name), repo=repo,
                   path=path, line=int(line or 0), end_line=int(kw.pop("end_line", None) or line or 0), language=lang,
                   module=module_of(repo, path), summary=summary, doc=doc, path_label=path_label(path),
                   extra_json=json.dumps(extra, default=str, sort_keys=True) if extra else None, commit=commit,
                   indexed_at=self.now, **kw)
        row["entry_id"] = hashlib.sha256(f"{repo}:{path}:{row['line']}:{kind}:{name}".encode()).hexdigest()
        row["search_text"] = " ".join(x for x in (
            self.se.tokenize(row["name"], row["qualified_name"] or "", path), kind, lang, summary.lower(),
            (row.get("task_queue") or "").lower(), (row.get("route_path") or "").lower()) if x)
        self.entries.append(row)
        return row

    # ------------------------------------------------ symbols, files, docstrings, calls (all languages)

    def code(self, root: Path, repo: str, commit: str, files: list[str]) -> None:
        """Symbols and file rows for every tracked code file, with docstrings and call sites."""
        se = self.se
        for rel in files:
            lang = se.EXT_LANG.get(os.path.splitext(rel)[1].lower())
            if not lang:
                continue
            try:
                text = (root / rel).read_text("utf8", "replace")
                tree = se.get_parser(lang).parse(text)
                src = text.encode("utf8")
                syms = se.extract_symbols(tree, src)
            except Exception as exc:  # parse failure stays visible in the run counts
                self.errors.append(f"{repo}:{rel}: {type(exc).__name__}")
                continue
            lines = text.splitlines()
            pydocs = {}
            module_doc = ""
            if lang == "python":
                try:
                    mod = ast.parse(text)
                    module_doc = ast.get_docstring(mod) or ""
                    for n in ast.walk(mod):
                        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                            pydocs[n.lineno] = ast.get_docstring(n) or ""
                except SyntaxError:
                    self.errors.append(f"{repo}:{rel}: python SyntaxError (docstrings)")
            else:
                head = 0
                while head < len(lines) and not lines[head].strip():
                    head += 1
                block = []
                while head < len(lines) and re.match(r"^\s*(//|/\*|\*|#(?!!)|--)", lines[head]):
                    block.append(lines[head])
                    head += 1
                module_doc = clean_doc(block)
            self.add(repo, commit, "file", rel.rsplit("/", 1)[-1], rel, 1, end_line=len(lines), doc=module_doc,
                     qualified_name=rel, language=lang)
            d = (repo, os.path.dirname(rel))
            for name, kind, parent, sl, el, sig in syms:
                doc = pydocs.get(sl, "") if lang == "python" else comment_above(lines, sl)
                row = self.add(repo, commit, kind, name, rel, sl, end_line=el, signature=sig, doc=doc,
                               qualified_name=f"{parent}.{name}" if parent else name, language=lang)
                self.symbols_by_dir.setdefault(d, {}).setdefault(name, []).append(row)
            self._calls(tree, src, repo, rel, lang)

    def _calls(self, tree, src: bytes, repo: str, rel: str, lang: str) -> None:
        """Record every call site (callee = last identifier of the called expression) with its enclosing symbol."""
        se = self.se
        out = self.calls
        temporal = TEMPORAL_CALLS.get(lang, {})
        rel = sys.intern(rel)

        def walk(node, encl):
            k = node.kind()
            if k in se.NODE_KIND:
                n = se.node_name(node, src)
                if n:
                    encl = (sys.intern(n), node.start_position().row + 1)
            if k in ("call", "call_expression", "method_invocation", "invocation_expression"):
                fn = node.child_by_field_name("function") or node.child_by_field_name("name")
                if fn is not None:
                    ftxt = src[fn.start_byte():fn.end_byte()].decode("utf8", "replace")
                    m = re.search(r"([A-Za-z_]\w*)\s*(?:<[^<>]*>)?\s*$", ftxt)
                    if m:
                        callee = sys.intern(m.group(1))
                        atxt = ""
                        if callee in temporal:  # argument text only where it names a Temporal target
                            args = node.child_by_field_name("arguments")
                            atxt = src[args.start_byte():args.end_byte()].decode("utf8", "replace")[:600] if args else ""
                        out.append((repo, rel, encl[0], encl[1], callee, node.start_position().row + 1, atxt, lang))
            for i in range(node.child_count()):
                walk(node.child(i), encl)

        walk(tree.root_node(), ("<module>", 0))

    # ------------------------------------------------ modules and registries

    def modules(self, root: Path, repo: str, commit: str, files: list[str]) -> None:
        """Module rows: Go packages, Python packages, go.mod / package.json / pyproject projects, top folders."""
        go_pkgs: dict[str, list[str]] = {}
        for rel in files:
            if rel.endswith(".go") and not rel.endswith("_test.go"):
                go_pkgs.setdefault(os.path.dirname(rel), []).append(rel)
        for d, gofiles in go_pkgs.items():
            doc, pkg, line, at = "", "", 1, gofiles[0]
            for rel in sorted(gofiles, key=lambda r: (not r.endswith("/doc.go"), r)):
                lines = (root / rel).read_text("utf8", "replace").splitlines()
                for i, s in enumerate(lines):
                    m = re.match(r"^package\s+(\w+)", s)
                    if m:
                        pkg = pkg or m.group(1)
                        c = comment_above(lines, i + 1)
                        if c and not doc and not c.lower().startswith("byline"):
                            doc, at, line = c, rel, i + 1
                        break
                if doc:
                    break
            self.add(repo, commit, "module", pkg or os.path.basename(d), at, line, doc=doc, language="go",
                     qualified_name=d, extra={"kind": "go_package", "dir": d, "files": len(gofiles)})
        for rel in files:
            base = rel.rsplit("/", 1)[-1]
            try:
                if base == "__init__.py":
                    doc = ast.get_docstring(ast.parse((root / rel).read_text("utf8", "replace"))) or ""
                    self.add(repo, commit, "module", os.path.basename(os.path.dirname(rel)) or rel, rel, 1, doc=doc,
                             language="python", qualified_name=os.path.dirname(rel), extra={"kind": "python_package"})
                elif base == "go.mod":
                    m = re.search(r"^module\s+(\S+)", (root / rel).read_text(), re.M)
                    self.add(repo, commit, "module", m.group(1) if m else rel, rel, 1, language="go",
                             extra={"kind": "go_module"})
                elif base == "package.json" and "node_modules" not in rel:
                    pj = json.loads((root / rel).read_text("utf8"))
                    self.add(repo, commit, "module", pj.get("name") or os.path.dirname(rel), rel, 1,
                             doc=pj.get("description") or "", language="javascript",
                             extra={"kind": "npm_package", "scripts": sorted((pj.get("scripts") or {}).keys())})
                elif base == "pyproject.toml":
                    import tomllib
                    pp = tomllib.loads((root / rel).read_text("utf8")).get("project", {})
                    self.add(repo, commit, "module", pp.get("name") or os.path.dirname(rel), rel, 1,
                             doc=pp.get("description") or "", language="python",
                             extra={"kind": "python_project", "scripts": pp.get("scripts")})
                elif re.search(r"(?i)(^|/)(registry|catalog|formats)[^/]*\.(ya?ml|json|toml)$|REGISTRY[^/]*\.md$", rel) \
                        and "node_modules" not in rel:
                    text = (root / rel).read_text("utf8", "replace")
                    summ = ""
                    if rel.endswith(".json"):
                        try:
                            blob = json.loads(text)
                            summ = blob.get("description", "") if isinstance(blob, dict) else ""
                        except ValueError:
                            pass
                    summ = summ or next((s.lstrip("#> ").strip() for s in text.splitlines()
                                         if s.strip() and not s.startswith("---")), "")
                    self.add(repo, commit, "registry", base, rel, 1, summary=summ[:300], doc=text[:DOC_MAX],
                             language=os.path.splitext(rel)[1].lstrip("."))
            except Exception as exc:
                self.errors.append(f"{repo}:{rel}: module row {type(exc).__name__}")
        tops = set()
        for rel in files:
            parts = rel.split("/")
            if parts[0] in ("modules", "plugins", "forks") and len(parts) > 2:
                tops.add("/".join(parts[:2]))
            if parts[0] == "modules" and len(parts) > 3:
                tops.add("/".join(parts[:3]))
        for top in sorted(tops):
            for readme in ("AGENTS.md", "README.md"):
                if (root / top / readme).is_file():
                    text = (root / top / readme).read_text("utf8", "replace")
                    summ = next((s.lstrip("#> ").strip() for s in text.splitlines()
                                 if s.strip() and not s.startswith(("---", "> _Byline", "_Byline"))), "")
                    self.add(repo, commit, "module", top.split("/")[-1], f"{top}/{readme}", 1, summary=summ[:300],
                             doc=text[:DOC_MAX], qualified_name=top, language="markdown",
                             extra={"kind": "top_module"})
                    break

    # ------------------------------------------------ Python (existing generator)

    def python_inventory(self, root: Path, repo: str, commit: str, top: str) -> dict:
        """Python Temporal declarations, MCP tools and CLIs through generate_wiki_inventory, widened to *top*."""
        self.wiki.CONSIGNATIO_SOURCE_ROOTS = (top,)
        inv = self.wiki.consignatio_inventory(root)
        self.errors.extend(f"{repo}: {e}" for e in inv["errors"])
        kinds = {"temporal_activities": "temporal_activity", "temporal_workflows": "temporal_workflow",
                 "mcp_tools": "mcp_tool", "human_commands": "cli", "unresolved_declarations": None}
        if repo == "propria-plugins":  # plugin MCP tools and scripts come from plugin_inventory (no duplicates)
            kinds = {k: v for k, v in kinds.items() if k not in ("mcp_tools", "human_commands")}
        for key, kind in kinds.items():
            for r in inv[key]:
                k = kind or ("temporal_activity" if "activity" in r.get("category", "") else
                             "temporal_workflow" if "workflow" in r.get("category", "") else
                             "mcp_tool" if "tool" in r.get("category", "") else "unresolved")
                src = r["source"]
                doc = r.get("docstring") or r.get("summary") or ""
                doc = "" if doc.strip() in ("Missing docstring.", "Missing module docstring.") else doc
                self.add(repo, commit, k, r["name"], src["path"], src.get("line", 1), language="python",
                         doc=doc, signature=r.get("signature"),
                         extra={x: r.get(x) for x in ("name_resolution", "registration_source", "invocation",
                                                      "flags", "inputs", "outputs", "effects") if r.get(x)})
        return inv

    def python_queues(self, root: Path, files: list[str]) -> list[dict]:
        """Find Python `Worker(..., task_queue=...)` calls and resolve the queue (literal, constant, env default)."""
        workers = []
        for rel in files:
            if not rel.endswith(".py"):
                continue
            text = (root / rel).read_text("utf8", "replace")
            if "task_queue" not in text or "Worker(" not in text:
                continue
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            consts = self.wiki._literal_constants(tree)
            names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
                    {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
            assigns = {}
            for n in ast.walk(tree):
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                    assigns[n.targets[0].id] = n.value
            imported = set()  # path suffixes of the modules this worker file imports
            for n in ast.walk(tree):
                if isinstance(n, ast.ImportFrom):
                    if n.level:
                        base = os.path.dirname(rel)
                        for _ in range(n.level - 1):
                            base = os.path.dirname(base)
                        base = "/".join(x for x in (base, (n.module or "").replace(".", "/")) if x)
                    else:
                        base = (n.module or "").replace(".", "/")
                    imported.add(base + ".py")
                    imported.update(f"{base}/{al.name}.py" for al in n.names)
                elif isinstance(n, ast.Import):
                    imported.update(al.name.replace(".", "/") + ".py" for al in n.names)
            for n in ast.walk(tree):
                if not (isinstance(n, ast.Call) and ast.unparse(n.func).split(".")[-1] == "Worker"):
                    continue
                kw = next((k.value for k in n.keywords if k.arg == "task_queue"), None)
                if kw is None:
                    continue
                expr = assigns.get(kw.id, kw) if isinstance(kw, ast.Name) else kw
                env, value = None, None
                if isinstance(expr, ast.Call) and ast.unparse(expr.func) in ("os.environ.get", "os.getenv", "environ.get"):
                    env = expr.args[0].value if expr.args and isinstance(expr.args[0], ast.Constant) else None
                    if len(expr.args) > 1:
                        d = expr.args[1]
                        value = d.value if isinstance(d, ast.Constant) else consts.get(getattr(d, "id", ""), None)
                elif isinstance(expr, ast.Constant):
                    value = expr.value
                elif isinstance(expr, ast.Name):
                    value = consts.get(expr.id)
                workers.append({"path": rel, "line": n.lineno, "env": env, "default": value, "names": names,
                                "imports": imported, "expr": ast.unparse(kw),
                                "module": rel[:-3].replace("/", ".")})
        return workers

    # ------------------------------------------------ Go Temporal, routes, MCP tools

    def go(self, root: Path, repo: str, commit: str, files: list[str], compose_env: dict, coolify: dict) -> None:
        """Go Temporal registrations with resolved names and queues, Go routes and Go MCP tools."""
        mods = {}
        for rel in files:
            if rel.endswith("go.mod"):
                m = re.search(r"^module\s+(\S+)", (root / rel).read_text(), re.M)
                if m:
                    mods[m.group(1)] = os.path.dirname(rel)
        raw: dict[str, dict[str, tuple]] = {}  # dir -> const name -> (expression text, file)
        consts: dict[str, dict[str, str]] = {}  # dir -> const name -> resolved string value
        imports: dict[str, dict[str, str]] = {}  # file -> alias -> dir
        texts = {}
        for rel in files:
            if not rel.endswith(".go") or rel.endswith("_test.go"):
                continue
            text = (root / rel).read_text("utf8", "replace")
            texts[rel] = text
            d = os.path.dirname(rel)
            for block in re.findall(r"(?ms)^const\s*\((.*?)^\)", text):  # raw expressions, resolved below
                for name, val in re.findall(r'(?m)^\s*(\w+)\s*(?:[\w.]+\s*)?=\s*("[^"\n]*"|[^\n"]+?)\s*(?://[^\n]*)?$',
                                            block):
                    raw.setdefault(d, {})[name] = (val, rel)
            for name, val in re.findall(r'(?m)^const\s+(\w+)\s*(?:[\w.]+\s*)?=\s*("[^"\n]*"|[^\n"]+?)\s*(?://[^\n]*)?$',
                                        text):
                raw.setdefault(d, {})[name] = (val, rel)
            amap = {}
            for alias, ipath in re.findall(r'(?m)^\s*(?:import\s+)?(\w+\s+)?"([\w./-]+)"\s*$', text):
                for mpath, mdir in mods.items():
                    if ipath == mpath or ipath.startswith(mpath + "/"):
                        idir = os.path.normpath(os.path.join(mdir, ipath[len(mpath):].lstrip("/"))).replace("\\", "/")
                        amap[(alias.strip() or ipath.rsplit("/", 1)[-1])] = idir
            imports[rel] = amap

        def const_value(d: str, name: str, depth: int = 0):
            """Resolve constant *name* of package dir *d* to a string (follows aliases to other constants)."""
            if name in consts.get(d, {}):
                return consts[d][name]
            if name not in raw.get(d, {}) or depth > 8:
                return None
            expr, frel = raw[d][name]
            value, _ = resolve(expr, frel, depth + 1)
            if value is not None:
                consts.setdefault(d, {})[name] = value
            return value

        def resolve(expr: str, rel: str, depth: int = 0):
            """Resolve a Go name expression (literal, string(X), X, pkg.X) to (value, how) or (None, "unresolved")."""
            e = expr.strip()
            m = re.fullmatch(r"string\((.*)\)", e)
            e = m.group(1).strip() if m else e
            if re.fullmatch(r'"[^"]*"', e):
                return e[1:-1], "literal"
            if re.fullmatch(r"\w+", e):
                v = const_value(os.path.dirname(rel), e, depth)
                if v is not None:
                    return v, "package constant"
            m = re.fullmatch(r"(\w+)\.(\w+)", e)
            if m:
                idir = imports.get(rel, {}).get(m.group(1))
                v = const_value(idir, m.group(2), depth) if idir else None
                if v is not None:
                    return v, f"constant {m.group(1)}.{m.group(2)}"
            return None, "unresolved"

        # package import graph for queue attribution
        pkg_imports: dict[str, set] = {}
        for rel, amap in imports.items():
            pkg_imports.setdefault(os.path.dirname(rel), set()).update(amap.values())

        def closure(d):
            seen, todo = {d}, [d]
            while todo:
                for n in pkg_imports.get(todo.pop(), ()):
                    if n not in seen:
                        seen.add(n)
                        todo.append(n)
            return seen

        workers = []
        for rel, text in texts.items():
            for m in re.finditer(r"\bworker\.New\(", text):
                args = split_args(balanced(text, m.end() - 1))
                if len(args) < 2:
                    continue
                value, how = resolve(args[1], rel)
                env = None
                if value is None:
                    field = args[1].split(".")[-1]
                    for orel, otext in texts.items():
                        if os.path.dirname(orel) != os.path.dirname(rel):
                            continue
                        fm = re.search(rf'\b{field}:\s*[^\n]*?(?:Getenv|require\w*|env\w*)\(\s*"(\w+)"', otext)
                        if fm:
                            env = fm.group(1)
                            break
                    dm = re.search(rf'\.{args[1].split(".")[-1]}\s*=\s*(\w+)\s*$', "\n".join(
                        t for r2, t in texts.items() if os.path.dirname(r2) == os.path.dirname(rel)), re.M)
                    if dm and const_value(os.path.dirname(rel), dm.group(1)) is not None:
                        value, how = const_value(os.path.dirname(rel), dm.group(1)), f"default constant {dm.group(1)}"
                workers.append({"dir": os.path.dirname(rel), "path": rel, "line": line_at(text, m.start()),
                                "expr": args[1], "value": value, "how": how, "env": env,
                                "reach": closure(os.path.dirname(rel))})
        mains = {os.path.dirname(r) for r, t in texts.items() if re.search(r"(?m)^package main\b", t)}
        main_reach = {m: closure(m) for m in mains}

        def queue_for(d: str) -> tuple[str, str]:
            """Queues of every Go worker whose package imports *d* (directly or not), with where each came from."""
            queues, sources = set(), []
            for w in workers:
                if d not in w["reach"]:
                    continue
                cmds = [m for m, reach in main_reach.items() if w["dir"] in reach]
                markers = [f"cmd/{os.path.basename(c)}" for c in cmds] or [w["dir"]]
                q, src = queue_values(w["value"], w["env"], self.services_running(markers), coolify, w["path"])
                queues |= q
                sources.append(f"worker {w['path']}:{w['line']} worker.New(.., {w['expr']}) -> {src}")
            return ",".join(sorted(queues)), "; ".join(sources) or "no Go worker.New found that imports this package"

        for rel, text in texts.items():
            d = os.path.dirname(rel)
            for m in re.finditer(r"\.Register(Workflow|Activity)(WithOptions)?\(", text):
                kind = "temporal_" + m.group(1).lower()
                inner = balanced(text, m.end() - 1)
                args = split_args(inner)
                if not args or "interface{}" in args[0]:
                    continue  # interface method declarations
                fn = args[0]
                impl = fn.split(".")[-1]
                cands = self.symbols_by_dir.get((repo, d), {}).get(impl, [])
                if not cands and "." in fn:
                    idir = imports.get(rel, {}).get(fn.split(".")[0])
                    cands = self.symbols_by_dir.get((repo, idir), {}).get(impl, []) if idir else []
                if not cands and "." in fn:  # method on a struct value: look across the repo by method name
                    cands = [r for (rp, _), names in self.symbols_by_dir.items() if rp == repo
                             for r in names.get(impl, []) if r["language"] == "go"]
                impl_row = cands[0] if len(cands) == 1 else None
                name, how = None, "function-name default"
                if m.group(2) and len(args) > 1:
                    nm = re.search(r"\bName:\s*([^,}]+)", args[1])
                    cm = re.fullmatch(r"\w+(?:\.\w+)?\((.+)\)", args[1].strip())
                    target = nm.group(1) if nm else cm.group(1) if cm else None
                    if target:
                        name, how = resolve(target, rel)
                    if name is None:
                        name, how = f"UNRESOLVED: {args[1][:120]}", "unresolved"
                elif not cands:
                    name, how = (f"UNRESOLVED: {fn[:120]} (a struct value registers each exported method under its "
                                 f"own name)"), "unresolved"
                else:
                    name = impl
                q, qsrc = queue_for(d)
                self.add(repo, commit, kind, name, rel, line_at(text, m.start()), language="go",
                         doc=impl_row["doc"] if impl_row else "", signature=f"{m.group(0)}{inner[:200]})",
                         task_queue=q, queue_source=qsrc,
                         extra={"name_resolution": how, "implementation": fn,
                                "implementation_at": f"{impl_row['path']}:{impl_row['line']}" if impl_row else
                                f"{len(cands)} candidates" if cands else "not found"})
            for m in re.finditer(r'\.(HandleFunc|Handle|Get|Post|Put|Patch|Delete|Method)\(\s*"((?:[A-Z]+ )?/[^"]*)"', text):
                route = m.group(2)
                method = route.split(" ")[0] if " " in route else (m.group(1).upper() if m.group(1) not in
                                                                    ("HandleFunc", "Handle", "Method") else "ANY")
                path = route.split(" ", 1)[-1]
                rest = split_args(balanced(text, text.index("(", m.start())))
                handler = rest[1] if len(rest) > 1 else ""
                hname = re.sub(r"\(.*", "", handler).split(".")[-1]
                hrow = (self.symbols_by_dir.get((repo, d), {}).get(hname) or [None])[0]
                self.add(repo, commit, "route", f"{method} {path}", rel, line_at(text, m.start()), language="go",
                         http_method=method, route_path=path, doc=hrow["doc"] if hrow else "",
                         signature=m.group(0)[1:], extra={"handler": handler[:200]})
            for m in re.finditer(r'mcp\.NewTool\(\s*"([\w.-]+)"', text):
                self.add(repo, commit, "mcp_tool", m.group(1), rel, line_at(text, m.start()), language="go",
                         doc=comment_above(text.splitlines(), line_at(text, m.start())))
        for d in list(raw):  # resolve every constant once, for Temporal call targets in resolve_calls
            for name in list(raw[d]):
                const_value(d, name)
        self.go_consts, self.go_imports = consts, imports

    def python_queue_rows(self, repo: str, py_workers: list[dict], compose_env: dict, coolify: dict) -> None:
        """Attach task queues to Python Temporal rows from the worker files that reference their function names."""
        for row in self.entries:
            if row["repo"] != repo or row["language"] != "python" or \
                    row["kind"] not in ("temporal_activity", "temporal_workflow"):
                continue
            m = re.search(r"(?:async\s+def|def|class)\s+(\w+)", row.get("signature") or "")
            fn = m.group(1) if m else row["name"]
            self.py_fn_to_name[fn] = row["name"]
            queues, sources = set(), []
            for w in py_workers:
                if w["path"] == row["path"]:
                    why = "is in the worker file"
                elif any(row["path"].endswith(s) for s in w["imports"]):
                    why = f"imports {row['path'].rsplit('/', 1)[-1]}"
                elif fn in w["names"] or row["name"] in w["names"]:
                    why = f"names {fn} (lexical)"
                else:
                    continue
                parts = w["module"].split(".")
                markers = [".".join(parts[i:]) for i in range(len(parts) - 1)] + \
                          ["/".join(parts[i:]) + ".py" for i in range(len(parts) - 1)]
                q, src = queue_values(w["default"], w["env"], self.services_running(markers), coolify, w["path"])
                queues |= q
                sources.append(f"python worker {w['path']}:{w['line']} {why} -> {src}")
            row["task_queue"] = ",".join(sorted(queues))
            row["queue_source"] = "; ".join(sources) or "no Python Worker(...) found that references it"
            row["search_text"] += " " + row["task_queue"].lower()

    # ------------------------------------------------ Python routes, TS/JS routes and MCP tools

    def routes_py_ts(self, root: Path, repo: str, commit: str, files: list[str]) -> None:
        """FastAPI/Starlette decorator routes (Python) and express/hono-style routes and MCP tools (TS/JS)."""
        for rel in files:
            ext = os.path.splitext(rel)[1]
            if ext == ".py":
                text = (root / rel).read_text("utf8", "replace")
                if not re.search(r"@\w+\.(get|post|put|patch|delete|api_route|websocket)\(", text):
                    continue
                try:
                    tree = ast.parse(text)
                except SyntaxError:
                    continue
                prefixes = {}
                for n in ast.walk(tree):
                    if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and len(n.targets) == 1 \
                            and isinstance(n.targets[0], ast.Name):
                        for k in n.value.keywords:
                            if k.arg == "prefix" and isinstance(k.value, ast.Constant):
                                prefixes[n.targets[0].id] = k.value.value
                for n in ast.walk(tree):
                    if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    for dec in n.decorator_list:
                        if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                                and dec.func.attr in ("get", "post", "put", "patch", "delete", "api_route", "websocket")
                                and dec.args and isinstance(dec.args[0], ast.Constant)
                                and isinstance(dec.args[0].value, str)):
                            continue
                        owner = ast.unparse(dec.func.value)
                        path = prefixes.get(owner, "") + dec.args[0].value
                        method = dec.func.attr.upper() if dec.func.attr not in ("api_route",) else "ANY"
                        self.add(repo, commit, "route", f"{method} {path}", rel, dec.lineno, language="python",
                                 http_method=method, route_path=path, doc=ast.get_docstring(n) or "",
                                 signature=f"{'async def' if isinstance(n, ast.AsyncFunctionDef) else 'def'} {n.name}",
                                 extra={"handler": n.name, "router": owner,
                                        "prefix_note": "router prefix from this file only; include_router prefixes "
                                                       "applied elsewhere are not added"})
            elif ext in (".ts", ".tsx", ".js", ".mjs", ".cjs"):
                if "node_modules" in rel:
                    continue
                text = (root / rel).read_text("utf8", "replace")
                lines = text.splitlines()
                for m in re.finditer(r"\b(app|router|server|api|hono|r)\.(get|post|put|patch|delete|all)\(\s*['\"`](/[^'\"`]*)", text):
                    ln = line_at(text, m.start())
                    self.add(repo, commit, "route", f"{m.group(2).upper()} {m.group(3)}", rel, ln,
                             http_method=m.group(2).upper(), route_path=m.group(3), doc=comment_above(lines, ln),
                             signature=lines[ln - 1].strip()[:200])
                for m in re.finditer(r"\b(?:server|mcp|mcpServer)\.(?:tool|registerTool)\(\s*['\"]([\w.-]+)['\"]\s*,?\s*(['\"`])?", text):
                    ln = line_at(text, m.start())
                    desc = ""
                    if m.group(2):
                        rest = text[m.end():m.end() + 600]
                        desc = rest.split(m.group(2), 1)[0]
                    self.add(repo, commit, "mcp_tool", m.group(1), rel, ln, doc=desc or comment_above(lines, ln),
                             signature=lines[ln - 1].strip()[:200])

    # ------------------------------------------------ database objects

    def db_objects(self, root: Path, repo: str, commit: str, files: list[str]) -> None:
        """Tables, views, functions and schemas from SQL/SurrealQL files and SQL strings in code; migration files."""
        sql_re = re.compile(r"(?i)\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:UNLOGGED\s+|TEMP(?:ORARY)?\s+)?"
                            r"(TABLE|MATERIALIZED\s+VIEW|VIEW|FUNCTION|SCHEMA)\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"`]+)")
        surql_re = re.compile(r"(?i)\bDEFINE\s+(TABLE|FUNCTION|ANALYZER)\s+(?:OVERWRITE\s+|IF\s+NOT\s+EXISTS\s+)?([\w:.`]+)")
        for rel in files:
            ext = os.path.splitext(rel)[1].lower()
            if ext not in (".sql", ".surql", ".py", ".go", ".ts", ".js", ".mjs"):
                continue
            text = (root / rel).read_text("utf8", "replace")
            lines = text.splitlines()
            lang = {"sql": "sql", "surql": "surrealql"}.get(ext.lstrip("."), self.se.EXT_LANG.get(ext, ""))
            if ext in (".sql", ".surql") and re.search(r"(?i)(^|/)migrations?/|/\d{3,}[_-][^/]*\.(sql|surql)$", rel):
                self.add(repo, commit, "db_migration", rel.rsplit("/", 1)[-1], rel, 1, language=lang,
                         doc=clean_doc([s for s in lines[:12] if re.match(r"^\s*(--|//|#)", s)]))
            for rx, store in ((sql_re, "sql"), (surql_re, "surrealdb")):
                if ext == ".surql" and store == "sql":
                    continue
                for m in rx.finditer(text):
                    obj = re.sub(r"\s+", "_", m.group(1).lower())
                    name = m.group(2).strip('"`')
                    if name.upper() in ("IF", "AS", "ON") or name.startswith("{"):
                        continue
                    ln = line_at(text, m.start())
                    self.add(repo, commit, f"db_{'view' if 'view' in obj else obj}", name, rel, ln, language=lang,
                             doc=comment_above(lines, ln), signature=lines[ln - 1].strip()[:200],
                             extra={"store": store, "statement": obj, "in_code": ext not in (".sql", ".surql")})

    # ------------------------------------------------ plugins (existing generator)

    def plugins(self, root: Path, commit: str) -> None:
        """Plugin, skill, command, agent, MCP server, MCP tool and script rows through plugin_inventory."""
        registered = json.loads((root / ".claude-plugin/marketplace.json").read_text("utf8"))["plugins"]
        names = {p["name"] for p in registered}
        for path in sorted((root / "plugins").glob("*/.claude-plugin/plugin.json")):
            meta = json.loads(path.read_text("utf8"))
            if meta.get("name") not in names:
                registered.append({**meta, "source": path.parent.parent.relative_to(root).as_posix(), "registered": False})

        def rel(p):
            return Path(p).resolve().relative_to(root.resolve()).as_posix()

        for reg in sorted(registered, key=lambda p: p["name"]):
            inv = self.wiki.plugin_inventory(root, reg, {})
            base = rel(inv["source_root"]) if Path(inv["source_root"]).exists() else reg.get("source", "")
            self.add("propria-plugins", commit, "plugin", inv["name"], base + "/.claude-plugin/plugin.json", 1,
                     doc=inv.get("description") or "", language="json",
                     extra={"version": inv.get("version"), "registered": inv.get("registered"),
                            "errors": inv.get("errors")})
            for key, kind in (("skills", "skill"), ("commands", "plugin_command"), ("agents", "agent")):
                for item in inv[key]:
                    self.add("propria-plugins", commit, kind, item["name"], rel(item["source"]["path"]), 1,
                             doc=str(item.get("description") or ""), language="markdown",
                             qualified_name=f"{inv['name']}:{item['name']}",
                             extra={"plugin": inv["name"], "invocation": item.get("invocation"),
                                    "argument_hint": item.get("argument_hint")})
            for item in inv["mcp_servers"]:
                self.add("propria-plugins", commit, "mcp_server", item["name"], rel(item["source"]["path"]), 1,
                         language="json", qualified_name=f"{inv['name']}:{item['name']}",
                         summary=f"MCP server ({item['transport']}) declared by plugin {inv['name']}",
                         extra={"plugin": inv["name"], "transport": item["transport"],
                                "configuration_names": item["configuration_names"]})
            for item in inv["mcp_tools"]:
                self.add("propria-plugins", commit, "mcp_tool", item["name"], rel(item["source"]["path"]),
                         item["source"].get("line", 1), language="python", doc=item.get("description") or "",
                         qualified_name=f"{inv['name']}:{item['name']}", extra={"plugin": inv["name"]})
            for item in inv["scripts"]:
                self.add("propria-plugins", commit, "cli", item["name"], rel(item["source"]["path"]), 1,
                         language="python", doc=item.get("description") or "",
                         qualified_name=f"{inv['name']}:{item['name']}",
                         extra={"plugin": inv["name"], "classification": item.get("classification"),
                                "flags": item.get("flags")})

    # ------------------------------------------------ compose services and Coolify apps

    def deploy(self, root: Path, repo: str, commit: str, files: list[str], coolify: dict) -> dict:
        """Compose service rows, Coolify app/service rows joined to their compose file; returns env -> values."""
        import yaml
        env_values: dict[str, list[tuple]] = {}
        compose_files = [r for r in files if re.search(r"\.ya?ml$", r) and
                         (re.search(r"(compose|deploy/)", r) and "node_modules" not in r)]
        apps_by_compose: dict[str, list[dict]] = {}
        for app in (coolify or {}).get("applications", []):
            if (app.get("git_repository") or "").endswith("/" + repo):
                cpath = os.path.normpath((app.get("base_directory") or "/") + "/" +
                                         (app.get("docker_compose_location") or "")).replace("\\", "/").lstrip("/")
                apps_by_compose.setdefault(cpath, []).append(app)
        for rel in compose_files:
            text = (root / rel).read_text("utf8", "replace")
            try:
                doc = yaml.safe_load(text)
            except yaml.YAMLError:
                continue
            if not isinstance(doc, dict) or not isinstance(doc.get("services"), dict):
                continue
            head = clean_doc([s for s in text.splitlines()[:15] if s.lstrip().startswith("#")])
            for svc, spec in doc["services"].items():
                spec = spec if isinstance(spec, dict) else {}
                m = re.search(rf"(?m)^\s{{2}}{re.escape(str(svc))}:\s*$", text)
                ln = line_at(text, m.start()) if m else 1
                env = spec.get("environment") or {}
                keys = sorted(env.keys()) if isinstance(env, dict) else sorted(str(e).split("=", 1)[0] for e in env)
                queue = None
                if isinstance(env, dict) and "TEMPORAL_TASK_QUEUE" in env:
                    raw = str(env["TEMPORAL_TASK_QUEUE"])
                    dm = re.fullmatch(r"\$\{\w+:?-([^}]*)\}", raw)
                    queue = dm.group(1) if dm else raw
                build = spec.get("build")
                dockerfile_text = ""
                programs: list[dict] = []
                if isinstance(build, dict) and build.get("dockerfile"):
                    # Coolify's base directory makes compose-relative paths ambiguous: try the compose folder with
                    # its context, the path as repo-relative, then the dockerfile under each ancestor folder.
                    cdir, df = os.path.dirname(rel), build["dockerfile"]
                    cands = [os.path.join(cdir, build.get("context") or ".", df), df]
                    a = cdir
                    while a:
                        cands.append(os.path.join(a, df))
                        a = os.path.dirname(a)
                    for c in cands:
                        c = os.path.normpath(c).replace("\\", "/")
                        if not c.startswith("..") and (root / c).is_file():
                            dockerfile_text = (root / c).read_text("utf8", "replace")
                            for conf in sorted((root / os.path.dirname(c)).glob("*.conf")):  # supervisord programs
                                ctext = conf.read_text("utf8", "replace")
                                for pm in re.finditer(r"(?ms)^\[program:([\w-]+)\](.*?)(?=^\[|\Z)", ctext):
                                    cm = re.search(r"(?m)^command\s*=\s*(.+)$", pm.group(2))
                                    qm = re.search(r'TEMPORAL_TASK_QUEUE="?([\w.-]+)', pm.group(2))
                                    programs.append({"where": f"{os.path.dirname(c)}/{conf.name} [program:{pm.group(1)}]",
                                                     "command": cm.group(1) if cm else "",
                                                     "queue": qm.group(1) if qm else None})
                            break
                self.compose_services.append({
                    "where": f"{rel}:{ln} service {svc}", "queue": queue, "programs": programs,
                    "apps": [a["name"] for a in apps_by_compose.get(rel, [])],
                    "text": dockerfile_text + "\n" + json.dumps(spec.get("command") or "") + "\n" +
                            json.dumps(spec.get("entrypoint") or "")})
                if queue is not None:
                    env_values.setdefault("TEMPORAL_TASK_QUEUE", []).append(self.compose_services[-1])
                self.add(repo, commit, "compose_service", str(svc), rel, ln, language="yaml", summary=first_line(head),
                         qualified_name=f"{rel}#{svc}",
                         extra={"image": spec.get("image"), "build": build, "command": spec.get("command"),
                                "env_keys": keys, "coolify_apps": [a["name"] for a in apps_by_compose.get(rel, [])]})
        for cpath, apps in apps_by_compose.items():
            for app in apps:
                self.add(repo, commit, "deploy_app", app["name"], cpath, 1, language="yaml",
                         qualified_name=app["uuid"], summary=app.get("description") or
                         f"Coolify app {app['name']} on {app.get('server')} ({app.get('status')})",
                         extra={k: app.get(k) for k in ("uuid", "server", "status", "git_branch", "git_commit_sha",
                                                       "base_directory", "docker_compose_location", "fqdn",
                                                       "build_pack", "temporal_task_queue", "watch_paths")}
                         | {"compose_in_repo": (root / cpath).is_file()})
        return env_values

    def deploy_other(self, coolify: dict, commit_by_repo: dict) -> None:
        """Coolify apps built from other repos and Coolify one-click services (no compose file in these repos)."""
        for app in (coolify or {}).get("applications", []):
            repo = (app.get("git_repository") or "").rsplit("/", 1)[-1]
            if repo in commit_by_repo:
                continue
            path = os.path.normpath((app.get("base_directory") or "/") + "/" + (app.get("docker_compose_location") or
                                                                              "")).replace("\\", "/").lstrip("/")
            self.add(repo or "coolify", "", "deploy_app", app["name"], path, 1, language="yaml",
                     qualified_name=app["uuid"], summary=app.get("description") or
                     f"Coolify app {app['name']} on {app.get('server')} ({app.get('status')}), repo {app.get('git_repository')}",
                     extra={k: app.get(k) for k in ("uuid", "server", "status", "git_repository", "git_branch",
                                                   "base_directory", "docker_compose_location", "fqdn")})
        for svc in (coolify or {}).get("services", []):
            self.add("coolify", "", "deploy_service", svc["name"], "", 0, language="", qualified_name=svc["uuid"],
                     summary=svc.get("description") or f"Coolify service {svc['name']} on {svc.get('server')}",
                     extra=svc)

    # ------------------------------------------------ call edges

    def resolve_calls(self) -> list[dict]:
        """Turn raw call sites into edges: Temporal targets by registered name, other calls by indexed name."""
        symbol_kinds = {"function", "method", "class", "type", "struct", "interface", "temporal_activity",
                        "temporal_workflow"}
        counts: dict[str, int] = {}
        for r in self.entries:
            if r["kind"] in symbol_kinds:
                counts[r["name"]] = counts.get(r["name"], 0) + 1
        edges = []
        for repo, rel, cname, cline, callee, line, atxt, lang in self.calls:
            table = TEMPORAL_CALLS.get(lang, {})
            if callee in table:
                args = split_args(atxt[1:-1] if atxt.startswith("(") else atxt)
                if lang == "go" and callee == "SignalWithStartWorkflow":
                    target = args[5] if len(args) > 5 else ""
                elif lang == "go":  # the first argument that is not a context or options value names the target
                    rest = [x for x in args if not (
                        re.fullmatch(r"(?i)\w*ctx|ctx\w*|context\.\w+\(.*\)|workflow\.With\w+\(.*\)|\w*(opts|options)"
                                     r"|\w*(options|context)\(.*\)",
                                     x, re.S) or "Options{" in x)]
                    target = rest[0] if rest else ""
                else:
                    i = table[callee]
                    target = args[i] if len(args) > i else ""
                name, how = None, "temporal_unresolved"
                if lang == "go":
                    t = target.strip()
                    if re.fullmatch(r'"[^"]*"', t):
                        name = t[1:-1]
                    else:
                        d = os.path.dirname(rel)
                        e = re.sub(r"^string\((.*)\)$", r"\1", t)
                        if e in self.go_consts.get(d, {}):
                            name = self.go_consts[d][e]
                        elif re.fullmatch(r"\w+\.\w+", e):
                            idir = self.go_imports.get(rel, {}).get(e.split(".")[0])
                            name = self.go_consts.get(idir, {}).get(e.split(".")[1]) if idir else None
                            name = name or (e.split(".")[1] if e.split(".")[0][:1].islower() and idir is None else None)
                        elif re.fullmatch(r"\w+", e):
                            name = e  # a function value: Temporal's default name is the function name
                else:
                    t = target.strip()
                    if re.fullmatch(r"(['\"]).*\1", t):
                        name = t[1:-1]
                    elif re.fullmatch(r"[\w.]+", t):
                        fn = t.split(".")[-2] if t.endswith(".run") and "." in t else t.split(".")[-1]
                        const = self.py_constants(repo, rel).get(fn) if re.fullmatch(r"[A-Z_][A-Z0-9_]*", fn) else None
                        # a module constant holding the name, else a function reference: its registered name
                        name = const if isinstance(const, str) else self.py_fn_to_name.get(fn, fn)
                if name:
                    how = "temporal_name"
                edges.append({"repo": repo, "caller_path": rel, "caller_name": cname, "caller_line": cline,
                              "callee_name": name or f"UNRESOLVED: {target[:150]}", "call_line": line,
                              "resolution": how, "callee_matches": counts.get(name or "", 0)})
            elif callee in counts:
                edges.append({"repo": repo, "caller_path": rel, "caller_name": cname, "caller_line": cline,
                              "callee_name": callee, "call_line": line, "resolution": "name_match",
                              "callee_matches": counts[callee]})
        return edges


def queue_values(default, env, services, coolify, worker_path) -> tuple[set, str]:
    """Resolve a worker's queue: a literal/constant, or env var -> the compose services that run it and Coolify.

    *services* is (matched, list): the compose services whose Dockerfile or command runs the worker, or, when none
    matched, every compose service that sets TEMPORAL_TASK_QUEUE (said so in the source text).
    """
    if default and not env:
        return {default}, f"queue {default!r} in source"
    out, src = set(), []
    if default:
        out.add(default)
        src.append(f"source default {default!r}")
    if env:
        matched, svcs = services
        src.append(f"env {env}" + ("" if matched else f"; no compose service found that runs {worker_path}, so "
                                   f"every compose value of TEMPORAL_TASK_QUEUE is listed"))
        live = {a["name"]: a.get("temporal_task_queue") or [] for a in (coolify or {}).get("applications", [])}
        deployed, defaults = set(), set()
        for s in svcs:
            if env == "TEMPORAL_TASK_QUEUE" and s["queue"]:
                defaults.add(s["queue"])
                src.append(f"compose {s['where']} default {s['queue']!r}")
                for app in s["apps"]:
                    for v in live.get(app, []):
                        deployed.add(v)
                        src.append(f"Coolify app {app} sets {env}={v!r} (deployed value)")
            elif s["queue"] is None or env != "TEMPORAL_TASK_QUEUE":
                src.append(f"compose {s['where']} runs it (no {env} value read)")
        # the value a deployed Coolify app sets is the queue; compose defaults count only when no app sets one
        out |= deployed or defaults
    return {q for q in out if q}, "; ".join(src) or "unresolved"


# ---------------------------------------------------------------- Delta + Unity


def storage_options() -> dict:
    """Return S3 options for B2 from the host rclone remote `b2:`; values are never printed."""
    conf = json.loads(sh("rclone", "config", "dump"))["b2"]
    return {"AWS_ACCESS_KEY_ID": conf["account"], "AWS_SECRET_ACCESS_KEY": conf["key"],
            "AWS_ENDPOINT_URL": "https://s3.us-west-004.backblazeb2.com", "AWS_REGION": "us-west-004",
            "AWS_S3_ALLOW_UNSAFE_RENAME": "true"}


def unity(method: str, path: str, body=None):
    """Call the Unity REST API; return (status, parsed body)."""
    req = urllib.request.Request(UNITY + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode(errors="replace")[:300]}


def register(table: str, columns: list[tuple]) -> str:
    """Create schema platform_bldr.code if missing, then register *table* as an external Delta table if missing."""
    status, _ = unity("GET", f"/schemas/{CATALOG}.{SCHEMA_NAME}")
    if status != 200:
        status, body = unity("POST", "/schemas", {"name": SCHEMA_NAME, "catalog_name": CATALOG,
                                                   "comment": "Platform code index (platform_bldr_index_20261116.py)"})
        if status != 200:
            raise SystemExit(f"Unity schema creation failed: HTTP {status} {body}")
    full = f"{CATALOG}.{SCHEMA_NAME}.{table}"
    status, _ = unity("GET", "/tables/" + full)
    if status == 200:
        return f"{full}: already registered"
    cols = [{"name": n, "type_text": "string" if t == "string" else "bigint",
             "type_name": "STRING" if t == "string" else "LONG", "position": i, "nullable": True,
             "type_json": json.dumps({"name": n, "type": t, "nullable": True, "metadata": {}})}
            for i, (n, t) in enumerate(columns)]
    status, body = unity("POST", "/tables", {
        "name": table, "catalog_name": CATALOG, "schema_name": SCHEMA_NAME, "table_type": "EXTERNAL",
        "data_source_format": "DELTA", "storage_location": f"{BASE}/{table}", "columns": cols,
        "comment": TABLE_COMMENTS[table]})
    if status != 200:
        raise SystemExit(f"Unity registration of {full} failed: HTTP {status} {body}")
    return f"{full}: registered {body.get('table_id', '')}"


def arrow_schema(columns):
    """Build the pyarrow schema for a column list (string / int64)."""
    import pyarrow as pa
    return pa.schema([(n, pa.string() if t == "string" else pa.int64()) for n, t in columns])


def write_table(name: str, rows: list[dict], columns, opts: dict, mode: str) -> int:
    """Write *rows* to the Delta table *name* (overwrite through delta_stream_write, or append); return the version."""
    import pyarrow as pa
    from deltalake import DeltaTable, write_deltalake
    from deltalake.exceptions import TableNotFoundError

    uri = f"{BASE}/{name}"
    schema = arrow_schema(columns)
    try:
        before = DeltaTable(uri, storage_options=opts).version()
    except TableNotFoundError:
        before = -1
    names = [n for n, _ in columns]
    if mode == "append":
        write_deltalake(uri, pa.Table.from_pylist(rows, schema=schema), mode="append" if before >= 0 else "error",
                        storage_options=opts)
    else:
        stream = load("delta_stream_write", HERE / "delta_stream_write.py")

        def batches():
            for i in range(0, len(rows), 50_000):
                yield pa.RecordBatch.from_pylist([{n: r.get(n) for n in names} for r in rows[i:i + 50_000]],
                                                 schema=schema)
        stream.overwrite(uri, batches(), schema, opts)
    after = DeltaTable(uri, storage_options=opts).version()
    if after != before + 1:
        raise SystemExit(f"{name}: version moved {before} -> {after}, expected +1 (another writer?)")
    back = DeltaTable(uri, storage_options=opts).to_pyarrow_dataset().count_rows()
    print(f"{name}: wrote version {after}, read back {back} rows", flush=True)
    return after


# ---------------------------------------------------------------- main


def counts_of(entries: list[dict], calls: list[dict], errors: list[str]) -> dict:
    """Completeness counts: rows and rows with a summary, by kind and language; call resolutions; parse errors."""
    by = {}
    for r in entries:
        k = f"{r['repo']}|{r['kind']}|{r['language']}"
        c = by.setdefault(k, [0, 0])
        c[0] += 1
        c[1] += bool(r["summary"])
    res = {}
    for e in calls:
        res[e["resolution"]] = res.get(e["resolution"], 0) + 1
    unresolved = sum(1 for r in entries if str(r["name"]).startswith("UNRESOLVED"))
    return {"by_repo_kind_language": {k: {"rows": v[0], "with_summary": v[1]} for k, v in sorted(by.items())},
            "calls_by_resolution": res, "unresolved_names": unresolved, "parse_errors": len(errors),
            "parse_error_sample": errors[:30]}


def main() -> None:
    """Build all rows for both checkouts, print completeness counts, and write the three Delta tables."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--plugins", type=Path)
    ap.add_argument("--coolify", type=Path)
    ap.add_argument("--coolify-dump", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--dump", type=Path, help="also write every row as JSON lines to this file (inspection)")
    a = ap.parse_args()
    if a.coolify_dump:
        coolify_dump(a.coolify_dump)
        return
    sys.setrecursionlimit(20000)
    se = load("smart_explore", a.plugins / "plugins/search/smart_explore.py")
    wiki = load("generate_wiki_inventory", HERE / "generate_wiki_inventory.py")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    coolify = json.loads(a.coolify.read_text()) if a.coolify and a.coolify.is_file() else {}
    ix = Index(se, wiki, now)
    commits = {}
    for root, repo in ((a.repo, "propria"), (a.plugins, "propria-plugins")):
        commit = sh("git", "rev-parse", "HEAD", cwd=root).strip()
        commits[repo] = commit
        ix.roots[repo] = root
        files = [f for f in sh("git", "ls-files", "-z", cwd=root).split("\0") if f and (root / f).is_file()]
        print(f"{repo} {commit}: {len(files)} tracked files", flush=True)
        ix.code(root, repo, commit, files)
        ix.modules(root, repo, commit, files)
        compose_env = ix.deploy(root, repo, commit, files, coolify)
        ix.go(root, repo, commit, files, compose_env, coolify)
        ix.routes_py_ts(root, repo, commit, files)
        ix.db_objects(root, repo, commit, files)
        before = len(ix.entries)
        ix.python_inventory(root, repo, commit, "modules" if repo == "propria" else "plugins")
        py_workers = ix.python_queues(root, files)
        ix.python_queue_rows(repo, py_workers, compose_env, coolify)
        print(f"{repo}: python inventory rows {len(ix.entries) - before}, python workers {len(py_workers)}", flush=True)
        if repo == "propria-plugins":
            ix.plugins(root, commit)
    ix.deploy_other(coolify, commits)
    calls = ix.resolve_calls()
    for e in calls:
        e["commit"] = commits.get(e["repo"], "")
    counts = counts_of(ix.entries, calls, ix.errors)
    kinds = {}
    for r in ix.entries:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print("entries by kind:", json.dumps(dict(sorted(kinds.items(), key=lambda x: -x[1]))), flush=True)
    print("completeness (rows / with summary), by repo|kind|language:", flush=True)
    for k, v in counts["by_repo_kind_language"].items():
        if v["rows"] >= 5:
            print(f"  {k}: {v['rows']} / {v['with_summary']}", flush=True)
    print(f"calls {len(calls)} by resolution {counts['calls_by_resolution']}; unresolved names "
          f"{counts['unresolved_names']}; parse errors {counts['parse_errors']}", flush=True)
    if a.dump:  # inspection copy of the rows (JSON lines), e.g. for a dry run
        with open(a.dump, "w") as fh:
            for r in ix.entries:
                fh.write(json.dumps(r) + "\n")
            for e in calls:
                fh.write(json.dumps({"_call": True, **e}) + "\n")
    if a.dry_run:
        print("dry run: nothing written")
        return
    opts = storage_options()
    v_entries = write_table("entries", ix.entries, ENTRY_COLUMNS, opts, "overwrite")
    v_calls = write_table("calls", calls, CALL_COLUMNS, opts, "overwrite")
    run = {"run_id": f"{now}-{commits['propria'][:9]}", "indexed_at": now, "propria_commit": commits["propria"],
           "plugins_commit": commits["propria-plugins"], "entries_rows": len(ix.entries), "calls_rows": len(calls),
           "counts_json": json.dumps(counts | {"entries_version": v_entries, "calls_version": v_calls})}
    write_table("runs", [run], RUN_COLUMNS, opts, "append")
    for table, cols in (("entries", ENTRY_COLUMNS), ("calls", CALL_COLUMNS), ("runs", RUN_COLUMNS)):
        print(register(table, cols), flush=True)


if __name__ == "__main__":
    main()
