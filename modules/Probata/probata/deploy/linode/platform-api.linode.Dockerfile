ARG PLATFORM_API_BASE_IMAGE
ARG PLATFORM_API_COMPILED_IMAGE
FROM ${PLATFORM_API_COMPILED_IMAGE} AS compiled
FROM ${PLATFORM_API_BASE_IMAGE}
COPY modules/Probata/probata/requirements.txt /tmp/propria-runtime-requirements.txt
RUN uv pip install --system --no-cache --constraint /tmp/propria-runtime-requirements.txt 'surrealdb[pydantic]' openrouter redis==6.4.0 onnxruntime==1.23.2
ARG PLATFORM_API_COMPILED_IMAGE
LABEL org.propria.compiled-image="${PLATFORM_API_COMPILED_IMAGE}"
RUN --mount=type=bind,target=/inputs --mount=type=bind,from=compiled,source=/inputs.sha256,target=/tmp/compiled.sha256 cd /inputs && python modules/Probata/probata/deploy/builds/verify.py api /tmp/compiled.sha256
COPY --from=compiled /usr/local/bin/ /usr/local/bin/
RUN rm -rf -- /app/static /app/sbv-static /app/modules/workbench/message-sdk
COPY --from=compiled /app/static/ /app/static/
COPY --from=compiled /app/sbv-static/ /app/sbv-static/
COPY --from=compiled /app/modules/workbench/message-sdk/ /app/modules/workbench/message-sdk/
RUN node --version
COPY modules/Probata/probata/deploy/service-port-registry.json /app/deploy/service-port-registry.json
COPY modules/Probata/probata/registry/formats.yaml /app/registry/formats.yaml
COPY modules/Probata/probata/registry/embedding.yaml /app/registry/embedding.yaml
COPY modules/Probata/probata/modules/engine/smsraw/names.json /app/modules/engine/smsraw/names.json
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ /usr/local/lib/python3.12/site-packages/propria_containerkit/
COPY modules/Consignatio/Intake/backend/src/casebible_index/ /usr/local/lib/python3.12/site-packages/casebible_index/
RUN rm -rf -- /app/server
COPY modules/Probata/probata/server/ /app/server/
COPY modules/Probata/probata/modules/ConflictAnalysisApp/src/rules/behaviors.yaml /app/modules/ConflictAnalysisApp/src/rules/behaviors.yaml
COPY modules/Probata/probata/modules/workbench/api/app/ /app/modules/workbench/api/app/
