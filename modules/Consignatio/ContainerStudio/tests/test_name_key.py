"""Names unique ignoring case, enforced by the store: the name_key fields and their unique indexes.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix; Surreal advisor review 2026-11-16, Matt 16:45 "get
> everything reviewed")_

``naming.check_unique`` reads every name before a write and gives the helpful message; it cannot see a name another
process takes after that read (the writer lock is per process, and the code also runs as the Go worker's child
steps). The unique ``name_key`` indexes are the authority. These tests run the real app on a real embedded SurrealKV
store (purged with ``tmp_path``), the same fixture as the naming tests.
"""
from __future__ import annotations

import pytest

from propria_containerkit import naming
from propria_containerkit.membership import MembershipError, MembershipStore
from propria_containerkit.workspace import STORE_SCHEMA_VERSION

from test_studioproc import adopted  # noqa: F401  (the fixture: one created container, one adopted package)


def test_name_key_is_set_on_created_containers_and_adopted_packages_only(adopted):  # noqa: F811
    """Candidates keep no name_key, so the unique indexes never compare them (a UNIQUE index skips NONE)."""
    _client, ws, cid, pid = adopted
    head = ws._query("SELECT name_key FROM ONLY $r;", {"r": ws._rid("cs_container", cid)})
    assert head["name_key"] == "chatgpt"
    package = ws._query("SELECT name_key FROM ONLY $r;", {"r": ws._rid("cs_package", pid)})
    assert package["name_key"] == "first-name"
    candidates = ws._query("SELECT VALUE name_key FROM cs_container WHERE (record_kind ?? '') != 'working';")
    assert candidates and all(key is None for key in candidates)
    # Two candidate packages with the same detector key (no owner): both are written, both keep NONE.
    for key in ("twin-a", "twin-b"):
        ws._query("CREATE $r CONTENT { unit_id: $k, group_key: 'Same_Key', container_id: 'ctr_candidate' };",
                  {"r": ws._rid("cs_package", key), "k": key})
    twins = ws._query("SELECT VALUE name_key FROM cs_package WHERE group_key = 'Same_Key';")
    assert len(twins) == 2 and all(key is None for key in twins), "several candidates share NONE"
    meta = ws._read("cs_meta", "schema")
    assert meta["store_schema_version"] == STORE_SCHEMA_VERSION and meta["schema_version"] == "1.0.0"


def test_the_index_refuses_a_case_twin_that_got_past_the_read_check(adopted, monkeypatch):  # noqa: F811
    """Another process took the name after check_unique read it: the store refuses, and the API answers 409."""
    _client, ws, cid, _pid = adopted
    monkeypatch.setattr(naming, "check_unique", lambda *args, **kwargs: None)
    before = ws._query("SELECT VALUE unit_id FROM cs_container WHERE record_kind = 'working';")
    with pytest.raises(MembershipError) as refused:
        MembershipStore(ws).create({"request_key": "twin", "label": "CHATGPT"}, actor="matt-uid", approved_by="matt")
    assert refused.value.status == 409
    assert refused.value.error["code"] == "name_taken"
    assert [hit["id"] for hit in refused.value.error.get("taken_by", [])] in ([cid], [])
    after = ws._query("SELECT VALUE unit_id FROM cs_container WHERE record_kind = 'working';")
    assert sorted(after) == sorted(before), "nothing of the refused container was written"
    other = MembershipStore(ws).create({"request_key": "other", "label": "CHATGPT-2"}, actor="matt-uid",
                                       approved_by="matt")
    assert other["container_id"] != cid
