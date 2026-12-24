#!/usr/bin/env bash
set -euo pipefail

# Technitium DNS Deployment Script
# Entry point for the Technitium DNS migration.
# Stages: setup -> import -> verify -> cutover
#
# CoreDNS continues running during setup/import/verify.
# Cutover stops CoreDNS and switches Technitium to production ports.
# Rollback restores CoreDNS if cutover reveals issues.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MIGRATE_SCRIPT="${SCRIPT_DIR}/migrate-technitium.sh"

case "${1:-}" in
  ""|setup|import|verify|cutover|rollback)
    bash "${MIGRATE_SCRIPT}" "$@"
    ;;
  *)
    echo "Usage: $0 {setup|import|verify|cutover|rollback}"
    echo ""
    echo "  setup    - Deploy Technitium on alternate ports alongside CoreDNS"
    echo "  import   - Import CoreDNS zone data into Technitium via API"
    echo "  verify   - Compare CoreDNS vs Technitium records before cutover"
    echo "  cutover  - Stop CoreDNS, switch Technitium to production ports (53/853/5380)"
    echo "  rollback - Restore CoreDNS on production ports if cutover fails"
    echo ""
    echo "Workflow: setup -> import -> verify -> cutover"
    echo "If cutover reveals issues: rollback"
    exit 1
    ;;
esac
