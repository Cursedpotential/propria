# Docstore service code, built from the Propria monorepo root.
# Byline: Codex · GPT-6.1-sol · 2026-10-07.
# The seven documentation roots and private additions are staged on the host at
# /data/probata/volumes/docstore-sources, then bound writable at /app/docs.
# ADR and governed source sync writes remain durable; service.py verifies the
# complete source tree and private additions before starting either API.
FROM node:24-bookworm-slim AS picker
WORKDIR /build
COPY modules/Probata/probata/plugins/docstore/control/picker/package*.json ./
RUN npm ci --no-audit --no-fund
COPY modules/Probata/probata/plugins/docstore/control/picker/build.mjs modules/Probata/probata/plugins/docstore/control/picker/picker.* ./
RUN npm run build

FROM python:3.13-slim AS docstore-base

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DOCSTORE_MCP_PORT=8084

COPY modules/Probata/probata/deploy/docker/docstore/requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir -r /app/requirements.lock

COPY modules/Probata/probata/scripts/docstore/ /app/scripts/docstore/
COPY modules/Probata/probata/server/core/embedding_model.py /app/server/core/embedding_model.py
COPY modules/Probata/probata/registry/embedding.yaml /app/registry/embedding.yaml
COPY modules/Probata/probata/plugins/docstore/control/ /app/plugins/docstore/control/
COPY --from=picker /build/dist.html /app/plugins/docstore/control/picker/dist.html
COPY modules/Probata/probata/tests/release/ /app/tests/
COPY modules/Probata/probata/deploy/docker/docstore/pyproject.toml /app/pyproject.toml
COPY modules/Probata/probata/deploy/docker/docstore/Dockerfile /app/deploy/docker/docstore/Dockerfile
COPY modules/Probata/probata/deploy/docstore.yaml /app/deploy/docstore.yaml

FROM docstore-base AS mcp-runtime
ENV DOCSTORE_MCP_HOST=0.0.0.0
EXPOSE 8084
CMD ["python", "plugins/docstore/control/hosted.py"]

FROM docstore-base
EXPOSE 8000 8084
CMD ["python", "scripts/docstore/service.py"]
