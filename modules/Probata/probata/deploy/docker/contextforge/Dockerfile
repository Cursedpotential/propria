# Upstream ContextForge v1.1.2 (latest release 2026-11-25; upgraded from v1.1.0 2026-12-02, TASK-300), pinned by digest, with our tailnet, resource-header, payload-cap and body-limit patches.
# Byline: Claude Code · Opus 5.5 · 2026-11-13 (body-limit patch; the stray literal "\n" in the RUN line removed).
# Plugin modes and our own plugins are NOT baked in: they live in the bind-mounted plugin folder
# (plugins/ here, /data/probata/config/contextforge/plugins on ovh-app, /app/plugins/propria in the
# container; PLUGINS_CONFIG_FILE in deploy/contextforge.yaml), so adding one needs a restart only.
FROM ghcr.io/ibm/mcp-context-forge@sha256:63eaf2348f4008ba5427dd2e52da7321dcfb4f89b97ddbfef111deb8f6e41ef2
USER root
COPY patch_allow_tailnet.py patch_resource_header.py resource_identity.py propria_resource_aliases.json patch_privacy_scope.py patch_payload_size.py patch_body_limit.py patch_docstore_picker.py patch_think_entrypoints.py patch_empty_cursor.py /opt/propria-contextforge/
# Catalog (MCPGATEWAY_CATALOG_FILE): IBM's built-in /app/mcp-catalog.yml plus our entries from mcp-catalog.yml;
# where one of ours clashes with IBM's, ours gets "-propria" / " (Propria)" (owner 2026-12-02). No secrets in it.
COPY mcp-catalog.yml merge_catalog.py /opt/propria-contextforge/
RUN /app/.venv/bin/python /opt/propria-contextforge/merge_catalog.py /app/mcp-catalog.yml /opt/propria-contextforge/mcp-catalog.yml  && /app/.venv/bin/python /opt/propria-contextforge/patch_allow_tailnet.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_resource_header.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_privacy_scope.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_payload_size.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_body_limit.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_docstore_picker.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_think_entrypoints.py \
 && /app/.venv/bin/python /opt/propria-contextforge/patch_empty_cursor.py
USER 10001:10001
