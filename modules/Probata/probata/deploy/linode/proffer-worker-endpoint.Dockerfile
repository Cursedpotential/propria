# Byline: ChatGPT GPT-6 Astra Pro, 2026-12-09.
# Migration-only binary rebuild from clean source commit 2ba5313004413aa8fd16f63b545b1b2d523ba326.
# Apply only extraction/model/client.go's LiteLLM endpoint relocation before building.
# Preserve the deployed Bookworm/Go/CGO profile and the complete immutable worker runtime.
# Rebuild both existing consumers of this pin: worker and toolkit-currency-review.
FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS builder
ENV GOMAXPROCS=2 GOMEMLIMIT=1536MiB GOFLAGS=-p=1
WORKDIR /src/modules/Probata/probata/modules/engine
COPY modules/Probata/probata/modules/forks/sbv/ /src/modules/Probata/probata/modules/forks/sbv/
COPY modules/Probata/probata/modules/engine/ ./
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go test -tags fts5 ./extraction/model ./extraction/libraryvalidation
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/proffer-worker ./cmd/proffer-worker
RUN --mount=type=cache,id=propria-linode-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-linode-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/toolkit-currency-review ./cmd/toolkit-currency-review
FROM platform-proffer-worker:ovh-20261208-79b55957
COPY --from=builder /out/proffer-worker /out/toolkit-currency-review /usr/local/bin/
