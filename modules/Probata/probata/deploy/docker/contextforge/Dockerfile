# Preserve the deployed 1.0.4 image and dependencies; change only transport guards and plugin modes.
FROM ghcr.io/ibm/mcp-context-forge@sha256:18fb40e1b34a783acd4bbbc84929e41c0465938ebea71e211bd22efb6b9c71e2
USER root
COPY patch_transport.py test_transport.py apply_plugin_modes.py /opt/propria-contextforge/
RUN python /opt/propria-contextforge/test_transport.py /app/mcpgateway/transports/streamablehttp_transport.py /opt/propria-contextforge/patch_transport.py \
    && python /opt/propria-contextforge/patch_transport.py /app/mcpgateway/transports/streamablehttp_transport.py
RUN /app/.venv/bin/python /opt/propria-contextforge/apply_plugin_modes.py /app/plugins/config.yaml
USER 10001:10001
