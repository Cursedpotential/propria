"""Resolve a private Compose service at startup. The relay runs unprivileged."""
import ipaddress
import json
import os
from pathlib import Path
import subprocess


def run(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()


env = os.environ
status = json.loads(run("tailscale", "status", "--json"))
tailnet = {ipaddress.ip_address(ip) for node in [status["Self"], *status["Peer"].values()]
           for ip in node.get("TailscaleIPs", [])}
bind = ipaddress.IPv4Address(run("tailscale", "ip", "-4"))
peer = ipaddress.IPv4Address(env["FILE_HOST"])
if bind not in tailnet or peer not in tailnet or bind == peer:
    raise ValueError("Need distinct private tailnet peers")
ids = run("docker", "ps", "-q",
          "--filter", "label=com.docker.compose.project=" + env["PROJECT"],
          "--filter", "label=com.docker.compose.service=" + env["SERVICE"]).splitlines()
container, = ids
networks = json.loads(run("docker", "inspect", "--format", "{{json .NetworkSettings.Networks}}", container))
target = ipaddress.IPv4Address(networks[env["NETWORK"]]["IPAddress"])
if not target.is_private or target.is_unspecified or target.is_loopback:
    raise ValueError("Expected a private container address")
for key in ("LISTEN_PORT", "SERVICE_PORT"):
    if not env[key].isdecimal() or not 1024 <= int(env[key]) <= 65535:
        raise ValueError("Invalid relay port")
path = Path(env["RUNTIME_DIRECTORY"]) / "target.env"
path.unlink(missing_ok=True)
with path.open("x") as stream:
    stream.write(f"BIND_ADDR={bind}\nBACKEND={target}\n")
