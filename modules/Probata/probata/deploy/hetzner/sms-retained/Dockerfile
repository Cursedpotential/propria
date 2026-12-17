# Build from the repository root. The recovery command extends the fork only
# inside this build. Neither deployed SBV preview nor SMS import depends on it.
FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS builder
ENV GOMAXPROCS=1 GOMEMLIMIT=384MiB GOFLAGS=-p=1
WORKDIR /src
COPY modules/Probata/probata/modules/forks/sbv/go.mod modules/Probata/probata/modules/forks/sbv/go.sum ./
COPY modules/Probata/probata/modules/forks/sbv/internal/ ./internal/
COPY modules/Probata/probata/modules/forks/sbv/pkg/ ./pkg/
COPY modules/Probata/probata/deploy/hetzner/sms-retained/internal/ ./internal/
COPY modules/Probata/probata/deploy/hetzner/sms-retained/cmd/ ./cmd/
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" -o /out/sms-retained ./cmd/sms-retained
FROM scratch
COPY --from=builder /out/sms-retained /sms-retained
