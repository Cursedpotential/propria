"""Read the platform text-embedding registry without a model fallback."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import yaml


@dataclass(frozen=True)
class EmbeddingSettings:
    model: str
    dimensions: int
    base_url: str
    litellm_alias_prefix: str
    compatible_stored_models: frozenset[str]
    cache_identity_model: str
    input_types: tuple[tuple[str, str], ...]

    @property
    def litellm_model(self) -> str:
        return self.litellm_alias_prefix + self.model

    def input_type(self, side: str) -> str:
        """The provider's ``input_type`` for one side of the search: ``query`` or ``passage``. No default."""
        for name, value in self.input_types:
            if name == side:
                return value
        raise RuntimeError(f"Embedding registry has no input_type for {side!r}")

    def accepts_stored_model(self, model: object) -> bool:
        return isinstance(model, str) and (model == self.model or model in self.compatible_stored_models)


def embedding_settings(env: Mapping[str, str] | None = None) -> EmbeddingSettings:
    """Resolve the same registry in an installed service or a source checkout."""
    config = os.environ if env is None else env
    location = config.get("EMBEDDING_REGISTRY_FILE")
    if location is not None and not location.strip():
        raise RuntimeError("EMBEDDING_REGISTRY_FILE is empty")
    path = Path(location) if location is not None else Path(__file__).resolve().parents[2] / "registry/embedding.yaml"
    return _load(path.resolve())


@lru_cache(maxsize=8)
def _load(path: Path) -> EmbeddingSettings:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise RuntimeError(f"Cannot load embedding registry {path}: {error}") from error
    item = document.get("embedding") if isinstance(document, dict) else None
    if not isinstance(item, dict):
        raise RuntimeError(f"Embedding registry {path} requires an embedding mapping")

    model = item.get("model")
    base_url = item.get("base_url")
    alias_prefix = item.get("litellm_alias_prefix")
    if not all(isinstance(value, str) and value.strip() == value and value for value in (model, base_url, alias_prefix)):
        raise RuntimeError(f"Embedding registry {path} requires model, base_url and litellm_alias_prefix")
    endpoint = urlsplit(base_url)
    if endpoint.scheme not in {"http", "https"} or not endpoint.hostname or endpoint.query or endpoint.fragment:
        raise RuntimeError(f"Embedding registry {path} requires an HTTP(S) embedding base_url")

    dimensions = item.get("dimensions")
    if type(dimensions) is not int or dimensions <= 0:
        raise RuntimeError(f"Embedding registry {path} requires positive integer dimensions")
    stored = item.get("compatible_stored_models")
    if not isinstance(stored, list) or any(not isinstance(name, str) or not name.strip() for name in stored):
        raise RuntimeError(f"Embedding registry {path} requires a list of compatible_stored_models")
    cache_identity = item.get("cache_identity_model")
    if not isinstance(cache_identity, str) or cache_identity not in {model, *stored}:
        raise RuntimeError(f"Embedding registry {path} requires a cache_identity_model from the same vector space")

    input_types = item.get("input_types")
    if (not isinstance(input_types, dict) or set(input_types) != {"query", "passage"}
            or any(not isinstance(value, str) or not value.strip() for value in input_types.values())):
        raise RuntimeError(f"Embedding registry {path} requires input_types for query and passage")

    return EmbeddingSettings(
        model, dimensions, base_url.rstrip("/"), alias_prefix, frozenset(stored), cache_identity,
        tuple(sorted(input_types.items())),
    )
