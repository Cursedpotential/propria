#!/usr/bin/env bash
set -euo pipefail

# Technitium DNS Migration Script
# Migrates CoreDNS zone data to Technitium, runs both in parallel for verification,
# then cuts over to Technitium on production ports.
#
# Usage: ./migrate-technitium.sh [stage]
#   stage: setup | import | verify | cutover | rollback

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"
ENV_FILE="${SCRIPT_DIR}/.env"

# ── Helpers ────────────────────────────────────────────────────────────────
log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }

require_env() {
  if [[ ! -f "${ENV_FILE}" ]]; then
    log "ERROR: ${ENV_FILE} not found. Copy .env.example to .env and fill in secrets."
    exit 1
  fi
  # shellcheck disable=SC1090
  set -a; source "${ENV_FILE}"; set +a
  : "${COREDNS_DOMAIN:?Set COREDNS_DOMAIN in runtime configuration}"
  : "${COREDNS_ACME_ZONE:?Set COREDNS_ACME_ZONE in runtime configuration}"
  : "${TECH_HOST:?Set TECH_HOST}"
  : "${TECH_PORT:?Set TECH_PORT}"
  : "${TECH_DNS_PORT:?Set TECH_DNS_PORT}"
  : "${TECH_DOT_PORT:?Set TECH_DOT_PORT}"
  : "${CORE_DNS_HOST:?Set CORE_DNS_HOST}"
  : "${CORE_DNS_PORT:?Set CORE_DNS_PORT}"
  : "${CORE_DOT_PORT:?Set CORE_DOT_PORT}"
  : "${TECH_PROD_HTTP_PORT:?Set TECH_PROD_HTTP_PORT}"
  : "${DNS_NETWORK:?Set DNS_NETWORK}"
  : "${TECH_CONTAINER_HOST:?Set TECH_CONTAINER_HOST for the container healthcheck}"
  INT_DOMAIN="$COREDNS_DOMAIN"
  ZONE_FILE="${SCRIPT_DIR}/${INT_DOMAIN}.zone"
  ACME_ZONE_FILE="${SCRIPT_DIR}/zones/${COREDNS_ACME_ZONE}.db"
  export INT_DOMAIN CORE_DNS_PORT CORE_DOT_PORT TECH_HOST TECH_CONTAINER_HOST TECH_PROD_HTTP_PORT DNS_NETWORK


  if [[ -z "${TECHNITIUM_API_KEY:-}" || "${TECHNITIUM_API_KEY}" == "REPLACE_WITH_API_KEY" ]]; then
    log "ERROR: TECHNITIUM_API_KEY not set in ${ENV_FILE}"
    exit 1
  fi
}

tech_api() {
  local method="$1" path="$2" body="${3:-}"
  curl -s -X "${method}" \
    -H "Content-Type: application/json" \
    -H "X-API-Key: ${TECHNITIUM_API_KEY}" \
    "${body:+-d ${body}}" \
    "http://${TECH_HOST}:${TECH_PORT}/api/${path}" 2>/dev/null || echo "{}"
}

wait_for_technitium() {
  log "Waiting for Technitium to be ready on port ${TECH_PORT}..."
  for i in $(seq 1 30); do
    if curl -s -o /dev/null -w "%{http_code}" "http://${TECH_HOST}:${TECH_PORT}/" 2>/dev/null | grep -q "200\|401"; then
      log "Technitium is ready."
      return 0
    fi
    sleep 2
  done
  log "ERROR: Technitium did not become ready."
  exit 1
}

# ── Stage: setup ───────────────────────────────────────────────────────────
stage_setup() {
  require_env
  log "Stage: setup — deploying Technitium alongside CoreDNS"
  log "CoreDNS continues running on configured production DNS ports — no interruption."

  mkdir -p "${SCRIPT_DIR}/data"

  # Deploy Technitium on alternate ports
  docker compose -f "${COMPOSE_FILE}" up -d

  wait_for_technitium

  log "Technitium deployed. Web UI: http://${TECH_HOST}:${TECH_PORT}"
  log "Next: run './migrate-technitium.sh import' to migrate zone data."
}

