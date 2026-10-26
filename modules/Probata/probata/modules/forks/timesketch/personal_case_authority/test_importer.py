"""Exercise importer delivery/readback using synthetic PG and OpenSearch boundaries.

Run with python -m unittest personal_case_authority.test_importer from the fork root.
These tests do not claim live database, Timesketch application or browser validation.
The donor tests execute unchanged pinned donor method ASTs with a recording bulk client.
"""

from __future__ import annotations

import ast
import codecs
import copy
import json
import logging
import socket
import unittest
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from personal_case_authority.importer import (
    IMPORTER_VERSION,
    MAX_PAGE_PAYLOAD_BYTES,
    TimelineProjector,
    check_page_payload_budget,
    observed_content_hash,
)


def member(version="v1", doc_id="doc-v1"):
    return dict(
        stable_member_id="member-1", opensearch_doc_id=doc_id,
        authority_state="candidate_context", amends_stable_member_id=None,
        display_at_utc=datetime(2020, 1, 2, tzinfo=timezone.utc),
        display_summary="Synthetic account: perhaps the next morning 🌅",
        event_type="planned_meeting", temporal_precision="uncertain", occurred_at=None,
        valid_from=None, valid_to=None, temporal_confidence=None, entity_refs=["source-person-1"],
        verification_state="disputed", privacy_level="private", privileged=False,
        source_system="ai_chat", source_record_id="synthetic-source/passage-4",
        source_record_version=version, member_content_hash="pg-intent-domain-" + version,
    )


class PG:
    def __init__(self, rows=None):
        self.generations = {"g1": rows if rows is not None else [member()]}
        self.latest = "g1"
        self.receipts = []
        self.queries = []
        self.commits = 0
        self.lose_commit_ack = False
        self.trace = []

    def cursor(self):
        return Cursor(self)

    def commit(self):
        self.commits += 1
        self.trace.append("commit")
        if self.lose_commit_ack:
            self.lose_commit_ack = False
            raise ConnectionError("synthetic lost PG acknowledgement")


class Cursor:
    def __init__(self, pg):
        self.pg = pg

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params):
        self.pg.queries.append((sql, params))
        if sql.startswith("SELECT g.id"):
            generation = params[1] if len(params) == 2 else self.pg.latest
            self.one = (generation,) if generation in self.pg.generations and params[0] == "primary" else None
        elif sql.startswith("SELECT stable_member_id"):
            rows = self.pg.generations[params[0]]
            if "ORDER BY stable_member_id LIMIT %s" in sql:
                rows = sorted(rows, key=lambda row: row["stable_member_id"])
                if "stable_member_id > %s" in sql:
                    rows = [row for row in rows if row["stable_member_id"] > params[1]]
                rows = rows[:params[-1]]
            keys = list(rows[0]) if rows else []
            self.description = [type("Column", (), {"name": key}) for key in keys]
            self.many = [tuple(row[key] for key in keys) for row in rows]
        elif sql.startswith("SELECT id FROM"):
            self.one = ("projection-member-id",)
        elif sql.startswith("SELECT 1 FROM"):
            self.one = (1,) if any(row["stable_member_id"] == params[1] for row in self.pg.generations[params[0]]) else None
        elif sql.startswith("INSERT INTO"):
            self.pg.trace.append("receipt:" + params[3])
            self.pg.receipts.append(dict(
                generation=params[0], status=params[3], expected=params[4], observed=params[5],
                doc_id=params[6], error=params[8], observed_at=params[11],
            ))
        else:
            raise AssertionError(sql)

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.many


