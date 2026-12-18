"""Private connection profiles. Read only the typed catalogs through the owning APIs."""

from pathlib import Path
from typing import Literal
import httpx
from registry import operation, Model
from spatial import Empty


class Profile(Model):
    name: str
    label: str
    engine: str


class Profiles(Model):
    deployments: list[Profile]


class Selection(Model):
    name: Literal["geo", "geo2", "dawarich"]


class Connected(Profile):
    fields: list[str]
    catalog: str
    rows: int
    status: str


profiles = {
    "geo": ("Sources · analysis/geo", "SurrealDB", "sources"),
    "geo2": ("Report definitions · analysis/geo2", "SurrealDB", "reports"),
    "dawarich": ("Dawarich · places", "PostgreSQL via Dawarich", "places"),
}


@operation({})
def deployments(x: Empty) -> Profiles:
    """List existing Geo data interfaces. Use connect for an actual read and authentication status."""
    return Profiles(
        deployments=[
            Profile(name=k, label=v[0], engine=v[1]) for k, v in profiles.items()
        ]
    )


@operation(dict(name="geo"))
def connect(x: Selection) -> Connected:
    """Verify a live private catalog read. Return field names and row count without personal data."""
    label, engine, kind = profiles[x.name]
    url = "https://workbench.tilapia-skilift.ts.net/api/geo/" + kind
    headers = {"Accept": "application/json"}
    if x.name == "dawarich":
        url = "https://dawarich.tilapia-skilift.ts.net/api/v1/places?per_page=1"
        token = Path.home() / "dawarich.key"
        if token.exists():
            headers["Authorization"] = "Bearer " + token.read_text().strip()
    try:
        r = httpx.get(
            url, headers=headers, timeout=12, follow_redirects=False, trust_env=False
        )
        if r.status_code in (401, 403):
            raise ValueError("Authentication required for " + label)
        if r.status_code != 200:
            raise ValueError(f"Catalog HTTP {r.status_code}")
        items = r.json()
    except httpx.HTTPError:
        raise ValueError("Catalog transport unavailable") from None
    if not isinstance(items, list) or any(not isinstance(i, dict) for i in items):
        raise ValueError("Unexpected catalog shape")
    fields = sorted({k for item in items for k in item})
    expected = {"geo": {"sha256", "point_count"}, "geo2": {"name", "sections", "ready"}}
    if items and not expected.get(x.name, set()).issubset(fields):
        raise ValueError("Catalog fields changed")
    return Connected(
        name=x.name,
        label=label,
        engine=engine,
        fields=fields,
        rows=len(items),
        catalog=kind,
        status="verified read",
    )
