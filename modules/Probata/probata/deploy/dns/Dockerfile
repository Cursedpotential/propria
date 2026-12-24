FROM technitium/dns-server:latest

# Technitium is configured through its web UI (port 5380)
# Zone data and settings persist in /data volume
# No Corefile needed - configuration is managed via the Technitium admin interface

VOLUME ["/data"]

EXPOSE 53/tcp 53/udp 853/tcp 5380/tcp

CMD []
