# Toolchain pinned to match modules/engine/go.mod (`go 1.26.6`).
FROM golang:1.26-bookworm AS builder

# Bound compilation alongside the managed worker build on the original host.
# Inputs: engine and SBV fork source. Output: starter binary. Effects: build resource limits only.
ENV GOMAXPROCS=2 GOMEMLIMIT=2048MiB GOFLAGS=-p=1

# Modules download at build time, pinned by go.sum (engine vendor/ dropped 2026-11-12, owner).
# github.com/lowcarbdev/sbv resolves through go.mod `replace => ../forks/sbv`, so the fork
# is copied beside the engine. Build context is the Probata module root (`context: .`).
# Byline: Claude Code · Opus 5.5 · 2026-11-12
WORKDIR /src/engine
COPY modules/forks/sbv/ /src/forks/sbv/
COPY modules/engine/ ./
RUN --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go build \
    -tags fts5 \
    -trimpath \
    -ldflags="-s -w" \
    -o /out/proffer-starter \
    ./temporal/cmd/starter

FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install --no-install-recommends -y ca-certificates curl tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 platform \
    && useradd --system --uid 10001 --gid platform --home-dir /nonexistent --shell /usr/sbin/nologin platform

COPY --from=builder /out/proffer-starter /usr/local/bin/proffer-starter

USER 10001:10001
EXPOSE 8091
ENV REFERENCE_STARTER_ADDR=:8091
ENV REFERENCE_STARTER_HEALTH_URL=http://127.0.0.1:8091/healthz

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=4 \
    CMD curl --fail --silent --show-error "$REFERENCE_STARTER_HEALTH_URL" || exit 1

ENTRYPOINT ["/usr/local/bin/proffer-starter"]
