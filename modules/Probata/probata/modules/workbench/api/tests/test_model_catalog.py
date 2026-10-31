"""Release gates for live model discovery and the Workbench catalog contract.

Byline: Codex · GPT-5 · 2026-08-16
Byline: Codex · GPT-5.6 · 2026-08-29 (trusted-proxy authentication contract)
Byline: Claude Code · Opus 5.5 · 2026-10-31 (one LiteLLM /models list replaces the per-provider catalogs)
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
from app.runtime import auth
from app.service import litellm_client, model_catalog
from app.service.model_catalog import ModelCatalogService
from app.types.classification import ProviderInfo, ProviderName, ProvidersListResponse
from fastapi.testclient import TestClient
from main import app


def _proxy(monkeypatch, handler) -> None:
    real_client = httpx.AsyncClient
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "http://litellm.test/v1")
    monkeypatch.setattr(litellm_client.settings, "litellm_api_key_file", "")
    monkeypatch.setattr(
        litellm_client.httpx, "AsyncClient", lambda *a, **k: real_client(transport=httpx.MockTransport(handler))
    )


def test_catalog_lists_the_proxy_models_once_and_honors_refresh(monkeypatch) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, json={"object": "list", "data": [{"id": "model-b"}, {"id": "model-a"}, {"id": "model-a"}]})

    _proxy(monkeypatch, handler)
    service = ModelCatalogService(ttl=timedelta(minutes=5))

    first = asyncio.run(service.list())
    cached = asyncio.run(service.list())
    refreshed = asyncio.run(service.list(refresh=True))

    assert len(first.providers) == len(ProviderName)
    assert first.cache_hit is False and cached.cache_hit is True and refreshed.cache_hit is False
    assert calls == ["http://litellm.test/v1/models"] * 2
    assert first.providers[0].models == ["model-a", "model-b"]
    assert first.providers[0].source == "live"


def test_catalog_reports_a_proxy_failure_with_its_real_text(monkeypatch) -> None:
    _proxy(monkeypatch, lambda request: httpx.Response(401, text="invalid api key"))

    response = asyncio.run(ModelCatalogService().list(refresh=True))

    assert {item.source for item in response.providers} == {"error"}
    assert all("401" in (item.error or "") and "invalid api key" in (item.error or "") for item in response.providers)
    assert all(item.models == [] for item in response.providers)


def test_catalog_says_which_setting_is_missing(monkeypatch) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "")

    response = asyncio.run(ModelCatalogService().list(refresh=True))

    assert {item.source for item in response.providers} == {"unconfigured"}
    assert all(not item.available and "LITELLM_BASE_URL" in (item.error or "") for item in response.providers)


def test_both_catalog_routes_share_the_api_contract(monkeypatch) -> None:
    observed_refresh: list[bool] = []
    response = ProvidersListResponse(
        providers=[
            ProviderInfo(
                provider=ProviderName.OPENAI,
                models=["gateway-model"],
                default_model="gateway-model",
                available=True,
                source="live",
            )
        ],
        refreshed_at=datetime.now(UTC),
    )

    async def list_catalog(*, refresh: bool = False) -> ProvidersListResponse:
        observed_refresh.append(refresh)
        return response

    monkeypatch.setattr(auth.settings, "trusted_auth_proxy_cidrs", "10.0.0.0/8")
    monkeypatch.setattr(auth.settings, "tailnet_auth_bypass_enabled", False)
    monkeypatch.setattr(model_catalog.model_catalog_service, "list", list_catalog)
    client = TestClient(app, client=("10.1.2.3", 50000))
    headers = {
        "X-authentik-uid": "user-123",
        "X-authentik-username": "owner@example.test",
    }

    classification = client.get("/api/classification/providers?refresh=true", headers=headers)
    comparison = client.get("/api/comparison/providers", headers=headers)

    assert classification.status_code == 200
    assert comparison.status_code == 200
    assert classification.json()["providers"][0]["provider"] == "openai"
    assert classification.json()["providers"][0]["models"] == ["gateway-model"]
    assert comparison.json()["providers"] == classification.json()["providers"]
    assert observed_refresh == [True, False]
