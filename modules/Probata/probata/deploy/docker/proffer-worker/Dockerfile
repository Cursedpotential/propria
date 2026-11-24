# Toolchain pinned to match modules/engine/go.mod (`go 1.26.6`).
FROM golang:1.26-bookworm AS builder

# Bound compiler/test work to one package and two threads on the original server.
# Inputs: engine and SBV fork source; outputs: tested binaries. Effects: image build only.
# Byline: Codex · GPT-6.1-sol · 2026-10-08.
ENV GOMAXPROCS=2 GOMEMLIMIT=2048MiB GOFLAGS=-p=1 AI_WORKPRODUCT_TEST_ROOT=/tmp/to_be_deleted

# Modules download at build time, pinned by go.sum (engine vendor/ dropped 2026-11-12, owner).
# github.com/lowcarbdev/sbv resolves through go.mod `replace => ../forks/sbv`, so the fork
# is copied beside the engine. Build context is the repo root (deploy/proffer-worker.yaml `context: ../../..`).
# Byline: Claude Code · Opus 5.5 · 2026-11-12
WORKDIR /src/modules/Probata/probata/modules/engine
COPY modules/Probata/probata/modules/forks/sbv/ /src/modules/Probata/probata/modules/forks/sbv/
COPY modules/Probata/probata/modules/engine/ ./
# Preserve repository-relative inputs for the existing focused contract tests.
# Inputs: tracked deployment, parser, schema and fixture files. Outputs: test-only builder files.
# Effects: build context copy only; final image does not inherit these files.
# Byline: Codex · GPT-6.1-sol · 2026-10-08.
COPY modules/Probata/probata/deploy/proffer-worker.yaml /src/modules/Probata/probata/deploy/proffer-worker.yaml
COPY modules/Probata/probata/deploy/docker/proffer-worker/Dockerfile /src/modules/Probata/probata/deploy/docker/proffer-worker/Dockerfile
COPY modules/Probata/probata/deploy/docker/proffer-worker/supervisord.conf /src/modules/Probata/probata/deploy/docker/proffer-worker/supervisord.conf
COPY modules/Probata/probata/server/__init__.py /src/modules/Probata/probata/server/__init__.py
# The Python step table, which profferworker's TestPythonStepTablesMatch checks against the Go step tables (pymove).
COPY modules/Probata/probata/server/pystep.py /src/modules/Probata/probata/server/pystep.py
COPY modules/Probata/probata/server/tools/__init__.py modules/Probata/probata/server/tools/registry.py /src/modules/Probata/probata/server/tools/
COPY modules/Probata/probata/server/tools/extractors/__init__.py modules/Probata/probata/server/tools/extractors/extract_text.py /src/modules/Probata/probata/server/tools/extractors/
COPY modules/Probata/probata/server/tools/extractors/html_text/__init__.py modules/Probata/probata/server/tools/extractors/html_text/_common.py modules/Probata/probata/server/tools/extractors/html_text/_ranks.py modules/Probata/probata/server/tools/extractors/html_text/lxml_html.py /src/modules/Probata/probata/server/tools/extractors/html_text/
COPY modules/Probata/probata/sql/bootstrap/schema_snapshot_20260907.sql /src/modules/Probata/probata/sql/bootstrap/schema_snapshot_20260907.sql
COPY modules/Probata/probata/server/analysis/native_semantica.py modules/Probata/probata/server/analysis/native_semantica_result.py /src/modules/Probata/probata/server/analysis/
COPY modules/Probata/probata/tests/fixtures/probata_mixed_demo/imessage-thread.txt /src/modules/Probata/probata/tests/fixtures/probata_mixed_demo/imessage-thread.txt
COPY modules/Consignatio/casebible/catalog_reconcile/toolkit_recovery_catalog_20261004.sql /src/modules/Consignatio/casebible/catalog_reconcile/toolkit_recovery_catalog_20261004.sql
COPY modules/Probata/probata/sql/bootstrap/toolkit_working_catalog_20261005.sql /src/modules/Probata/probata/sql/bootstrap/toolkit_working_catalog_20261005.sql
# One focused test invocation shares the existing CGO/fts5 build runtime.
RUN --mount=type=cache,id=propria-proffer-go,target=/root/.cache/go-build --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go test -tags fts5 ./superindex ./profferworker
# Check only the existing AI context packaging Activities without broad activity tests.
RUN --mount=type=cache,id=propria-proffer-go,target=/root/.cache/go-build --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go test -tags fts5 ./activities -run '^TestAIContextPackage' -count=1
RUN --mount=type=cache,id=propria-proffer-go,target=/root/.cache/go-build --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go build \
    -tags fts5 \
    -trimpath \
    -ldflags="-s -w" \
    -o /out/proffer-worker \
    ./cmd/proffer-worker