# ── Stage: import ──────────────────────────────────────────────────────────
stage_import() {
  require_env
  log "Stage: import — migrating CoreDNS zone data to Technitium"

  # Parse the CoreDNS zone file and create Technitium zones via API
  # Zone 1: ${INT_DOMAIN} (internal)
  log "Creating zone: ${INT_DOMAIN}"
  tech_api "POST" "zones" "$(cat <<JSON
{
  "name": "${INT_DOMAIN}",
  "type": "Master",
  "ttl": 60,
  "networks": [],
  "isReverse": false
}
JSON
)"

  # Zone 2: ${COREDNS_ACME_ZONE} (ACME DNS-01)
  log "Creating zone: ${COREDNS_ACME_ZONE}"
  tech_api "POST" "zones" "$(cat <<JSON
{
  "name": "${COREDNS_ACME_ZONE}",
  "type": "Master",
  "ttl": 60,
  "networks": [],
  "isReverse": false
}
JSON
)"

  # Parse and import records from ${INT_DOMAIN}.zone
  log "Importing records from ${INT_DOMAIN}.zone"
  while IFS= read -r line; do
    # Skip comments, SOA, NS records (handled by zone creation), empty lines
    [[ "${line}" =~ ^\; ]] && continue
    [[ "${line}" =~ ^$ ]] && continue
    [[ "${line}" =~ ^\$ ]] && continue
    [[ "${line}" =~ SOA ]] && continue
    [[ "${line}" =~ " IN NS " ]] && continue

    # Parse: name IN TYPE value
    if [[ "${line}" =~ ([^[:space:]]+)[[:space:]]+IN[[:space:]]+([A-Z]+)[[:space:]]+(.+) ]]; then
      local name="${BASH_REMATCH[1]}"
      local rtype="${BASH_REMATCH[2]}"
      local rdata="${BASH_REMATCH[3]}"

      # Skip @ (apex) for A/AAAA records — zone apex handled by SOA/NS
      if [[ "${name}" == "@" && ( "${rtype}" == "A" || "${rtype}" == "AAAA" ) ]]; then
        continue
      fi

      # Convert @ to empty string for Technitium (apex)
      if [[ "${name}" == "@" ]]; then
        name=""
      fi

      # Remove trailing dot from CNAME targets
      rdata="${rdata%.}"

      log "  Adding record: ${name} ${rtype} ${rdata}"
      tech_api "POST" "zones/${INT_DOMAIN}/records" "$(cat <<JSON
{
  "type": "${rtype}",
  "name": "${name}",
  "ttl": 60,
  "record": "${rdata}"
}
JSON
)"
    fi
  done < "${ZONE_FILE}"

  # Import ACME zone records
  log "Importing records from _acme-challenge zone"
  if [[ -f "${ACME_ZONE_FILE}" ]]; then
    while IFS= read -r line; do
      [[ "${line}" =~ ^\; ]] && continue
      [[ "${line}" =~ ^$ ]] && continue
      [[ "${line}" =~ ^\$ ]] && continue
      [[ "${line}" =~ SOA ]] && continue
      [[ "${line}" =~ " IN NS " ]] && continue

      if [[ "${line}" =~ ([^[:space:]]+)[[:space:]]+IN[[:space:]]+TXT[[:space:]]+(.+) ]]; then
        local name="${BASH_REMATCH[1]}"
        local rdata="${BASH_REMATCH[2]}"
        rdata="${rdata%.}"
        rdata="${rdata#\"}"
        rdata="${rdata%\"}"

        if [[ "${name}" == "@" ]]; then
          name=""
        fi

        log "  Adding ACME record: ${name} TXT ${rdata}"
        tech_api "POST" "zones/${COREDNS_ACME_ZONE}/records" "$(cat <<JSON
{
  "type": "TXT",
  "name": "${name}",
  "ttl": 60,
  "record": "${rdata}"
}
JSON
)"
      fi
    done < "${ACME_ZONE_FILE}"
  fi

  # Configure TSIG key for RFC 2136 dynamic updates (ACME)
  log "Configuring TSIG key: acme-updater"
  tech_api "POST" "keys" "$(cat <<JSON
{
  "name": "acme-updater",
  "algorithm": "hmac-sha256",
  "secret": "${COREDNS_TSIG_SECRET:-REPLACE_WITH_BASE64_TSIG_SECRET}"
}
JSON
)"

  log "Zone import complete."
  log "Next: run './migrate-technitium.sh verify' to compare CoreDNS vs Technitium."
}

