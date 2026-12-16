"""Export the DB-stored models of the live LiteLLM gateway into the tracked `db_models.json`.

`config.json` (see render_compose.py) carries the models baked into the service config. Models added
live through the admin API (`POST /model/new`, no redeploy) are stored in the gateway's database; this
script reads them back with `GET /model/info`, keeps only the routes with `db_model: true`, and writes
them beside config.json with secrets stripped: `api_key` is always an `os.environ/<NAME>` reference
chosen from the provider prefix of the upstream model (or the api_base for OpenAI-compatible endpoints like Radium), never a value.

    python sync_from_live.py            # write db_models.json
    python sync_from_live.py --check    # exit 1 if db_models.json differs from the live gateway

The admin key (LITELLM_MASTER_KEY) is read from the running container's environment on ovh-app over
ssh and is held in memory only. LITELLM_BASE_URL supplies the gateway endpoint.
Byline: Claude Code · Sonnet · 2026-11-11; KEPT_PARAMS added by Claude Code · Opus 5.5 · 2026-11-12; Radium carve-out added by Muse · 2026-11-12
"""

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

CONTAINER = "litellm-rikoni2ph5wcyv4zfedj0yve"
OUT = Path(__file__).with_name("db_models.json")
ENV_BY_PROVIDER = {
    "openrouter": "OPENROUTER_API_KEY",
    "nvidia_nim": "NVIDIA_NIM_API_KEY",
    "gemini": "GEMINI_API_KEY_1",
    "groq": "GROQ_API_KEY",
    "cerebras": "CEREBRAS_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "jina_ai": "JINA_API_KEY",
    "voyage": "VOYAGE_API_KEY",
    "ollama_chat": "OLLAMA_API_KEY",
}
INFO_KEYS = ("mode", "display_name", "catalog_group", "access_tier", "tags", "full_api_route", "default_model")
KEPT_PARAMS = ("order", "max_tokens", "additional_drop_params", "chat_template_kwargs")


def master_key():
    """Return LITELLM_MASTER_KEY from the gateway container; it is never printed or written."""
    out = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "ovh-app", f"docker exec {CONTAINER} printenv LITELLM_MASTER_KEY"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if not out:
        raise RuntimeError("could not read LITELLM_MASTER_KEY from the gateway container")
    return out


def live_models(base_url, key):
    """Return the /model/info rows."""
    req = urllib.request.Request(base_url.removesuffix("/v1") + "/model/info", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.load(response)["data"]


def export(rows):
    """Turn DB-stored /model/info rows into config-shaped entries with env-reference keys only."""
    models = []
    for row in rows:
        if not row.get("model_info", {}).get("db_model"):
            continue
        upstream = row["litellm_params"]["model"]
        api_base = row["litellm_params"].get("api_base")
        if api_base == "https://api.radium.cloud/v1":
            # Radium is an OpenAI-compatible endpoint, not a native LiteLLM provider:
            # its models arrive as openai/<id> with this api_base (owner 2026-11-12).
            params = {"model": upstream, "api_key": "os.environ/RADIUM_API_KEY", "api_base": api_base}
        else:
            provider = upstream.split("/", 1)[0]
            if provider not in ENV_BY_PROVIDER:
                raise ValueError(f"unknown provider prefix {provider!r} for {row['model_name']}")
            params = {"model": upstream, "api_key": "os.environ/" + ENV_BY_PROVIDER[provider]}
            if provider == "nvidia_nim":
                params["use_chat_completions_api"] = True
            if provider == "ollama_chat":
                params["api_base"] = "https://ollama.com"
        # Routing and output settings a route depends on (brain-extract, 2026-11-12): priority `order`, the route's
        # own `max_tokens`, request params it drops, and chat-template switches. None of these is a secret.
        for key in KEPT_PARAMS:
            if row["litellm_params"].get(key) not in (None, [], ""):
                params[key] = row["litellm_params"][key]
        info = {k: row["model_info"][k] for k in INFO_KEYS if row["model_info"].get(k) not in (None, [], "")}
        models.append({"model_name": row["model_name"], "litellm_params": params, "model_info": info})
    return sorted(models, key=lambda m: m["model_name"])


def main():
    base_url = os.environ.get("LITELLM_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        raise SystemExit("LITELLM_BASE_URL is not set")
    text = json.dumps({"model_list": export(live_models(base_url, master_key()))}, indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text(encoding="utf-8") == text else 1)
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.name}: {text.count(chr(34) + 'model_name' + chr(34))} routes")


if __name__ == "__main__":
    main()
