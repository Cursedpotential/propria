FROM svhd/logto@sha256:d5e208ce705cbcf7c79ddba421216eb65413d0b0531aa658fb22a4ba659be983

ARG LOGTO_DCR_ISSUER
ARG LOGTO_DCR_MCP_ORIGIN
ENV PROPRIA_DCR_ISSUER=${LOGTO_DCR_ISSUER} \
    PROPRIA_DCR_MCP_ORIGIN=${LOGTO_DCR_MCP_ORIGIN}

COPY integrate.mjs propria-dcr.ts /etc/logto/propria-dcr/
RUN node propria-dcr/integrate.mjs \
    && cd packages/core \
    && ./node_modules/.bin/tsup --config tsup.propria.config.ts