class Store:
    def __init__(self, trace):
        self.trace = trace
        self.queued = []
        self.persisted = {}
        self.flush_error = None
        self.flush_report = {"errors_in_upload": False}
        self.enqueue_errors = set()
        self.read_error = None
        self.change_read = lambda envelope: envelope
        self.lose_flush_ack = False
        self.mutate_input = False

    def import_event(self, index, *, event, event_id, timeline_id=None, create_if_missing=False):
        if not create_if_missing:
            raise AssertionError("projector must opt in to deterministic creation")
        self.trace.append("enqueue:" + event_id)
        if event_id in self.enqueue_errors:
            raise ConnectionError("synthetic enqueue failure")
        if timeline_id:
            event["__ts_timeline_id"] = timeline_id
        if self.mutate_input:
            event["message"] = "corrupted during delivery"
        self.queued.append((index, event_id, deepcopy(event)))

    def flush_queued_events(self):
        self.trace.append("flush")
        if self.flush_error:
            raise self.flush_error
        for index, doc_id, payload in self.queued:
            self.persisted[index, doc_id] = deepcopy(payload)
        self.queued = []
        if self.lose_flush_ack:
            self.lose_flush_ack = False
            raise TimeoutError("synthetic lost write acknowledgement")
        return self.flush_report

    def get_event(self, index, doc_id):
        self.trace.append("read:" + doc_id)
        if self.read_error:
            raise self.read_error
        payload = self.persisted.get((index, doc_id))
        envelope = dict(_index=index, _id=doc_id, found=payload is not None)
        if payload is not None:
            envelope["_source"] = {k: deepcopy(v) for k, v in payload.items() if k != "timesketch_label"}
        return self.change_read(envelope)


