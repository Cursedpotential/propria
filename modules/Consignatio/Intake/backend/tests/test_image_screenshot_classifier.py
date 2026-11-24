"""Synthetic contract tests for the optional screenshot/app proposal in the image stage."""

import base64
import hashlib
import io
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from PIL import Image

from casebible_index.image_screenshot_classifier import (
    APPS,
    CHAIN_APP_MODEL,
    CHAIN_MODEL,
    CHAIN_PROVIDER,
    CHAIN_SCREENSHOT_MODEL,
    DECISIONS_MODEL,
    DECISIONS_TOTAL_BYTES,
    DETECTOR_PROVIDER,
    VERSION,
    cache_path,
    classifier_version,
    classify,
    load_reference_bundle,
    target_jpeg,
    unknown,
    validate_decisions_reply,
    validate_detector_reply,
    validate_reply,
)
from casebible_index.image_slice import ImageItem, Slice, table_path


def _image() -> bytes:
    """Return a synthetic PNG with no source or personal data.

    Inputs: none. Output: bytes. Side effects: none. Pick this for classifier request tests.
    """
    data = io.BytesIO()
    Image.new("RGB", (400, 800), "white").save(data, format="PNG")
    return data.getvalue()


def _reply(decision: str, app: str, confidence: int) -> dict:
    """Build the exact hosted JSON response shape for a mocked request.

    Inputs: decision, app and score. Output: provider response. Side effects: none. Pick this for
    request and stage contract tests without external inference.
    """
    return {
        "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({
            "screenshot_decision": decision,
            "app": app,
            "confidence": confidence,
            "basis": "Visible navigation chrome",
        })}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
    }


def _decisions_reply(decision: str = "yes", app: str = "messages", *, probability: float = 0.8) -> dict:
    """Build complete typed distributions without a real provider call.

    Inputs: selected screenshot/app choices and winning probability. Output: Decisions API
    response. Side effects: none. Pick this for strict response and routing tests.
    """
    def answer(choice: str, labels: list[str]) -> dict:
        """Distribute remaining probability across every unselected label.

        Inputs: winning label and options. Output: complete choice answer. Side effects: none.
        Pick this only for synthetic Decisions fixtures.
        """
        others = (1 - probability) / (len(labels) - 1)
        return {
            "type": "choice",
            "choice": choice,
            "probabilities": {label: probability if label == choice else others for label in labels},
            "confidence": 0.33,
        }
    return {
        "model": "perplexity/pplx-decider-v1.1-27b-20261006",
        "answers": {
            "screenshot": answer(decision, ["yes", "no", "unknown"]),
            "app": answer(app, sorted(APPS)),
        },
        "usage": {"input_tokens": 100, "output_tokens": 0, "cost": 0.001},
    }


def _bundle(root: Path, *, version: str = "refs-v1"):
    """Create two synthetic, labeled JPEG references and their verified manifest.

    Inputs: test output root and set version. Output: manifest path and loaded bundle. Side
    effects: fixture files under the test root. Pick this for single-image provider tests.
    """
    folder = root / "si_datasets" / "images" / "classifier-references" / version
    folder.mkdir(parents=True, exist_ok=True)
    refs = []
    for index, app in enumerate(("messages", "snapchat")):
        image = io.BytesIO()
        Image.new("RGB", (300, 600), (index * 100, 80, 170)).save(image, format="JPEG")
        content = image.getvalue()
        filename = f"{app}.jpg"
        (folder / filename).write_bytes(content)
        refs.append({
            "image": filename,
            "source_sha256": hashlib.sha256(f"source-{app}".encode()).hexdigest(),
            "derived_sha256": hashlib.sha256(content).hexdigest(),
            "expected": {"screenshot_decision": "yes", "app": app, "confidence": 90, "basis": "visible UI controls"},
        })
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": 1, "reference_set_version": version, "references": refs}))
    return manifest, load_reference_bundle(manifest, root)


