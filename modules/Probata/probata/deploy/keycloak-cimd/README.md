# Patched Keycloak CIMD image

This image keeps Propria on the deployed Keycloak `26.8.2` release while
applying the upstream 26.8 backport for standards-compliant Client ID Metadata
Document parsing:

- upstream issue: <https://github.com/keycloak/keycloak/issues/51236>
- upstream fix: `3ae27d6573a41facc37d7d697ec158fe53944eaf`
- 26.8 backport: <https://github.com/keycloak/keycloak/pull/55366>
- pinned backport commit: `77a491143b77d0c1658eb7305cd3b4e78b4326e4`

The patch changes only Keycloak's `keycloak-services` JAR. It makes CIMD
metadata parsing ignore unknown properties, as RFC 7591 section 2 requires.
This is needed because real MCP clients publish extension metadata. In
particular, Codex metadata includes properties that unpatched Keycloak 26.8.2
rejects with `Client Metadata fetch failed`.

Build and test this image only on the VPS devbox. The production deployment
must pin the resulting immutable GHCR digest, retain anonymous DCR, and start
Keycloak with `--features=cimd` so clients can use either registration method.

Do not remove this patch merely because a newer tag exists. First verify that
the deployed upstream release contains the backport and passes the real Codex,
ChatGPT, and Claude client metadata probes.