# ── Stage: verify ──────────────────────────────────────────────────────────
stage_verify() {
  log "Stage: verify — comparing CoreDNS vs Technitium records"

  require_env
  local core_dns="$CORE_DNS_HOST"
  local tech_dns="$TECH_HOST"
  local all_pass=true

  # Test internal zone
  for record in "logto.${INT_DOMAIN}" "coolify.${INT_DOMAIN}" "workbench.${INT_DOMAIN}" "contextforge.${INT_DOMAIN}" "temporal.${INT_DOMAIN}"; do
    local core_result tech_result
    core_result=$(dig @${core_dns} -p ${CORE_DNS_PORT} "${record}" CNAME +short 2>/dev/null || echo "FAIL")
    tech_result=$(dig @${tech_dns} -p ${TECH_DNS_PORT} "${record}" CNAME +short 2>/dev/null || echo "FAIL")

    if [[ "${core_result}" == "${tech_result}" ]]; then
      log "  PASS: ${record} -> ${tech_result}"
    else
      log "  FAIL: ${record} CoreDNS=${core_result} Technitium=${tech_result}"
      all_pass=false
    fi
  done

  # Test ACME zone
  local core_acme tech_acme
  core_acme=$(dig @${core_dns} -p ${CORE_DNS_PORT} "${COREDNS_ACME_ZONE}" NS +short 2>/dev/null || echo "FAIL")
  tech_acme=$(dig @${tech_dns} -p ${TECH_DNS_PORT} "${COREDNS_ACME_ZONE}" NS +short 2>/dev/null || echo "FAIL")

  if [[ "${core_acme}" == "${tech_acme}" ]]; then
    log "  PASS: ACME zone NS records match"
  else
    log "  FAIL: ACME zone NS records differ"
    all_pass=false
  fi

  # Test DoT
  if curl -s --insecure "https://${TECH_HOST}:${TECH_DOT_PORT}/" >/dev/null 2>&1; then
    log "  PASS: Technitium DoT on port ${TECH_DOT_PORT}"
  else
    log "  WARN: Technitium DoT may need TLS config in web UI"
  fi

  if [[ "${all_pass}" == "true" ]]; then
    log "All verification checks passed. Ready for cutover."
    log "Next: run './migrate-technitium.sh cutover' to switch to Technitium."
  else
    log "Some checks failed. Do NOT cut over yet."
    exit 1
  fi
}

