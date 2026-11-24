"""Pin the SBV streaming parser identity and the per-format ordinal rules of the SBV context contract.

Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).
Inputs: synthetic wire records built in the test; no live store is touched.
Outputs: pass/fail on the identity string (the Go TestStreamingIdentityParity pins the same one), the
parser-ID scheme, element:N numbering for the XML formats and first_ordinal numbering for every other format.
Effects: none outside the process.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from casebible_index.investigation import sbv_context


def wire(position: str, kind: str = "message") -> str:
    """One complete Go Record wire string with the given SourcePos."""
    return json.dumps({"Status": "parsed", "StatusReason": "", "Kind": kind, "SourcePos": position, "Raw": "eA==",
                       "OccurredAt": None, "Participants": None, "Sender": "s", "Recipients": None, "Content": "hi",
                       "Metadata": {"raw_timestamp": "x"}, "RawLocator": None, "Attachments": None,
                       "AttachmentReferences": None, "AttachmentFailures": None, "CapturedAttachments": 0})


def test_sms_identity_matches_the_go_string():
    # The same literal is pinned in engine adapters/sbv/streaming_identity_test.go.
    identity = sbv_context.parser_id_for("smsbackuprestore_sms_xml") + ":" + sbv_context.SMS_PARSER_VERSION
    assert identity == "sbv_streaming:smsbackuprestore_sms_xml:1.6.0"


def test_parser_id_scheme_is_validated():
    assert sbv_context.parser_format("sbv_streaming:imessage_txt") == "imessage_txt"
    for bad in ("sbv_streaming_sms", "sbv_streaming:", "sbv_streaming:Bad", "other:imessage_txt", None):
        with pytest.raises(ValueError):
            sbv_context.parser_format(bad)


def test_xml_formats_keep_element_positions():
    parser = "sbv_streaming:smsbackuprestore_sms_xml"
    records = sbv_context.records_for_batch([wire("element:3"), wire("element:4")], parser, 3)
    assert [r.ordinal for r in records] == [3, 4]
    assert records[0].locator["parser_id"] == parser
    # An XML record without element:N is not a valid record; it is kept flagged, in its place.
    flagged = sbv_context.records_for_batch([wire("element:3"), wire("line:9")], parser, 3)
    assert flagged[1].kind == sbv_context.MALFORMED_KIND and flagged[1].ordinal == 4


def test_other_formats_number_from_first_ordinal_with_opaque_positions():
    parser = "sbv_streaming:imessage_txt"
    records = sbv_context.records_for_batch([wire("line:1"), wire("line:5")], parser, 7)
    assert [r.ordinal for r in records] == [7, 8]
    assert [r.native_id for r in records] == ["line:1", "line:5"]
    assert all(r.locator["parser_id"] == parser for r in records)
    empty = sbv_context.records_for_batch([wire("line:1"), wire("")], parser, 1)
    assert empty[1].kind == sbv_context.MALFORMED_KIND and empty[1].ordinal == 2


def test_batch_contract_requires_parser_id_and_first_ordinal():
    selection = {"matter_id": "m", "unit_id": "u", "occurrence_id": "o", "version_id": "v", "generation_id": "g"}
    batch = sbv_context.WireBatch.model_validate({"selection": selection, "parser_id": "sbv_streaming:google_voice_html",
                                                  "parser_version": "1.5.0", "first_ordinal": 1, "wire_records": [wire("html-record:1")]})
    assert batch.parser_id == "sbv_streaming:google_voice_html"
    for missing in ("parser_id", "first_ordinal"):
        body = {"selection": selection, "parser_id": "sbv_streaming:imessage_txt", "parser_version": "1.5.0",
                "first_ordinal": 1, "wire_records": [wire("line:1")]}
        del body[missing]
        with pytest.raises(ValidationError):
            sbv_context.WireBatch.model_validate(body)
    with pytest.raises(ValidationError):
        sbv_context.WireBatch.model_validate({"selection": selection, "parser_id": "sbv_streaming_sms", "parser_version": "1.5.0",
                                              "first_ordinal": 1, "wire_records": [wire("element:1")]})


class FakeStore:
    """Holds one generation's records the way context.store.list_records pages them."""

    def __init__(self, generation, records):
        self.generation = generation
        self.records = sorted(records, key=lambda r: r["ordinal"])

    async def get_generation(self, matter_id, occurrence_id, version_id, generation_id):
        return self.generation

    async def list_records(self, matter_id, occurrence_id, version_id, generation_id, *, after_ordinal=-1, limit=100):
        items = [r for r in self.records if r["ordinal"] > after_ordinal][:limit]
        more = len([r for r in self.records if r["ordinal"] > after_ordinal]) > limit
        return {"items": items, "next_after_ordinal": items[-1]["ordinal"] if more else None}


SELECTION = sbv_context.Selection(matter_id="m", unit_id="u", occurrence_id="o", version_id="v", generation_id="g")


def scan(parser_id: str, records: list, generation_parser: str | None = None) -> dict:
    """Run scan_generation over stored records without artifacts, on a fake store."""
    import asyncio
    store = FakeStore(sbv_context._generation(SELECTION, generation_parser or parser_id),
                      [r.model_dump(mode="json") for r in records])
    return asyncio.run(sbv_context.scan_generation(store, None, None, SELECTION, parser_id, artifacts=False))


def test_scan_generation_accepts_opaque_positions_numbered_from_first_ordinal():
    parser = "sbv_streaming:imessage_txt"
    first = sbv_context.records_for_batch([wire("line:1"), wire("line:5")], parser, 1)
    second = sbv_context.records_for_batch([wire("line:9")], parser, 3)
    result = scan(parser, first + second)
    assert result["record_count"] == 3 and result["parser_id"] == parser and result["flagged_records"] == 0


def test_scan_generation_refuses_repeated_position_gap_and_other_parser():
    parser = "sbv_streaming:imessage_txt"
    with pytest.raises(ValueError, match="position repeated"):
        scan(parser, sbv_context.records_for_batch([wire("line:1"), wire("line:1")], parser, 1))
    with pytest.raises(ValueError, match="ordinal gap"):
        scan(parser, sbv_context.records_for_batch([wire("line:1")], parser, 1) +
             sbv_context.records_for_batch([wire("line:9")], parser, 3))
    with pytest.raises(ValueError, match="generation parser"):
        scan(parser, sbv_context.records_for_batch([wire("line:1")], parser, 1), generation_parser="sbv_streaming:imessage_html")


def test_scan_generation_keeps_element_rules_for_sms():
    parser = "sbv_streaming:smsbackuprestore_sms_xml"
    assert scan(parser, sbv_context.records_for_batch([wire("element:1"), wire("element:2")], parser, 1))["record_count"] == 2
    with pytest.raises(ValueError, match="ordinal gap"):
        scan(parser, sbv_context.records_for_batch([wire("element:1"), wire("element:3")], parser, 1))

def test_generations_stored_before_the_rename_stay_readable():
    """Generations stored under the IDs before the 2026-11-22 rename keep their parser ID and its element:N rule."""
    for old, current in (("smsbackuprestore_xml", "smsbackuprestore_sms_xml"),
                         ("callsbackuprestore_xml", "smsbackuprestore_calls_xml")):
        for fmt in (old, current):
            parser = sbv_context.parser_id_for(fmt)
            assert sbv_context.parser_format(parser) == fmt
            assert sbv_context.element_positions(parser)
            records = sbv_context.records_for_batch([wire("element:1")], parser, 1)
            assert records[0].ordinal == 1
