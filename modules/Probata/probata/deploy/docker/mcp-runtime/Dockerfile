# mcp-runtime — hosts our custom MCP servers on one tailnet name (Stele TASK-301).
# Built ONCE: Go binary + Node (npx) + uv (uvx) + Python with lxml. MCP servers come
# from servers.json on the persistent volume, so adding one needs no rebuild; tools
# are folders under tools/ (copied in below, found by the router's scan). See
# modules/engine/cmd/mcp-runtime/README.md. Build context: the Probata module root.
FROM golang:1.26-bookworm AS builder
WORKDIR /src/engine
COPY modules/forks/sbv/ /src/forks/sbv/
COPY modules/engine/ ./
RUN --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=0 go build \
    -trimpath -ldflags="-s -w" -o /out/mcp-runtime ./cmd/mcp-runtime

FROM node:22-bookworm-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.5 /uv /uvx /usr/local/bin/
RUN apt-get update && apt-get install --no-install-recommends -y ca-certificates python3 python3-lxml \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /out/mcp-runtime /usr/local/bin/mcp-runtime
# The tools root: the one place the path is written; the router reads it from here.
ENV MCP_RUNTIME_TOOLS=/opt/mcp/tools
COPY deploy/docker/mcp-runtime/tools/ ${MCP_RUNTIME_TOOLS}/
# /srv/mcp is the persistent volume: servers.json, tsnet state and the run log (runs/).
ENV MCP_RUNTIME_CONFIG=/srv/mcp/servers.json \
    MCP_RUNTIME_PORT=80 \
    TSNET_LISTENER_ENABLED=true \
    TSNET_STATE_DIR=/srv/mcp/tsnet \
    TSNET_AUTHKEY_FILE=/run/secrets/tsnet-authkey \
    TSNET_TAGS=tag:docker \
    HOME=/srv/mcp/home
ENTRYPOINT ["/bin/sh", "-c", "mkdir -p \"$HOME\" && exec mcp-runtime"]