RUN --mount=type=cache,id=propria-proffer-go,target=/root/.cache/go-build --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" \
    -o /out/derive-sms ./cmd/derive-sms
# Byline: Codex, 2026-10-04. Protected operator CLI shares this image's actual parser runtime.
RUN --mount=type=cache,id=propria-proffer-go,target=/root/.cache/go-build --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" \
    -o /out/toolkit-currency-review ./cmd/toolkit-currency-review
# Canonical graph schema emission and bounded operator operations use the same image.
RUN --mount=type=cache,id=propria-proffer-go,target=/root/.cache/go-build --mount=type=cache,id=propria-gomod,target=/go/pkg/mod CGO_ENABLED=1 go build -tags fts5 -trimpath -ldflags="-s -w" \
    -o /out/context-graph ./cmd/context-graph

# Platform worker (owner 2026-11-05 23:22 EST: one worker container for the platform's Temporal workers;
# the Superindex worker stays its own container). This stage carries the Go proffer-worker (task queue
# proffer-desktop-v1) and the Python platform worker (server.temporal.worker, task queue evidence-pipeline),
# run as two processes by supervisord, which restarts each one on its own (deploy/docker/proffer-worker/
# supervisord.conf). The Python layers are the former deploy/docker/temporal-worker/Dockerfile.
# Byline: Codex · GPT-6.1 · 2026-10-04 (library validation runtime); Claude Code · Opus 5.5 · 2026-11-05 (platform worker)
FROM python:3.12-slim-bookworm

