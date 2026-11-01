"""Validate real hosted catalog operations against retained synthetic context only.

Run inside the existing configured Intake container: python live_unit_catalog.py
/tmp/propria-unit-catalog-20261030.py. Leaves labeled synthetic projections retained;
no original source, parser output or existing workspace is removed or modified.
"""

import asyncio
import importlib.util
import json
import sys
import uuid

from starlette.requests import Request


def load(path):
    """Load the candidate module without replacing or hot-patching the running application."""
    from pathlib import Path
    model_path = Path(path).with_name("unit_models.py")
    if model_path.is_file():
        model_spec = importlib.util.spec_from_file_location("casebible_index.investigation.unit_models", model_path)
        models = importlib.util.module_from_spec(model_spec)
        sys.modules[model_spec.name] = models
        model_spec.loader.exec_module(models)
    spec = importlib.util.spec_from_file_location("casebible_index.investigation.unit_catalog_candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_models(module):
    """Validate explicit deep package/file boundaries and strict revisions without external writes."""
    from pydantic import ValidationError
    from casebible_index.investigation.unit_models import RegisterUnitCommand, UnitDeclaration

    root = "b2://original/" + "/".join(f"ancestor-{n}" for n in range(14)) + "/SelectedUnit"
    def original(ref):
        """Return a metadata-only synthetic source pin for deterministic contract checks."""
        return {"source_ref": ref, "occurrence_id": "pure-contract-occurrence", "version_id": "native-v1",
                "provider_version_id": "provider-v1", "source_kind": "human_messaging", "attribution": "first_party"}
    declaration = {"unit_slug": "SelectedUnit", "boundary": "atomic-package", "category": "messages",
        "content_version": "original-v1", "member_revision": 1, "revision": 1, "source_root": root,
        "members": [{"member_id": "messages", "native_path": root + "/internal/messages.xml", "required": True,
                     "source": original(root + "/internal/messages.xml")},
                    {"member_id": "attachment", "native_path": root + "/attachments/photo.jpg", "required": True,
                     "source": original(root + "/attachments/photo.jpg")}]}
    parsed = UnitDeclaration.model_validate(declaration)
    assert [m.native_path for m in parsed.members] == ["internal/messages.xml", "attachments/photo.jpg"]
    assert parsed.members[0].source.source_ref == root + "/internal/messages.xml"
    file_ref = root + "/SMS.xml"
    independent = declaration | {"boundary": "independent", "source_root": file_ref,
        "members": [{"member_id": "sms", "native_path": file_ref, "required": True, "source": original(file_ref)}]}
    assert UnitDeclaration.model_validate(independent).members[0].native_path == "SMS.xml"
    invalid = [declaration | {"members": []}, independent | {"boundary": "atomic-package"}]
    for path in ("../escape", "internal/../escape", "%2e%2e/escape"):
        invalid.append(declaration | {"members": [{"member_id": "missing", "native_path": path, "required": True, "source": None}]})
    invalid.append(declaration | {"members": [{"member_id": "outside", "native_path": "outside.xml", "source": original(root + "-sibling/outside.xml")}]})
    for field in ("revision", "member_revision"):
        for value in (True, 1.5, "1", 2**64):
            invalid.append(declaration | {field: value})
    for candidate in invalid:
        try:
            UnitDeclaration.model_validate(candidate)
            raise AssertionError("Invalid declaration accepted")
        except ValidationError:
            pass
    for value in (True, 0.0, "0", 2**64):
        try:
            RegisterUnitCommand.model_validate({"request_key": "strict-revision", "expected_revision": value, "declaration": declaration})
            raise AssertionError("Invalid expected revision accepted")
        except ValidationError:
            pass


async def main():
    """Read and enrich a retained synthetic generation, then verify cold-read and actor isolation."""
    module = load(sys.argv[1])
    validate_models(module)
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
    source = version["source"].copy()
    request_key = "live-canonical-unit-20261030-v2"
    canonical_id = str(uuid.uuid5(uuid.NAMESPACE_OID, module.canonical([module.SCOPE, selection["subject"], selection["matter_id"], request_key])))
    source.update(unit_id=canonical_id, occurrence_id="canonical-unit-validation-20261030-chatgpt-v2", metadata={"validation_fixture": True})
    root = source["source_ref"].rsplit("/", 1)[0]
    native = source["source_ref"].rsplit("/", 1)[1]
    command = {"subject": selection["subject"], "matter_id": selection["matter_id"], "mode": "LIVE",
               "request_key": request_key, "expected_revision": 0,
               "declaration": {"unit_id": canonical_id, "unit_slug": "synthetic-canonical-unit",
                    "boundary": "atomic-package", "category": "ai_conversation",
                    "content_version": "original-v1", "member_revision": 1, "revision": 1,
                    "source_root": root, "metadata": {"validation_fixture": True},
                    "members": [{"member_id": "original", "native_path": source["source_ref"], "required": True, "source": source},
                                {"member_id": "missing-companion", "native_path": "attachments/required.txt", "required": True, "source": None}]}}
    canonical = await module.register_declaration(command)
    again = await module.register_declaration(command)
    assert canonical["unit_id"] == canonical_id and again["revision"] == canonical["revision"]
    assert again["status"] == "unchanged", again
    assert canonical["declaration"]["members"][0]["native_path"] == native, canonical
    assert canonical["declaration"]["members"][0]["source"]["source_ref"] == source["source_ref"]
    assert canonical["missing_required_members"] == ["missing-companion"], canonical
    registration_request = selection | {"unit_id": canonical_id, "occurrence_id": source["occurrence_id"]}
    registration_request.pop("generation_id")
    await module.register_unit(registration_request)
    canonical_request = Request({"type": "http", "method": "GET", "path": "/context/unit-catalog/resolve-source", "query_string": b"",
        "headers": [(b"x-propria-subject", selection["subject"].encode()), (b"x-propria-matter-id", selection["matter_id"].encode())]})
    resolved = await module.resolve_source(canonical_request, source["source_ref"], source["provider_version_id"])
    assert resolved["status"] in {"resolved", "ambiguous"}, resolved
    assert any(m["unit_id"] == canonical_id and m["declaration"] == canonical["declaration"] for m in resolved["matches"]), resolved
    reopen = await read(selection["subject"], unit_id=canonical_id)
    assert reopen["items"][0]["declaration"] == canonical["declaration"], reopen
    assert reopen["items"][0]["missing_required_members"] == ["missing-companion"], reopen
    direct = await module.read_unit(canonical_request, canonical_id)
    assert direct["declaration"] == canonical["declaration"] and direct["missing_required_members"] == ["missing-companion"], direct
    conflict = json.loads(json.dumps(command))
    conflict["declaration"]["category"] = "changed-same-command"
    try:
        await module.register_declaration(conflict)
        raise AssertionError("Reused request key accepted changed declaration")
    except ValueError as exc:
        assert "different unit declaration" in str(exc), exc
    bad_cas = json.loads(json.dumps(command))
    bad_cas["request_key"] = "live-canonical-unit-20261030-invalid-cas"
    try:
        await module.register_declaration(bad_cas)
        raise AssertionError("Stale canonical revision accepted")
    except ValueError as exc:
        assert "revision conflict" in str(exc), exc
    other = json.loads(json.dumps(command))
    other["request_key"] = "live-canonical-unit-20261030-second-occurrence-v2"
    other_id = str(uuid.uuid5(uuid.NAMESPACE_OID, module.canonical([module.SCOPE, selection["subject"], selection["matter_id"], other["request_key"]])))
    other["declaration"]["unit_id"] = other_id
    other_source = other["declaration"]["members"][0]["source"]
    other_source.update(unit_id=other_id, occurrence_id="canonical-unit-validation-20261030-other-occurrence-v2")
    await module.register_declaration(other)
    ambiguous = await module.resolve_source(canonical_request, source["source_ref"], source["provider_version_id"])
    assert ambiguous["status"] == "ambiguous" and len(ambiguous["matches"]) >= 2, ambiguous
    disambiguated = await module.resolve_source(canonical_request, source["source_ref"], source["provider_version_id"],
        unit_id=canonical_id, occurrence_id=source["occurrence_id"], version_id=source["version_id"])
    assert disambiguated["status"] == "resolved" and disambiguated["matches"][0]["source"] == source, disambiguated
    assert disambiguated["matches"][0]["selection"]["unit_id"] == canonical_id
    unresolved = await module.resolve_source(canonical_request, source["source_ref"], "not-the-retained-provider-version")
    assert unresolved == {"status": "unresolved", "matches": []}, unresolved
    isolated_request = Request({"type": "http", "method": "GET", "path": "/context/unit-catalog/resolve-source", "query_string": b"",
        "headers": [(b"x-propria-subject", b"different-catalog-actor"), (b"x-propria-matter-id", selection["matter_id"].encode())]})
    isolated_pin = await module.resolve_source(isolated_request, source["source_ref"], source["provider_version_id"])
    assert isolated_pin == {"status": "unresolved", "matches": []}, isolated_pin
    mismatch_request = Request({"type": "http", "method": "GET", "path": "/context/unit-catalog", "query_string": b"",
        "headers": [(b"x-propria-subject", b"first"), (b"x-authentik-uid", b"second"),
                    (b"x-propria-matter-id", selection["matter_id"].encode())]})
    from fastapi import HTTPException
    try:
        module.caller(mismatch_request)
        raise AssertionError("Conflicting propagated subjects accepted")
    except HTTPException as exc:
        assert exc.status_code == 403, exc
    async with module.graph_session(selection["subject"]) as (store, _, binding):
        plan = await store._query("""SELECT * FROM context_unit_source_lookup
            WHERE scope = $scope AND actor = $actor AND matter_id = $matter
            AND source_ref = $source AND provider_version_id = $provider AND active = true EXPLAIN;""",
            {"scope": module.SCOPE, "actor": binding.actor, "matter": selection["matter_id"],
             "source": source["source_ref"], "provider": source["provider_version_id"]})
        assert "context_unit_source_pin" in str(plan), plan
    print(json.dumps({"registered": registered, "enriched": enriched, "retry": retry,
                      "read_total": page["total"], "temporal_bounds": version["temporal_bounds"],
                      "missing_metadata": row["missing_metadata"], "actor_isolation": True,
                      "paged_total": first["total"], "second_page_unit": following["items"][0]["unit_id"],
                      "canonical_unit_id": canonical_id, "canonical_revision": canonical["revision"],
                      "resolver_status": resolved["status"], "ambiguous_occurrences": len(ambiguous["matches"]),
                      "resolver_index_verified": True, "cas_conflict_rejected": True,
                      "full_membership_preserved": True, "missing_required_visible": True}))


if __name__ == "__main__":
    asyncio.run(main())