class ImporterTests(unittest.TestCase):
    def setUp(self):
        self.pg = PG()
        self.store = Store(self.pg.trace)
        self.projector = TimelineProjector(self.pg, self.store, index_name="u15-synthetic")

    def run_import(self):
        return self.projector.project_and_import(generation_id="g1")

    def test_success_requires_flush_then_actual_read_then_receipt(self):
        result = self.run_import()[0]
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(self.pg.trace, ["enqueue:doc-v1", "flush", "read:doc-v1", "receipt:succeeded", "commit"])
        actual = self.store.get_event("u15-synthetic", "doc-v1")["_source"]
        self.assertEqual(result.observed_hash, observed_content_hash(actual))
        self.assertNotEqual(result.observed_hash, self.pg.receipts[0]["expected"])
        self.assertEqual(actual["pca_projection_generation"], "g1")
        self.assertEqual(actual["pca_importer_version"], IMPORTER_VERSION)

    def test_reported_flush_failure_never_succeeds_even_if_written(self):
        self.store.flush_report = {"errors_in_upload": True}
        result = self.run_import()[0]
        self.assertEqual(result.status, "failed_retryable")
        self.assertIsNone(result.observed_hash)
        self.assertNotIn("read:doc-v1", self.pg.trace)

    def test_raised_flush_failure_never_succeeds(self):
        self.store.flush_error = TimeoutError()
        self.assertEqual(self.run_import()[0].status, "failed_retryable")

    def test_malformed_flush_response_never_succeeds(self):
        self.store.flush_report = None
        self.assertEqual(self.run_import()[0].status, "failed_retryable")

    def test_missing_event_never_succeeds(self):
        self.store.change_read = lambda e: {"found": False}
        self.assertEqual(self.run_import()[0].status, "failed_retryable")

    def test_unreadable_event_never_succeeds(self):
        self.store.read_error = ConnectionError()
        self.assertEqual(self.run_import()[0].status, "failed_retryable")

    def test_wrong_id_index_and_invalid_source_never_succeed(self):
        for field, value in [("_id", "wrong"), ("_index", "wrong"), ("_source", []), ("found", 1)]:
            with self.subTest(field=field):
                self.store.change_read = lambda e: {**e, field: value}
                self.assertEqual(self.run_import()[0].status, "failed_retryable")

    def test_changed_missing_extra_and_type_changed_payload_fail(self):
        for change in [
            lambda s: {**s, "message": "altered"},
            lambda s: {k: v for k, v in s.items() if k != "pca_source_record_version"},
            lambda s: {**s, "extra_assertion": "unrequested"},
            lambda s: {**s, "pca_privileged": 0},
            lambda s: {**s, "pca_temporal_confidence": float("nan")},
        ]:
            with self.subTest(change=change):
                self.store.change_read = lambda e: {**e, "_source": change(e["_source"])}
                self.assertEqual(self.run_import()[0].status, "failed_retryable")

    def test_mismatch_hash_is_observed_payload_not_intent(self):
        self.store.change_read = lambda e: {**e, "_source": {**e["_source"], "message": "different"}}
        result = self.run_import()[0]
        actual = self.store.get_event("u15-synthetic", "doc-v1")["_source"]
        self.assertEqual(result.observed_hash, observed_content_hash(actual))
        self.assertEqual(result.error, "readback_content_mismatch")

    def test_mutating_donor_cannot_mutate_expected_payload(self):
        self.store.mutate_input = True
        self.assertEqual(self.run_import()[0].error, "readback_content_mismatch")

    def test_partial_enqueue_failure_does_not_hide_other_members(self):
        self.pg.generations["g1"].append({**member("v2", "doc-v2"), "stable_member_id": "member-2"})
        self.store.enqueue_errors.add("doc-v1")
        self.assertEqual([o.status for o in self.run_import()], ["failed_retryable", "succeeded"])

    def test_lost_flush_ack_retry_is_pinned_and_does_not_duplicate(self):
        self.store.lose_flush_ack = True
        self.assertEqual(self.run_import()[0].status, "failed_retryable")
        self.pg.generations["g2"] = [member("v2", "doc-v2")]
        self.pg.latest = "g2"
        self.assertEqual(self.run_import()[0].status, "succeeded")
        self.assertEqual(len(self.store.persisted), 1)
        self.assertEqual(self.store.persisted["u15-synthetic", "doc-v1"]["pca_source_record_version"], "v1")
        self.assertEqual([r["generation"] for r in self.pg.receipts], ["g1", "g1"])

    def test_lost_pg_ack_propagates_and_retry_appends_receipt(self):
        self.pg.lose_commit_ack = True
        with self.assertRaises(ConnectionError):
            self.run_import()
        self.assertEqual(self.run_import()[0].status, "succeeded")
        self.assertEqual(len(self.pg.receipts), 2)
        self.assertEqual(len(self.store.persisted), 1)

    def test_successor_keeps_original_version_and_temporal_uncertainty(self):
        self.run_import()
        original = deepcopy(self.store.persisted["u15-synthetic", "doc-v1"])
        self.pg.generations["g2"] = [member("v2", "doc-v2")]
        self.projector.project_and_import(generation_id="g2")
        self.assertEqual(self.store.persisted["u15-synthetic", "doc-v1"], original)
        self.assertEqual(original["pca_temporal_precision"], "uncertain")
        self.assertIsNone(original["pca_occurred_at"])
        self.assertEqual(original["pca_authority_state"], "candidate_context")
        self.assertEqual(original["pca_source_record_id"], "synthetic-source/passage-4")

    def test_unknown_or_foreign_generation_fails_before_delivery(self):
        for kwargs in [dict(generation_id="absent"), dict(generation_id="g1", collection_slug="foreign")]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.projector.project_and_import(**kwargs)
        self.assertEqual(self.pg.trace, [])

    def test_empty_generation_has_no_delivery_or_receipt(self):
        self.pg.generations["g1"] = []
        self.assertEqual(self.run_import(), [])
        self.assertEqual(self.pg.trace, [])

    def test_timeline_membership_must_read_back(self):
        self.projector = TimelineProjector(self.pg, self.store, index_name="u15-synthetic", timeline_id=12)
        self.assertEqual(self.run_import()[0].status, "succeeded")
        self.store.change_read = lambda e: {**e, "_source": {k: v for k, v in e["_source"].items() if k != "__ts_timeline_id"}}
        self.assertEqual(self.run_import()[0].error, "readback_content_mismatch")


def pinned_donor_store():
    """Load three unchanged donor methods with fake external dependencies, without Flask setup."""
    path = Path(__file__).parents[1] / "timesketch/lib/datastores/opensearch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "OpenSearchDataStore")
    names = {"import_event", "flush_queued_events", "get_event"}
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in names]
    cls.bases = []
    class FakeTransportError(Exception):
        status_code = 500
    class CounterMetric:
        def inc(self):
            pass
    namespace = dict(
        Optional=Optional, Dict=Dict, Any=Any, codecs=codecs, copy=copy, socket=socket, Counter=Counter,
        ConnectionTimeout=TimeoutError, TransportError=FakeTransportError,
        NotFoundError=KeyError, METRICS={"search_get_event": CounterMetric()},
        os_logger=logging.getLogger("u15-donor"),
    )
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(path), "exec"), namespace)
    store = namespace["OpenSearchDataStore"]()
    store.import_events = []
    store.import_events_size = 0
    store.import_counter = {"events": 0}
    store.flush_byte_size = 1024 * 1024
    store.flush_interval = 1000
    store._error_container = {}
    store._request_timeout = 1
    store.version = "2"
    return store


