FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS builder
ENV GOMAXPROCS=1 GOMEMLIMIT=640MiB GOFLAGS=-p=1
WORKDIR /src/modules/Probata/probata/modules/engine
COPY modules/Probata/probata/modules/forks/sbv/ ../forks/sbv/
COPY modules/Probata/probata/modules/engine/ ./
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/sms-vault-worker ./cmd/sms-vault-worker
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY modules/Probata/probata/registry/formats.yaml /app/registry/formats.yaml
ENV FORMAT_REGISTRY_FILE=/app/registry/formats.yaml
COPY modules/Probata/probata/requirements.txt /tmp/requirements.txt
RUN grep -E '^(httpx|starlette|lxml|cryptography|[Pp][Yy][Yy][Aa][Mm][Ll])==' /tmp/requirements.txt > /tmp/file-worker.txt && pip install --no-cache-dir -r /tmp/file-worker.txt
COPY modules/Probata/probata/server/studio/seafile_client.py modules/Probata/probata/server/studio/sms_vault.py server/studio/
COPY modules/Probata/probata/server/studio/vault_*.py modules/Probata/probata/server/studio/filestash_source.py server/studio/
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ /usr/local/lib/python3.12/site-packages/propria_containerkit/
COPY modules/Probata/probata/server/studio/seafile_client.py modules/Probata/probata/server/studio/sms_vault.py modules/Probata/probata/server/studio/vault_links.py modules/Probata/probata/server/studio/vault_tree.py server/studio/
COPY modules/Probata/probata/server/studio/vault_*.py modules/Probata/probata/server/studio/filestash_source.py server/studio/
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ propria_containerkit/
COPY modules/Consignatio/Intake/backend/src/casebible_index/object_store.py casebible_index/
COPY modules/Consignatio/Intake/backend/src/casebible_index/investigation/container_move.py casebible_index/investigation/
COPY modules/Probata/probata/server/tools/repair/sms_backup.py server/tools/repair/
COPY modules/Probata/probata/server/api/sms_preview.py server/api/
COPY --from=builder /out/sms-vault-worker /usr/local/bin/
USER 10001:10001
RUN python -c "import server.studio.vault_placement"
ENTRYPOINT ["sms-vault-worker"]
