"""Read-only projection of the existing central allocation and observed registry."""
import json
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter()

_OBSERVED_FIELDS = (
    "id", "name", "address", "visibility", "kind", "source", "status", "health", "as_of", "backend_port", "details"
)
_SOURCE_FIELDS = ("source", "status", "as_of", "detail")


def registry_view(registry: dict) -> dict:
    # An allocated backend port is not an observed listener or a live client URL.
    endpoints = [
        {
            "product": product,
            "family": endpoint["family"],
            "service": endpoint.get("service"),
            "client_endpoint": endpoint.get("client_endpoint"),
            "canonical_backend_port": endpoint["canonical_backend_port"],
            "allocation_status": endpoint.get("allocation_status", "declared"),
        }
        for product, entry in registry["products"].items()
        for endpoint in entry.get("endpoints", [])
    ]
    result = {"endpoints": endpoints}
    observed = registry.get("observed")
    if observed is not None:
        # Only the public UI contract is returned, not arbitrary provider data or
        # credentials that might be present elsewhere in an operator's file.
        sources = [{key: item.get(key) for key in _SOURCE_FIELDS} for item in observed["sources"]]
        rows = [{key: item.get(key) for key in _OBSERVED_FIELDS} for item in observed["endpoints"]]
        if not isinstance(observed["as_of"], str) or any(
            not all(isinstance(item.get(field), str) and item[field] for field in (
                "id", "name", "visibility", "kind", "source", "status", "health", "as_of"
            )) for item in rows
        ):
            raise ValueError("Invalid observed registry")
        result["observed"] = {"as_of": observed["as_of"], "sources": sources, "endpoints": rows}
    return result


@router.get("/api/service-port-registry")
def service_port_registry():
    # Deployment supplies the explicit central runtime copy when observed
    # inventory is available. The packaged allocation remains the truthful
    # fallback when no inventory path is configured, not a fleet health report.
    configured = os.environ.get("SERVICE_PORT_REGISTRY_FILE")
    path = Path(configured) if configured else Path(__file__).resolve().parents[5] / "deploy" / "service-port-registry.json"
    try:
        if not path.is_absolute():
            raise ValueError("Registry path must be absolute")
        return registry_view(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=503, detail="Service registry unavailable") from None
