"""SBV's thread key in Python (server/api/sms_threads.py) against SBV's own rule.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C). The live check matched SBV's scan on both real backups
(Boost 113 threads, Nov 2 111 threads: keys, counts, dates, participants, names); these pin the rule's edges.
"""

from server.api.sms_threads import record_key, thread_rows

OWN = {"+18103535467"}


def test_sms_key_is_the_normalized_address():
    assert record_key("sms", "(810) 555-0101", None, OWN) == ("+18105550101", "+18105550101")
    assert record_key("sms", "611", None, OWN) == ("611", "611")
    assert record_key("sms", "+18103535467", None, OWN) == ("self", "+18103535467")


def test_group_mms_joins_three_or_more_addrs_with_commas_as_sbv_does():
    key, participant = record_key("mms", "x", ["8105550103", "+18105550101", "+18103535467"], OWN)
    assert participant == "+18103535467,+18105550101,+18105550103"
    assert key == "+181035354671810555010118105550103"  # SBV's Party reads the comma list as one number


def test_two_party_mms_uses_its_address():
    assert record_key("mms", "8105550101", ["8105550101", "+18103535467"], OWN)[0] == "+18105550101"


def test_rows_merge_by_key_largest_first():
    rows = thread_rows([
        ({"kind": "sms", "address": "8105550101", "addrs": None}, {"sms": 2, "mms": 0, "first_ms": 1000, "last_ms": 5000, "names": ["A &amp; B"]}),
        ({"kind": "sms", "address": "+1 810 555 0101", "addrs": None}, {"sms": 1, "mms": 0, "first_ms": 500, "last_ms": 900, "names": ["(Unknown)"]}),
        ({"kind": "sms", "address": "611", "addrs": None}, {"sms": 1, "mms": 0, "first_ms": 1, "last_ms": 1, "names": []}),
    ], OWN)
    assert rows[0] == {"thread_key": "+18105550101", "participants": ["+18105550101"], "names": ["A & B"], "sms": 3, "mms": 0,
                       "first_date": 0, "last_date": 5}
    assert [r["thread_key"] for r in rows] == ["+18105550101", "611"]
