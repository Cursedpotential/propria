#!/usr/bin/env bash
set -euo pipefail

# Docker DNAT happens before Tailscale processes forwarded connections. Keep the
# peer address for HTTPS addressed to this host so Traefik can enforce its IP allow list.
tailnet_ip=100.77.129.19
test "$(tailscale ip -4)" = "$tailnet_ip"
rule=( -s 100.64.0.0/10 -p tcp -m conntrack --ctdir ORIGINAL
       --ctorigdst "$tailnet_ip" --ctorigdstport 443
       -m comment --comment propria-tailnet-https-source -j ACCEPT )
iptables -w -t nat -C POSTROUTING "${rule[@]}" 2>/dev/null || \
  iptables -w -t nat -I POSTROUTING 1 "${rule[@]}"
