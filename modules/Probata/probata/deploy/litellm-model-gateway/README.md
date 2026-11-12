# LiteLLM model gateway config (tracked)

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_

- **Service:** Coolify service `litellm-model-gateway`, uuid `rikoni2ph5wcyv4zfedj0yve`, on ovh-app. Tailnet door `http://100.72.169.40:4110/v1`.
- **How the config reaches it:** the service's raw compose embeds the whole config as one gzip+base64 string; the entrypoint decodes it to `/tmp/propria-litellm.yaml` and starts `litellm --config` on it.
- **Source of truth:** `config.json` here. It holds only `os.environ/...` key references, never key values.
- **Baseline:** committed byte-identical to the live decoded config on 2026-11-11 (sha256 `60abcdc8d95c946992c10ac5ff9cd98fdc728be2cd91bc4e9b8061f9415e16ef`, 255,485 bytes, 776 routes), also the hash of `/tmp/propria-litellm.yaml` in the running container (started 2026-11-05 10:06 UTC). Before this, the config existed only inside Coolify.
- **Change procedure:**
  1. Edit `config.json`, commit, push.
  2. `python render_compose.py apply` writes it into the live compose.
  3. Redeploy the service.
  4. Probe the changed route and `default`.
- **Drift check:** `python render_compose.py check`.
- **Rollback copy of the pre-change compose:** `b2:salem-data/cleanup-archive/ovh-app-20261111/litellm-model-gateway/compose-raw-d7d5b56aba61.yaml`. It is 20,372 bytes, raw sha256 `d7d5b56a…9ff6`.
- **`store_model_in_db: true`:** routes added in the LiteLLM UI live in its database and are not in this file. Check `/model/info` after a change.
- **`brain-extract` lives in the database, not in `config.json` (2026-11-12).**
  - The route is a database model (id `992b69ed-9487-475c-9a0f-163b2d22c765`, tracked in `db_models.json`): `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b`, `order: 1`, `max_tokens: 16000`, `additional_drop_params: ["max_completion_tokens"]`.
  - **`order: 1`** sends every call to this deployment.
  - **The dropped parameter** removes the Brain's own `max_completion_tokens` (at least 1,500), so the route's 16,000 applies and the model has room to reason.
  - **The old Lightning entry** was removed from `config.json`, but the running config still holds it until the next `render_compose.py apply` and redeploy. Until then it receives no traffic, because it has no `order`.
  - Results and procedure: `docs/receipts/2026-11-12-brain-purge-and-extract-model.md` at the Propria root.
  - _Claude Code · Opus 5.5 · 2026-11-12_
- **`deploy/docker/gateway/litellm-config.yaml`** is an older, unrelated config and is not what this service runs.
