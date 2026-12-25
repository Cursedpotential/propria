"""Read only host listener/Serve/Traefik metadata for registry refresh.

Never emits complete Docker labels, configs, environment values or credentials.
Run via existing authorized host access; pipe its sanitized output to controller.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HOST = re.compile(r"\bHost\(([^)]*)\)")
PATH = re.compile(r"\b(?:Path|PathPrefix)\(([^)]*)\)")
LITERAL = re.compile(r"[`\"']([^`\"']+)[`\"']")
DNS = re.compile(r"[A-Za-z0-9.-]+")


def run(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=15, check=False)
        return p.stdout if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def read_json(args):
    raw = run(args)
    try:
        return json.loads(raw) if raw is not None else None
    except ValueError:
        return None


def private_allowlist(values):
    try:
        networks = [ipaddress.ip_network(x, strict=False) for x in values]
        # Python classifies RFC1918/ULA/loopback and shared address space
        # directly; non-global shared ranges have neither private nor global
        # classification. Never infer private from a publicly routable range.
        return bool(networks) and all(
            n.is_private or (not n.is_global and not n.is_multicast and not n.is_reserved)
            for n in networks
        )
    except (TypeError, ValueError):
        return False


def route_records(host, identifier, name, rule, tls, visibility):
    if not isinstance(rule, str):
        return []
    names = {x.lower() for match in HOST.findall(rule) for x in LITERAL.findall(match) if DNS.fullmatch(x)}
    paths = {x for match in PATH.findall(rule) for x in LITERAL.findall(match) if x.startswith("/") and "?" not in x}
    # Only represent a path where it is a single explicit rule, not a guessed
    # cross product of complex boolean rule clauses.
    path = next(iter(paths)) if len(paths) == 1 and len(names) == 1 and "||" not in rule else "/"
    scheme = "https" if tls else "http"
    return [{"id": f"{host}:{identifier}", "name": name, "address": f"{scheme}://{n}{path}",
             "visibility": visibility, "status": "configured rule"} for n in sorted(names)]


def collect():
    now = datetime.now(timezone.utc).isoformat()
    state = read_json(["tailscale", "status", "--json"]) or {}
    host = (state.get("Self") or {}).get("HostName") or socket.gethostname()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", host):
        raise ValueError("Unexpected host identity")
    listeners = []
    listeners_complete = True
    for family, wildcard in (("-4", "0.0.0.0"), ("-6", "::")):
        result = run(["ss", "-H", "-ltn", family])
        if result is None:
            listeners_complete = False
            continue
        for line in result.splitlines():
            fields = line.split()
            if len(fields) < 4:
                continue
            addr, _, port = fields[3].rpartition(":")
            try:
                bind = str(ipaddress.ip_address(addr.strip("[]") if addr != "*" else wildcard))
                number = int(port)
            except ValueError:
                continue
            listeners.append({"id": f"{host}:{family[1]}:{number}", "host": host,
                              "name": f"{host} TCP {number}", "bind": bind, "port": number})
    serve = read_json(["tailscale", "serve", "status", "--json"]) or {}
    https = {}
    for name, service in (serve.get("Services") or {}).items():
        ports = []
        for port, config in (service.get("TCP") or {}).items():
            if isinstance(config, dict) and config.get("HTTPS") is True and str(port).isdigit():
                ports.append(int(port))
        if ports:
            https[name] = ports
    proxy = []
    proxy_complete = True
    # Existing Coolify dynamic-provider location, not a new routing inventory.
    directory = Path("/data/coolify/proxy/dynamic")
    files = {}
    try:
        import yaml
        if directory.is_dir():
            for p in directory.glob("*.y*ml"):
                try:
                    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
                    files[p.name] = data.get("http") or {}
                except (OSError, ValueError, yaml.YAMLError):
                    proxy_complete = False
    except ImportError:
        proxy_complete = False
    private_middleware = set()
    for data in files.values():
        for name, cfg in (data.get("middlewares") or {}).items():
            allow = (cfg or {}).get("ipAllowList") or (cfg or {}).get("ipWhiteList") or {}
            if private_allowlist(allow.get("sourceRange", [])):
                private_middleware.add(name)
    for filename, data in files.items():
        for name, cfg in (data.get("routers") or {}).items():
            if not isinstance(cfg, dict) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name):
                continue
            visibility = "private" if any(str(x).split("@")[0] in private_middleware for x in cfg.get("middlewares", [])) else "unknown"
            proxy += route_records(host, "file:" + filename + ":" + name, name, cfg.get("rule"), "tls" in cfg and cfg["tls"] is not False, visibility)
    docker = (["sudo", "-n"] if os.geteuid() else []) + ["docker"]
    ids = run(docker + ["ps", "-q"])
    if ids is None:
        proxy_complete = False
    elif ids.strip():
        labels = run(docker + ["inspect", "--format", "{{json .Config.Labels}}", *ids.split()])
        if labels is None:
            proxy_complete = False
        else:
            for line in labels.splitlines():
                try:
                    values = json.loads(line) or {}
                except ValueError:
                    proxy_complete = False
                    continue
                for label, rule in values.items():
                    if not re.fullmatch(r"traefik\.http\.routers\.[A-Za-z0-9_.-]+\.rule", label):
                        continue
                    name = label[len("traefik.http.routers."):-len(".rule")]
                    prefix = label[:-len("rule")]
                    tls = str(values.get(prefix + "tls", "")).lower() == "true" or prefix + "tls.certresolver" in values
                    visibility = "private" if any(x.split("@")[0] in private_middleware for x in str(values.get(prefix + "middlewares", "")).split(",")) else "unknown"
                    proxy += route_records(host, "docker:" + name, name, rule, tls, visibility)
    return {"host": host, "as_of": now, "listeners": listeners, "listeners_complete": listeners_complete,
            "proxy": proxy, "proxy_complete": proxy_complete, "serve_https": https}


if __name__ == "__main__":
    print(json.dumps(collect(), ensure_ascii=True))
