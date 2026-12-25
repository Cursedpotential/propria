"""Merge sanitized control-plane observations into the existing port registry.

Reads one explicit metadata document and a checked-in allocation registry. No
network calls or credentials. Operators collect provider metadata with existing
read-only access and run this on the controller; only this merged file is served.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from validate_service_ports import validate

SOURCES = ("tailscale", "coolify", "contextforge", "proxy", "listeners")
VISIBILITIES = {"private", "internal", "public", "unknown"}


def stamp(value: str) -> str:
    if not isinstance(value, str) or datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is None:
        raise ValueError("An observation requires a timezone-aware timestamp")
    return value


def clean(value, limit=180) -> str:
    return str(value or "").strip()[:limit]


def address(value: str) -> str | None:
    """Represent an endpoint without passwords, queries or tokens in fragments."""
    if not isinstance(value, str) or len(value) > 2000:
        return None
    try:
        parts = urlsplit(value.strip())
        if parts.scheme not in {"https", "http", "wss", "ws", "tcp", "postgresql", "grpc"} or not parts.hostname:
            return None
        if parts.username or parts.password or any(c.isspace() for c in parts.hostname):
            return None
        hostname = parts.hostname
        if ":" in hostname:
            hostname = f"[{hostname}]"
        netloc = hostname + (f":{parts.port}" if parts.port else "")
        return urlunsplit((parts.scheme, netloc, parts.path[:500], "", ""))
    except ValueError:
        return None


def identity(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", value):
        raise ValueError("Provider observation lacks a stable source identity")
    return value


def key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def row(identifier, name, addr, visibility, kind, source, status, as_of, *, backend_port=None, details=None):
    if visibility not in VISIBILITIES:
        visibility = "unknown"
    return {
        "id": identity(identifier), "name": clean(name), "address": addr, "visibility": visibility,
        "kind": kind, "source": source, "status": clean(status) or "unknown", "health": "not_checked",
        "as_of": stamp(as_of), "backend_port": backend_port, "details": clean(details, 900) or None,
    }


def tailscale_rows(items, registry, as_of):
    suffix = registry["tailnet_dns_suffix"]
    allocations = {
        e["service"]: e for p in registry["products"].values() for e in p["endpoints"]
        if e.get("service") and e.get("allocation_status", "declared") == "declared"
    }
    for item in items:
        service = identity(item["name"])
        if not re.fullmatch(r"svc:[a-z0-9][a-z0-9-]{0,62}", service):
            raise ValueError("Invalid Tailscale service name")
        host = service[4:] + suffix
        hosts = item.get("hosts", [])
        # Approval alone is not a proven healthy or reachable endpoint.
        state = "unhosted" if not hosts else "configured" if any(
            str(h.get("approval", "")).startswith("approved") and h.get("configured") == "ready"
            and h.get("online") is True for h in hosts
        ) else "host unavailable or unverified"
        details = "; ".join(
            f"{clean(h.get('host'))}: {clean(h.get('approval'))}, {clean(h.get('configured'))}, "
            f"online={h.get('online') if isinstance(h.get('online'), bool) else 'unknown'}"
            for h in hosts[:20]
        ) or "No advertised hosts reported by provider"
        allocated = allocations.get(service)
        for port_spec in item.get("ports", []):
            match = re.fullmatch(r"tcp:(\d{1,5})", str(port_spec))
            if not match or not 0 < int(match[1]) < 65536:
                continue
            port = int(match[1])
            # Use verified Serve HTTPS metadata or the existing canonical scheme;
            # port 443 alone is not a claim of HTTP.
            scheme = "https" if port in item.get("https_ports", []) else "tcp"
            if allocated and allocated.get("client_endpoint") and port == registry["families"][allocated["family"]]["client_port"]:
                scheme = urlsplit(allocated["client_endpoint"]).scheme
            endpoint = address(f"{scheme}://{host}:{port}")
            yield row(f"tailscale:{identity(item['id'])}:{port}", service, endpoint, "private", "ingress",
                      "tailscale", state, as_of, details=details)


def coolify_rows(items, as_of):
    for item in items:
        identifier = identity(item["uuid"])
        name = clean(item["name"])
        status = clean(item.get("status")) or "unknown"
        # FQDN is a configured ingress, not proof of external accessibility.
        fqdn = item.get("fqdn") or ""
        urls = sorted({v for x in (fqdn.split(",") if isinstance(fqdn, str) else fqdn) if (v := address(x))})
        if not urls:
            yield row(f"coolify:{identifier}", name, None, "unknown", "application", "coolify", status, as_of,
                      details="No configured ingress returned by Coolify")
        for url in urls:
            yield row(f"coolify:{identifier}:{key(url)}", name, url, "unknown", "ingress", "coolify", status,
                      as_of, details="Configured resource FQDN; visibility and endpoint health not verified")


def contextforge_rows(items, as_of):
    for item in items:
        identifier = identity(item["id"])
        enabled = item.get("enabled")
        status = "enabled" if enabled is True else "disabled" if enabled is False else "unknown"
        visibility = {"private": "private", "team": "private", "public": "public"}.get(item.get("visibility"), "unknown")
        reported = item.get("reachable")
        details = f"{clean(item.get('transport'))} registration; provider reachability={reported if isinstance(reported, bool) else 'unknown'}"
        # Catalog list intentionally omits sensitive gateway URLs; absent address stays absent.
        yield row(f"contextforge:{identifier}", item["name"], address(item.get("url")), visibility, "connector",
                  "contextforge", status, as_of, details=details)


def proxy_rows(items, as_of):
    for item in items:
        url = address(item.get("address"))
        if url:
            yield row(f"proxy:{identity(item['id'])}:{key(url)}", item["name"], url, item.get("visibility", "unknown"),
                      "ingress", "proxy", item.get("status", "configured"), as_of, details="Observed proxy route configuration")


def listener_rows(items, as_of):
    for item in items:
        port = item.get("port")
        if type(port) is not int or not 0 < port < 65536:
            raise ValueError("Invalid observed listener port")
        identifier = identity(item["id"])
        bind = clean(item.get("bind"))
        try:
            ip = ipaddress.ip_address(bind)
        except ValueError:
            raise ValueError("Listener requires a verified bind address") from None
        display = f"[{ip}]:{port}" if ip.version == 6 else f"{ip}:{port}"
        # Private binding is diagnostic only; never turn it into a client ingress.
        visibility = "internal" if ip.is_loopback else "unknown"
        yield row(f"listeners:{identifier}:{key(display)}", item["name"], display, visibility, "listener", "listeners",
                  "observed bound", as_of, backend_port=port, details=f"Host {clean(item.get('host'))}; external reachability not established")


def merge(registry: dict, observations: dict) -> dict:
    as_of = stamp(observations["as_of"])
    provided = observations.get("sources", {})
    endpoints = {}
    coverage = []
    for source in SOURCES:
        snapshot = provided.get(source)
        if not snapshot:
            coverage.append({"source": source, "status": "unavailable", "as_of": None, "detail": "No observation supplied"})
            continue
        when = stamp(snapshot["as_of"])
        status = snapshot["status"]
        if status not in {"complete", "partial", "unavailable"}:
            raise ValueError("Invalid provider coverage status")
        items = snapshot.get("items", [])
        if not isinstance(items, list):
            raise ValueError("Invalid provider observation collection")
        if status == "unavailable" and items:
            raise ValueError("Unavailable source cannot report current rows")
        coverage.append({"source": source, "status": status, "as_of": when,
                         "detail": f"{len(items)} provider records; endpoint health not checked"})
        if source == "tailscale":
            generated = tailscale_rows(items, registry, when)
        else:
            generated = {"coolify": coolify_rows, "contextforge": contextforge_rows, "proxy": proxy_rows,
                         "listeners": listener_rows}[source](items, when)
        for endpoint in generated:
            previous = endpoints.setdefault(endpoint["id"], endpoint)
            if previous != endpoint:
                raise ValueError("Conflicting provider identity in observed registry")
    return {**registry, "observed": {"as_of": as_of, "sources": coverage,
            "endpoints": sorted(endpoints.values(), key=lambda e: (e["source"], e["name"], e["id"]))}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--observations", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    validate(args.registry)
    data = merge(json.loads(args.registry.read_text(encoding="utf-8")),
                 json.loads(args.observations.read_text(encoding="utf-8")))
    # Same-file replacement is atomic; a reader sees old or complete new snapshot.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent, delete=False) as temp:
        json.dump(data, temp, indent=2, ensure_ascii=False)
        temp.write("\n")
        name = temp.name
    try:
        os.chmod(name, 0o640)
        os.replace(name, args.output)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    print(json.dumps({"observed": len(data["observed"]["endpoints"]), "as_of": data["observed"]["as_of"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
