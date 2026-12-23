"""Check storage configuration in staged additions, a Git range, or the tracked tree."""

import argparse
import ast
import csv
import hashlib
import io
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
CODE_SUFFIXES = {".go", ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".sh", ".ps1", ".rs", ".sql", ".surql",
                 ".bash", ".zsh", ".psm1", ".cmd", ".bat", ".mts", ".cts", ".php", ".java", ".kt", ".cs", ".rb"}
CONFIG_SUFFIXES = {".yaml", ".yml", ".env", ".toml", ".ini", ".conf", ".properties", ".json", ".jsonc", ".tf"}
NON_RUNTIME_DIRS = {
    "archive", "deploy", "docs", "fixtures", "forks", "migrations", "node_modules",
    "snapshots", "testdata", "tests", "vendor", "vendored", "__tests__",
}
CONFIG_OWNERS = {
    "modules/Consignatio/ContainerStudio/src/propria_containerkit/storage_config.py",
    "modules/Consignatio/ContainerStudio/src/propria_containerkit/locations.py",
    "modules/Consignatio/Intake/backend/src/casebible_index/object_store.py",
    "modules/Probata/probata/modules/engine/objectstores/objectstores.go",
    "modules/Probata/probata/modules/engine/objectstores/primary.go",
}
BUCKET = re.compile(
    r"(?<![\w-])(?:salem-data|salem85-drive|vault/propria-containers|casevault\.placement\.vault)(?![\w-])|"
    r"""\blinode://main(?:/|['"`])|\bbucket(?:_?name)?\s*[:=]\s*['"`]main['"`]""",
    re.IGNORECASE,
)
PROVIDER_HOST = re.compile(
    r"\b(?:[\w.{}-]+\.)?(?:linodeobjects\.com|backblazeb2\.com|"
    r"r2\.cloudflarestorage\.com|wasabisys\.com|digitaloceanspaces\.com)\b",
    re.IGNORECASE,
)
HOST_PATH = re.compile(r"/(?:srv/openlist|run/secrets|var/cache/propria-search)(?=/|[\s'\"`]|$)")
STORAGE_ENV = (
    r"(?:PROPRIA_(?:PRIMARY|UPLOAD)_STORAGE_[A-Z_]+|OBJECT_STORES_JSON|SOURCE_ROOTS_JSON|"
    r"INTAKE_OBJECT_STORE_CREDENTIALS|CS_SOURCE_BUCKET|SOURCE_BUCKET|SEARCH_B2_KEY_FILE|"
    r"(?:PRIMARY|UPLOAD)_STORAGE_(?:BUCKET|ENDPOINT|SCHEME)|"
    r"(?:AWS|B2|GDRIVE|LINODE|R2|S3)_(?:[A-Z_]*ENDPOINT[A-Z_]*|"
    r"[A-Z_]*BUCKET[A-Z_]*|[A-Z_]*CONFIG_PATH|ACCESS_KEY_ID|SECRET_ACCESS_KEY))"
)
DIRECT_ENV = re.compile(
    r"\b(?:getenv|Getenv|LookupEnv|environ\.get|env\.get)\s*\(\s*['\"]"
    + STORAGE_ENV
    + r"['\"]|\b(?:environ|env)\s*\[\s*['\"]"
    + STORAGE_ENV
    + r"['\"]\s*\]|\b(?:process\.env\.|\$env:)"
    + STORAGE_ENV
    + r"\b|\$\{?"
    + STORAGE_ENV
    + r"\b"
    + r"|\b(?:Getenv|LookupEnv)\s*\(\s*objectstores\.(?:StoresEnv|SourceRootsEnv)\b"
)
B2_LITERAL = r"""['"`]b2['"`]"""
RETIRED_STORAGE_ACCESS = re.compile(
    r"\bB2_(?:APPLICATION_KEY|KEY_ID|S3_ENDPOINT|REGION)\b"
    r"|(?:casebible-b2\.json|/run/secrets/duckdb-elt-b2)\b"
    r"|\b(?:openStore|resolve|stores|object_store|configured_credentials|_source_s3|_s3_source)"
    r"\(\s*" + B2_LITERAL,
    re.I,
)
B2_DEFAULT = re.compile(
    r"(?i)(?:\b(?:default_?)?(?:primary|upload)(?:_?storage)?_?scheme\b\s*[:=]+\s*"
    + B2_LITERAL
    + r"|\b(?:getenv|get|Getenv)\(\s*['\"]PROPRIA_(?:PRIMARY|UPLOAD)_STORAGE_SCHEME['\"]\s*,\s*"
    + B2_LITERAL
    + r"|PROPRIA_(?:PRIMARY|UPLOAD)_STORAGE_SCHEME[^\r\n]*?(?:\bor\b|\?\?|\|\||:-)\s*"
    + B2_LITERAL
    + r")"
)
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout.decode("utf-8", errors="replace")