def _many_image_slice(root: Path, count: int, slice_id: str) -> Slice:
    """Write distinct synthetic source images and return their test slice.

    Inputs are a test root, count and slice ID; output is a slice. Side effects are fixture
    files only. Pick this for cache budget regressions spanning more than five images.
    """
    items = []
    for n in range(count):
        name = f"{n:05d}.png"
        path = root / "spool" / "images" / slice_id / name
        path.parent.mkdir(parents=True, exist_ok=True)
        image = io.BytesIO()
        color = (n * 5 % 256, n * 7 % 256, n * 11 % 256)
        Image.new("RGB", (40, 80), color).save(image, format="PNG")
        path.write_bytes(image.getvalue())
        items.append(
            ImageItem(f"image-{n}", f"sha1-{n}", "b2", "bucket", name, path.stat().st_size, 1, name)
        )
    return Slice(slice_id, "image", items)


def _chain_bundle(root: Path):
    """Load the fixed chain from synthetic reviewed references; effects are fixture reads."""
    manifest, _ = _bundle(root)
    return manifest, load_reference_bundle(
        manifest, root, provider=CHAIN_PROVIDER, model=CHAIN_MODEL
    )


def _chain_reply(request: httpx.Request, decision: str, app: str, cost: float) -> httpx.Response:
    """Return one typed component reply with the requested model and synthetic cost."""
    body = json.loads(request.content)
    model = body["model"]
    payload = _decisions_reply(decision, app)
    if set(body["questions"]) == {"screenshot"}:
        payload["answers"].pop("app")
    payload["model"] = model
    payload["usage"]["cost"] = cost
    return httpx.Response(200, json=payload)


def _write_component_cache(root: Path, digest: str, version: str, app: str) -> None:
    """Retain one synthetic component result; inputs identify the cache, output none."""
    target = cache_path(root, digest, version=version)
    target.parent.mkdir(parents=True, exist_ok=True)
    provider = (
        DETECTOR_PROVIDER if version.startswith(f"{DETECTOR_PROVIDER}:")
        else "openrouter-decisions"
    )
    result = unknown("model_ok", version=version, provider=provider)
    result.update(
        screenshot_decision="yes",
        screenshot_app="unknown" if provider == DETECTOR_PROVIDER else app,
        screenshot_app_confidence=0 if provider == DETECTOR_PROVIDER else 80,
    )
    target.write_text(json.dumps({"result": result, "retry_after": 0}))


def test_classifier_rejects_structurally_invalid_result():
    """Reject unexpected model shapes and avoid treating its score as a boolean.

    Inputs: synthetic JSON. Output: validation assertions. Side effects: none. Pick this for the
    boundary before a model proposal reaches Parquet.
    """
    with pytest.raises(ValueError):
        validate_reply(json.dumps({"screenshot_decision": "yes", "app": "messages", "confidence": True, "basis": "UI"}))
    with pytest.raises(ValueError):
        validate_reply(json.dumps({"screenshot_decision": "no", "app": "whatsapp", "confidence": 50, "basis": "UI"}))
    with pytest.raises(ValueError):
        validate_reply(json.dumps({"screenshot_decision": "yes", "app": "messages", "confidence": 90, "basis": "UI", "extra": "text"}))
    valid = _reply("yes", "messages", 77)["choices"][0]["message"]["content"]
    assert validate_reply(f"```json\n{valid}\n```")["screenshot_app"] == "messages"
    with pytest.raises(ValueError):
        validate_reply(f"Here is the answer: {valid}")


