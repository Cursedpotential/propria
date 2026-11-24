# Keycloak 26.8.2 plus the upstream 26.8 CIMD interoperability fix.
#
# Upstream backport: https://github.com/keycloak/keycloak/pull/55366
# Fix commit:       77a491143b77d0c1658eb7305cd3b4e78b4326e4
# Base release:     https://github.com/keycloak/keycloak/releases/tag/26.8.2

FROM maven:3.9.11-eclipse-temurin-21@sha256:6fdc855a6ed81d288ca7ca37ac6ff5e9308b612485c0801d70b25a858c83d237 AS build

ARG KEYCLOAK_VERSION=26.8.2

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src

RUN git clone --branch "${KEYCLOAK_VERSION}" --depth 1 \
    https://github.com/keycloak/keycloak.git .

COPY keycloak-cimd-unknown-properties.patch /tmp/keycloak-cimd-unknown-properties.patch

RUN git apply --check /tmp/keycloak-cimd-unknown-properties.patch \
    && git apply /tmp/keycloak-cimd-unknown-properties.patch

# Build the official services module and its reactor dependencies. Tests run
# separately against the built image on the VPS devbox; they are not executed
# during image assembly.
RUN ./mvnw -B -pl services -am \
    -DskipTests=true \
    -DskipExamples=true \
    package \
    && test -s "services/target/keycloak-services-${KEYCLOAK_VERSION}.jar" \
    && cp "services/target/keycloak-services-${KEYCLOAK_VERSION}.jar" \
       /tmp/keycloak-services.jar

FROM quay.io/keycloak/keycloak:26.8.2@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3

COPY --from=build --chown=keycloak:keycloak \
    /tmp/keycloak-services.jar \
    /opt/keycloak/lib/lib/main/org.keycloak.keycloak-services-26.8.2.jar

LABEL org.opencontainers.image.title="Propria Keycloak"
LABEL org.opencontainers.image.description="Keycloak 26.8.2 with upstream CIMD unknown-property parser fix"
LABEL org.opencontainers.image.source="https://github.com/Cursedpotential/Propria"
LABEL org.opencontainers.image.version="26.8.2-cimd-77a4911"
LABEL com.mitechconsult.keycloak.upstream-fix="77a491143b77d0c1658eb7305cd3b4e78b4326e4"