def runtime_source(path: str) -> bool:
    file = PurePosixPath(path)
    return (
        path != "scripts/check_storage_config.py"
        and file.suffix in CODE_SUFFIXES
        and not NON_RUNTIME_DIRS.intersection(file.parts[:-1])
        and not file.name.startswith("test_")
        and not file.stem.endswith(("_test", ".test", ".spec", "_generated"))
        and ".generated." not in file.name
    )


def check_source(path: str) -> bool:
    file = PurePosixPath(path)
    if (NON_RUNTIME_DIRS - {"deploy"}).intersection(file.parts[:-1]):
        return False
    if file.name.endswith(("-lock.json", ".lock", ".generated.json")):
        return False
    return (runtime_source(path) or file.suffix.lower() in CONFIG_SUFFIXES
            or file.name.startswith((".env", "Dockerfile", "Containerfile"))
            or file.name in {"Makefile", "Caddyfile", "pre-commit", "pre-push"}
            or ("deploy" in file.parts and file.suffix in CODE_SUFFIXES))


def added_lines(comparison: str):
    path = ""
    line_number = 0
    in_hunk = False
    patch = git(
        "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--find-renames", "--unified=0",
        "--diff-filter=ACMR", "--src-prefix=a/", "--dst-prefix=b/", comparison, "--",
    )
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
            path = ""
        elif not in_hunk and line.startswith("+++ "):
            target = line[4:].rstrip("\t")
            if target.startswith('"'):
                target = ast.literal_eval(target)
            path = target.removeprefix("b/")
        elif match := HUNK.match(line):
            in_hunk = True
            line_number = int(match[1])
        elif in_hunk and line.startswith(("+", " ")):
            if line.startswith("+") and check_source(path):
                yield path, line_number, line[1:]
            line_number += 1


def tracked_lines():
    for path in git("ls-files", "--cached", "-z").split("\0"):
        if check_source(path):
            file = ROOT / path
            if file.is_file() and not file.is_symlink():
                for line_number, line in enumerate(
                    file.read_text(encoding="utf-8", errors="replace").splitlines(), 1
                ):
                    yield path, line_number, line