# Debian's python3 (3.11) keeps the library-validation venv exactly as before; the worker uses /usr/local/bin/python.
RUN apt-get update \
    && apt-get install --no-install-recommends -y ca-certificates tzdata python3 python3-venv libmagic1 \
    && rm -rf /var/lib/apt/lists/* \
    && /usr/bin/python3 -m venv --copies /opt/library-validation/venv \
    && groupadd --system --gid 10001 platform \
    && useradd --system --uid 10001 --gid platform --home-dir /nonexistent --shell /usr/sbin/nologin platform \
    && install -d -o platform -g platform -m 0750 \
       /data/proffer/source-objects \
       /data/proffer/parser-bundles \
       /data/proffer/normalized-bundles \
       /data/proffer/inventory-manifests \
       /data/proffer/derive-scratch

# --- Python platform worker (was deploy/docker/temporal-worker/Dockerfile) ---
WORKDIR /app
COPY modules/Probata/probata/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir temporalio supervisor==4.3.0 "setuptools<81"
COPY modules/Probata/probata/requirements-html-tools.txt ./
RUN pip install --no-cache-dir -r requirements-html-tools.txt
COPY modules/Probata/probata/requirements-extractors.txt ./
RUN pip install --no-cache-dir -r requirements-extractors.txt
# Chonkie's Neural chunker on distilbert, CPU torch, the pinned model baked in and loaded offline.
COPY modules/Probata/probata/deploy/docker/temporal-worker/requirements-chunking.txt ./requirements-chunking.txt
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-chunking.txt
ENV HF_HOME=/opt/hf-cache
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('mirth/chonky_distilbert_base_uncased_1', revision='01d8aae08726368a1b1645de2a7086610f2e86a5')" \
    && mkdir -p /opt/hf-cache/hub/models--mirth--chonky_distilbert_base_uncased_1/refs \
    && printf '%s' 01d8aae08726368a1b1645de2a7086610f2e86a5 > /opt/hf-cache/hub/models--mirth--chonky_distilbert_base_uncased_1/refs/main \
    && chmod -R a+rX /opt/hf-cache
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
COPY modules/Probata/probata/requirements-discovery.txt ./
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-discovery.txt
# Intake (casebible_index): the code of the package processing and container placement Python steps, which the Go
# worker runs as capped child processes (`python -m server.pystep <step>`, engine/steprunner; one engine, owner
# 2026-11-16 09:32). Installed as a library, exactly as the Platform API image does: --no-deps because its third-party
# imports are pinned in requirements.txt above, and surrealfs from the commit Intake pins (its own surrealdb==3.0.0b8
# pin is overridden by the platform's 3.0.0b10, as in Intake's uv.lock). Container Studio's propria_containerkit
# (path rules the archive step imports; its one dependency, PyYAML, is in requirements.txt) is installed the same way.
# Kept before the neural-stack check below so that check still sees the last install. Claude Code · Opus 5.5 · 2026-11-16.
COPY modules/Consignatio/Intake/backend/pyproject.toml modules/Consignatio/Intake/backend/README.md /opt/intake/
COPY modules/Consignatio/Intake/backend/src /opt/intake/src
COPY modules/Consignatio/ContainerStudio/pyproject.toml /opt/containerstudio/pyproject.toml
COPY modules/Consignatio/ContainerStudio/src /opt/containerstudio/src
RUN pip install --no-cache-dir --no-deps /opt/intake /opt/containerstudio \
        "surrealfs @ https://github.com/surrealdb/surrealfs/archive/0b031af1d26248117a9776d37e0702f33fb61684.tar.gz"
# Check the neural stack AFTER the last pip install of this stage, so it checks what ships: the discovery install used
# to downgrade transformers below the chunking pins after an earlier check had passed (found by E1 S6, 2026-11-16).
# The check fails the build when an installed version differs from requirements-chunking.txt or the model cannot chunk.
# Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S6)
RUN python -c "import importlib.metadata as m, re; pins = dict(re.findall(r'^([A-Za-z0-9_.-]+)==(\S+)', open('requirements-chunking.txt').read(), re.M)); bad = {n: (v, m.version(n)) for n, v in pins.items() if m.version(n) != v}; assert not bad, f'neural stack drifted from requirements-chunking.txt: {bad}'; import chonkie; c = chonkie.NeuralChunker(model='mirth/chonky_distilbert_base_uncased_1', min_characters_per_chunk=1); print('neural chunker ok,', len(c.chunk('see you at six sounds good did you eat yes thanks')), 'chunk(s)', pins)"
COPY modules/Probata/probata/server/ ./server/
COPY modules/Probata/probata/registry/embedding.yaml ./registry/embedding.yaml
# The copy-quality policy (which copies stay out; Matt 2026-11-24 16:05), read by propria_containerkit.quality.
COPY modules/Probata/probata/registry/copy_quality.yaml ./registry/copy_quality.yaml
ENV COPY_QUALITY_REGISTRY_FILE=/app/registry/copy_quality.yaml
COPY modules/Probata/probata/scripts/ ./scripts/
# The one writer of Unity's casevault.index.files and its Delta writer, for the upload workflow's prefix refresh
# (unity_files_refresh_upload_step reads UNITY_REFRESH_TOOLS_DIR, default this folder). Claude Code · Opus 5.5 ·
# 2026-11-23 (task upload).
COPY modules/Consignatio/casebible/tools/unity_files_refresh_b2.py modules/Consignatio/casebible/tools/delta_stream_write.py modules/Consignatio/casebible/tools/copy_quality.py modules/Consignatio/casebible/tools/unity_index_port.py /opt/casebible-tools/
COPY modules/Probata/probata/sql/ ./sql/
# Fail the build if the worker module or its Activity imports are broken (no Temporal connection is opened).
RUN PYTHONPATH=/app python -c "import server.temporal.worker"
# Fail the build if any Python step the Go worker runs cannot be imported or carries the wrong Activity name, or if
# prlimit (which caps each step child's memory) is missing (pymove, 2026-11-16).
RUN PYTHONPATH=/app python -m server.pystep --check && prlimit --version

# --- Go proffer-worker and its library-validation runtime ---
COPY modules/Probata/probata/modules/engine/extraction/libraryvalidation/runtime/requirements.txt /opt/library-validation/requirements.txt
RUN /opt/library-validation/venv/bin/python -m pip install --no-cache-dir --only-binary=:all: --no-deps \
    -r /opt/library-validation/requirements.txt
COPY modules/Probata/probata/server/__init__.py /opt/library-validation/project/server/__init__.py
COPY modules/Probata/probata/server/tools/__init__.py modules/Probata/probata/server/tools/registry.py /opt/library-validation/project/server/tools/
COPY modules/Probata/probata/server/tools/extractors/__init__.py modules/Probata/probata/server/tools/extractors/extract_text.py /opt/library-validation/project/server/tools/extractors/
COPY modules/Probata/probata/server/tools/extractors/html_text/__init__.py modules/Probata/probata/server/tools/extractors/html_text/_common.py modules/Probata/probata/server/tools/extractors/html_text/_ranks.py modules/Probata/probata/server/tools/extractors/html_text/lxml_html.py /opt/library-validation/project/server/tools/extractors/html_text/
COPY modules/Probata/probata/modules/engine/extraction/libraryvalidation/extractor_bridge.py /opt/library-validation/project/modules/engine/extraction/libraryvalidation/extractor_bridge.py
RUN install -d -o 10001 -g 10001 -m 0700 /data/proffer/library-validation

COPY --from=builder /out/proffer-worker /usr/local/bin/proffer-worker
# derive-sms (2026-09-20): SBV streams a large SMS XML into per-thread NDJSON + media beside the source.
COPY --from=builder /out/derive-sms /usr/local/bin/derive-sms
COPY --from=builder /out/toolkit-currency-review /usr/local/bin/toolkit-currency-review
COPY --from=builder /out/context-graph /usr/local/bin/context-graph
COPY modules/Probata/probata/deploy/docker/proffer-worker/supervisord.conf /etc/platform-worker/supervisord.conf
# The format registry the Go worker reads at start (E1 §2g; FORMAT_REGISTRY_FILE). The tracked file is the one
# source; this is the image's copy of it. Byline: Claude Code · Opus 5.5 · 2026-11-16.
COPY modules/Probata/probata/registry/formats.yaml /opt/propria/registry/formats.yaml
COPY modules/Probata/probata/registry/schemas/ /opt/propria/registry/schemas/
# Fail the build if supervisord cannot parse the two-process config (both programs, per-child autorestart).
RUN TEMPORAL_HOST_PORT=x ANALYSIS_GRAPH_MATTER_ID=x python -c "from supervisor.options import ServerOptions; o = ServerOptions(); o.configfile = '/etc/platform-worker/supervisord.conf'; o.process_config(do_usage=False); names = sorted(p.name for g in o.process_group_configs for p in g.process_configs); assert names == ['platform-python', 'proffer-go'], names; print('supervisord config ok', names)"

USER 10001:10001
ENV SOURCE_OBJECT_DIR=/data/proffer/source-objects \
    PARSER_BUNDLE_DIR=/data/proffer/parser-bundles \
    NORMALIZED_BUNDLE_DIR=/data/proffer/normalized-bundles \
    INVENTORY_MANIFEST_DIR=/data/proffer/inventory-manifests \
    TOOLKIT_VALIDATION_PYTHON=/opt/library-validation/venv/bin/python \
    TOOLKIT_VALIDATION_PROJECT_ROOT=/opt/library-validation/project \
    TOOLKIT_VALIDATION_BRIDGE_FILE=/opt/library-validation/project/modules/engine/extraction/libraryvalidation/extractor_bridge.py \
    TOOLKIT_VALIDATION_SCRATCH_ROOT=/data/proffer/library-validation \
    FORMAT_REGISTRY_FILE=/opt/propria/registry/formats.yaml

# Fail the image build if the non-root runtime cannot import the pinned existing parsers.
RUN PYTHONPATH=/opt/library-validation/project /opt/library-validation/venv/bin/python -B \
    /opt/library-validation/project/modules/engine/extraction/libraryvalidation/extractor_bridge.py --check-runtime

WORKDIR /
ENTRYPOINT ["supervisord", "-n", "-c", "/etc/platform-worker/supervisord.conf"]
