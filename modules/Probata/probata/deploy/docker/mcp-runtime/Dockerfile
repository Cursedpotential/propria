# mcp-runtime — hosts our custom MCP servers on one tailnet name (Stele TASK-301).
# Built ONCE: Go binary + Node (npx) + uv (uvx). Servers come from servers.json on
# the persistent volume, so adding one needs no rebuild. See
# modules/engine/cmd/mcp-runtime/README.md. Build context: the Probata module root.
FROM golang:1.26-bookworm AS builder
WORKDIR /src/engine
COPY modules/forks/sbv/ /src/forks/sbv/
COPY modules/engine/ ./
RUN --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=0 go build \
    -trimpath -ldflags="-s -w" -o /out/mcp-runtime ./cmd/mcp-runtime

FROM node:22-bookworm-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.5 /uv /uvx /usr/local/bin/
RUN apt-get update && apt-get install --no-install-recommends -y ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /out/mcp-runtime /usr/local/bin/mcp-runtime
# /srv/mcp is the persistent volume: servers.json and tsnet state.
ENV MCP_RUNTIME_CONFIG=/srv/mcp/servers.json \
    MCP_RUNTIME_PORT=80 \
    TSNET_LISTENER_ENABLED=true \
    TSNET_STATE_DIR=/srv/mcp/tsnet \
    TSNET_AUTHKEY_FILE=/run/tsnet-authkey \
    TSNET_TAGS=tag:docker \
    HOME=/srv/mcp/home
# The auth key arrives as the Coolify variable TS_AUTHKEY; tsnetlisten reads a file.
ENTRYPOINT ["/bin/sh", "-c", "printf %s \"$TS_AUTHKEY\" > \"$TSNET_AUTHKEY_FILE\" && unset TS_AUTHKEY && mkdir -p \"$HOME\" && exec mcp-runtime"]
