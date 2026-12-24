FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS sbvpreview
ARG BUILD_MEMORY
ENV GOMAXPROCS=1 GOMEMLIMIT=${BUILD_MEMORY} GOFLAGS=-p=1
WORKDIR /src/sbv
COPY modules/Probata/probata/modules/forks/sbv/go.mod modules/Probata/probata/modules/forks/sbv/go.sum ./
COPY modules/Probata/probata/modules/forks/sbv/internal/ ./internal/
COPY modules/Probata/probata/modules/forks/sbv/pkg/ ./pkg/
COPY modules/Probata/probata/modules/forks/sbv/cmd/sms-preview/ ./cmd/sms-preview/
RUN --mount=type=cache,id=propria-worker-gomod,target=/go/pkg/mod --mount=type=cache,id=propria-worker-go,target=/root/.cache/go-build CGO_ENABLED=1 go build -tags fts5 -trimpath -o /out/sms-preview ./cmd/sms-preview

FROM node:22-alpine AS webbuild
ARG WEB_HEAP_MB
ENV NODE_OPTIONS=--max-old-space-size=${WEB_HEAP_MB} GOMAXPROCS=1
WORKDIR /src/modules/workbench/web
COPY modules/Probata/probata/modules/workbench/web/package.json modules/Probata/probata/modules/workbench/web/package-lock.json ./
RUN --mount=type=cache,id=propria-web-npm,target=/root/.npm npm ci --no-audit --no-fund
COPY modules/Probata/probata/modules/workbench/web/ ./
COPY modules/Probata/probata/modules/forks/timesketch/timesketch/frontend-v3/src/components/Explore/explore-histogram.ts /src/modules/forks/timesketch/timesketch/frontend-v3/src/components/Explore/explore-histogram.ts
RUN npm run build

FROM webbuild AS sbvbuild
WORKDIR /src/modules/forks/sbv/frontend
COPY modules/Probata/probata/modules/forks/sbv/frontend/package.json modules/Probata/probata/modules/forks/sbv/frontend/package-lock.json ./
RUN --mount=type=cache,id=propria-web-npm,target=/root/.npm npm ci --no-audit --no-fund
COPY modules/Probata/probata/modules/forks/sbv/frontend/ ./
RUN npm run build -- --base=/sbv/

FROM sbvpreview AS manifest
RUN --mount=type=bind,target=/inputs cd /inputs && find modules -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > /tmp/inputs.sha256

# Server-only official SDK + Surqlize, separate from browser dependencies.
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS messagesdk
WORKDIR /sdk
COPY modules/Probata/probata/modules/workbench/message-sdk/package.json modules/Probata/probata/modules/workbench/message-sdk/package-lock.json ./
RUN --mount=type=cache,id=propria-web-npm,target=/root/.npm npm ci --ignore-scripts --no-audit --no-fund
COPY modules/Probata/probata/modules/workbench/message-sdk/ ./
RUN node repair-vendor-declaration.mjs && ./node_modules/.bin/tsc && npm prune --omit=dev --ignore-scripts --no-audit --no-fund

FROM scratch
COPY --from=manifest /tmp/inputs.sha256 /inputs.sha256
COPY --from=sbvpreview /out/sms-preview /usr/local/bin/sms-preview
COPY --from=webbuild /src/modules/workbench/web/dist/ /app/static/
COPY --from=sbvbuild /src/modules/forks/sbv/frontend/dist/ /app/sbv-static/
COPY --from=messagesdk /usr/local/bin/node /usr/local/bin/node
COPY --from=messagesdk /sdk/package.json /app/modules/workbench/message-sdk/package.json
COPY --from=messagesdk /sdk/node_modules/ /app/modules/workbench/message-sdk/node_modules/
COPY --from=messagesdk /sdk/dist/ /app/modules/workbench/message-sdk/dist/
