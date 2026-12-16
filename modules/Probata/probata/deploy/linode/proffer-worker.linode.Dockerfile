ARG PROFFER_WORKER_BASE_IMAGE
FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS retrieval
ENV GOMAXPROCS=2 GOMEMLIMIT=750MiB GOFLAGS=-p=1 GOTOOLCHAIN=go1.27.4
WORKDIR /build
COPY modules/Probata/probata/modules/forks/ragflow-backend/ ./
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/propria-ragflow ./cmd/propria-retrieval

FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS builder
ENV GOMAXPROCS=2 GOMEMLIMIT=1536MiB GOFLAGS=-p=1
WORKDIR /src/modules/Probata/probata/modules/engine
COPY modules/Probata/probata/modules/forks/sbv/ /src/modules/Probata/probata/modules/forks/sbv/
COPY modules/Probata/probata/modules/engine/ ./
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/proffer-worker ./cmd/proffer-worker
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/derive-sms ./cmd/derive-sms
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/toolkit-currency-review ./cmd/toolkit-currency-review
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/context-graph ./cmd/context-graph

# The Linode build host pins the accepted Proffer runtime under this tag.
FROM ${PROFFER_WORKER_BASE_IMAGE}
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libimage-exiftool-perl && rm -rf /var/lib/apt/lists/*
COPY modules/Probata/probata/requirements.txt /tmp/propria-runtime-requirements.txt
RUN python -m pip install --no-cache-dir --constraint /tmp/propria-runtime-requirements.txt 'surrealdb[pydantic]'
COPY --from=retrieval /out/propria-ragflow /usr/local/bin/
COPY --from=retrieval /build/internal/rag/res/ /internal/rag/res/
COPY --from=builder /out/proffer-worker /out/derive-sms /out/toolkit-currency-review /out/context-graph /usr/local/bin/
COPY modules/Probata/probata/registry/formats.yaml /opt/propria/registry/formats.yaml
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ /usr/local/lib/python3.12/site-packages/propria_containerkit/
COPY modules/Consignatio/Intake/backend/src/casebible_index/ /usr/local/lib/python3.12/site-packages/casebible_index/
COPY modules/Probata/probata/server/ /app/server/
RUN PYTHONPATH=/app python -m server.pystep --check
USER 10001:10001
WORKDIR /
