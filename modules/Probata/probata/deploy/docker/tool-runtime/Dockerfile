# =============================================================================
# tool-runtime — one container hosting Probata's executable tool capabilities
# =============================================================================
# Hosts, under supervisord:
#   - SBV (SMS Backup & Restore viewer/extractor) — built from source in this
#     image from modules/forks/sbv (the fork lives in the monorepo), carrying our
#     H1/H2/H3 custody hooks and the Intake reader. REST API + GUI :8085.
#   - tools-facade (FastAPI, :8090) — one HTTP/MCP surface over the ported
#     parsers/extractors (chat exports, messaging, location, pdf/unstructured)
# Media conversion deps (HEIC/3GP/AMR) come from ffmpeg + libheif.
#
# BUILD CONTEXT = the REPOSITORY ROOT.
#
# Corrected 2026-09-05. The previous note claimed the context was `deploy/`,
# because the compose spec resolves a relative `context:` against the compose
# file's directory. Coolify does NOT run compose that way: its deployment log
# shows `docker compose --project-directory <repo root> -f <repo root>/deploy/
# tool-runtime.yaml build`, so `context: .` is the repo root. The file was
# also internally inconsistent — it mixed `COPY docker/tools/...` (deploy/
# context) with `COPY server/...` (repo-root context), and no single context
# satisfied both. Every COPY below is now repo-root-relative, matching the
# working reference deploy/proffer-worker.yaml.
#   deploy/docker/tool-runtime/...   this dir's facade + supervisord
#   server/                   the platform server package
# =============================================================================

# Full upstream Brain backend, compiled with Node 24 on Debian Bookworm.
# Official library/node manifest verified 2026-10-30; Bookworm matches final glibc.
FROM node:24-bookworm-slim@sha256:55fb5f5a527ea2c5c4a95f963e48ef90aa38c7b346054fdc8ee9957a2b55d205 AS brain-build
WORKDIR /opt/brain
COPY modules/forks/inite-brain/package.json modules/forks/inite-brain/pnpm-lock.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile
COPY modules/forks/inite-brain/tsconfig.json modules/forks/inite-brain/nest-cli.json ./
COPY modules/forks/inite-brain/src ./src
RUN pnpm build

# -----------------------------------------------------------------------------
# SBV, built from modules/forks/sbv (Matt 2026-11-23: "Build in Coolify"). The old
# ghcr.io/cursedpotential/sbv-forensic image came from a standalone repo last pushed
# 2026-09-21; the fork has lived in the monorepo since, where that CI never runs.
# Same final layout as that image (alpine:3, /app/sbv, /app/frontend/dist, musl
# libs in /usr/lib), so the final-stage COPYs are unchanged.
# Memory: this box (ovh-app) is 4 CPU / 8 GB. Measured on the devbox 2026-11-23:
# cold Go build ~490 MB peak / ~95 s, frontend npm ci + vite ~430 MB / ~16 s. The
# two SBV stages wait for brain-build and then for each other (the marker COPYs),
# so the three heavy builds never run at once beside the live services.
# HEIC transcode stays DISABLED (no `heic` tag; see restore-heic TODO in
# docs/COORDINATION.md); HEIC bytes are still ingested and custody-hashed.
# Claude Code · Opus 5.5 · 2026-11-23.
# -----------------------------------------------------------------------------
FROM golang:1.25-alpine@sha256:1ae0735f00daffa3aaf1363a5184c0d2dc55c78e3db4ec70241cdac97bf84b59 AS sbv-backend
COPY --from=brain-build /opt/brain/package.json /tmp/after-brain-build.json
RUN apk add --no-cache gcc g++ musl-dev
WORKDIR /app
COPY modules/forks/sbv/go.mod modules/forks/sbv/go.sum ./
RUN go mod download
COPY modules/forks/sbv/main.go ./
COPY modules/forks/sbv/internal/ internal/
COPY modules/forks/sbv/pkg/ pkg/
RUN CGO_ENABLED=1 go build -p 2 -tags fts5 -o sbv .

FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS sbv-frontend
COPY --from=sbv-backend /app/go.mod /tmp/after-sbv-backend.mod
WORKDIR /app/frontend
COPY modules/forks/sbv/frontend/package.json modules/forks/sbv/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY modules/forks/sbv/frontend/ ./
ENV VITE_API_URL=/api
RUN npm run build

FROM alpine:3@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS sbv
RUN apk add --no-cache ca-certificates wget ffmpeg libheif
WORKDIR /app
COPY --from=sbv-backend /app/sbv ./sbv
COPY --from=sbv-frontend /app/frontend/dist ./frontend/dist
RUN echo '{"version":"monorepo"}' > /app/version.json

FROM node:24-bookworm-slim@sha256:55fb5f5a527ea2c5c4a95f963e48ef90aa38c7b346054fdc8ee9957a2b55d205 AS brain-production
WORKDIR /opt/brain
COPY modules/forks/inite-brain/package.json modules/forks/inite-brain/pnpm-lock.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile --prod
COPY --from=brain-build /opt/brain/dist ./dist
COPY modules/forks/inite-brain/packs ./packs

# -----------------------------------------------------------------------------
# Final image: python facade + the SBV binary/assets lifted from the sbv stage.
# The SBV binary is musl-linked (Alpine), so we also carry the musl loader and
# Alpine's shared libs (libheif & friends); supervisord runs it with
# LD_LIBRARY_PATH=/opt/sbv-libs. (These three COPYs are unchanged from the
# ghcr-image version — only the SBV *source* changed, not this layout.)
# -----------------------------------------------------------------------------
FROM python:3.12-slim-bookworm@sha256:782412e85d0f0984994c290652577d4018aff08145c85b262bb63dc0c7522254
ARG POPPLER_UTILS_VERSION=22.12.0-2+deb12u3
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg libheif1 libmagic1 libstdc++6 libgomp1 supervisor curl \
        poppler-utils=${POPPLER_UTILS_VERSION} tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY --from=brain-production /usr/local/bin/node /usr/local/bin/node
COPY --from=brain-production /opt/brain /opt/brain
RUN groupadd --gid 1001 brain && useradd --uid 1001 --gid brain --home-dir /opt/brain brain \
    && mkdir -p /opt/brain/.cache \
    && chown -R brain:brain /opt/brain/.cache
COPY deploy/docker/tool-runtime/brain_start.py deploy/docker/tool-runtime/brain_health.py /opt/tools/
COPY --from=sbv /app /opt/sbv
COPY --from=sbv /lib/ld-musl-x86_64.so.1 /lib/ld-musl-x86_64.so.1
COPY --from=sbv /usr/lib /opt/sbv-libs

# tools facade (parsers/extractors API) — registry-backed. The `server` package
# is BAKED IN at build (COPY server/ below), NOT bind-mounted: Coolify does not
# honor relative bind mounts, and the runtime app rebuilds this image from its
# scoped watch paths, so a self-contained image is strictly better than a runtime
# mount. facade.py imports `server.tools.registry` + `load_builtin_tools()`,
# which resolves from the baked /opt/tools/server tree.
# pydantic = NormalizedRecord schema dep for the parser tools. Repair and
# extraction dependencies are pinned to the repository lock/requirements
# versions rather than installing the whole application dependency graph. That
# keeps this capability image small and prevents an optional local model stack
# from arriving through an unrelated extra.
WORKDIR /opt/tools
COPY deploy/docker/tool-runtime/tools/ /opt/tools/
# The whole server tree: server.tools.registry pulls in server.contracts.records
# (the NormalizedRecord schema, ADR-0035) + server.tools/parsers/* +
# server.tools._sbv_client + server.vendored.chatminer transitively.
# All lightweight; heavy modules (api/workflows/core) are never imported by
# load_builtin_tools. Optional repair imports remain function-local, but every
# engine advertised by this production image must be present.
COPY server/ /opt/tools/server/
RUN pip install --no-cache-dir \
        fastapi uvicorn python-multipart pydantic httpx==0.28.1 \
        mcp==2.2.0 \
        beautifulsoup4==4.15.0 \
        charset-normalizer==3.4.9 \
        chonkie==1.7.0 \
        chonkie-core==0.10.2 \
        clevercsv==0.8.5 \
        ijson==3.5.1 \
        json-repair==0.62.0 \
        lxml==6.1.1 \
        pdf2image==1.17.0 \
        pdfplumber==0.11.10 \
        pikepdf==10.11.0 \
        pillow==12.3.0 \
        pypdf==6.15.0 \
        pytesseract==0.3.13 \
    && python -c "from server.tools.repair.engines import manifest; expected={'xml','html','json','ndjson','csv','pdf','image'}; rows=manifest(); ready={row['format'] for row in rows if row['ready']}; missing=sorted(expected-ready); assert not missing, f'repair engines unavailable: {missing}; manifest={rows}'" \
    && python -c "import pikepdf; assert pikepdf.__version__" \
    && command -v tesseract >/dev/null \
    && command -v pdftoppm >/dev/null \
    && python -c "from server.tools.engine_profiles import inspect_poppler; result=inspect_poppler({'expected_profile_id':'poppler-linux-amd64','expected_package_version':'${POPPLER_UTILS_VERSION}'}); assert result['ready'], result"

