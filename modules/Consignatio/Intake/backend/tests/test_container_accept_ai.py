"""AI Accept keeps whole exports and catalog pointers, using real embedded SurrealDB."""

from __future__ import annotations

import json

import pytest
from container_fixtures import embedded_store
from test_container_accept import MATTER, _session, command, patch_vault, store_import

from casebible_index.investigation import container_accept as accept
from casebible_index.investigation import container_catalog as catalog

ORIGINAL = "b2://salem-data/consignatio/vault/v1/AI/Claude/conversations.json"


def ai_bundle() -> dict:
    """Two ChatGPT records reference one complete pinned export and one intact container."""
    container = {
        "id": "ctr_a1b2c3d4",
        "provider": "ai_chat",
        "export_key": "Claude export",
        "extracted_roots": ["AI/Claude"],
        "archives": ["original.zip"],
        "metadata": {"ai_chat_platforms": ["chatgpt"], "home": "containers/ai-chats/chatgpt/"},
    }
    packages, occurrences = [], []
    for path, uri in (
        ("original.zip", ORIGINAL.replace("conversations.json", "original.zip")),
        ("conversations.json", ORIGINAL),
        ("assets/image.png", ORIGINAL.replace("conversations.json", "assets/image.png")),
    ):
        occurrences.append(
            {
                "package_id": None,
                "path": path,
                "uri": uri,
                "role": "container_source",
                "payload": {"version_id": "b2-original-version", "size": 123},
            }
        )
    for index in range(2):
        package_id = f"pkg_chat_{index}"
        pointer = f"json:/[{index}]"
        packages.append(
            {
                "id": package_id,
                "kind": "ai_conversation",
                "group_key": "conversations.json#" + pointer,
                "selection": "keep",
                "representation": "json_record",
                "identity": {
                    "platform": "chatgpt",
                    "platform_basis": "content",
                    "format": "chatgpt_native_json",
                    "native_conversation_id": f"native-chat-{index}",
                    "context_only": True,
                    "evidence_eligible": False,
                },
                "stats": {"record_index": index},
            }
        )
        occurrences.append(
            {
                "package_id": package_id,
                "path": "conversations.json",
                "uri": ORIGINAL + "#" + pointer,
                "record_pointer": pointer,
                "role": "ai_chat_transcript",
                "payload": {"metadata": {"native_record": index}},
            }
        )
    return {
        "contract": accept.UNIT_CONTRACT,
        "container": container,
        "packages": packages,
        "occurrences": occurrences,
    }


def test_ai_destination_uses_confirmed_content_not_the_path_or_home_hint():
    b = ai_bundle()
    assert accept.destination(b["container"], b["packages"]) == (
        "consignatio/casevault/containers/ai-chats/chatgpt/Claude export__a1b2c3/"
    )
    assert accept.type_folder("ai_chat") == "ai-chats/unknown"
    assert "/ai-chats/unknown/" in accept.destination(b["container"])
    for package in b["packages"]:
        package["identity"]["platform_basis"] = "filename_hint"
    assert "/ai-chats/unknown/" in accept.destination(b["container"], b["packages"])
    b["container"]["metadata"].update(platform="gemini", platform_basis="content")
    assert "/ai-chats/gemini/" in accept.destination(b["container"], b["packages"])


def test_ai_conflicting_or_unknown_content_platform_stays_unknown():
    b = ai_bundle()
    b["packages"][1]["identity"]["platform"] = "claude"
    assert "/ai-chats/unknown/" in accept.destination(b["container"], b["packages"])
    b["packages"][0]["identity"]["platform"] = "unknown"
    b["packages"][1]["identity"]["platform"] = "unknown"
    assert "/ai-chats/unknown/" in accept.destination(b["container"], b["packages"])


def test_ai_package_inside_another_export_keeps_its_content_platform():
    b = ai_bundle()
    b["container"]["provider"] = "google_takeout"
    declaration = accept.package_declaration(b["packages"][0], b["container"], "D/", 1, "digest")
    assert declaration["category"] == "exports/google-takeout"
    assert declaration["metadata"]["platform"] == "chatgpt"
    assert declaration["metadata"]["platform_basis"] == "content"


def test_ai_package_refs_keep_exact_pointer_and_physical_pin():
    b = ai_bundle()
    pinned = {row["path"]: row for row in accept.member_rows(b, "D/")}
    before = json.dumps(b, sort_keys=True)
    for index, package in enumerate(b["packages"]):
        refs = accept.package_members(b, package["id"], pinned)
        assert refs == [
            {
                "path": "conversations.json",
                "b2_version": "b2-original-version",
                "size": 123,
                "ordinal": 0,
                "source_ref": ORIGINAL,
                "record_pointer": f"json:/[{index}]",
                "role": "ai_chat_transcript",
                "metadata": {"native_record": index},
            }
        ]
        declaration = accept.package_declaration(package, b["container"], "D/", 1, "digest")
        metadata = declaration["metadata"]
        assert declaration["category"] == "ai-chats/chatgpt"
        assert metadata["identity"] == package["identity"]
        assert metadata["stats"] == package["stats"]
        assert metadata["representation"] == "json_record"
        assert metadata["source_kind"] == "ai_conversation"
        assert metadata["platform"] == "chatgpt"
        assert metadata["context_only"] is True and metadata["evidence_eligible"] is False
    assert len(pinned) == 3 and json.dumps(b, sort_keys=True) == before


@pytest.mark.asyncio
async def test_ai_accept_round_trips_shared_export_refs_and_metadata(monkeypatch):
    """Accept twice, then read real catalog rows without copying or splitting original bytes."""
    async with embedded_store() as store:
        monkeypatch.setattr(accept, "graph_session", _session(store))
        patch_vault(monkeypatch)
        b = ai_bundle()
        cmd = command(b)
        await store_import(store, cmd, b)
        first = await accept.accept_container_rows(cmd)
        assert first == await accept.accept_container_rows(cmd)
        assert first["catalog_revision"] == 1 and first["member_count"] == 3
        container = await catalog.get_container(store, MATTER, b["container"]["id"])
        assert container["metadata"] == b["container"]["metadata"]
        members, _ = await catalog.page_members(store, MATTER, b["container"]["id"])
        assert {row["path"] for row in members} == {
            "original.zip", "conversations.json", "assets/image.png"
        }
        for index, package in enumerate(b["packages"]):
            unit_id = first["unit_ids"][package["id"]]
            refs = await catalog.page_package_members(store, MATTER, unit_id)
            assert len(refs) == 1
            # Accept now points members at their verified Case Vault copy (9ed1456f), not the vault/v1 original.
            assert refs[0]["source_ref"].startswith("b2://salem-data/consignatio/casevault/containers/ai-chats/")
            assert refs[0]["source_ref"].endswith("/uncompressed/conversations.json")
            assert refs[0]["record_pointer"] == f"json:/[{index}]"
            assert refs[0]["role"] == "ai_chat_transcript"
            assert refs[0]["metadata"] == {"native_record": index}
            unit = (
                await store._query(
                    "SELECT * FROM context_unit_catalog WHERE unit_id = $uid;", {"uid": unit_id}
                )
            )[0][0]
            payload = json.loads(unit["payload_json"])
            assert payload["declaration"]["metadata"]["identity"] == package["identity"]
            assert unit["source_kind"] == "ai_conversation" and unit["platform"] == "chatgpt"
            assert payload["classification"]["source_kind"] == "ai_conversation"
