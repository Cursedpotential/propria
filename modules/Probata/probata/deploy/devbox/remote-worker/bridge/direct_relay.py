"""Owner-only direct command relay, separate from inference and team MCP tools."""
import asyncio
import hmac
import ipaddress
import json
import shlex
import time
from pathlib import Path

from starlette.responses import JSONResponse

MAX_COMMAND = 16384
MAX_BODY = 24576
MAX_OUTPUT = 32768
MAX_TIMEOUT = 30
HOST_ALIAS = "propria-dot-devbox-relay"


def valid_token(header: str, token: str) -> bool:
    return bool(token and hmac.compare_digest(header.encode(), ("Bearer " + token).encode()))


def parse_command(body: dict) -> tuple[str, int]:
    if not isinstance(body, dict) or set(body) - {"command", "timeout_seconds"}:
        raise ValueError("Only command and timeout_seconds are accepted")
    command = body.get("command")
    timeout = body.get("timeout_seconds", 20)
    if not isinstance(command, str) or not command.strip() or len(command.encode()) > MAX_COMMAND:
        raise ValueError("An explicit bounded command is required")
    if any((ord(ch) < 32 and ch not in "\n\t") or ord(ch) == 127 for ch in command):
        raise ValueError("Invalid command control character")
    if type(timeout) is not int or not 1 <= timeout <= MAX_TIMEOUT:
        raise ValueError("timeout_seconds must be an integer from 1 to 30")
    return command, timeout


def ssh_arguments(state: Path, target: str, command: str, timeout: int) -> list[str]:
    # The target comes only from the registered local tailscale interface. RFC6598
    # carrier-grade NAT addresses are neither private nor globally routable.
    ip = ipaddress.ip_address(target)
    if ip.version != 4 or ip.is_global or ip.is_private or ip.is_multicast or ip.is_reserved:
        raise ValueError("Devbox target must be its private Tailnet address")
    # This string is evaluated *only inside* the existing forced-command container helper.
    wrapped = shlex.join(["/usr/bin/timeout", "--signal=TERM", "--kill-after=2s",
                          str(timeout) + "s", "/bin/bash", "--noprofile", "--norc", "-c", command])
    return [
        "/usr/bin/ssh", "-F", "/dev/null", "-T", "-n",
        "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=yes", "-o", f"HostKeyAlias={HOST_ALIAS}",
        "-o", f"UserKnownHostsFile={state / 'dot-relay-known-hosts'}",
        "-o", "GlobalKnownHostsFile=/dev/null", "-o", "ConnectTimeout=4",
        "-o", "ClearAllForwardings=yes", "-o", "ForwardAgent=no",
        "-o", "PasswordAuthentication=no", "-o", "KbdInteractiveAuthentication=no",
        "-i", str(state / "dot-relay-ssh"), f"dot-devbox@{ip}", wrapped,
    ]


async def collect(reader: asyncio.StreamReader) -> tuple[bytes, bool]:
    result = bytearray()
    truncated = False
    while block := await reader.read(4096):
        limit = MAX_OUTPUT - len(result)
        result.extend(block[:limit])
        truncated |= len(block) > limit
    return bytes(result), truncated


async def run_command(state: Path, command: str, timeout: int) -> dict:
    started = time.monotonic()
    # Resolve the existing local Tailnet address; do not accept caller-supplied targets.
    ip_proc = await asyncio.create_subprocess_exec(
        "/usr/bin/tailscale", "status", "--json", "--peers=false", stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        ip_bytes, _ = await asyncio.wait_for(ip_proc.communicate(), 3)
    except BaseException:
        if ip_proc.returncode is None:
            ip_proc.kill()
            await ip_proc.wait()
        raise
    if ip_proc.returncode != 0:
        raise RuntimeError("Devbox Tailnet address unavailable")
    status = json.loads(ip_bytes)
    local = status.get("Self") or {}
    if status.get("BackendState") != "Running" or local.get("Online") is not True:
        raise RuntimeError("Devbox Tailnet identity is not online")
    target = [address for address in local.get("TailscaleIPs", [])
              if ipaddress.ip_address(address).version == 4]
    if len(target) != 1:
        raise RuntimeError("Devbox Tailnet identity has no unique IPv4 address")
    argv = ssh_arguments(state, target[0], command, timeout)
    proc = await asyncio.create_subprocess_exec(
        *argv, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out = asyncio.create_task(collect(proc.stdout))
    err = asyncio.create_task(collect(proc.stderr))
    timed_out = False
    try:
        await asyncio.wait_for(proc.wait(), timeout + 8)
    except TimeoutError:
        timed_out = True
        proc.kill()
        await proc.wait()
    except BaseException:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
        await asyncio.gather(out, err, return_exceptions=True)
        raise
    (stdout, out_cut), (stderr, err_cut) = await asyncio.gather(out, err)
    return {"exit_code": proc.returncode, "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
            "truncated": out_cut or err_cut, "timed_out": timed_out or proc.returncode == 124,
            "duration_ms": round((time.monotonic() - started) * 1000)}


def install_direct_relay(mcp, state_dir: Path) -> None:
    # A REST route, not an MCP tool: exposure is separately owner-private at ContextForge.
    # Missing credentials fail closed, including on direct Tailnet requests.
    active = asyncio.Lock()

    async def execute(request):
        try:
            token = (state_dir / "dot-relay-bearer").read_text().strip()
        except OSError:
            token = ""
        if not valid_token(request.headers.get("authorization", ""), token):
            return JSONResponse({"error": "Authentication required"}, status_code=401,
                                headers={"WWW-Authenticate": "Bearer"})
        if active.locked():
            return JSONResponse({"error": "A direct command is already running"}, status_code=429)
        try:
            raw = bytearray()
            async for part in request.stream():
                if len(raw) + len(part) > MAX_BODY:
                    return JSONResponse({"error": "Request too large"}, status_code=413)
                raw.extend(part)
            command, timeout = parse_command(json.loads(raw))
        except (ValueError, UnicodeError):
            return JSONResponse({"error": "Invalid command or timeout"}, status_code=422)
        if active.locked():
            return JSONResponse({"error": "A direct command is already running"}, status_code=429)
        async with active:
            try:
                return JSONResponse(await run_command(state_dir, command, timeout))
            except (OSError, ValueError, RuntimeError, TimeoutError):
                # Do not log command, output, token, or private key material.
                return JSONResponse({"error": "Devbox connection unavailable"}, status_code=503)

    mcp.custom_route("/devbox/direct/exec", methods=["POST"])(execute)
