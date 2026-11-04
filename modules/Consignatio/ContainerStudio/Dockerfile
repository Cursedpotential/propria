# Container Studio, hosted: the FastAPI Unit API plus the built TanStack UI from one process (owner, 2026-11-04:
# "deploy the Container Studio"). Built by Coolify from this module folder; compose: deploy/container-studio.yaml.
# The package is installed editable from /app so api.py finds the UI at /app/web/dist (it looks two levels up).
FROM node:22-bookworm-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ src/
COPY schemas/ schemas/
COPY examples/ examples/
RUN pip install -e '.[surreal,ui,s3,pg,analytics]'
COPY --from=web /app/web/dist /app/web/dist
EXPOSE 8766
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8766/api/health', timeout=4)" || exit 1
# --allow-remote: the container binds all interfaces, but compose publishes it only on the ovh-files tailnet address.
CMD ["container-studio", "serve", "--host", "0.0.0.0", "--port", "8766", "--allow-remote"]
