# Preserve both deployed runtimes byte-for-byte; never rebuild workflow code here.
# Inputs: locally pinned immutable image aliases, supervisor source.
# Outputs: one non-root image for evidence-pipeline and proffer-v1.
# Effects: image layers only. Byline: Codex, GPT-6, 2026-10-20.
ARG PROFFER_IMAGE=local/preserved-proffer:20261020
ARG EVIDENCE_IMAGE=local/preserved-evidence:20261020
FROM ${PROFFER_IMAGE} AS proffer
FROM ${EVIDENCE_IMAGE}
USER root
COPY --from=proffer /usr/local/bin/proffer-worker /usr/local/bin/proffer-worker
COPY --from=proffer /usr/local/bin/derive-sms /usr/local/bin/derive-sms
COPY --from=proffer /usr/local/bin/context-graph /usr/local/bin/context-graph
COPY --from=proffer /usr/local/bin/toolkit-currency-review /usr/local/bin/toolkit-currency-review
COPY --from=proffer /opt/library-validation /opt/library-validation
COPY --from=proffer /usr/lib/python3.11 /usr/lib/python3.11
COPY --from=proffer /usr/bin/python3.11 /usr/bin/python3.11
COPY --from=proffer /usr/lib/x86_64-linux-gnu/libexpat.so.1* /opt/worker-consolidation/proffer-libs/
COPY supervise.py /opt/worker-consolidation/supervise.py
USER 10001:10001
RUN LD_LIBRARY_PATH=/opt/worker-consolidation/proffer-libs /opt/library-validation/venv/bin/python -B /opt/library-validation/project/modules/engine/extraction/libraryvalidation/extractor_bridge.py --check-runtime
ENTRYPOINT []
CMD ["python", "/opt/worker-consolidation/supervise.py"]