@pytest.mark.asyncio
async def test_classifier_sends_native_two_shot_turns_and_reuses_versioned_sha_cache(tmp_path: Path):
    """Send distinct image-answer examples before target and cache identical target bytes.

    Inputs: synthetic image and mock HTTP client. Output: proposal and one call count. Side
    effects: local lake cache only. Pick this to verify provider shape and SHA/version reuse.
    """
    source = tmp_path / "renamed.jpg"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _bundle(tmp_path)
    calls = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        body = json.loads(request.content)
        assert body["model"] == "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"
        assert body["response_format"] == {"type": "json_object"}
        assert body["reasoning_budget"] == 128 and body["max_tokens"] == 512
        messages = body["messages"]
        assert [message["role"] for message in messages] == ["system", "user", "assistant", "user", "assistant", "user"]
        assert "never conversation topics or filenames" in messages[0]["content"]
        assert "without transcribing messages, names, credentials" in messages[0]["content"]
        for user_index, assistant_index, reference_index in ((1, 2, 0), (3, 4, 1)):
            content = messages[user_index]["content"]
            assert [part["type"] for part in content] == ["image_url", "text"]
            assert f"REFERENCE {'AB'[reference_index]} only" in content[1]["text"]
            assert base64.b64decode(content[0]["image_url"]["url"].split(",", 1)[1]) == bundle.images[reference_index]
            assert json.loads(messages[assistant_index]["content"]) == bundle.expected[reference_index]
        target_content = messages[5]["content"]
        assert [part["type"] for part in target_content] == ["image_url", "text"]
        assert "TARGET only" in target_content[1]["text"]
        target_bytes = base64.b64decode(target_content[0]["image_url"]["url"].split(",", 1)[1])
        assert target_bytes not in bundle.images
        target_image = Image.open(io.BytesIO(target_bytes))
        assert target_image.format == "JPEG" and max(target_image.size) <= 1024
        return httpx.Response(200, json=_reply("yes", "facebook-messenger", 76))

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
        second = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert {k: v for k, v in first.items() if not k.startswith("_")} == {k: v for k, v in second.items() if not k.startswith("_")}
    assert first["_request_made"] and second["_cache_hit"] and len(calls) == 1
    assert (first["screenshot_app"], first["screenshot_classifier_status"]) == ("facebook-messenger", "model_ok")
    assert first["screenshot_classifier_version"] == bundle.version


@pytest.mark.asyncio
async def test_decisions_request_routes_three_bounded_images_and_uses_separate_cache(tmp_path: Path):
    """Send reference-answer pairs and final target to the Decisions endpoint only.

    Inputs: synthetic images and mock HTTP response. Output: validated proposal and isolated
    cache. Side effects: test-only derived cache. Pick this to verify provider selection without
    sending original source bytes or mixing prior NIM results.
    """
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest, nim_bundle = _bundle(tmp_path)
    bundle = load_reference_bundle(manifest, tmp_path, provider="openrouter-decisions", model=DECISIONS_MODEL)
    assert bundle.version != nim_bundle.version
    assert cache_path(tmp_path, digest, version=bundle.version) != cache_path(tmp_path, digest, version=nim_bundle.version)
    calls = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert str(request.url) == "https://openrouter.ai/api/alpha/decisions"
        body = json.loads(request.content)
        assert body["model"] == DECISIONS_MODEL and set(body) == {"model", "state", "questions"}
        assert list(body["questions"]) == ["screenshot", "app"]
        assert set(body["questions"]["screenshot"]["criteria"]) == {"yes", "no", "unknown"}
        assert set(body["questions"]["app"]["criteria"]) == APPS
        state = body["state"]
        assert len(state) == 6
        assert all(isinstance(state[index], str) for index in (0, 2, 4))
        assert "REFERENCE A only" in state[0] and "REFERENCE B only" in state[2]
        assert "TARGET only" in state[4]
        assert json.dumps(bundle.expected[0], sort_keys=True, separators=(",", ":")) in state[0]
        assert json.dumps(bundle.expected[1], sort_keys=True, separators=(",", ":")) in state[2]
        decoded = [base64.b64decode(state[index]["image_url"]["url"].split(",", 1)[1]) for index in (1, 3, 5)]
        assert all(state[index]["type"] == "image_url" for index in (1, 3, 5))
        assert sum(map(len, decoded)) <= DECISIONS_TOTAL_BYTES
        assert decoded[2] not in decoded[:2]
        assert all(Image.open(io.BytesIO(data)).format == "JPEG" for data in decoded)
        reply = _decisions_reply()
        reply["usage"] = {"input_tokens": 2091, "output_tokens": 2, "cost": 0.00004182}
        return httpx.Response(200, json=reply)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
        second = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert len(calls) == 1 and second["_cache_hit"]
    assert first["screenshot_classifier_provider"] == "openrouter-decisions"
    assert (first["screenshot_decision"], first["screenshot_app"], first["screenshot_app_confidence"]) == ("yes", "messages", 80)
    assert first["_usage"] == {"prompt_tokens": 2091, "completion_tokens": 2, "total_tokens": 2093}
    assert first["_billed_cost_usd"] == 0.00004182
    assert "_usage" not in second and "_billed_cost_usd" not in second
    assert first["_diagnostic"]["served_model"] == "perplexity/pplx-decider-v1.1-27b-20261006"
    assert json.loads(cache_path(tmp_path, digest, version=bundle.version).read_text())["billed_cost_usd"] == 0.00004182


