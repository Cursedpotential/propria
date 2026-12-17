# Historical OVH 0.3.2 recipe only. Hetzner uses IBM's pinned upstream Dockerfile via build.sh.
FROM registry.access.redhat.com/ubi9/nodejs-22@sha256:d1f88101a85776886e459995eacdd7ebaa97c6e0c80b35c5a07a8a7b938ea9a3 AS bff-build
WORKDIR /opt/app-root/src
COPY --chown=1001:0 oidc.patch /tmp/oidc.patch
RUN git clone --depth 1 --branch v0.3.2 https://github.com/contextforge-org/contextforge-web-ui.git upstream \
 && test "$(git -C upstream rev-parse HEAD)" = 48fa90958f18655ec4a18ecfa3398308f7f69a2d \
 && git -C upstream apply --whitespace=error /tmp/oidc.patch
WORKDIR /opt/app-root/src/upstream/server
RUN npm ci --no-audit --no-fund && npm run build

# Keep the official SPA, production dependencies, user, healthcheck and startup.
FROM ghcr.io/contextforge-org/contextforge-web-ui:0.3.2@sha256:1710facdd8394c26dda1e726d3d4898e178c0ae8305ed3623233718139ad31b1
COPY --from=bff-build --chown=1001:0 /opt/app-root/src/upstream/server/dist /opt/app-root/src/dist
