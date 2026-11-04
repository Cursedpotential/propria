"""Live model discovery for the Workbench model test surface.

One call to the LiteLLM proxy (GET /models) lists every model the Workbench can use; the proxy owns the
providers behind it. The same list is shown under each provider label, whose only job is to pick a default model.

Byline: Codex · GPT-5 · 2026-08-16
Byline: Claude Code · Opus 5.5 · 2026-10-31 (Agno and per-provider catalogs retired: one LiteLLM list)
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.service import litellm_client
from app.service.model_providers import _model_id
from app.types.classification import ProviderInfo, ProviderName, ProvidersListResponse


class ModelCatalogService:
    """Server-side live model catalog with a short, explicit cache."""

    def __init__(self, ttl: timedelta = timedelta(minutes=5)) -> None:
        self._ttl = ttl
        self._cached: ProvidersListResponse | None = None

    def clear_cache(self) -> None:
        """Forget the cached catalog so the next list() asks the proxy again."""
        self._cached = None

    async def list(self, *, refresh: bool = False) -> ProvidersListResponse:
        """Return the provider list with the proxy's models, cached for the TTL unless *refresh* is set.

        Inputs: refresh flag. Output: one ProviderInfo per provider label. A proxy that is unset or failing is
        reported on every entry with its real error text; nothing is hidden and the call does not raise.
        """
        now = datetime.now(UTC)
        if not refresh and self._cached and now - self._cached.refreshed_at < self._ttl:
            return self._cached.model_copy(update={"cache_hit": True})
        models: list[str] = []
        error: str | None = None
        if not litellm_client.configured():
            error = "LITELLM_BASE_URL is not set; set it to the LiteLLM proxy URL to list models"
            source = "unconfigured"
        else:
            try:
                models = await litellm_client.list_models()
                source = "live"
                error = None if models else "The LiteLLM proxy returned an empty model list"
            except litellm_client.LlmError as failure:
                source, error = "error", f"Live model discovery failed: {failure.detail}"
        providers = [
            ProviderInfo(
                provider=provider,
                models=models,
                default_model=_model_id(provider),
                available=source != "unconfigured",
                source=source,
                error=error,
            )
            for provider in ProviderName
        ]
        self._cached = ProvidersListResponse(providers=providers, refreshed_at=now)
        return self._cached


model_catalog_service = ModelCatalogService()