FUNCTION_SUFFIXES = (".py", ".go", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
FUNCTION_PATHS = tuple("*" + suffix for suffix in FUNCTION_SUFFIXES)


def function_files(revision: str | None, *, all_paths=False):
    """Read path-to-blob mappings from the index or the requested tree."""
    if revision is None:
        records = git("ls-files", "--stage", "-z", "--", *FUNCTION_PATHS)
    else:
        records = git("ls-tree", "-r", "-z", revision)
    for record in records.split("\0"):
        if not record:
            continue
        metadata, path = record.split("\t", 1)
        if not path.endswith(FUNCTION_SUFFIXES) or not (all_paths or check_source(path)):
            continue
        mode, kind_or_oid, oid_or_stage = metadata.split()
        if mode not in {"100644", "100755"}:
            continue
        if revision is not None:
            yield path, oid_or_stage
        elif oid_or_stage == "0":
            yield path, kind_or_oid


def function_blobs(files: dict[str, str]):
    """Read bounded batches without launching Git separately for every file."""
    entries = list(files.items())
    for offset in range(0, len(entries), 128):
        batch = entries[offset:offset + 128]
        output = subprocess.run(
            ["git", "cat-file", "--batch"],
            cwd=ROOT,
            input="".join(f"{oid}\n" for _, oid in batch).encode("ascii"),
            stdout=subprocess.PIPE,
            check=True,
        ).stdout
        with io.BytesIO(output) as stream:
            for path, oid in batch:
                header = stream.readline().split()
                if len(header) != 3 or header[:2] != [oid.encode("ascii"), b"blob"]:
                    raise RuntimeError(f"Cannot read Git blob for {path}")
                yield path, stream.read(int(header[2]))
                stream.read(1)


def python_implementations(source: bytes, path: str, identifiers=None):
    try:
        tree = ast.parse(source, filename=path)
    except (SyntaxError, ValueError):
        # Language-version and syntax checks are owned by the Python build.
        return
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = node.body[1:] if ast.get_docstring(node) is not None else node.body
        statement_count = sum(
            isinstance(child, ast.stmt) and not isinstance(child, ast.Pass)
            for statement in body
            for child in ast.walk(statement)
        )
        if statement_count < 5:
            continue
        implementation = (
            type(node).__name__,
            ast.dump(node.args),
            tuple(ast.dump(decorator) for decorator in node.decorator_list),
            tuple(ast.dump(statement) for statement in body),
        )
        fingerprint = hashlib.sha256(repr(implementation).encode("utf-8")).digest()
        if identifiers is not None:
            # Equal bodies must mention the same identifiers. Skip unrelated
            # blobs before parsing them, keeping the full comparison in CI.
            names = {
                child.id.encode("ascii")
                for statement in body for child in ast.walk(statement)
                if isinstance(child, ast.Name) and child.id.isascii()
            }
            identifiers[fingerprint] = sorted(names, key=len, reverse=True)[:3]
        yield fingerprint, node.name, node.lineno


# Only complete, top-level block functions. Keep the entire signature and
# exact body so different receiver types, string literals and types stay distinct.
_DECLARATION = re.compile(
    rb"^(?:func (?:\([^()\n]*\) )?|(?:export )?(?:default )?(?:async )?function |"
    rb"(?:export )?const )(?P<name>[A-Za-z_$][\w$]*)(?P<rest>[^\n]*\{)[ \t]*$",
    re.MULTILINE,
)
_END_BLOCK = re.compile(rb"^};?[ \t]*$", re.MULTILINE)


def language(path):
    return b"py" if path.endswith(".py") else b"go" if path.endswith(".go") else b"js"


def function_bodies(source: bytes, path: str, identifiers=None):
    if path.endswith(".py"):
        yield from python_implementations(source, path, identifiers)
        return
    source = source.replace(b"\r\n", b"\n")
    family = language(path)
    for start in _DECLARATION.finditer(source):
        if b"const " in start[0] and b"=>" not in start["rest"]:
            continue
        end = _END_BLOCK.search(source, start.end())
        if end is None:
            continue
        body = source[start.end():end.start()]
        lines = [line for line in body.splitlines() if line.strip() and not line.lstrip().startswith(b"//")]
        if len(lines) < 5 or not all(line.startswith((b" ", b"\t")) for line in lines):
            continue
        signature = source[start.start():start.start("name")] + start["rest"]
        fingerprint = hashlib.sha256(family + signature + body).digest()
        if identifiers is not None:
            identifiers[fingerprint] = [max(lines, key=len)]
        yield fingerprint, start["name"].decode("ascii"), 1 + source.count(b"\n", 0, start.start())


def duplicate_functions(comparison: str, audit: bool, *, all_paths=False):
    occurrences = defaultdict(list)
    candidates = defaultdict(list)
    identifiers = {}
    if audit:
        files = dict(function_files(None, all_paths=all_paths))
        sources = (
            (path, (ROOT / path).read_bytes())
            for path in files
            if (ROOT / path).is_file() and not (ROOT / path).is_symlink()
        )
    else:
        statuses = iter(git(
            "diff", "--name-status", "-z", "--find-renames", "--diff-filter=AMR",
            comparison, "--", *FUNCTION_PATHS,
        ).rstrip("\0").split("\0"))
        original_paths = {}
        for status in statuses:
            if not status:
                break
            original = next(statuses)
            path = next(statuses) if status.startswith("R") else original
            if path.endswith(FUNCTION_SUFFIXES) and check_source(path):
                original_paths[path] = original
        if not original_paths:
            return
        if comparison == "--cached":
            base, target = "HEAD", None
        else:
            base, dots, target = re.split(r"(\.{2,3})", comparison, maxsplit=1)
            target = target or "HEAD"
            base = base or "HEAD"
            if dots == "...":
                base = git("merge-base", base, target).strip()
        families = {language(path) for path in original_paths}
        files = {path: oid for path, oid in function_files(target) if language(path) in families}
        originals = set(original_paths.values())
        previous_files = {path: oid for path, oid in function_files(base) if path in originals}
        previous = {
            path: Counter((fingerprint, name) for fingerprint, name, _ in function_bodies(source, path))
            for path, source in function_blobs(previous_files)
        }
        changed_files = {path: oid for path, oid in files.items() if path in original_paths}
        for path, source in function_blobs(changed_files):
            implementations = list(function_bodies(source, path, identifiers))
            prior_names = previous.get(original_paths[path], Counter())
            prior_counts = Counter()
            for (fingerprint, _), count in prior_names.items():
                prior_counts[fingerprint] += count
            new_counts = Counter(fingerprint for fingerprint, _, _ in implementations)
            for fingerprint, name, definition in implementations:
                location = (path, definition, name)
                occurrences[fingerprint].append(location)
                if prior_names[fingerprint, name]:
                    prior_names[fingerprint, name] -= 1
                elif new_counts[fingerprint] > prior_counts[fingerprint]:
                    candidates[fingerprint].append(location)
        if not candidates:
            return
        sources = function_blobs({path: oid for path, oid in files.items() if path not in changed_files})

    for path, source in sources:
        if not audit and (not path.endswith(".py") or source.isascii()) and not any(
            all(name in source for name in identifiers[key]) for key in candidates
        ):
            continue
        for fingerprint, name, definition in function_bodies(source, path):
            location = (path, definition, name)
            if audit or fingerprint in candidates:
                occurrences[fingerprint].append(location)
            if audit:
                candidates[fingerprint].append(location)

    for fingerprint, changes in candidates.items():
        matches = occurrences[fingerprint]
        if len(matches) < 2:
            continue
        for path, line, name in changes:
            sibling_path, sibling_line, sibling_name = next(
                match for match in matches if match != (path, line, name)
            )
            yield path, line, (
                f"Function {name} duplicates {sibling_name} at "
                f"{sibling_path}:{sibling_line}; reuse one implementation"
            )


DEPLOYMENT_HOST = re.compile(
    r"(?<![\w.])(?:192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))"
    r"(?:\.\d{1,3}){2}(?![\w.])"
    r"|(?<![\w.])10(?:\.\d{1,3}){3}(?![\w.])"
    r"|\.(?:ts\.net|mitechconsult\.com)\b", re.I
)

# TASK-346 (approved CoreDNS migration): the deploy/dns/ route-target
# configuration intentionally publishes Tailscale service identities (*.ts.net)
# and the int.mitechconsult.com targets. These are deployment configuration
# data for the DNS migration, not hardcoded application targets, so they are
# exempt from the DEPLOYMENT_HOST rule; every other rule still applies.
TASK346_DNS_CONFIG_PATHS = {
    "modules/Probata/probata/deploy/dns/check_routes.py",
    "modules/Probata/probata/deploy/dns/route-targets.json",
    "modules/Probata/probata/deploy/dns/.env.example",
    "modules/Probata/probata/deploy/dns/Corefile.template",
    "modules/Probata/probata/deploy/dns/deploy.sh",
    "modules/Probata/probata/deploy/dns/docker-compose.yml",
    "modules/Probata/probata/deploy/dns/zones/_acme-challenge.int.mitechconsult.com.db",
    "modules/Probata/probata/deploy/obot/.env.example",
    "modules/Probata/probata/deploy/obot/deploy.sh",
    "modules/Probata/probata/deploy/obot/docker-compose.yml",
    "docker-compose.yml",
    "modules/Probata/probata/docker-compose.yml",
}

URL_DEFAULT = re.compile(
    r"""(?:getenv|environ\.get|env\.get)\s*\(\s*['"][\w]+['"]\s*,\s*['"](?:https?|wss?|postgres(?:ql)?|redis|s3)://"""
    r"""|(?:process\.env\.[\w]+\s*(?:\|\||\?\?)\s*['"`]|\$\{\w+:-)(?:https?|wss?|postgres(?:ql)?|redis|s3)://""", re.I
)


def violations(path: str, line: str):
    if line.lstrip().startswith(("#", "//", "/*", "* ", "--", '"""', "'''")):
        return
    if re.search(r"\b(?:LITELLM|ENTITY_MODEL|AI_CONTEXT_(?:MODEL|SEGMENT))_BASE_URL\b.*https?://", line, re.I) or re.search(
        r"https?://(?:litellm(?:[.:/]|\b)|[\w.-]+:4110\b)", line, re.I
    ):
        yield "model gateway URL literal: use project.LITELLM_BASE_URL"
    if (
        "." in line
        and path not in TASK346_DNS_CONFIG_PATHS
        and path != "config/shared-variables.json"
        and DEPLOYMENT_HOST.search(line)
    ):
        yield "deployment host literal: use a shared setting"
    # Hosted connection selectors must accept runtime-discovered targets, not schema enums.
    if re.search(r"(?:^|/)(?:hosted|connections?|adapters?)(?:/|\.py$)", path, re.I) and re.search(
        r"\b(?:Database|Namespace|DatabaseName|NamespaceName|TargetName|name|database|namespace)\s*(?::|=)\s*Literal\s*\[", line, re.I
    ):
        yield "fixed database scope schema: use runtime-discovered profiles and targets"
    if "://" in line and URL_DEFAULT.search(line):
        yield "service URL fallback: resolve the configured endpoint"
    if path == "config/shared-variables.json":
        return
    if re.search(r"""['"](?:google-drive|vault-v1)['"]""", line):
        yield "resolve the mount through the configured source roots"
    if BUCKET.search(line):
        yield "deployment bucket literal"
    if PROVIDER_HOST.search(line):
        yield "storage provider endpoint literal"
    if HOST_PATH.search(line):
        yield "deployment mount or secret path literal"
    if B2_DEFAULT.search(line):
        yield "B2 fallback for primary or upload storage"
    if RETIRED_STORAGE_ACCESS.search(line):
        yield "retired storage credential or client requested; use the active storage registry"
    if runtime_source(path) and path not in CONFIG_OWNERS and DIRECT_ENV.search(line):
        yield "direct storage environment read outside the owning configuration module"


def coverage(path: str) -> str:
    if not check_source(path):
        return "outside automated rules"
    if path.endswith(FUNCTION_SUFFIXES):
        return "configuration and functions"
    return "configuration only"


def review_tree(scopes):
    """Inventory non-runtime references too. Never follow symlinks or load modules."""
    for path in git("ls-files", "-z").split("\0"):
        if not path:
            continue
        file = ROOT / path
        if file.is_symlink() or not file.is_file():
            scopes[path] = "not a regular file"
            continue
        data = file.read_bytes()
        if b"\0" in data:
            scopes[path] = "binary"
            continue
        scope = coverage(path)
        if scope == "outside automated rules":
            scope = "review only, configuration"
            if path.endswith(FUNCTION_SUFFIXES):
                scope += " and functions"
        scopes[path] = scope
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            yield path, number, line


def write_inventory(directory: Path, findings, scopes):
    directory.mkdir(parents=True, exist_ok=True)
    counts = Counter(path for path, _, _ in findings)
    with (directory / "coverage.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["path", "scope", "findings"])
        for path in git("ls-files", "-z").split("\0"):
            if path:
                file = ROOT / path
                scope = coverage(path) if file.is_file() and not file.is_symlink() else "not a regular file"
                writer.writerow([path, scopes.get(path, scope), counts[path]])
    with (directory / "findings.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["path", "line", "finding"])
        writer.writerows(findings)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cached", action="store_true", help="check staged additions")
    mode.add_argument("--range", metavar="BASE..HEAD", help="check additions between Git refs")
    mode.add_argument("--audit", action="store_true", help="check all tracked working-tree source")
    mode.add_argument("--review-tree", action="store_true", help="inventory all tracked text including donor and historical references")
    parser.add_argument("--inventory", type=Path, help="write audit coverage and findings without source values")
    args = parser.parse_args()
    if args.inventory and not (args.audit or args.review_tree):
        parser.error("--inventory requires --audit or --review-tree")
    if args.range and (args.range.startswith("-") or ".." not in args.range):
        parser.error("--range requires a BASE..HEAD or BASE...HEAD range")

    findings = []
    comparison = args.range or "--cached"
    scopes = {}
    lines = review_tree(scopes) if args.review_tree else tracked_lines() if args.audit else added_lines(comparison)
    for path, line_number, line in lines:
        for message in violations(path, line):
            findings.append((path, line_number, message))
    findings.extend(duplicate_functions(comparison, args.audit or args.review_tree, all_paths=args.review_tree))
    if args.inventory:
        write_inventory(args.inventory, findings, scopes)
    for path, line_number, message in findings:
        print(f"{path}:{line_number}: {message}")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
