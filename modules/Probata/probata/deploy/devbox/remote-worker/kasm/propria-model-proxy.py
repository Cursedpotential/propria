"""Single-job, fixed-upstream LiteLLM capability; called from a root-only supervisor."""
import http.client
import http.server
import json
import os
import socketserver
import stat
import sys
from urllib.parse import urlsplit

MODELS = {
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "minimaxai/minimax-m3.1-flash",
}
def read_gateway_key():
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    home_fd = os.open("/home/kasm-user", directory_flags)
    try:
        config_fd = os.open(".codex", directory_flags, dir_fd=home_fd)
        try:
            flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
            fd = os.open("litellm-gateway.key", flags, dir_fd=config_fd)
            with os.fdopen(fd, "rb") as source:
                info = os.fstat(source.fileno())
                if not stat.S_ISREG(info.st_mode) or not 4 <= info.st_size <= 2048:
                    raise RuntimeError("Worker gateway credential unavailable")
                key = source.read(2049).strip().decode("ascii")
                if not key or any(not 0x21 <= ord(c) <= 0x7e for c in key):
                    raise RuntimeError("Invalid worker gateway credential")
                return key
        finally:
            os.close(config_fd)
    finally:
        os.close(home_fd)

class Responses(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/responses":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16 * 1024 * 1024:
                self.send_error(413)
                return
            body = json.loads(self.rfile.read(size))
            if body.get("model") != self.server.model or body.get("stream") is not True:
                self.send_error(400)
                return
            # Send only Responses API fields and local tool contracts. Drop gateway
            # routing, credential/cost overrides and server-executed tools.
            allowed = ("model","input","instructions","tools","tool_choice","parallel_tool_calls",
                       "reasoning","text","max_output_tokens","temperature","top_p",
                       "stream","include","truncation","prompt_cache_key")
            payload = {key: body[key] for key in allowed if key in body}
            if not isinstance(payload.get("tools", []), list) or any(
                not isinstance(tool, dict) or tool.get("type") not in ("function","custom","namespace")
                for tool in payload.get("tools", [])):
                self.send_error(400, "Only local worker tools are supported")
                return
            payload["store"] = False
            conn = http.client.HTTPSConnection(self.server.upstream, timeout=120)
            try:
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream",
                }
                if self.server.key:
                    headers["Authorization"] = "Bearer " + self.server.key
                conn.request("POST", self.path, json.dumps(payload).encode(), headers)
                response = conn.getresponse()
                self.send_response(response.status)
                self.send_header("Content-Type", response.getheader("Content-Type", "application/json"))
                self.end_headers()
                if response.status >= 400:
                    # Do not forward gateway diagnostics that may contain credentials.
                    self.wfile.write(json.dumps({"error":{"message":f"LiteLLM returned HTTP {response.status}"}}).encode())
                else:
                    while data := response.read1(32768):
                        self.wfile.write(data)
                        self.wfile.flush()
            finally:
                conn.close()
        except (ValueError, TypeError, AttributeError, OSError, http.client.HTTPException):
            self.close_connection = True

class UnixHTTP(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

model = sys.argv[2]
if model not in MODELS:
    raise SystemExit("Unknown worker model")
with open("/root/.local/libexec/litellm-url", encoding="utf-8") as source:
    upstream = urlsplit(source.read().strip())
if upstream.scheme != "https" or not upstream.hostname or upstream.path.rstrip("/") != "/v1":
    raise SystemExit("Expected a private LiteLLM HTTPS v1 endpoint")
key = read_gateway_key()
with UnixHTTP(sys.argv[1], Responses) as server:
    os.chmod(sys.argv[1], 0o600)
    server.key = key
    server.model = model
    server.upstream = upstream.netloc
    server.serve_forever()
