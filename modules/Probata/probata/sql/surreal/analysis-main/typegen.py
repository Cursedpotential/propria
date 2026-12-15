"""Generate the managed Analysis types from the live catalog with SurrealKit.

SurrealKit 1.0.0-rc.3 drops DEFINE TYPE entries during introspection. Expand
the catalog's named object shapes in a temporary compiler input and keep the
native definitions beside the generated files. Neither command changes the
target database. The managed schema and rollout files are not inputs to edit.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from mirror_schema import dump, write_schema


TYPE_DEFINITION = re.compile(
    r"DEFINE TYPE (?:OVERWRITE )?(?P<name>\w+) AS (?P<kind>\{.+\}) PERMISSIONS FULL;?",
    re.DOTALL,
)
TYPE_TOKEN = re.compile(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|`[^`]*`|\b\w+\b""")
FIELD_TYPE = re.compile(
    r"^(DEFINE FIELD [^\n]+? TYPE )([^\n]+?)"
    r"(?= (?:FLEXIBLE|DEFAULT|ASSERT|READONLY|VALUE|REFERENCE|COMMENT|PERMISSIONS)\b|;[ \t]*$)",
    re.MULTILINE,
)


def named_kinds(definitions: dict[str, str]) -> dict[str, str]:
    kinds = {}
    for name, definition in definitions.items():
        match = TYPE_DEFINITION.fullmatch(definition.strip())
        if not match or match["name"] != name:
            raise ValueError(f"Unsupported named type definition: {name}")
        kinds[name] = match["kind"]
    return kinds


def expand_fields(schema: Path, kinds: dict[str, str]) -> None:
    """Resolve named types in field declarations, preserving enum strings and clauses."""
    def expand(expression: str, stack: tuple[str, ...] = ()) -> str:
        def replace(token: re.Match[str]) -> str:
            name = token[0]
            if name not in kinds:
                return name
            if name in stack:
                raise ValueError(f"Circular named type: {name}")
            return expand(kinds[name], (*stack, name))

        return TYPE_TOKEN.sub(replace, expression)

    for path in sorted((schema / "tables").glob("*.surql")):
        native = path.read_text(encoding="utf-8")
        expanded = FIELD_TYPE.sub(lambda field: field[1] + expand(field[2]), native)
        if expanded != native:
            path.write_text(expanded, encoding="utf-8", newline="\n")


def generate(catalog: dict, output: Path, binary: str) -> tuple[int, int]:
    """Use SurrealKit for both strict schema compilation and TypeScript generation."""
    with TemporaryDirectory(prefix="analysis-typegen-") as scratch:
        project = Path(scratch)
        schema = project / "database" / "schema"
        table_count, _definition_count = write_schema(catalog, schema)
        kinds = named_kinds(catalog["types"])
        native_types = schema / "00_types.surql"
        expand_fields(schema, kinds)
        (project / "surrealkit.toml").write_text(
            '[typegen]\nschema_version = 2\ntypescript = "schema.generated.ts"\n',
            encoding="utf-8",
        )
        subprocess.run([binary, "compile", "--out", "schema.json"], cwd=project, check=True)
        document = json.loads((project / "schema.json").read_text(encoding="utf-8"))
        if len(document["tables"]) != table_count:
            raise ValueError("Generated table count does not match the managed live catalog")
        output.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(native_types, output / "named-types.surql")
        for artifact in ("schema.json", "schema.generated.ts"):
            shutil.copyfile(project / artifact, output / artifact)
        return table_count, len(kinds)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--surrealkit", default="surrealkit", help="Path to the approved SurrealKit binary")
    parser.add_argument("--catalog-stdin", action="store_true", help="Read a captured live catalog from stdin")
    args = parser.parse_args()
    binary = shutil.which(args.surrealkit)
    if not binary:
        parser.error("SurrealKit executable not found")
    catalog = json.load(sys.stdin) if args.catalog_stdin else dump()
    tables, kinds = generate(catalog, args.output.resolve(), binary)
    print(f"Generated {tables} managed tables with {kinds} native type definitions in {args.output}")


if __name__ == "__main__":
    main()
