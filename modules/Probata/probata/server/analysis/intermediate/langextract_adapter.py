"""Run typed extraction through the existing LangExtract/LiteLLM provider boundary."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from server.analysis.intermediate.extraction import adapt_extractions, prepare_text
from server.contracts.intermediate import record_adapter
from server.contracts.intermediate_extraction import (
    ExtractionContext,
    ExtractionRecipe,
    GroundedExtraction,
    PromptExample,
    SourceTurn,
)
from server.contracts.intermediate_graph import AnalyticalRecord


def extraction_schema(recipe: ExtractionRecipe) -> dict[str, Any]:
    """Describe allowed payloads from Pydantic without asking a model to mint scope or IDs.

    Inputs: versioned recipe. Output: LangExtract's envelope with a discriminated
    extraction_class and generated payload shape. No I/O/provider capability is
    assumed; examples and post-validation work with the pinned existing runtime.
    """
    source = record_adapter.json_schema()
    variants = []
    known = set()
    for entry in source["oneOf"]:
        model = source["$defs"][entry["$ref"].rsplit("/", 1)[-1]]
        kind = model["properties"]["type"]["const"]
        known.add(kind)
        if kind not in recipe.allowed_record_types:
            continue
        payload = model["properties"].get("payload")
        if payload is None:
            # Reified analysis variants retain their own typed, flat contract.
            payload = {
                "type": "object",
                "additionalProperties": False,
                "properties": {k: v for k, v in model["properties"].items() if k not in _ENVELOPE_FIELDS},
                "required": [k for k in model.get("required", []) if k not in _ENVELOPE_FIELDS],
            }
        variants.append(
            {
                "type": "object",
                "additionalProperties": False,
                "required": ["extraction_class", "extraction_text", "attributes"],
                "properties": {
                    "extraction_class": {"const": kind, "type": "string"},
                    "extraction_text": {"type": "string", "minLength": 1},
                    "attributes": payload,
                },
            }
        )
    unknown = set(recipe.allowed_record_types) - known
    if unknown:
        raise ValueError(f"Unknown intermediate record types in recipe: {sorted(unknown)}")
    result = {
        "type": "object",
        "additionalProperties": False,
        "required": ["extractions"],
        "properties": {"extractions": {"type": "array", "items": {"oneOf": variants}}},
    }
    keep: dict[str, Any] = {}
    pending: list[Any] = [variants]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            ref = value.get("$ref", "")
            if ref.startswith("#/$defs/"):
                name = ref.rsplit("/", 1)[-1]
                if name not in keep:
                    keep[name] = source["$defs"][name]
                    pending.append(keep[name])
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
    result["$defs"] = keep
    return result


_ENVELOPE_FIELDS = {"type", *AnalyticalRecord.model_fields}


def run_langextract(
    turns: list[SourceTurn],
    context: ExtractionContext,
    recipe: ExtractionRecipe,
    examples: list[PromptExample],
) -> dict[str, Any]:
    """Extract one already prepared bounded chunk through the existing LiteLLM model.

    Inputs: authorized exact turns, scope, versioned recipe and pinned examples.
    Output: typed candidates, exact spans and per-extraction errors. Side effects:
    model calls through the existing provider; no persistence or orchestration.
    Pick this for LangExtract execution; adapt_extractions alone calls no model.
    """
    import json
    from importlib import import_module

    lx = import_module("langextract")

    from server.tools.extractors.entity_events.langextract_extractor import build_model, config_from_env

    if {(x.ref.item_id, x.ref.revision_id) for x in examples} != {
        (x.item_id, x.revision_id) for x in recipe.example_refs
    }:
        raise ValueError("Resolved examples differ from the exact recipe example revisions")
    if recipe.role not in {"source_extraction", "analysis"}:
        raise ValueError("A routing/NER recipe is not a LangExtract extraction recipe")
    text, _ = prepare_text(turns)
    if not text or len(text) > 12000:
        raise ValueError("LangExtract consumes one prepared nonempty chunk of at most 12000 characters")
    schema = extraction_schema(recipe)
    native_examples = []
    for example in examples:
        for extraction in example.extractions:
            if extraction.extraction_class not in recipe.allowed_record_types:
                raise ValueError("Example extraction class is outside its recipe")
            if extraction.extraction_text not in example.text:
                raise ValueError("Few-shot extraction text is not present in its example")
        native_examples.append(
            lx.data.ExampleData(
                text=example.text,
                extractions=[
                    lx.data.Extraction(
                        extraction_class=x.extraction_class, extraction_text=x.extraction_text, attributes=x.attributes
                    )
                    for x in example.extractions
                ],
            )
        )
    prompt = (
        recipe.instructions
        + (
            "\nPreserve source roles, negation and uncertainty. Copy extraction_text exactly from one turn body. "
            "Return only payload fields in attributes; the platform assigns all identities, provenance and time bindings. "
            "Extract recorded content; do not turn an assistant account into a human statement or a reported event into fact."
        )
        + "\nTarget payload schema: "
        + json.dumps(schema, ensure_ascii=False)
    )
    config = replace(config_from_env(), model_id=recipe.model_route)
    result = lx.extract(
        text_or_documents=text,
        prompt_description=prompt,
        examples=native_examples,
        model=build_model(config),
        format_type=lx.data.FormatType.JSON,
        fence_output=False,
        use_schema_constraints=False,
        max_char_buffer=len(text),
        max_workers=1,
        extraction_passes=recipe.extraction_passes,
        show_progress=False,
    )
    outputs = []
    for value in result.extractions or []:
        interval = value.char_interval
        outputs.append(
            GroundedExtraction(
                extraction_class=value.extraction_class,
                extraction_text=value.extraction_text,
                start=interval.start_pos if interval else None,
                end=interval.end_pos if interval else None,
                attributes=value.attributes or {},
            )
        )
    adapted = adapt_extractions(outputs, turns, context, recipe)
    adapted["raw_extractions"] = [x.model_dump(mode="json") for x in outputs]
    adapted["prompt_ref"] = recipe.prompt_ref.model_dump()
    adapted["example_refs"] = [x.model_dump() for x in recipe.example_refs]
    return adapted
