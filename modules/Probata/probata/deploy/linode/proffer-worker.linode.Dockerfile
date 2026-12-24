ARG PROFFER_WORKER_BASE_IMAGE
ARG PROFFER_WORKER_COMPILED_IMAGE
FROM ${PROFFER_WORKER_COMPILED_IMAGE} AS compiled
FROM ${PROFFER_WORKER_BASE_IMAGE}
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libimage-exiftool-perl && rm -rf /var/lib/apt/lists/*
COPY modules/Probata/probata/requirements.txt /tmp/propria-runtime-requirements.txt
RUN python -m pip install --no-cache-dir --constraint /tmp/propria-runtime-requirements.txt 'surrealdb[pydantic]' openrouter redis==6.4.0
ARG PROFFER_WORKER_COMPILED_IMAGE
LABEL org.propria.compiled-image="${PROFFER_WORKER_COMPILED_IMAGE}"
RUN python -m pip install --no-cache-dir --no-deps \
    'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl' \
    && python -c "import spacy; spacy.load('en_core_web_sm')"
RUN --mount=type=bind,target=/inputs --mount=type=bind,from=compiled,source=/inputs.sha256,target=/tmp/compiled.sha256 cd /inputs && python modules/Probata/probata/deploy/builds/verify.py worker /tmp/compiled.sha256
COPY --from=compiled /usr/local/bin/ /usr/local/bin/
COPY --from=compiled /internal/rag/res/ /internal/rag/res/
COPY modules/Probata/probata/deploy/linode/activity-budget.json /etc/propria/activity-budget.json
COPY modules/Probata/probata/registry/formats.yaml /opt/propria/registry/formats.yaml
COPY modules/Probata/probata/registry/embedding.yaml /app/registry/embedding.yaml
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ /usr/local/lib/python3.12/site-packages/propria_containerkit/
COPY modules/Consignatio/Intake/backend/src/casebible_index/ /usr/local/lib/python3.12/site-packages/casebible_index/
COPY modules/Probata/probata/server/ /app/server/
RUN PYTHONPATH=/app python -m server.pystep --check
USER 10001:10001
WORKDIR /
