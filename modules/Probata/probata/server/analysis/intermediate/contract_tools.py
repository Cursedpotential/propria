"""Generate schemas and validate explicit intermediate fixtures with no service calls."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from server.analysis.intermediate.validation import validate_bundle
from server.contracts.intermediate import CapturedInputSnapshot, ExternalObject, IntermediateBundle, record_adapter
from server.contracts.intermediate_extraction import ExtractionRecipe, LoadedSelection


def schemas() -> dict[str, dict]:
    """Return generated wire schemas from the actual owning models; no I/O or duplicated catalog."""
    from server.analysis.intermediate.agent import PlanRequest

    return {
        "intermediate-record": record_adapter.json_schema(),
        "intermediate-bundle": IntermediateBundle.model_json_schema(),
        "captured-input-snapshot": CapturedInputSnapshot.model_json_schema(),
        "extraction-recipe": ExtractionRecipe.model_json_schema(),
        "loaded-selection": LoadedSelection.model_json_schema(),
        "context-plan": PlanRequest.model_json_schema(),
    }


def main() -> int:
    """Generate selected schema files or validate an explicit bundle/input fixture.

    Inputs: command-line paths. Output: a compact JSON receipt and exit status.
    Effects: writes only requested generated schemas; never loads credentials,
    connects to a service, discovers a corpus or performs model calls.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-schemas", type=Path)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--external", type=Path)
    parser.add_argument("--write-brain-pack", type=Path)
    parser.add_argument("--write-openapi", type=Path)
    args = parser.parse_args()
    result: dict[str, Any] = {}
    if args.write_openapi:
        from fastapi import FastAPI
        from server.api.intermediate_routes import register_intermediate_routes

        app = FastAPI(title="Propria intermediate operations", version="0.2-proposed")
        register_intermediate_routes(app)
        args.write_openapi.parent.mkdir(parents=True, exist_ok=True)
        args.write_openapi.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result["openapi"] = str(args.write_openapi.resolve())
    if args.write_brain_pack:
        from server.analysis.intermediate.brain_adapter import pack_manifest

        args.write_brain_pack.parent.mkdir(parents=True, exist_ok=True)
        args.write_brain_pack.write_text(
            json.dumps(pack_manifest(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        result["brain_pack"] = str(args.write_brain_pack.resolve())
    if args.write_schemas:
        args.write_schemas.mkdir(parents=True, exist_ok=True)
        result["schemas"] = []
        for name, schema in schemas().items():
            path = args.write_schemas / (name + ".schema.json")
            path.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            result["schemas"].append(str(path.resolve()))
    if args.bundle or args.external:
        if not args.bundle or not args.external:
            parser.error("--bundle and --external must be provided together")
        report = validate_bundle(
            IntermediateBundle.model_validate_json(args.bundle.read_text(encoding="utf-8")),
            [ExternalObject.model_validate(x) for x in json.loads(args.external.read_text(encoding="utf-8"))],
        )
        result["validation"] = report.model_dump(mode="json")
    if not result:
        parser.error("Request schema generation or explicit fixture validation")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("validation", {}).get("valid", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
