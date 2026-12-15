FROM node:22-alpine AS webbuild
ENV NODE_OPTIONS=--max-old-space-size=1024
WORKDIR /src/modules/workbench/web
COPY modules/Probata/probata/modules/workbench/web/package.json modules/Probata/probata/modules/workbench/web/package-lock.json ./
RUN --mount=type=cache,id=propria-linode-web-npm,target=/root/.npm npm ci --no-audit --no-fund
COPY modules/Probata/probata/modules/workbench/web/ ./
COPY modules/Probata/probata/modules/forks/timesketch/timesketch/frontend-v3/src/components/Explore/explore-histogram.ts /src/modules/forks/timesketch/timesketch/frontend-v3/src/components/Explore/explore-histogram.ts
RUN npm run build

# Last healthy Linode release 0b15deedd8. Keep this input separate from the Compose output tag.
FROM platform-api:linode-coolify@sha256:d7402b47e51a03854a2067009be4772b41b80ec421fc94447ecdfc6c6da47e14
COPY modules/Probata/probata/requirements.txt /tmp/propria-runtime-requirements.txt
RUN uv pip install --system --no-cache --constraint /tmp/propria-runtime-requirements.txt 'surrealdb[pydantic]'
COPY --from=webbuild /src/modules/workbench/web/dist/ /app/static/
COPY modules/Probata/probata/registry/formats.yaml /app/registry/formats.yaml
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ /usr/local/lib/python3.12/site-packages/propria_containerkit/
COPY modules/Consignatio/Intake/backend/src/casebible_index/ /usr/local/lib/python3.12/site-packages/casebible_index/
COPY modules/Probata/probata/server/ /app/server/
COPY modules/Probata/probata/modules/workbench/api/app/ /app/modules/workbench/api/app/