class DonorContractTests(unittest.TestCase):
    def test_opt_in_upsert_payload_places_membership_inside_doc(self):
        store = pinned_donor_store()
        original = {"message": "synthetic", "timesketch_label": []}
        store.import_event("u15", event=original, event_id="exact-id", timeline_id=12, create_if_missing=True)
        self.assertEqual(store.import_events, [
            {"update": {"_index": "u15", "_id": "exact-id"}},
            {"doc": {"message": "synthetic", "__ts_timeline_id": 12},
             "upsert": {"message": "synthetic", "__ts_timeline_id": 12, "timesketch_label": []}},
        ])
        self.assertEqual(original, {"message": "synthetic", "timesketch_label": []})

    def test_opt_in_rejects_unsupported_inputs_before_queue_changes(self):
        store = pinned_donor_store()
        for kwargs in [
            dict(event={"message": "x"}),
            dict(event={"message": "x"}, event_id=" "),
            dict(event={"message": "x"}, event_id=12),
            dict(event={}, event_id="d"),
            dict(event={"lang": "painless"}, event_id="d"),
            dict(event={"lang": None}, event_id="d"),
            dict(event={"message": "x"}, event_id="d", timeline_id=0),
            dict(event={"message": "x"}, event_id="d", timeline_id=True),
        ]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                store.import_event("u15", create_if_missing=True, **kwargs)
        self.assertEqual(store.import_events, [])
        self.assertEqual(store.import_counter["events"], 0)

    def test_legacy_index_and_script_payloads_unchanged(self):
        store = pinned_donor_store()
        store.import_event("u15", event={"message": "legacy"}, timeline_id=12)
        store.import_event("u15", event={"lang": "painless", "source": "noop"}, event_id="d")
        self.assertEqual(store.import_events, [
            {"index": {"_index": "u15"}}, {"message": "legacy", "__ts_timeline_id": 12},
            {"update": {"_index": "u15", "_id": "d"}},
            {"script": {"lang": "painless", "source": "noop"}},
        ])

    def test_donor_automatic_flush_failure_cannot_reuse_old_matching_document(self):
        pg = PG()
        store = pinned_donor_store()
        store.flush_interval = 1
        class Client:
            fail = False
            def bulk(self, *, body, timeout):
                if self.fail:
                    return {"errors": True, "items": [{"update": {"status": 404}}]}
                self.saved = deepcopy(body[1]["doc"])
                return {"errors": False}
            def get(self, *, index, id, _source_excludes):
                return dict(_index=index, _id=id, found=True,
                            _source={k: v for k, v in self.saved.items() if k not in _source_excludes})
        store.client = Client()
        projector = TimelineProjector(pg, store, index_name="u15-synthetic")
        self.assertEqual(projector.project_and_import(generation_id="g1")[0].status, "succeeded")
        store.client.fail = True
        with self.assertLogs("u15-donor", level="ERROR"):
            result = projector.project_and_import(generation_id="g1")[0]
        self.assertEqual(result.status, "failed_retryable")
        self.assertIsNone(result.observed_hash)
        store.client.fail = False
        self.assertEqual(projector.project_and_import(generation_id="g1")[0].status, "succeeded")

    def test_deterministic_id_uses_update_without_upsert(self):
        store = pinned_donor_store()
        store.import_event("u15", event={"message": "synthetic"}, event_id="exact-id", timeline_id=12)
        self.assertEqual(store.import_events, [
            {"update": {"_index": "u15", "_id": "exact-id"}},
            {"doc": {"message": "synthetic"}, "__ts_timeline_id": 12},
        ])
        self.assertNotIn("doc_as_upsert", store.import_events[1])

    def test_actual_donor_flush_and_get_with_recording_client(self):
        pg = PG()
        store = pinned_donor_store()
        class Client:
            def bulk(self, *, body, timeout):
                pg.trace.append("bulk")
                self.saved = deepcopy(body[1]["doc"])
                return {"errors": False}
            def get(self, *, index, id, _source_excludes):
                pg.trace.append("get")
                return dict(_index=index, _id=id, found=True,
                            _source={k: v for k, v in self.saved.items() if k not in _source_excludes})
        store.client = Client()
        projector = TimelineProjector(pg, store, index_name="u15-synthetic")
        self.assertEqual(projector.project_and_import(generation_id="g1")[0].status, "succeeded")
        self.assertEqual(pg.trace, ["bulk", "get", "receipt:succeeded", "commit"])


