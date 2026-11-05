# ===========================================================================
# Probata Platform API: the one Probata backend (owner, 2026-10-31)
# Stage 1 builds the Workbench web app; stage 2 is the Python runtime that serves the
# platform routes (/health, /v1/*), the Workbench API routes (/api/*) and the web build at /.
# Byline: Claude Code · 2026-11-04 (Workbench folded in; its separate image is retired)
# ===========================================================================

FROM node:22-alpine AS webbuild
WORKDIR /web
COPY modules/workbench/web/package.json modules/workbench/web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY modules/workbench/web/ ./
RUN npm run build

FROM python:3.12-slim

# ---------------------------------------------------------------------------
# System dependencies
# ---------------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

# ---------------------------------------------------------------------------
# Application code
# ---------------------------------------------------------------------------
WORKDIR /app
ENV PYTHONPATH=/app
COPY requirements.txt ./
RUN uv pip sync requirements.txt --system
# pymilvus REMOVED 2026-08-09 (D-042): owner ruled the Milvus->Weaviate cutover verified
# (ADR-0040), and its transitive grpcio pin was what made requirements.txt unsatisfiable.
# Legacy Milvus paths (server/analysis/milvus_forensic.py, vendored semantica milvus_store)
# import pymilvus lazily and raise a helpful install message if ever invoked.
COPY . .
# Workbench web build, served by the Workbench static mount (STATIC_DIR).
COPY --from=webbuild /web/dist /app/static
# Container Studio kit (propria_containerkit), imported as a library by server/studio (plan D9).
# It lives in modules/Consignatio/ContainerStudio, outside this build context, so deploy/exec.yaml
# passes it as the named build context "containerstudio". Its runtime deps are pinned in requirements.txt.
COPY --from=containerstudio pyproject.toml README.md /opt/containerstudio/
COPY --from=containerstudio src /opt/containerstudio/src
RUN uv pip install --system --no-deps /opt/containerstudio
# Intake (casebible_index), imported as a library by server/intake (one Probata backend, CP step 3, 2026-11-04).
# Named build context "intake" = modules/Consignatio/Intake/backend. Only its router modules are imported; their
# third-party deps are already in requirements.txt except surrealfs, installed here from the same pinned commit
# Intake uses. --no-deps because surrealfs pins surrealdb==3.0.0b8 and the platform runs 3.0.0b10 (Intake's
# uv.lock carries the same override).
COPY --from=intake pyproject.toml README.md /opt/intake/
COPY --from=intake src /opt/intake/src
RUN uv pip install --system --no-deps /opt/intake \
        "surrealfs @ https://github.com/surrealdb/surrealfs/archive/0b031af1d26248117a9776d37e0702f33fb61684.tar.gz"
ENV STATIC_DIR=/app/static \
    LANCEDB_PATH=/data/lancedb

# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
RUN chmod +x /app/scripts/entrypoint.sh
ENTRYPOINT ["/app/scripts/entrypoint.sh"]

# ---------------------------------------------------------------------------
# Default production API command
# ---------------------------------------------------------------------------
CMD ["uvicorn", "server.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