@pytest.mark.asyncio
async def test_chain_mercury_photo_never_requests_luna(tmp_path: Path):
    """A Mercury no returns photo without spending a Luna request or using Mercury's app."""
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)
    seen = []

    def respond(request):
        """Record the requested model and return a synthetic no decision."""
        seen.append(json.loads(request.content)["model"])
        return _chain_reply(request, "no", "unknown", 0.0)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert seen == [CHAIN_SCREENSHOT_MODEL]
    assert result["_request_count"] == 1 and result["_billed_cost_usd"] == 0.0
    assert (result["screenshot_decision"], result["screenshot_app"]) == ("no", "unknown")
    assert result["screenshot_classifier_status"] == "model_ok"


@pytest.mark.asyncio
async def test_chain_mercury_screenshot_gate_ignores_weak_app_guess(tmp_path: Path):
    """Ask Mercury only for screenshot status so a weak app guess cannot block Luna.

    Inputs are a confident screenshot distribution and a weak app distribution from the old
    joint contract. Output is Mercury yes followed by Luna app. Side effects are test caches.
    Pick this for the fixed detector/app role boundary.
    """
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)
    assert bundle.components is not None
    detector_version = bundle.components[0].version
    assert detector_version.startswith(f"{DETECTOR_PROVIDER}:")
    legacy = _decisions_reply("yes", "snapchat", probability=0.9)
    legacy_app = legacy["answers"]["app"]
    legacy_app["probabilities"] = {
        name: 0.4 if name == "snapchat" else 0.6 / (len(APPS) - 1)
        for name in APPS
    }
    assert validate_decisions_reply(
        legacy, version="old-joint"
    )["screenshot_classifier_status"] == "model_unknown"
    detector = {**legacy, "answers": {"screenshot": legacy["answers"]["screenshot"]}}
    assert validate_detector_reply(
        detector, version=detector_version
    )["screenshot_decision"] == "yes"
    seen = []

    def respond(request):
        """Assert Mercury receives only screenshot labels and return typed child replies."""
        body = json.loads(request.content)
        seen.append(body["model"])
        if body["model"] == CHAIN_SCREENSHOT_MODEL:
            assert set(body["questions"]) == {"screenshot"}
            assert all('"app"' not in body["state"][n] for n in (0, 2))
            return httpx.Response(200, json=detector)
        assert set(body["questions"]) == {"screenshot", "app"}
        return _chain_reply(request, "yes", "browser", 0.001)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert seen == [CHAIN_SCREENSHOT_MODEL, CHAIN_APP_MODEL]
    assert (result["screenshot_decision"], result["screenshot_app"]) == ("yes", "browser")


