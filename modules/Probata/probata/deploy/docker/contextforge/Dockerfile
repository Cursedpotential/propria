# Upstream ContextForge v1.1.0, pinned by digest, with our plugin modes and tailnet patch applied.
FROM ghcr.io/ibm/mcp-context-forge@sha256:7eb21fb9a8070df59435c03c76c40d8c71230c55ba89f884f2482d2cc81cff1c
USER root
COPY apply_plugin_modes.py tool-names.txt patch_allow_tailnet.py patch_resource_header.py /opt/propria-contextforge/
# The declared upstream list (MCPGATEWAY_CATALOG_FILE in deploy/contextforge.yaml); no secrets in it.
COPY mcp-catalog.yml /app/mcp-catalog.yml
RUN /app/.venv/bin/python /opt/propria-contextforge/apply_plugin_modes.py /app/plugins/config.yaml \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_allow_tailnet.py \n && /app/.venv/bin/python /opt/propria-contextforge/patch_resource_header.py
USER 10001:10001
