"""Read-only projection of the existing central deployment registry; no live health claims."""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter()

@router.get("/api/service-port-registry")
def service_port_registry():
    path = Path(__file__).resolve().parents[5] / "deploy" / "service-port-registry.json"
    try:
        registry = json.loads(path.read_text(encoding="utf-8"))
        return {"endpoints": [
            {"product": product, "family": endpoint["family"],
             "service": endpoint.get("service"),
             "client_endpoint": endpoint["client_endpoint"],
             "canonical_backend_port": endpoint["canonical_backend_port"]}
            for product, entry in registry["products"].items()
            for endpoint in entry.get("endpoints", [])
        ]}
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=503, detail="Service registry unavailable") from None