# HTML text-extraction tools (html.docling, html.unstructured, html.markitdown, html.html2text, html.selectolax; the
# beautifulsoup4 and lxml tools use the pins above) and the model-free Chonkie chunkers (chunking.chonkie-*, pinned
# above). Every pin is exact in requirements-html-tools.txt, shared with the temporal-worker image. docling-slim with
# its convert-core and format-html extras is Docling's HTML backend WITHOUT torch, transformers, OCR or layout
# models, so this adds no local model stack; libmagic1 (installed above) is the system library unstructured loads.
# The neural Chonkie chunkers (neural_distilbert, neural_modernbert) need a transformer model and stay out of this
# image; the build fails if any library a registered tool needs is missing, so a tool in GET /tools is a tool that runs.
# Byline: Claude Code · Sonnet 5.5 · 2026-10-02
COPY requirements-html-tools.txt /tmp/requirements-html-tools.txt
COPY registry/embedding.yaml ./registry/embedding.yaml
RUN pip install --no-cache-dir -r /tmp/requirements-html-tools.txt \
    && python -c "import docling, unstructured, markitdown, html2text, selectolax, bs4, lxml, chonkie, json_repair" \
    && python -c "from server.tools.registry import load_builtin_tools, registry; load_builtin_tools(); ids={t.id for t in registry.all()}; need={'html.docling','html.unstructured','html.markitdown','html.html2text','html.beautifulsoup4','html.lxml','html.selectolax','chunking.chonkie-token','chunking.chonkie-fast','chunking.chonkie-sentence','chunking.chonkie-recursive','repair.json-repair'}; missing=sorted(need-ids); assert not missing, missing; page='/tmp/probe.html'; open(page,'w',encoding='utf-8').write('<html><body><p>probe</p></body></html>'); failed=[i for i in sorted(need) if i.startswith('html.') and 'probe' not in registry.get(i).run({'path':page})['text']]; assert not failed, failed; r=registry.get('chunking.chonkie-fast').run({'lines':['a','b','c']}); assert r['spans'], r"

COPY deploy/docker/tool-runtime/supervisord.conf /etc/supervisor/conf.d/tool-runtime.conf
EXPOSE 8085 8090
CMD ["supervisord", "-n", "-c", "/etc/supervisor/supervisord.conf"]

# Byline amendment: Codex · GPT-5 · 2026-09-12 (`platform-tools` -> `tool-runtime`)
# Byline amendment: Claude Code · Sonnet 5.5 · 2026-10-02 (HTML text tools, Chonkie chunkers, libmagic1; build-time run of each)
# Byline amendment: Claude Code · Opus 5.5 · 2026-09-28 (mcp==2.2.0 for the single `atomic_tools`
# MCP surface at /mcp; mcp 2.x renamed FastMCP to MCPServer, so the pin is exact)