# ── Stage: cutover ─────────────────────────────────────────────────────────
stage_cutover() {
  require_env
  log "Stage: cutover — switching to Technitium on production ports"

  # 1. Stop CoreDNS
  log "Stopping CoreDNS container..."
  docker stop coredns-public 2>/dev/null || true
  docker rm coredns-public 2>/dev/null || true

  # 2. Update Technitium compose to use production ports
  log "Updating Technitium to configured production ports..."
  cat > "${SCRIPT_DIR}/docker-compose.yml" <<'COMPOSE'
version: "3.8"

services:
  technitium:
    image: technitium/dns-server:latest
    container_name: dns-technitium
    restart: unless-stopped
    cap_add:
      - NET_BIND_SERVICE
    volumes:
      - ./data:/data
      - ./certs:/certs:ro
    ports:
      - "${CORE_DNS_PORT}:${CORE_DNS_PORT}/udp"
      - "${CORE_DNS_PORT}:${CORE_DNS_PORT}/tcp"
      - "${CORE_DOT_PORT}:${CORE_DOT_PORT}/tcp"
      - "${TECH_PROD_HTTP_PORT}:${TECH_PROD_HTTP_PORT}/tcp"
    environment:
      - TECHNITIUM_HTTP_PORT=${TECH_PROD_HTTP_PORT}
      - TECHNITIUM_DNS_PORT=${CORE_DNS_PORT}
      - TECHNITIUM_DOT_PORT=${CORE_DOT_PORT}
      - TECHNITIUM_DATA_PATH=/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "wget", "--no-verbose", "--tries=1", "--spider", "http://${TECH_CONTAINER_HOST}:${TECH_PROD_HTTP_PORT}/"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s

networks:
  public:
    external: true
    name: ${DNS_NETWORK}
COMPOSE

  # 3. Restart Technitium on production ports
  docker compose -f "${COMPOSE_FILE}" up -d

  TECH_PORT="$TECH_PROD_HTTP_PORT" wait_for_technitium

  # 4. Verify production ports
  log "Verifying Technitium on production ports..."
  for record in "logto.${INT_DOMAIN}" "workbench.${INT_DOMAIN}"; do
    local result
    result=$(dig @"${TECH_HOST}" -p "${CORE_DNS_PORT}" "${record}" CNAME +short 2>/dev/null || echo "FAIL")
    if [[ "${result}" != "FAIL" ]]; then
      log "  PASS: ${record} -> ${result}"
    else
      log "  FAIL: ${record} not resolving on production port"
      exit 1
    fi
  done

  log "Cutover complete. Technitium is now authoritative on configured production DNS ports."
  log "CoreDNS container has been removed. Zone data preserved in ${SCRIPT_DIR}/data/."
}

# ── Stage: rollback ────────────────────────────────────────────────────────
stage_rollback() {
  require_env
  log "Stage: rollback — restoring CoreDNS"

  # Stop Technitium
  docker compose -f "${COMPOSE_FILE}" down 2>/dev/null || true

  # Restore CoreDNS compose with production ports
  cat > "${SCRIPT_DIR}/docker-compose.yml" <<'COMPOSE'
version: "3.8"

services:
  coredns:
    image: coredns/coredns:1.12.0
    container_name: coredns-public
    restart: unless-stopped
    cap_add:
      - NET_BIND_SERVICE
    volumes:
      - ./Corefile:/Corefile
      - ./${INT_DOMAIN}.zone:/${INT_DOMAIN}.zone
      - ./zones:/zones
      - ./certs:/certs:ro
    ports:
      - "${CORE_DNS_PORT}:${CORE_DNS_PORT}/udp"
      - "${CORE_DNS_PORT}:${CORE_DNS_PORT}/tcp"
      - "${CORE_DOT_PORT}:${CORE_DOT_PORT}/tcp"
    networks:
      - public
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "coredns", "-plugins"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s

networks:
  public:
    external: true
    name: ${DNS_NETWORK}
COMPOSE

  docker compose -f "${COMPOSE_FILE}" up -d
  log "Rollback complete. CoreDNS restored on production ports."
}

# ── Main ───────────────────────────────────────────────────────────────────
STAGE="${1:-}"
case "${STAGE}" in
  setup)   stage_setup ;;
  import)  stage_import ;;
  verify)  stage_verify ;;
  cutover) stage_cutover ;;
  rollback) stage_rollback ;;
  *)
    echo "Usage: $0 {setup|import|verify|cutover|rollback}"
    echo ""
    echo "  setup    - Deploy Technitium on alternate ports alongside CoreDNS"
    echo "  import   - Import CoreDNS zone data into Technitium via API"
    echo "  verify   - Compare CoreDNS vs Technitium records"
    echo "  cutover  - Stop CoreDNS, switch Technitium to production ports"
    echo "  rollback - Restore CoreDNS on production ports"
    exit 1
    ;;
esac
