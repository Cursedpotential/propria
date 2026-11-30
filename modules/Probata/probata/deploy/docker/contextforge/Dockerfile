# Upstream ContextForge v1.1.0, pinned by digest, with our tailnet, resource-header, payload-cap and body-limit patches.
# Byline: Claude Code · Opus 5.5 · 2026-11-13 (body-limit patch; the stray literal "\n" in the RUN line removed).
# Plugin modes and our own plugins are NOT baked in: they live in the bind-mounted plugin folder
# (plugins/ here, /data/probata/config/contextforge/plugins on ovh-app, /app/plugins/propria in the
# container; PLUGINS_CONFIG_FILE in deploy/contextforge.yaml), so adding one needs a restart only.
FROM ghcr.io/ibm/mcp-context-forge@sha256:7eb21fb9a8070df59435c03c76c40d8c71230c55ba89f884f2482d2cc81cff1c
USER root
COPY patch_allow_tailnet.py patch_resource_header.py resource_identity.py propria_resource_aliases.json patch_privacy_scope.py patch_payload_size.py patch_body_limit.py patch_docstore_picker.py patch_empty_cursor.py /opt/propria-contextforge/
# The declared upstream list (MCPGATEWAY_CATALOG_FILE in deploy/contextforge.yaml); no secrets in it.
COPY mcp-catalog.yml /app/mcp-catalog.yml
RUN /app/.venv/bin/python /opt/propria-contextforge/patch_allow_tailnet.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_resource_header.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_privacy_scope.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_payload_size.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_body_limit.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_docstore_picker.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_empty_cursor.py
USER 10001:10001
