# =============================================================================
# brain — the INITE Brain backend as its own image (owner 2026-11-11 13:11: ovh-files, own Coolify app)
# =============================================================================
# BUILD CONTEXT = modules/Probata/probata (the Coolify app's base directory), the same context the
# tool-runtime image uses, so the COPY paths below match deploy/docker/tool-runtime/Dockerfile:46-61.
#
# The build and production stages are the tool-runtime image's brain-build / brain-production stages,
# unchanged. The final stage carries Python only for the launcher (brain_start.py), which validates the
# settings, reads the mounted secret files in memory, drops from root to the `brain` user and execs node.
#
# Byline: Claude Code · Opus 5.5 · 2026-11-11
# =============================================================================

# Full upstream Brain backend, compiled with Node 24 on Debian Bookworm.
# Official library/node manifest verified 2026-10-30; Bookworm matches the final glibc.
FROM node:24-bookworm-slim@sha256:55fb5f5a527ea2c5c4a95f963e48ef90aa38c7b346054fdc8ee9957a2b55d205 AS brain-build
WORKDIR /opt/brain
COPY modules/forks/inite-brain/package.json modules/forks/inite-brain/pnpm-lock.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile
COPY modules/forks/inite-brain/tsconfig.json modules/forks/inite-brain/nest-cli.json ./
COPY modules/forks/inite-brain/src ./src
RUN pnpm build

FROM node:24-bookworm-slim@sha256:55fb5f5a527ea2c5c4a95f963e48ef90aa38c7b346054fdc8ee9957a2b55d205 AS brain-production
WORKDIR /opt/brain
COPY modules/forks/inite-brain/package.json modules/forks/inite-brain/pnpm-lock.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile --prod
COPY --from=brain-build /opt/brain/dist ./dist
COPY modules/forks/inite-brain/packs ./packs
# The generated OpenAPI document (pnpm openapi:build) travels with the image for agents and ContextForge.
COPY modules/forks/inite-brain/docs/openapi.json ./docs/openapi.json

FROM python:3.12-slim-bookworm@sha256:782412e85d0f0984994c290652577d4018aff08145c85b262bb63dc0c7522254
COPY --from=brain-production /usr/local/bin/node /usr/local/bin/node
COPY --from=brain-production /opt/brain /opt/brain
RUN groupadd --gid 1001 brain && useradd --uid 1001 --gid brain --home-dir /opt/brain brain \
    && mkdir -p /opt/brain/.cache \
    && chown -R brain:brain /opt/brain/.cache
COPY deploy/docker/tool-runtime/brain_start.py deploy/docker/tool-runtime/brain_health.py /opt/tools/
WORKDIR /opt/brain
EXPOSE 8091
# Starts as root only long enough to read the 0600 secret files; brain_start.py drops to uid 1001 before exec.
CMD ["python", "/opt/tools/brain_start.py"]