class RecordingBulkClient:
    """Model documented doc/upsert merge semantics while recording actual donor requests.

    This is an in-memory test boundary, not an OpenSearch implementation or live proof.
    """

    def __init__(self):
        self.documents = {}
        self.requests = []
        self.lose_ack = False
        self.read_fails = False
        self.reject_ids = set()

    def bulk(self, *, body, timeout):
        self.requests.append(deepcopy(body))
        errors = False
        items = []
        for offset in range(0, len(body), 2):
            header, action = body[offset:offset + 2]
            meta = header["update"]
            key = meta["_index"], meta["_id"]
            if set(action) - {"doc", "upsert"}:
                raise ValueError("invalid update envelope")
            if meta["_id"] in self.reject_ids or (key not in self.documents and "upsert" not in action):
                errors = True
                items.append({"update": {"_index": key[0], "_id": key[1], "status": 404}})
            else:
                if key in self.documents:
                    self.documents[key].update(deepcopy(action["doc"]))
                else:
                    self.documents[key] = deepcopy(action["upsert"])
                items.append({"update": {"_index": key[0], "_id": key[1], "status": 200}})
        if self.lose_ack:
            self.lose_ack = False
            raise OSError("synthetic acknowledgement lost after persistence")
        return {"errors": errors, "items": items}

    def get(self, *, index, id, _source_excludes):
        if self.read_fails:
            raise ConnectionError("synthetic read unavailable")
        payload = self.documents[index, id]
        return dict(_index=index, _id=id, found=True,
                    _source={k: deepcopy(v) for k, v in payload.items() if k not in _source_excludes})


class UpsertDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.pg = PG()
        self.store = pinned_donor_store()
        self.client = self.store.client = RecordingBulkClient()
        self.projector = TimelineProjector(self.pg, self.store, index_name="u15", timeline_id=12)

    def run_import(self, generation="g1"):
        return self.projector.project_and_import(generation_id=generation)

    def test_create_retry_update_keeps_labels_alternatives_and_canonical_history(self):
        alternative = {**member("other-account", "doc-other"), "stable_member_id": "other-member"}
        self.pg.generations["g1"].append(alternative)
        original_generation = deepcopy(self.pg.generations["g1"])
        self.assertTrue(all(o.status == "succeeded" for o in self.run_import()))
        self.client.documents["u15", "doc-v1"]["timesketch_label"] = [{"name": "star", "sketch_id": 4}]
        other = deepcopy(self.client.documents["u15", "doc-other"])
        self.assertTrue(all(o.status == "succeeded" for o in self.run_import()))
        self.pg.generations["g2"] = [{**member(), "display_summary": "Synthetic successor interpretation"}]
        self.assertEqual(self.run_import("g2")[0].status, "succeeded")
        self.assertEqual(len(self.client.documents), 2)
        current = self.client.documents["u15", "doc-v1"]
        self.assertEqual(current["message"], "Synthetic successor interpretation")
        self.assertEqual(current["__ts_timeline_id"], 12)
        self.assertEqual(current["timesketch_label"], [{"name": "star", "sketch_id": 4}])
        # A new generation updates serving state, not the immutable PG generation or other account.
        self.assertEqual(self.pg.generations["g1"], original_generation)
        self.assertEqual(self.client.documents["u15", "doc-other"], other)

    def test_lost_ack_can_be_reconciled_by_readback_then_retried_without_duplicate(self):
        self.client.lose_ack = True
        self.assertEqual(self.run_import()[0].status, "failed_retryable")
        intended = self.client.requests[0][1]["upsert"]
        observed, error = self.projector.verify_event(doc_id="doc-v1", intended=intended)
        self.assertIsNone(error)
        self.assertIsNotNone(observed)
        self.assertEqual(self.run_import()[0].status, "succeeded")
        self.assertEqual(len(self.client.documents), 1)
        self.assertEqual([r["status"] for r in self.pg.receipts], ["failed_retryable", "succeeded"])

    def test_read_failure_after_create_remains_failed_then_reconciles(self):
        self.client.read_fails = True
        self.assertEqual(self.run_import()[0].status, "failed_retryable")
        self.client.read_fails = False
        self.assertEqual(self.run_import()[0].status, "succeeded")
        self.assertEqual(len(self.client.documents), 1)

    def test_partial_bulk_failure_never_attests_whole_batch(self):
        self.pg.generations["g1"].append({**member("v2", "doc-v2"), "stable_member_id": "m2"})
        self.client.reject_ids.add("doc-v2")
        with self.assertLogs("u15-donor", level="ERROR"):
            outcomes = self.run_import()
        self.assertTrue(all(o.status == "failed_retryable" for o in outcomes))
        self.assertIn(("u15", "doc-v1"), self.client.documents)
        self.assertNotIn(("u15", "doc-v2"), self.client.documents)