@pytest.mark.asyncio
async def test_chain_mercury_yes_uses_independent_luna_app_and_component_caches(tmp_path: Path):
    """Mercury's wrong app cannot override Luna, and a final cache hit costs no requests."""
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)
    seen = []

    def respond(request):
        """Return independent Mercury and Luna choices with synthetic usage."""
        model = json.loads(request.content)["model"]
        seen.append(model)
        if model == CHAIN_SCREENSHOT_MODEL:
            return _chain_reply(request, "yes", "snapchat", 0.0)
        assert model == CHAIN_APP_MODEL
        return _chain_reply(request, "yes", "browser", 0.002)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
        repeat = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert seen == [CHAIN_SCREENSHOT_MODEL, CHAIN_APP_MODEL]
    assert (first["screenshot_decision"], first["screenshot_app"]) == ("yes", "browser")
    assert first["_request_count"] == 2 and first["_billed_cost_usd"] == 0.002
    assert first["_usage"] == {"prompt_tokens": 200, "completion_tokens": 0, "total_tokens": 200}
    assert repeat["_cache_hit"] and repeat["_request_count"] == 0
    assert bundle.components is not None
    assert all(cache_path(tmp_path, digest, version=child.version).is_file()
               for child in bundle.components)


@pytest.mark.asyncio
@pytest.mark.parametrize("mercury_reply,status", [
    ("unknown", "model_unknown"),
    ("http_429", "mercury_model_http_429"),
])
async def test_chain_mercury_uncertain_or_failed_never_calls_luna(
    tmp_path: Path, mercury_reply: str, status: str
):
    """Unknown and provider failure stay unknown with no Luna request or fabricated app."""
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)
    seen = []

    def respond(request):
        """Return uncertainty or HTTP 429 from Mercury and reject any Luna call."""
        model = json.loads(request.content)["model"]
        seen.append(model)
        assert model == CHAIN_SCREENSHOT_MODEL
        if mercury_reply == "http_429":
            return httpx.Response(429, text="PRIVATE_BODY")
        return _chain_reply(request, "unknown", "unknown", 0.0)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
        repeat = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert seen == [CHAIN_SCREENSHOT_MODEL]
    assert (first["screenshot_decision"], first["screenshot_app"]) == ("unknown", "unknown")
    assert first["screenshot_classifier_status"] == status
    assert repeat["_cache_hit"] and repeat["_request_count"] == 0
    assert "PRIVATE_BODY" not in cache_path(tmp_path, digest, version=bundle.version).read_text()


@pytest.mark.asyncio
@pytest.mark.parametrize("luna_decision", ["no", "unknown"])
async def test_chain_keeps_mercury_yes_when_luna_has_no_app(tmp_path: Path, luna_decision: str):
    """Luna no or unknown cannot overturn Mercury's screenshot decision."""
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)

    def respond(request):
        """Return Mercury yes and a Luna non-app answer."""
        model = json.loads(request.content)["model"]
        if model == CHAIN_SCREENSHOT_MODEL:
            return _chain_reply(request, "yes", "messages", 0.0)
        return _chain_reply(request, luna_decision, "unknown", 0.001)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert (result["screenshot_decision"], result["screenshot_app"]) == ("yes", "unknown")
    assert result["screenshot_classifier_status"] == "model_ok"


@pytest.mark.asyncio
async def test_chain_budget_partial_reuses_mercury_on_next_pass(tmp_path: Path):
    """One remaining call caches Mercury, then a later pass completes Luna without repetition."""
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)
    seen = []

    def respond(request):
        """Return Mercury yes or Luna's app and record the model."""
        model = json.loads(request.content)["model"]
        seen.append(model)
        return _chain_reply(
            request, "yes", "browser", 0.0 if model == CHAIN_SCREENSHOT_MODEL else 0.001
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle,
                               request_budget=1)
        assert not cache_path(tmp_path, digest, version=bundle.version).exists()
        second = await classify(source, digest, tmp_path, "placeholder-key", client, bundle,
                                request_budget=1)
    assert seen == [CHAIN_SCREENSHOT_MODEL, CHAIN_APP_MODEL]
    assert first["screenshot_classifier_status"] == "budget_exhausted"
    assert first["screenshot_decision"] == "yes" and first["_request_count"] == 1
    assert second["screenshot_app"] == "browser" and second["_request_count"] == 1
    assert second["_component_cache_hits"] == 1


