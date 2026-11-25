"""A stored object address maps back to its configured root and key (SBV preview of package members, 2026-11-25).

Byline: Claude Code · Opus 5.5 · 2026-11-25. Matt 00:04: "yea use sbv".
"""
import pytest

from app.types.source_roots import locate_source_ref

ROOTS = ('[{"id": "b2-vault", "label": "Casevault", "url": "b2://salem-data/consignatio/casevault/"},'
         ' {"id": "b2-salem-data", "label": "Whole bucket", "url": "b2://salem-data/"}]')


@pytest.fixture(autouse=True)
def roots(monkeypatch):
    monkeypatch.setenv("SOURCE_ROOTS_JSON", ROOTS)


def test_whole_bucket_root_holds_an_archive_address():
    root, key = locate_source_ref("b2://salem-data/archive/vault/v1/calls-20251122002301.xml")
    assert (root.root_id, key) == ("b2-salem-data", "archive/vault/v1/calls-20251122002301.xml")
    assert root.source_ref(key) == "b2://salem-data/archive/vault/v1/calls-20251122002301.xml"


def test_longest_prefix_wins_when_two_roots_share_the_bucket():
    root, key = locate_source_ref("b2://salem-data/consignatio/casevault/SourceCorpus/messaging/sms.xml")
    assert (root.root_id, key) == ("b2-vault", "SourceCorpus/messaging/sms.xml")


@pytest.mark.parametrize("ref", [
    "b2://other-bucket/x.xml",
    "r2://salem-data/x.xml",
    "b2://salem-data/../x.xml",
    "b2://salem-data/x.xml?versionId=1",
    "b2://salem-data/",
    "not a url",
])
def test_addresses_outside_every_root_are_refused(ref):
    assert locate_source_ref(ref) is None
