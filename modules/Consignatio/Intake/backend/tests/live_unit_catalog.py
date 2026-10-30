"""Validate real hosted catalog operations against retained synthetic context only.

Run inside the existing configured Intake container: python live_unit_catalog.py
/tmp/propria-unit-catalog-20261030.py. Leaves labeled synthetic projections retained;
no original source, parser output or existing workspace is removed or modified.
"""

import asyncio
import importlib.util
import json
import sys

from starlette.requests import Request


def load(path):
    """Load the candidate module without replacing or hot-patching the running application."""
    spec = importlib.util.spec_from_file_location("casebible_index.investigation.unit_catalog_candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def main():
    """Read and enrich a retained synthetic generation, then verify cold-read and actor isolation."""
    module = load(sys.argv[1])
    selection = {"subject": "duckdb-validation-20261030", "matter_id": "01a0f751-e07b-75cc-9ad5-63ad9449a8ba",
                 "unit_id": "duckdb2-validation-chatgpt_json_array",
                 "occurrence_id": "duckdb2-validation-20261030-chatgpt_json_array",
                 "version_id": "duckdb2-original-v1-chatgpt_json_array",
                 "generation_id": "dedicated-duckdb2-retained-v1", "mode": "LIVE"}
    registered = await module.register_unit(selection)
    enriched = await module.enrich_unit(selection)
    retry = await module.enrich_unit(selection)
    assert retry["status"] == "unchanged", retry
    assert enriched["revision"] == retry["revision"], (enriched, retry)
    second = selection | {"unit_id": "duckdb2-validation-plain_text_document",
                          "occurrence_id": "duckdb2-validation-20261030-plain_text_document",
                          "version_id": "duckdb2-original-v1-plain_text_document"}
    await module.register_unit(second)

    async def read(subject, **filters):
        """Invoke the actual read function with trusted request headers and real storage."""
        request = Request({"type": "http", "method": "GET", "path": "/context/unit-catalog", "query_string": b"",
                           "headers": [(b"x-propria-subject", subject.encode()),
                                       (b"x-propria-matter-id", selection["matter_id"].encode())]})
        return await module.list_units(request, **filters)

    page = await read(selection["subject"], unit_id=selection["unit_id"], limit=1)
    assert page["total"] == 1 and len(page["items"]) == 1, page
    row = page["items"][0]
    assert row["unit_id"] == selection["unit_id"]
    version = next(iter(row["versions"].values()))
    assert version["source"]["version_id"] == selection["version_id"]
    assert version["generation"]["generation_id"] == selection["generation_id"]
    assert version["temporal_bounds"]["dated_record_count"] > 0 or "source_dates" in version["missing_metadata"], version
    filtered = await read(selection["subject"], unit_id=selection["unit_id"], platform=version["classification"]["platform"])
    assert filtered["total"] == 1, filtered
    absent = await read(selection["subject"], unit_id=selection["unit_id"], platform="no-such-native-platform")
    assert absent["total"] == 0 and absent["items"] == [], absent
    isolated = await read("unit-catalog-isolation-check-20261030", unit_id=selection["unit_id"])
    assert isolated["total"] == 0 and isolated["items"] == [], isolated
    first = await read(selection["subject"], limit=1)
    assert first["total"] >= 2 and first["next_after"], first
    following = await read(selection["subject"], limit=1, after=first["next_after"])
    assert following["total"] == first["total"] and following["items"][0]["unit_id"] != first["items"][0]["unit_id"], following
    unprocessed = await read(selection["subject"], unit_id=second["unit_id"])
    pending = next(iter(unprocessed["items"][0]["versions"].values()))
    assert pending["metadata_state"] == "registered_before_extraction" and pending["generation"] is None, pending
    dated = await read(selection["subject"], unit_id=selection["unit_id"], date_from="2026-01-01T00:00:00Z")
    if version["temporal_bounds"]["dated_record_count"] == 0:
        assert dated["total"] == 0, dated
    print(json.dumps({"registered": registered, "enriched": enriched, "retry": retry,
                      "read_total": page["total"], "temporal_bounds": version["temporal_bounds"],
                      "missing_metadata": row["missing_metadata"], "actor_isolation": True,
                      "paged_total": first["total"], "second_page_unit": following["items"][0]["unit_id"]}))


if __name__ == "__main__":
    asyncio.run(main())