@pytest.mark.asyncio
async def test_chain_luna_http_cooldown_retains_mercury_yes_without_final_success(tmp_path: Path):
    """A Luna 429 stays retryable with Mercury's yes and no paid fallback."""
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _chain_bundle(tmp_path)
    seen = []

    def respond(request):
        """Return Mercury yes then a synthetic Luna 429."""
        model = json.loads(request.content)["model"]
        seen.append(model)
        if model == CHAIN_SCREENSHOT_MODEL:
            return _chain_reply(request, "yes", "snapchat", 0.0)
        return httpx.Response(429, text="PRIVATE_LUNA_BODY")

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
        second = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert seen == [CHAIN_SCREENSHOT_MODEL, CHAIN_APP_MODEL]
    assert first["screenshot_classifier_status"] == "luna_model_http_429"
    assert (first["screenshot_decision"], first["screenshot_app"]) == ("yes", "unknown")
    assert second["_cache_hit"] and second["_request_count"] == 0
    assert "PRIVATE_LUNA_BODY" not in cache_path(
        tmp_path, digest, version=bundle.version
    ).read_text()


def test_decisions_reply_rejects_malformed_weak_and_contradictory_answers():
    """Reject malformed distributions and abstain on weak or contradictory choices.

    Inputs: synthetic typed Decisions replies. Output: safe unknown or ValueError. Side effects:
    none. Pick this to guard conversion of provider probabilities into flat proposal fields.
    """
    version = classifier_version("openrouter-decisions", DECISIONS_MODEL)
    assert validate_decisions_reply(_decisions_reply(), version=version)["screenshot_app_confidence"] == 80
    weak = _decisions_reply(probability=0.60)
    assert validate_decisions_reply(weak, version=version)["screenshot_decision"] == "unknown"
    contradictory = _decisions_reply("no", "messages")
    assert validate_decisions_reply(contradictory, version=version)["screenshot_decision"] == "unknown"
    photo = _decisions_reply("no", "unknown")
    assert validate_decisions_reply(photo, version=version)["screenshot_decision"] == "no"
    malformed = _decisions_reply()
    malformed["answers"]["app"]["probabilities"]["messages"] = float("nan")
    with pytest.raises(ValueError, match="probabilities"):
        validate_decisions_reply(malformed, version=version)
    malformed = _decisions_reply()
    del malformed["answers"]["app"]["probabilities"]["unknown"]
    with pytest.raises(ValueError, match="labels"):
        validate_decisions_reply(malformed, version=version)


@pytest.mark.asyncio
async def test_malformed_decisions_response_stays_unknown_without_raw_text(tmp_path: Path):
    """Cache only a controlled failure when the Decisions provider returns malformed answers.

    Inputs: synthetic image and mocked malformed HTTP 200. Output: unknown and short cooldown.
    Side effects: private test cache only. Pick this to prevent provider text from reaching facts.
    """
    source = tmp_path / "target.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest, _ = _bundle(tmp_path)
    bundle = load_reference_bundle(manifest, tmp_path, provider="openrouter-decisions", model=DECISIONS_MODEL)
    reply = _decisions_reply()
    reply["answers"]["app"]["probabilities"] = {"messages": 1.0, "PRIVATE_SOURCE_TEXT": 0.0}
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=reply))) as client:
        result = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert (result["screenshot_decision"], result["screenshot_classifier_status"]) == ("unknown", "model_failed_ValueError")
    stored = cache_path(tmp_path, digest, version=bundle.version).read_text()
    assert "PRIVATE_SOURCE_TEXT" not in stored and '"billed_cost_usd": 0.001' in stored


