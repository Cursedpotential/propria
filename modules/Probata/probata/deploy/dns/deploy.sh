#!/usr/bin/env bash
set -euo pipefail

# CoreDNS Public Deployment Script
# Renders Corefile template with secrets and deploys to Coolify

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"
ENV_FILE="${SCRIPT_DIR}/.env"
TEMPLATE_FILE="${SCRIPT_DIR}/Corefile.template"
OUTPUT_FILE="${SCRIPT_DIR}/Corefile"

# Load environment
if [[ -f "${ENV_FILE}" ]]; then
    set -a
    source "${ENV_FILE}"
    set +a
else
    echo "ERROR: ${ENV_FILE} not found. Copy .env.example to .env and fill in secrets."
    exit 1
fi

# Validate required secrets
if [[ -z "${COREDNS_TSIG_SECRET:-}" || "${COREDNS_TSIG_SECRET}" == "REPLACE_WITH_BASE64_TSIG_SECRET" ]]; then
    echo "ERROR: COREDNS_TSIG_SECRET not set in ${ENV_FILE}"
    echo "Generate with: tsig-keygen acme-updater"
    exit 1
fi

# Validate required domain configuration
if [[ -z "${COREDNS_DOMAIN:-}" ]]; then
    echo "ERROR: COREDNS_DOMAIN not set in ${ENV_FILE}"
    echo "Example: int.mitechconsult.com"
    exit 1
fi

if [[ -z "${COREDNS_ACME_ZONE:-}" ]]; then
    echo "ERROR: COREDNS_ACME_ZONE not set in ${ENV_FILE}"
    echo "Example: _acme-challenge.int.mitechconsult.com"
    exit 1
fi

# Render Corefile template
echo "Rendering Corefile..."
envsubst '${COREDNS_TSIG_SECRET} ${COREDNS_DOMAIN} ${COREDNS_ACME_ZONE}' < "${TEMPLATE_FILE}" > "${OUTPUT_FILE}"
echo "Corefile rendered to ${OUTPUT_FILE}"

# Verify Corefile syntax
echo "Validating Corefile..."
docker run --rm -v "${SCRIPT_DIR}:/config" coredns/coredns:1.12.0 -conf /config/Corefile -validate 2>&1 | head -20

# Deploy via docker-compose
echo "Deploying to Coolify network..."
docker compose -f "${COMPOSE_FILE}" up -d --build

echo "Deployment complete. Verify with:"
echo "  dig @<public-ip> ${COREDNS_ACME_ZONE} NS"
echo "  dig @<public-ip> ${COREDNS_DOMAIN} NS"
echo ""
echo "Test ACME challenge:"
echo "  lego --dns.rfc2136 --dns.rfc2136.server=<public-ip>:53 \\"
echo "       --dns.rfc2136.tsig-key=acme-updater \\"
echo "       --dns.rfc2136.tsig-secret=<secret> \\"
echo "       --dns.rfc2136.zone=${COREDNS_ACME_ZONE} \\"
echo "       --email=\${LETSENCRYPT_EMAIL} \\"
echo "       --domains='*.${COREDNS_DOMAIN}' \\"
echo "       --domains='${COREDNS_DOMAIN}' \\"
echo "       run"