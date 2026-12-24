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

# SBV's actual Messages view, served on the same host as the Platform API.
FROM node:22-alpine AS sbvbuild
WORKDIR /src/modules/forks/sbv/frontend
COPY modules/forks/sbv/frontend/package.json modules/forks/sbv/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY modules/forks/sbv/frontend/ ./
COPY modules/workbench/web/src/donors/dremio/ /src/modules/workbench/web/src/donors/dremio/
COPY modules/workbench/web/src/app/unit-workspace/workspace-tokens.css /src/modules/workbench/web/src/app/unit-workspace/workspace-tokens.css
RUN npm run build -- --base=/sbv/

FROM golang:1.26-bookworm AS chatsbuild
WORKDIR /src/modules/engine
COPY modules/engine/go.mod modules/engine/go.sum ./
COPY modules/forks/sbv/go.mod ../forks/sbv/go.mod
COPY modules/engine/chatshistory ./chatshistory
COPY modules/engine/historyagent ./historyagent
COPY modules/engine/extraction ./extraction
COPY modules/engine/cmd/chat-history ./cmd/chat-history
RUN CGO_ENABLED=0 go build -mod=readonly -trimpath -o /out/chat-history ./cmd/chat-history
COPY modules/engine/ ./
COPY modules/forks/sbv/ ../forks/sbv/
RUN CGO_ENABLED=0 go build -mod=readonly -trimpath -o /out/proffer-history ./cmd/proffer-history

FROM python:3.12-slim

# ---------------------------------------------------------------------------
# System dependencies
# ---------------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl xz-utils \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

# Document conversion programs for the shared converter tools (server/tools/converters: convert.pandoc,
# convert.typst-pdf). Owner 2026-11-10: "installed on the server… available tools… callable… atomic". Exact versions,
# checked against the SHA-256 of the official release archives (read from github.com/jgm/pandoc and
# github.com/typst/typst on 2026-11-10). pikepdf, used by pdf.set-metadata and pdf.attach-files, is in requirements.txt.
ARG PANDOC_VERSION=3.13
ARG PANDOC_SHA256=38aa33b325a2bc96a4c39409631212db55702f564250bcdbead180b3bf646389
ARG TYPST_VERSION=0.15.1
ARG TYPST_SHA256=a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c
RUN set -eux; cd /tmp; \
    curl -fsSL -o pandoc.tar.gz "https://github.com/jgm/pandoc/releases/download/${PANDOC_VERSION}/pandoc-${PANDOC_VERSION}-linux-amd64.tar.gz"; \
    echo "${PANDOC_SHA256}  pandoc.tar.gz" | sha256sum -c -; \
    tar -xzf pandoc.tar.gz; install -m 0755 "pandoc-${PANDOC_VERSION}/bin/pandoc" /usr/local/bin/pandoc; \
    curl -fsSL -o typst.tar.xz "https://github.com/typst/typst/releases/download/v${TYPST_VERSION}/typst-x86_64-unknown-linux-musl.tar.xz"; \
    echo "${TYPST_SHA256}  typst.tar.xz" | sha256sum -c -; \
    tar -xJf typst.tar.xz; install -m 0755 typst-x86_64-unknown-linux-musl/typst /usr/local/bin/typst; \
    rm -rf /tmp/pandoc* /tmp/typst*; pandoc --version | head -1; typst --version

# ---------------------------------------------------------------------------
# Application code
# ---------------------------------------------------------------------------
WORKDIR /app
ENV PYTHONPATH=/app
COPY requirements.txt ./
RUN uv pip sync requirements.txt --system
# pymilvus REMOVED 2026-08-09 (D-042): owner ruled the Milvus cutover verified
# (ADR-0040), and its transitive grpcio pin was what made requirements.txt unsatisfiable.
# Legacy Milvus paths (server/analysis/milvus_forensic.py, vendored semantica milvus_store)
# import pymilvus lazily and raise a helpful install message if ever invoked.
COPY . .
# Workbench web build, served by the Workbench static mount (STATIC_DIR).
COPY --from=webbuild /web/dist /app/static
COPY --from=chatsbuild /out/chat-history /usr/local/bin/chat-history
COPY --from=chatsbuild /out/proffer-history /usr/local/bin/proffer-history
COPY --from=sbvbuild /src/modules/forks/sbv/frontend/dist /app/sbv-static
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
    LANCEDB_PATH=/data/lancedb \
    COPY_QUALITY_REGISTRY_FILE=/app/registry/copy_quality.yaml

# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
RUN chmod +x /app/scripts/entrypoint.sh
ENTRYPOINT ["/app/scripts/entrypoint.sh"]

# ---------------------------------------------------------------------------
# Default production API command
# ---------------------------------------------------------------------------
CMD ["uvicorn", "server.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
