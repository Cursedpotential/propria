#!/usr/bin/env bash
# obot deployment script for Coolify
# This script can be used for manual deployment or CI/CD

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"
ENV_FILE="${SCRIPT_DIR}/.env"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $*"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $*"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $*"
}

check_requirements() {
    log_info "Checking requirements..."
    
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    if ! command -v docker compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    if [[ ! -f "${ENV_FILE}" ]]; then
        log_error "Environment file not found: ${ENV_FILE}"
        log_info "Copy .env.example to .env and fill in the required values"
        exit 1
    fi
    
    # Check required environment variables
    source "${ENV_FILE}"
    
    local required_vars=(
        "OBOT_BOOTSTRAP_TOKEN"
        "OBOT_SERVER_DSN"
        "OBOT_SERVER_DATABASE_URL"
        "OBOT_SERVER_TUNNEL_PEER_TOKEN"
    )
    
    local missing_vars=()
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            missing_vars+=("${var}")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_error "Missing required environment variables:"
        for var in "${missing_vars[@]}"; do
            echo "  - ${var}"
        done
        exit 1
    fi
    
    log_info "All requirements satisfied"
}

deploy() {
    log_info "Deploying obot..."
    
    cd "${SCRIPT_DIR}"
    
    # Pull latest image
    log_info "Pulling latest obot image..."
    docker compose -f "${COMPOSE_FILE}" pull
    
    # Start services
    log_info "Starting services..."
    docker compose -f "${COMPOSE_FILE}" up -d
    
    # Wait for health check
    log_info "Waiting for health check..."
    local max_attempts=30
    local attempt=0
    
    while [[ ${attempt} -lt ${max_attempts} ]]; do
        if docker compose -f "${COMPOSE_FILE}" ps --format json | grep -q '"Health":"healthy"'; then
            log_info "obot is healthy!"
            return 0
        fi
        
        attempt=$((attempt + 1))
        sleep 2
    done
    
    log_warn "Health check timeout, checking container status..."
    docker compose -f "${COMPOSE_FILE}" ps
    return 1
}

cleanup() {
    log_info "Cleaning up old images..."
    docker image prune -f
}

main() {
    log_info "Starting obot deployment"
    
    check_requirements
    deploy
    cleanup
    
    log_info "Deployment complete!"
    log_info "obot should be available at https://obot.mitechconsult.com"
}

main "$@"