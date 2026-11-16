"""Exercise actual intermediate transactions, persistence, retries and review conflicts on the embedded engine."""

from types import SimpleNamespace

import pytest
from surrealdb import RecordID

from propria_containerkit.async_transport import AsyncSurrealBridge
from propria_containerkit.sessions import ReentrantReadWriteLock
from propria_containerkit.workspace import json_safe
from server.analysis.intermediate.service import prepare_resolved_context
from server.analysis.intermediate.store import IntermediateStore
from server.contracts.intermediate import CapturedInputSnapshot, ExternalObject, IntermediateBundle
from server.contracts.intermediate_graph import RevisionRef
from tests.test_intermediate_integration import loaded_fixture


class EmbeddedWorkspace:
    """Use the production SDK transport against a task-owned persistent test datastore."""

    def __init__(self, path):
        self.config = SimpleNamespace(namespace="propria", database="platform")
        self.client = AsyncSurrealBridge("surrealkv://" + str(path))
        self.client.connect()
        self.client.use("propria", "platform")
        self.lock = ReentrantReadWriteLock()

    def _session_lock(self):
        return self.lock

    def _rid(self, table, key):
        return RecordID(table, key)

    def _query(self, statement, variables=None):
        return json_safe(self.client.query(statement, variables or {}).first())

    def _read(self, table, key):
        return self._query("SELECT * FROM ONLY $record;", {"record": self._rid(table, key)})


def test_real_empty_store_read_does_not_create_tables(tmp_path):
    ws = EmbeddedWorkspace(tmp_path / "empty-intermediate-fixture")
    try:
        before = ws._query("INFO FOR DB;")
        result = IntermediateStore(ws).list_publications(
            matter_ref="fixture-matter", container_ref="fixture-container", package_ids={"fixture-package"}
        )
        assert result == {"items": [], "truncated": False, "state": "not_initialized"}
        with pytest.raises(LookupError, match="No intermediate publication"):
            IntermediateStore(ws).read(
                "unknown-publication", matter_ref="fixture-matter", container_ref="fixture-container"
            )
        assert ws._query("INFO FOR DB;") == before
    finally:
        ws.client.close()


def test_real_store_publication_retry_reopen_review_cas_and_corruption_detection(tmp_path):
    prepared = prepare_resolved_context(
        loaded_fixture(),
        {"container_id": "fixture-container", "membership_revision": 4},
        package_id="fixture-package",
        matter_ref="fixture-matter",
        actor="owner-fixture",
    )
    bundle = IntermediateBundle.model_validate(prepared["bundle"])
    external = [ExternalObject.model_validate(value) for value in prepared["external"]]
    snapshot = CapturedInputSnapshot.model_validate(prepared["snapshot"])
    path = tmp_path / "intermediate-fixture"
    ws = EmbeddedWorkspace(path)
    try:
        store = IntermediateStore(ws)
        saved = store.publish(bundle, external, snapshot, actor="owner-fixture")
        again = store.publish(bundle, external, snapshot, actor="owner-fixture")
        assert saved == again
        assert ws._query("SELECT count() AS n FROM intermediate_publication GROUP ALL;")[0]["n"] == 1
        target = RevisionRef(item_id=bundle.records[0].item_id, revision_id=bundle.records[0].revision_id)
        review = store.review(
            saved["publication_id"],
            target,
            matter_ref="fixture-matter",
            container_ref="fixture-container",
            actor="owner-fixture",
            request_key="review-1",
            disposition="source_checked",
            rationale="Checked the exact fixture span",
            expected_review_ref=None,
        )
        assert review["factual_status"] == "not_assessed"
        assert review["supersedes"] is None
        history = store.read_reviews(
            saved["publication_id"], target, matter_ref="fixture-matter", container_ref="fixture-container"
        )
        assert history["reviews"] == [review]
        with pytest.raises(Exception, match="Review head changed"):
            store.review(
                saved["publication_id"],
                target,
                matter_ref="fixture-matter",
                container_ref="fixture-container",
                actor="owner-fixture",
                request_key="stale-review",
                disposition="rejected",
                rationale="Stale view",
                expected_review_ref=None,
            )
        with pytest.raises(LookupError):
            store.read(saved["publication_id"], matter_ref="other-matter", container_ref="fixture-container")
    finally:
        ws.client.close()
    ws = EmbeddedWorkspace(path)
    try:
        store = IntermediateStore(ws)
        reopened = store.read(saved["publication_id"], matter_ref="fixture-matter", container_ref="fixture-container")
        assert reopened == saved
        assert (
            len(
                store.list_publications(
                    matter_ref="fixture-matter", container_ref="fixture-container", package_ids={"fixture-package"}
                )["items"]
            )
            == 1
        )
        assert (
            store.list_publications(matter_ref="fixture-matter", container_ref="fixture-container", package_ids=set())[
                "items"
            ]
            == []
        )
        row = ws._read("intermediate_publication", saved["publication_id"])
        key = row["body"]["record_keys"][0]
        ws._query("UPDATE $record SET digest = 'changed';", {"record": ws._rid("intermediate_revision", key)})
        with pytest.raises(ValueError, match="content changed"):
            store.read(saved["publication_id"], matter_ref="fixture-matter", container_ref="fixture-container")
    finally:
        ws.client.close()