class PaginationTests(unittest.TestCase):
    def setUp(self):
        rows = [{**member(f"v{i}", f"doc-{i}"), "stable_member_id": f"m{i}"} for i in [4, 0, 3, 1, 2]]
        self.pg = PG(rows)
        self.store = Store(self.pg.trace)
        self.projector = TimelineProjector(self.pg, self.store, index_name="u15")

    def test_pages_cover_pinned_generation_once_in_stable_order(self):
        after = None
        seen = []
        while True:
            result = self.projector.project_and_import_page(generation_id="g1", after=after, limit=2)
            self.assertTrue(result.succeeded)
            self.assertLessEqual(len(result.outcomes), 2)
            seen.extend(outcome.stable_member_id for outcome in result.outcomes)
            if result.next_after is None:
                break
            after = result.next_after
            self.pg.generations["newer"] = [member("newer", "doc-newer")]
            self.pg.latest = "newer"
        self.assertEqual(seen, ["m0", "m1", "m2", "m3", "m4"])
        self.assertEqual(len(self.store.persisted), 5)
        self.assertTrue(all(r["generation"] == "g1" for r in self.pg.receipts))
        queries = [(q, p) for q, p in self.pg.queries if q.startswith("SELECT stable_member_id")]
        self.assertTrue(all("ORDER BY stable_member_id LIMIT %s" in q and p[-1] == 3 for q, p in queries))

    def test_failed_page_withholds_advance_and_retries_same_members(self):
        first = self.projector.project_and_import_page(generation_id="g1", limit=2)
        self.store.read_error = ConnectionError()
        failed = self.projector.project_and_import_page(generation_id="g1", after=first.next_after, limit=2)
        self.assertFalse(failed.succeeded)
        self.assertIsNone(failed.next_after)
        self.assertEqual(failed.retry_after, "m1")
        self.store.read_error = None
        retried = self.projector.project_and_import_page(generation_id="g1", after=failed.retry_after, limit=2)
        self.assertTrue(retried.succeeded)
        self.assertEqual([o.stable_member_id for o in failed.outcomes], [o.stable_member_id for o in retried.outcomes])
        self.assertEqual(retried.next_after, "m3")
        self.assertEqual(len(self.store.persisted), 4)

    def test_first_page_failure_is_not_exhaustion(self):
        self.store.flush_error = TimeoutError()
        result = self.projector.project_and_import_page(generation_id="g1", limit=2)
        self.assertFalse(result.succeeded)
        self.assertIsNone(result.next_after)
        self.assertIsNone(result.retry_after)
        self.assertEqual(len(result.outcomes), 2)

    def test_invalid_limits_and_empty_pins_fail_before_sql(self):
        for kwargs in [dict(limit=0), dict(limit=501), dict(limit=True), dict(limit=1.5), dict(after="")]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.projector.fetch_generation_page(generation_id="g1", **kwargs)
        with self.assertRaises(ValueError):
            self.projector.fetch_generation_page(generation_id="")
        self.assertEqual(self.pg.queries, [])

    def test_unknown_foreign_generation_and_cursor_fail_before_delivery(self):
        for kwargs in [dict(generation_id="missing"), dict(generation_id="g1", collection_slug="foreign"),
                       dict(generation_id="g1", after="foreign-member")]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.projector.project_and_import_page(**kwargs)
        self.assertEqual(self.pg.trace, [])

    def test_empty_generation_and_exact_page_boundary(self):
        self.pg.generations["empty"] = []
        empty = self.projector.project_and_import_page(generation_id="empty")
        self.assertTrue(empty.succeeded)
        self.assertEqual(empty.outcomes, ())
        self.assertIsNone(empty.next_after)
        exact = self.projector.project_and_import_page(generation_id="g1", limit=5)
        self.assertTrue(exact.succeeded)
        self.assertIsNone(exact.next_after)
        self.assertEqual(len(exact.outcomes), 5)

    def test_receipt_failure_returns_no_advanced_cursor(self):
        self.pg.lose_commit_ack = True
        with self.assertRaises(ConnectionError):
            self.projector.project_and_import_page(generation_id="g1", limit=2)
        retried = self.projector.project_and_import_page(generation_id="g1", limit=2)
        self.assertTrue(retried.succeeded)
        self.assertEqual(retried.next_after, "m1")
        self.assertEqual(len(self.store.persisted), 2)


