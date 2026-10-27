#!/usr/bin/env python3
"""Portkey Cloud acceptance probe, using only synthetic content.

This is intentionally separate from deployment and never prints credentials,
provider response bodies or private chat data.

Environment:
    PORTKEY_API_KEY: hosted workspace service credential.
    PORTKEY_BASE_URL: must equal https://api.portkey.ai/v1.

Examples:
    python scripts/portkey_cloud_acceptance.py
    python scripts/portkey_cloud_acceptance.py --provider-slug my-provider --model some-model

Exit codes:
    0: Authenticated catalog and optional end-to-end completion succeeded.
    1: Server returned a non-200 response or an invalid success body.
    2: Configuration missing/invalid.
    3: Transport error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

CLOUD_BASE = "https://api.portkey.ai/v1"


def _probe(method: str, path: str, key: str, body: dict | None = None) -> tuple[int, object]:
    url = CLOUD_BASE + path
    request = urllib.request.Request(
        url,
        method=method,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={
            "x-portkey-api-key": key,
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "Propria-Portkey-Acceptance/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            code = int(response.status)
            raw = response.read(131072)
    except urllib.error.HTTPError as error:
        # Read no error response body: errors may contain secrets or provider output.
        error.close()
        return int(error.code), {}
    try:
        parsed: object = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        parsed = {}
    return code, parsed


def verify(
    *,
    key: str,
    base_url: str = CLOUD_BASE,
    provider_slug: str | None = None,
    model: str | None = None,
) -> int:
    if not key or base_url.rstrip("/") != CLOUD_BASE:
        print("CONFIGURATION_BLOCKED: cloud service credential or canonical HTTPS gateway missing")
        return 2
    try:
        status, payload = _probe("GET", "/models?limit=1", key)
    except Exception:
        print("CATALOG_TRANSPORT_ERROR")
        return 3
    print(f"CATALOG_HTTP_STATUS={status}")
    if status != 200 or not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        print("AUTH_OR_CATALOG_NOT_VERIFIED")
        return 1
    if not payload["data"]:
        print("AUTHENTICATED_BUT_NO_MODELS_CONFIGURED")
        return 1
    print(f"CATALOG_VERIFIED listed={len(payload['data'])}")
    if provider_slug is None or model is None:
        print("COMPLETION_NOT_TESTED: supply an existing hosted provider slug and model")
        return 0
    if not provider_slug or provider_slug.startswith("@") or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in provider_slug.lower()):
        print("CONFIGURATION_BLOCKED: provider slug contains invalid characters")
        return 2
    if not model.strip() or any(c in model for c in "\r\n\x00"):
        print("CONFIGURATION_BLOCKED: invalid model")
        return 2
    sample = {
        "model": f"@{provider_slug}/{model}",
        "max_tokens": 16,
        "messages": [{"role": "user", "content": "Reply with the single word OK."}],
    }
    try:
        status, result = _probe("POST", "/chat/completions", key, sample)
    except Exception:
        print("CHAT_TRANSPORT_ERROR")
        return 3
    print(f"CHAT_HTTP_STATUS={status}")
    if status == 200 and isinstance(result, dict) and bool(result.get("choices")):
        print("HOSTED_CHAT_VERIFIED")
        return 0
    print("HOSTED_CHAT_NOT_VERIFIED")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-slug", help="Known, provisioned model-catalog provider slug")
    parser.add_argument("--model", help="Model ID under that provider")
    opts = parser.parse_args()
    if bool(opts.provider_slug) != bool(opts.model):
        print("CONFIGURATION_BLOCKED: provider slug and model must be supplied together")
        return 2
    return verify(
        key=os.getenv("PORTKEY_API_KEY", ""),
        base_url=os.getenv("PORTKEY_BASE_URL", CLOUD_BASE),
        provider_slug=opts.provider_slug,
        model=opts.model,
    )


if __name__ == "__main__":
    sys.exit(main())
