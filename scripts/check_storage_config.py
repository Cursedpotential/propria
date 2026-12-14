"""Check storage configuration in staged additions, a Git range, or the tracked tree."""

import argparse
import ast
import re
import subprocess
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
CODE_SUFFIXES = {".go", ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".sh", ".ps1", ".rs", ".sql", ".surql"}
NON_RUNTIME_DIRS = {
    "archive", "deploy", "docs", "fixtures", "forks", "migrations", "node_modules",
    "snapshots", "testdata", "tests", "vendor", "vendored", "__tests__",
}
CONFIG_OWNERS = {
    "modules/Consignatio/ContainerStudio/src/propria_containerkit/locations.py",
    "modules/Consignatio/Intake/backend/src/casebible_index/object_store.py",
    "modules/Probata/probata/modules/engine/objectstores/objectstores.go",
    "modules/Probata/probata/modules/engine/objectstores/primary.go",
}
BUCKET = re.compile(
    r"(?<![\w-])(?:salem-data|salem85-drive)(?![\w-])|"
    r"""\blinode://main(?:/|['"`])|\bbucket(?:_?name)?\s*[:=]\s*['"`]main['"`]""",
    re.IGNORECASE,
)
PROVIDER_HOST = re.compile(
    r"\b(?:[\w.{}-]+\.)?(?:linodeobjects\.com|backblazeb2\.com|"
    r"r2\.cloudflarestorage\.com|wasabisys\.com|digitaloceanspaces\.com)\b",
    re.IGNORECASE,
)
HOST_PATH = re.compile(r"/(?:srv/openlist|run/secrets)(?=/|[\s'\"`]|$)")
STORAGE_ENV = (
    r"(?:PROPRIA_(?:PRIMARY|UPLOAD)_STORAGE_[A-Z_]+|OBJECT_STORES_JSON|SOURCE_ROOTS_JSON|"
    r"INTAKE_OBJECT_STORE_CREDENTIALS|CS_SOURCE_BUCKET|SOURCE_BUCKET|"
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
            if line.startswith("+") and runtime_source(path):
                yield path, line_number, line[1:]
            line_number += 1


def tracked_lines():
    for path in git("ls-files", "--cached", "-z").split("\0"):
        if runtime_source(path):
            file = ROOT / path
            if file.is_file() and not file.is_symlink():
                for line_number, line in enumerate(
                    file.read_text(encoding="utf-8", errors="replace").splitlines(), 1
                ):
                    yield path, line_number, line


def violations(path: str, line: str):
    if line.lstrip().startswith(("#", "//", "/*", "* ", "--", '"""', "'''")):
        return
    if BUCKET.search(line):
        yield "deployment bucket literal"
    if PROVIDER_HOST.search(line):
        yield "storage provider endpoint literal"
    if HOST_PATH.search(line):
        yield "deployment mount or secret path literal"
    if B2_DEFAULT.search(line):
        yield "B2 fallback for primary or upload storage"
    if path not in CONFIG_OWNERS and DIRECT_ENV.search(line):
        yield "direct storage environment read outside the owning configuration module"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cached", action="store_true", help="check staged additions")
    mode.add_argument("--range", metavar="BASE..HEAD", help="check additions between Git refs")
    mode.add_argument("--audit", action="store_true", help="check all tracked working-tree source")
    args = parser.parse_args()
    if args.range and (args.range.startswith("-") or ".." not in args.range):
        parser.error("--range requires a BASE..HEAD or BASE...HEAD range")

    failed = False
    lines = tracked_lines() if args.audit else added_lines(args.range or "--cached")
    for path, line_number, line in lines:
        for message in violations(path, line):
            print(f"{path}:{line_number}: {message}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
