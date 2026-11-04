# ContextForge documentation site, pinned to the deployed gateway version (v1.1.0), served as static HTML on port 8000.
# Byline: Claude Code · Fable 5.1 · 2026-11-04 (owner request 09:51: the official docs, at our version, behind Traefik).
#
# Stage 1 builds the IBM mkdocs site from the v1.1.0 tag; stage 2 serves the result with nginx. No runtime data, no bind mount.
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git clone --depth 1 --branch v1.1.0 https://github.com/IBM/mcp-context-forge.git .
WORKDIR /src/docs
RUN pip install --no-cache-dir -r requirements.txt && mkdocs build --site-dir /site

FROM nginx:1.27-alpine
COPY --from=build /site /usr/share/nginx/html
RUN printf 'server {\n  listen 8000;\n  root /usr/share/nginx/html;\n  index index.html;\n  location / { try_files $uri $uri/ $uri/index.html =404; }\n}\n' > /etc/nginx/conf.d/default.conf
EXPOSE 8000
