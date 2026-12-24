"""Caller-ID suppression aliases join only proven original dial strings."""
import asyncio

from server.api import sms_routes

TARGET = "+15555550100"
SHORT = "675555550100"
LONG = "6715555550100"
MIXED = "675555550101"


def test_blocked_dial_prefix_is_not_a_generic_number_rewrite():
    assert sms_routes._blocked_caller_target("*675555550100") == TARGET
    assert sms_routes._blocked_caller_target("*6715555550100") == TARGET
    assert sms_routes._blocked_caller_target("*67 +1 (555) 555-0100") == TARGET
    assert sms_routes._blocked_caller_target(SHORT) is None
    assert sms_routes._blocked_caller_target("*67123") is None
    assert sms_routes._blocked_caller_target("*676712345678901") is None
    assert sms_routes._phone_registry_key("*67 +1 (555) 555-0100") == "5555550100"
    assert sms_routes._phone_registry_key(SHORT) == SHORT


def test_aliases_require_every_raw_row_and_merge_counts(monkeypatch):
    seen = []
    async def sql(statement, **params):
        seen.append((statement, params))
        if "string::starts_with" in statement:
            return [[{"thread_key": SHORT, "address": "*67" + TARGET[2:], "n": 1},
                     {"thread_key": LONG, "address": "*671" + TARGET[2:], "n": 2},
                     {"thread_key": MIXED, "address": "*675555550101", "n": 1}]]
        return [[{"thread_key": SHORT, "n": 1}, {"thread_key": LONG, "n": 2}, {"thread_key": MIXED, "n": 2}]]
    monkeypatch.setattr(sms_routes, "_sql", sql)
    result = asyncio.run(sms_routes._raw_caller_id_aliases("sms_raw"))
    assert result == {SHORT: TARGET, LONG: TARGET}
    assert asyncio.run(sms_routes._raw_caller_id_aliases("facebook_raw")) == {}
    assert asyncio.run(sms_routes._raw_thread_keys("sms_raw", SHORT, aliases=result)) == [
        TARGET, *sorted([SHORT, LONG])]
    assert asyncio.run(sms_routes._raw_thread_keys("sms_raw", MIXED, aliases=result)) == [MIXED]
    rows = sms_routes._collapse_raw_conversations([
        {"address": TARGET, "message_count": 10, "last_date": 10},
        {"address": SHORT, "message_count": 1, "last_date": 20},
        {"address": LONG, "message_count": 2, "last_date": 30},
        {"address": MIXED, "message_count": 2, "last_date": 5},
    ], result)
    assert rows[0] == {"address": TARGET, "message_count": 13, "last_date": 30, "aliases": [SHORT, LONG]}
    assert rows[1]["address"] == MIXED
    item = sms_routes._message_item("sms_raw", SHORT, {"id": "sms_raw:fixture",
          "address": "*675555550100", "type": "2"}, normalized=False)["message"]
    assert item["addresses"] == [TARGET]
    assert item["original_address"] == "*675555550100"
    assert item["id"] == "sms_raw:fixture"

def test_alias_item_uses_only_unique_canonical_registry_identity(monkeypatch):
    calls = []
    async def sql(query, **params):
        calls.append(params)
        assert "in.normalized_value IN $numbers" in query
        return [[{"phone": TARGET, "person": "person:fixture", "name": "Fixture Name"}]]
    monkeypatch.setattr(sms_routes, "_sql", sql)
    items = [{"addresses": [TARGET], "original_address": "*67" + TARGET[2:],
              "contact_name": "(Unknown)"}, {"addresses": [TARGET], "original_address": SHORT,
                                             "contact_name": "(Unknown)"}]
    asyncio.run(sms_routes._attach_caller_alias_names("sms_raw", items))
    assert calls == [{"numbers": [TARGET]}]
    assert items[0]["contact_name"] == "Fixture Name"
    assert items[0]["native_contact_name"] == "(Unknown)"
    assert items[0]["original_address"] == "*67" + TARGET[2:]
    assert items[1]["contact_name"] == "(Unknown)"
