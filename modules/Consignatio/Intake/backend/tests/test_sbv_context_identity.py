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
    identity = sbv_context.parser_id_for("smsbackuprestore_xml") + ":" + sbv_context.PARSER_VERSION
    assert identity == "sbv_streaming:smsbackuprestore_xml:1.5.0"


def test_parser_id_scheme_is_validated():
    assert sbv_context.parser_format("sbv_streaming:imessage_txt") == "imessage_txt"
    for bad in ("sbv_streaming_sms", "sbv_streaming:", "sbv_streaming:Bad", "other:imessage_txt", None):
        with pytest.raises(ValueError):
            sbv_context.parser_format(bad)


def test_xml_formats_keep_element_positions():
    parser = "sbv_streaming:smsbackuprestore_xml"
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