def test_reference_manifest_hashes_labels_and_native_target_are_bound(tmp_path: Path):
    """Bind example labels and derived hashes to cache identity while keeping target separate.

    Inputs: synthetic references and two target images. Output: version and panel assertions.
    Side effects: test bundle only. Pick this to prevent stale examples or target confusion.
    """
    manifest, bundle = _bundle(tmp_path)
    assert bundle.version.startswith(VERSION + ":")
    first_target = _image()
    changed_target = io.BytesIO()
    Image.new("RGB", (400, 800), "red").save(changed_target, format="PNG")
    first_jpeg = target_jpeg(first_target)
    changed_jpeg = target_jpeg(changed_target.getvalue())
    assert first_jpeg != changed_jpeg
    assert Image.open(io.BytesIO(first_jpeg)).size == (400, 800)
    manifest_data = json.loads(manifest.read_text())
    manifest_data["references"][0]["expected"]["basis"] = "changed visual controls"
    manifest.write_text(json.dumps(manifest_data))
    updated = load_reference_bundle(manifest, tmp_path)
    assert updated.version != bundle.version
    assert updated.expected != bundle.expected
    manifest_data["references"][0]["derived_sha256"] = "0" * 64
    manifest.write_text(json.dumps(manifest_data))
    with pytest.raises(ValueError, match="hash mismatch"):
        load_reference_bundle(manifest, tmp_path)


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["nvidia-nim", "openrouter-decisions"])
async def test_http_failure_is_unknown_cached_briefly_without_response_body(tmp_path: Path, provider: str):
    """Keep provider failures unknown and prevent rapid repeated calls or body leakage.

    Inputs: synthetic image and mocked HTTP 429. Output: unknown/cache hit. Side effects:
    private test cache only. Pick this for failure isolation and bounded retry behavior.
    """
    source = tmp_path / "source.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest, bundle = _bundle(tmp_path)
    if provider == "openrouter-decisions":
        bundle = load_reference_bundle(manifest, tmp_path, provider=provider, model=DECISIONS_MODEL)
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(429, text="PRIVATE_PROVIDER_BODY_DO_NOT_PERSIST")

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        first = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
        second = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert first["screenshot_classifier_status"] == "model_http_429"
    assert first["screenshot_classifier_provider"] == provider
    assert first["screenshot_decision"] == second["screenshot_decision"] == "unknown"
    assert len(calls) == 1 and second["_cache_hit"]
    assert "PRIVATE_PROVIDER_BODY_DO_NOT_PERSIST" not in cache_path(tmp_path, digest, version=bundle.version).read_text()


@pytest.mark.asyncio
async def test_invalid_json_keeps_usage_and_shape_only(tmp_path: Path):
    """Retain token cost and controlled format diagnostics when HTTP 200 carries prose.

    Inputs: synthetic image and mocked prose response. Output: unknown failure with usage and
    content category. Side effects: private test cache only. Pick this for the real-proof failure.
    """
    source = tmp_path / "source.png"
    source.write_bytes(_image())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    _, bundle = _bundle(tmp_path)
    secret_prose = "PRIVATE_MODEL_PROSE_DO_NOT_PERSIST"
    payload = {
        "choices": [{"finish_reason": "stop", "message": {"content": secret_prose}}],
        "usage": {"prompt_tokens": 95, "completion_tokens": 38, "total_tokens": 133},
    }
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))) as client:
        result = await classify(source, digest, tmp_path, "placeholder-key", client, bundle)
    assert result["screenshot_decision"] == "unknown"
    assert result["screenshot_classifier_status"] == "model_failed_JSONDecodeError"
    assert result["_usage"]["total_tokens"] == 133
    assert result["_diagnostic"] == {"finish_reason": "stop", "content_format": "prose"}
    stored = cache_path(tmp_path, digest, version=bundle.version).read_text()
    assert secret_prose not in stored and '"total_tokens": 133' in stored