class PageByteBudgetTests(unittest.TestCase):
    def make_projector(self, rows, *, timeline_id=None):
        pg = PG(deepcopy(rows))
        store = Store(pg.trace)
        projector = TimelineProjector(pg, store, index_name="u15", timeline_id=timeline_id)
        return pg, store, projector

    def assert_no_delivery(self, pg, store):
        self.assertEqual(pg.trace, [])
        self.assertEqual(pg.receipts, [])
        self.assertEqual(pg.commits, 0)
        self.assertEqual(store.queued, [])
        self.assertEqual(store.persisted, {})

    def payload_size(self, rows, *, timeline_id=None):
        # Independently serialize what a successful legacy delivery actually stored.
        pg, store, projector = self.make_projector(rows, timeline_id=timeline_id)
        self.assertTrue(all(o.status == "succeeded" for o in projector.project_and_import(generation_id="g1")))
        events = list(store.persisted.values())
        return len(json.dumps(events, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":"), allow_nan=False).encode("utf-8"))

    def test_utf8_bytes_include_multibyte_characters_escapes_and_array(self):
        events = [{"text": 'é🌅\n"'}]
        expected = '[{"text":"é🌅\\n\\\""}]'.encode("utf-8")
        self.assertEqual(check_page_payload_budget(events, max_payload_bytes=len(expected)), len(expected))
        with self.assertRaisesRegex(ValueError, "page payload exceeds"):
            check_page_payload_budget(events, max_payload_bytes=len(expected.decode("utf-8")))

    def test_invalid_ceilings_fail_before_read_or_delivery(self):
        pg, store, projector = self.make_projector([member()])
        for ceiling in [0, -1, True, False, 1.5, None, "100", MAX_PAGE_PAYLOAD_BYTES + 1]:
            with self.subTest(ceiling=ceiling), self.assertRaises(ValueError):
                projector.project_and_import_page(generation_id="g1", max_payload_bytes=ceiling)
        self.assertEqual(pg.queries, [])
        self.assert_no_delivery(pg, store)

    def test_one_oversized_member_blocks_entire_page_and_preserves_input(self):
        rows = [member(doc_id="first"), {**member(doc_id="oversized"),
                "stable_member_id": "member-2", "entity_refs": ["🌅" * (MAX_PAGE_PAYLOAD_BYTES // 4)]}]
        pg, store, projector = self.make_projector(rows)
        with self.assertRaisesRegex(ValueError, "max_payload_bytes=4194304"):
            projector.project_and_import_page(generation_id="g1")
        self.assert_no_delivery(pg, store)
        self.assertEqual(pg.generations["g1"], rows)

    def test_aggregate_overflow_even_when_each_member_fits(self):
        rows = [member(), {**member(doc_id="doc-2"), "stable_member_id": "member-2"}]
        ceiling = max(self.payload_size([row]) for row in rows)
        self.assertGreater(self.payload_size(rows), ceiling)
        pg, store, projector = self.make_projector(rows)
        with self.assertRaisesRegex(ValueError, "page payload exceeds"):
            projector.project_and_import_page(generation_id="g1", max_payload_bytes=ceiling)
        self.assert_no_delivery(pg, store)

    def test_exact_boundary_includes_timeline_membership_and_generation(self):
        rows = [member()]
        ceiling = self.payload_size(rows, timeline_id=17)
        self.assertGreater(ceiling, self.payload_size(rows))
        pg, store, projector = self.make_projector(rows, timeline_id=17)
        with self.assertRaisesRegex(ValueError, "page payload exceeds"):
            projector.project_and_import_page(generation_id="g1", max_payload_bytes=ceiling - 1)
        self.assert_no_delivery(pg, store)
        outcome = projector.project_and_import_page(generation_id="g1", max_payload_bytes=ceiling)
        self.assertTrue(outcome.succeeded)
        self.assertEqual(store.persisted["u15", "doc-v1"]["__ts_timeline_id"], 17)
        self.assertEqual(store.persisted["u15", "doc-v1"]["pca_projection_generation"], "g1")
        self.assertEqual(len(pg.receipts), 1)

    def test_exact_default_boundary_succeeds_and_legacy_remains_unbounded(self):
        row = member()
        baseline = self.payload_size([row])
        row["display_summary"] += "x" * (MAX_PAGE_PAYLOAD_BYTES - baseline)
        pg, store, projector = self.make_projector([row])
        self.assertTrue(projector.project_and_import_page(generation_id="g1").succeeded)
        stored = store.persisted["u15", "doc-v1"]
        self.assertEqual(len(json.dumps([stored], ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":")).encode("utf-8")), MAX_PAGE_PAYLOAD_BYTES)
        row["display_summary"] += "x"
        pg, store, projector = self.make_projector([row])
        with self.assertRaisesRegex(ValueError, "page payload exceeds"):
            projector.project_and_import_page(generation_id="g1")
        self.assert_no_delivery(pg, store)
        self.assertEqual(projector.project_and_import(generation_id="g1")[0].status, "succeeded")
        self.assertEqual(pg.generations["g1"], [row])

    def test_overflow_retry_keeps_same_pin_cursor_ceiling_and_no_advance(self):
        rows = [{**member(doc_id=f"doc-{i}"), "stable_member_id": f"m{i}"} for i in range(4)]
        ceiling = self.payload_size([rows[1]])
        pg, store, projector = self.make_projector(rows)
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, f"max_payload_bytes={ceiling}"):
                projector.project_and_import_page(generation_id="g1", after="m0", limit=2,
                                                  max_payload_bytes=ceiling)
        self.assert_no_delivery(pg, store)
        page_reads = [p for q, p in pg.queries if q.startswith("SELECT stable_member_id")]
        self.assertEqual(page_reads, [("g1", "m0", 3), ("g1", "m0", 3)])
        self.assertEqual(pg.generations["g1"], rows)

    def test_invalid_json_and_empty_array_are_checked_before_delivery(self):
        pg, store, projector = self.make_projector([{**member(), "entity_refs": [float("nan")]}])
        with self.assertRaises(ValueError):
            projector.project_and_import_page(generation_id="g1")
        self.assert_no_delivery(pg, store)
        pg, store, projector = self.make_projector([])
        with self.assertRaisesRegex(ValueError, "page payload exceeds"):
            projector.project_and_import_page(generation_id="g1", max_payload_bytes=1)
        self.assert_no_delivery(pg, store)
        self.assertTrue(projector.project_and_import_page(generation_id="g1", max_payload_bytes=2).succeeded)
        self.assert_no_delivery(pg, store)


if __name__ == "__main__":
    unittest.main()
