FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS builder
ARG BUILD_MEMORY
ENV GOMAXPROCS=1 GOMEMLIMIT=${BUILD_MEMORY} GOFLAGS=-p=1
WORKDIR /src/modules/Probata/probata/modules/engine
COPY modules/Probata/probata/modules/forks/sbv/ /src/modules/Probata/probata/modules/forks/sbv/
COPY modules/Probata/probata/modules/engine/ ./
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/proffer-worker ./cmd/proffer-worker
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/derive-sms ./cmd/derive-sms
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/toolkit-currency-review ./cmd/toolkit-currency-review
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/context-graph ./cmd/context-graph

# Build retrieval after the worker to avoid overlapping compilers on the shared host.
FROM builder AS retrieval
ENV GOTOOLCHAIN=go1.27.4
WORKDIR /build
COPY modules/Probata/probata/modules/forks/ragflow-backend/ ./
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/propria-ragflow ./cmd/propria-retrieval
RUN --mount=type=bind,target=/inputs cd /inputs && find modules -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > /tmp/inputs.sha256

FROM scratch
COPY --from=retrieval /tmp/inputs.sha256 /inputs.sha256
COPY --from=retrieval /out/ /usr/local/bin/
COPY --from=retrieval /build/internal/rag/res/ /internal/rag/res/
