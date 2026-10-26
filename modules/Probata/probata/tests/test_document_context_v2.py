"""Prove document v2 upload, lease, target and generation boundaries synthetically."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Event

import httpx
import pytest

from server.analysis import document_context as context
from tests.test_document_context import Embedder, Store, advance, prepared
from tests import test_document_context as fixtures


@pytest.fixture
def request_params(tmp_path, monkeypatch):
    """Reuse the source-bound synthetic document fixture without invoking a provider."""
    return fixtures.request_params.__wrapped__(tmp_path, monkeypatch)


def test_unknown_batch_never_repeats_paid_work_on_a_new_attempt(request_params):
    params = request_params
    prepared(params)

    class Batches(Embedder):
        batch_size = 1

        def __init__(self):
            self.actual_calls = 0

        def embed(self, texts):
            self.actual_calls += 1
            if self.actual_calls == 2:
                raise TimeoutError("synthetic unknown response")
            return super().embed(texts)

    first = Batches()
    with pytest.raises(TimeoutError):
        advance(params, "embed", embedder=first)
    assert first.actual_calls == 2
    folder = context._path(params, "embedded.json").parent
    outcomes = [
        json.loads(path.read_bytes())
        for path in folder.glob("provider-embedding-*.outcome.json")
    ]
    assert sorted(value["status"] for value in outcomes) == ["complete", "unknown"]
    resumed = {
        **params,
        "workflow_id": "context-source:retry",
        "temporal_run_id": "new-run",
    }
    second = Batches()
    with pytest.raises(context.ContextInvalid, match="failed or unknown"):
        advance(resumed, "embed", embedder=second)
    assert second.actual_calls == 0
    assert context._journal(params).consumed() == 2


def test_complete_batch_results_recover_after_aggregate_write_interruption(
    request_params, monkeypatch
):
    params = request_params
    prepared(params)
    save = context._save
    failures = []

    def interrupted(request, stage, **fields):
        if stage == "embedded" and not failures:
            failures.append(stage)
            raise OSError("synthetic aggregate write interruption")
        return save(request, stage, **fields)

    monkeypatch.setattr(context, "_save", interrupted)
    first = Embedder()
    with pytest.raises(OSError):
        advance(params, "embed", embedder=first)
    assert first.texts
    second = Embedder()
    result = advance(params, "embed", embedder=second)
    assert not hasattr(second, "texts") and result["vectors"] > 1
    assert context._journal(params).consumed() == 1


def test_two_activity_attempts_cannot_own_the_same_provider_lease(request_params):
    params = request_params
    prepared(params)
    entered, release = Event(), Event()
    calls = []

    class Slow(Embedder):
        def embed(self, texts):
            calls.append(texts)
            entered.set()
            assert release.wait(10)
            return super().embed(texts)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(context.embed, dict(params), embedder=Slow())
        assert entered.wait(10)
        second = pool.submit(context.embed, dict(params), embedder=Slow())
        try:
            with pytest.raises(context.ContextInvalid, match="unknown|another"):
                second.result(timeout=10)
        finally:
            release.set()
        assert first.result(timeout=10)["status"] == "complete"
    assert len(calls) == 1


def test_target_changes_stop_before_any_provider_or_publication_write(
    request_params, monkeypatch
):
    params = request_params
    prepared(params)
    advance(params, "embed", embedder=Embedder())
    store = Store()
    monkeypatch.setenv(
        "CONTEXT_SEARCH_DOCUMENT_COLLECTION", "AnotherDocumentCollection"
    )
    replacement = Embedder()
    with pytest.raises(context.ContextInvalid, match="pins changed"):
        advance(params, "embed", embedder=replacement)
    with pytest.raises(context.ContextInvalid, match="pins changed"):
        advance(params, "publish", store=store)
    assert not hasattr(replacement, "texts") and store.objects == {}


def test_unknown_initial_lease_stays_unknown_without_an_outcome(request_params):
    params = request_params
    prepared(params)

    class Interrupted(Embedder):
        def embed(self, texts):
            raise KeyboardInterrupt("synthetic process interruption")

    with pytest.raises(KeyboardInterrupt):
        advance(params, "embed", embedder=Interrupted())
    replacement = Embedder()
    with pytest.raises(context.ContextInvalid, match="outcome is unknown"):
        advance(params, "embed", embedder=replacement)
    assert not hasattr(replacement, "texts")


def test_missing_target_blocks_before_adapter_creation(request_params, monkeypatch):
    params = request_params
    prepared(params)
    monkeypatch.delenv("CONTEXT_SEARCH_DOCUMENT_COLLECTION")
    monkeypatch.setattr(
        context, "_embedder", lambda: pytest.fail("no adapter should be built")
    )
    with pytest.raises(context.ContextInvalid, match="before model work"):
        advance(params, "embed")
    assert context._journal(params).consumed() == 0


def test_frozen_generation_cannot_switch_original_workflow_or_chunk_recipe(
    request_params, monkeypatch
):
    params = request_params
    advance(params, "retain")
    original = deepcopy(params)
    with pytest.raises(context.ContextInvalid, match="pins changed"):
        advance(
            {**params, "source_workflow_id": "context-source:another-original"},
            "retain",
        )
    advance(params, "decode")
    advance(params, "scan_tag", segmenter=False)
    advance(params, "split")
    monkeypatch.setattr(context, "_chunker_id", lambda: "a-different-installed-recipe")
    with pytest.raises(context.ContextInvalid, match="installed chunker differs"):
        advance(params, "chunk")
    assert context._generation(params)[1]["chunker_id"] == original["chunker_id"]


def test_legacy_retained_body_is_readable_but_cannot_be_relabeled(request_params):
    legacy = {
        key: value for key, value in request_params.items() if key != "pipeline_recipe"
    }
    raw = context._source_bytes(legacy)
    body_ref = context._write_bytes(context._path(legacy, "body.raw"), raw)
    receipt = context._save(
        legacy,
        "retained",
        body_ref=body_ref,
        byte_count=len(raw),
        counts={"records": 0},
    )
    legacy["retained_ref"] = receipt["bundle_ref"]
    assert advance(legacy, "decode")["records"] == 1
    with pytest.raises(context.ContextInvalid, match="legacy document generation"):
        advance(legacy, "chunk")
    with pytest.raises(context.ContextInvalid, match="legacy recipe"):
        advance({**legacy, "pipeline_recipe": context.PIPELINE_RECIPE}, "retain")
    assert context._path(legacy, "body.raw").read_bytes() == raw


@pytest.mark.parametrize("changed", [None, "etag", "bytes", "redirect"])
def test_upload_resolves_exact_existing_server_receipt_without_path_guessing(
    request_params, monkeypatch, changed
):
    raw = "Uploaded account 😀\r\nUncertain date remains unspecified.\n".encode()
    digest = hashlib.sha256(raw).hexdigest()
    params = {**request_params, "source_ref": "upload://" + digest}
    monkeypatch.setenv("UPLOAD_ORIGIN_URL", "https://synthetic-upload.invalid")
    sent = []

    def transport(request):
        sent.append(str(request.url))
        return httpx.Response(
            302 if changed == "redirect" else 200,
            headers={"etag": '"' + ("0" * 64 if changed == "etag" else digest) + '"'},
            content=b"changed" if changed == "bytes" else raw,
        )

    client = httpx.Client
    monkeypatch.setattr(
        context.httpx,
        "Client",
        lambda **kwargs: client(transport=httpx.MockTransport(transport), **kwargs),
    )
    if changed:
        with pytest.raises(context.ContextInvalid, match="uploaded source"):
            advance(params, "retain")
        assert not context._root().exists()
    else:
        retained = advance(params, "retain")
        assert (
            context._body(
                params, context._read(params, "retained", retained["bundle_ref"])
            )
            == raw
        )
    assert sent == ["https://synthetic-upload.invalid/acquisition/upload/" + digest]


def test_scan_tag_split_are_document_specific_and_preserve_full_text(request_params):
    params = request_params
    advance(params, "retain")
    advance(params, "decode")
    sent = []

    def tagger(prompt):
        sent.append(prompt)
        units = json.loads(prompt.rsplit("\n", 1)[-1])
        return json.dumps(
            {
                "segments": [
                    {"start_id": units[0]["id"], "topic": "Attributed account"},
                    {"start_id": units[-1]["id"], "topic": "Closing question"},
                ]
            }
        )

    tagger.model_id = context._generation(params)[1]["scan_model_id"]
    tagged = advance(params, "scan_tag", segmenter=tagger)
    assert tagged["model_calls"] == 1 and tagged["untagged_windows"] == 0
    scan = context._read(params, "scan_tag", tagged["bundle_ref"])
    assert scan["coverage"]["full_body_scan"] is False
    assert all("role" not in unit for unit in scan["paragraphs"])
    assert "narrative/document paragraph" in sent[0]
    assert len(sent[0]) < 5000
    assert advance(params, "split")["segments"] == 2
    result = advance(params, "chunk")
    body = context._read(params, "decoded", params["decoded_ref"])["text"]
    prepared_body = context._read(params, "prepared", result["bundle_ref"])
    assert "".join(item["text"] for item in prepared_body["chunks"]) == body
    assert all(
        item["topic"] in {"Attributed account", "Closing question"}
        for item in prepared_body["chunks"]
    )


def test_model_budget_is_durable_across_batches(request_params):
    params = {**request_params, "max_model_calls": 1}
    prepared(params)
    calls = []

    class Small(Embedder):
        batch_size = 1

        def embed(self, texts):
            calls.append(texts)
            return super().embed(texts)

    with pytest.raises(context.ContextInvalid, match="budget is exhausted"):
        advance(params, "embed", embedder=Small())
    with pytest.raises(context.ContextInvalid, match="outcome is unknown"):
        advance(params, "embed", embedder=Small())
    assert len(calls) == 1 and context._journal(params).consumed() == 1


def test_publication_unknown_ack_reconciles_without_changing_ids_or_sentinel(
    request_params,
):
    params = request_params
    prepared(params)
    advance(params, "embed", embedder=Embedder())

    class UnknownAck(Store):
        def __init__(self):
            super().__init__()
            self.calls = []
            self.fail = True

        def add(self, obj):
            self.calls.append(obj["id"])
            super().add(obj)
            if self.fail:
                self.fail = False
                raise TimeoutError("synthetic lost write acknowledgement")

    store = UnknownAck()
    store.objects["unrelated-sentinel"] = {
        "source": "unselected",
        "text": "must remain unchanged",
    }
    sentinel = deepcopy(store.objects["unrelated-sentinel"])
    with pytest.raises(TimeoutError):
        advance(params, "publish", store=store)
    resumed = {
        **params,
        "workflow_id": "context-source:another-attempt",
        "temporal_run_id": "another-run",
    }
    receipt = advance(resumed, "publish", store=store)
    assert len(store.calls) == len(set(store.calls)) == receipt["objects_written"]
    assert store.objects["unrelated-sentinel"] == sentinel
    assert (
        advance(resumed, "verify", store=store)["objects_verified"]
        == receipt["objects_written"]
    )
    for obj in store.objects.values():
        if "properties" in obj:
            source = json.loads(obj["properties"]["provenance"][0])
            assert source["source_workflow_id"] == params["source_workflow_id"]
            assert source["workflow_id"] == params["source_workflow_id"]


def test_concurrent_scan_cannot_replace_confirmed_labels_with_unavailable(
    request_params,
):
    params = request_params
    advance(params, "retain")
    advance(params, "decode")
    entered, release = Event(), Event()
    calls = []

    def tagger(prompt):
        calls.append(prompt)
        entered.set()
        assert release.wait(10)
        return '{"segments":[{"start_id":"P0","topic":"Confirmed source topic"}]}'

    tagger.model_id = context._generation(params)[1]["scan_model_id"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(context.scan_tag, dict(params), segmenter=tagger)
        assert entered.wait(10)
        second = pool.submit(context.scan_tag, dict(params), segmenter=tagger)
        try:
            with pytest.raises(context.ContextInvalid, match="in-flight or unknown"):
                second.result(timeout=10)
            assert not context._path(params, "scan_tag.json").exists()
        finally:
            release.set()
        result = first.result(timeout=10)
    assert result["untagged_windows"] == 0 and len(calls) == 1
    params["scan_tag_ref"] = result["bundle_ref"]
    tagged = context._read(params, "scan_tag", result["bundle_ref"])
    assert all(
        segment["topic"] == "Confirmed source topic" for segment in tagged["segments"]
    )


def test_unknown_scan_never_publishes_a_false_unavailable_aggregate(request_params):
    params = request_params
    advance(params, "retain")
    advance(params, "decode")
    calls = []

    def tagger(prompt):
        calls.append(prompt)
        raise TimeoutError("synthetic tagger unknown outcome")

    tagger.model_id = context._generation(params)[1]["scan_model_id"]
    for _ in range(2):
        with pytest.raises(context.ContextInvalid, match="in-flight or unknown"):
            advance(params, "scan_tag", segmenter=tagger)
    assert len(calls) == 1 and not context._path(params, "scan_tag.json").exists()


def test_scan_observed_pending_stays_pending_when_owner_completes_before_handler(
    request_params, monkeypatch
):
    """Close the owner-completes-between-execute-and-handler race deterministically."""
    from server.analysis.document_context_journal import (
        DocumentProviderJournal,
        ProviderOutcomeUnknown,
    )

    params = request_params
    advance(params, "retain")
    advance(params, "decode")
    entered, release = Event(), Event()
    original_execute = DocumentProviderJournal.execute
    calls = []
    first = None

    def tagger(prompt):
        calls.append(prompt)
        entered.set()
        assert release.wait(10)
        return '{"segments":[{"start_id":"P0","topic":"Confirmed interleaved topic"}]}'

    tagger.model_id = context._generation(params)[1]["scan_model_id"]

    def interleave(journal, *args):
        try:
            return original_execute(journal, *args)
        except ProviderOutcomeUnknown:
            release.set()
            first.result(timeout=10)
            assert context._path(params, "scan_tag.json").exists()
            raise

    monkeypatch.setattr(DocumentProviderJournal, "execute", interleave)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(context.scan_tag, dict(params), segmenter=tagger)
        assert entered.wait(10)
        try:
            with pytest.raises(context.ContextInvalid, match="in-flight or unknown"):
                context.scan_tag(dict(params), segmenter=tagger)
        finally:
            release.set()
    assert len(calls) == 1
    retained = context._read(params, "scan_tag", first.result()["bundle_ref"])
    assert all(
        segment["topic"] == "Confirmed interleaved topic"
        for segment in retained["segments"]
    )
