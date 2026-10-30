"""Run dedicated DuckDB 2.0/Quack and the retained bounded ELT template transport.

Inputs: existing extraction SQL generated from Go, exact original bytes and locator.
Outputs: unchanged named native columns over NDJSON. Effects: scratch original copies
quarantined after execution; no derivative sidecars or PostgreSQL writes. The caller
persists results directly in hosted SurrealDB through a Temporal Activity.
"""
import hashlib
import hmac
import json
import os
import signal
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import duckdb

ROOT = Path(os.environ.get("DUCKDB_ELT_ROOT", "/data/duckdb-elt"))
TEMPLATES = json.loads(Path(__file__).with_name("templates.json").read_text())
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 50000
MAX_OUTPUT = 32 * 1024 * 1024
TOKEN = Path(os.environ["DUCKDB_ELT_TOKEN_FILE"]).read_text().strip()
SLOTS = threading.BoundedSemaphore(2)
WEBBED = False


def connect():
    """Open one isolated extraction session with bounded memory and threads.

    Inputs: server configuration. Output: DuckDB connection. Effects: session only;
    choose per extraction so sources and temporary tables never leak between jobs.
    """
    connection = duckdb.connect(config={"memory_limit": "1GB", "threads": 2,
                                         "temp_directory": str(ROOT / "spill")})
    # Preserve retained SQL lambdas while changing the execution host/version.
    # DuckDB 2.0 otherwise rejects the existing arrow syntax before execution.
    connection.execute("SET lambda_syntax='ENABLE_SINGLE_ARROW'")
    return connection


class Handler(BaseHTTPRequestHandler):
    """Serve authenticated retained templates and public non-secret version health.

    Inputs: bounded source bytes/template/locator. Outputs: native rows or explicit
    failure. Effects: scratch reads/writes only; choose over arbitrary SQL HTTP APIs.
    """
    def log_message(self, *_):
        """Suppress request bodies, credentials and private locators in HTTP logging."""

    def do_GET(self):
        """Return actual engine/version/template capability without executing extraction."""
        if self.path != "/health":
            self.send_error(404)
            return
        body = json.dumps({"version": duckdb.__version__, "templates": sorted(TEMPLATES),
                           "webbed": WEBBED, "result_destination": "hosted SurrealDB via caller"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """Execute one unchanged selected template and stream every native column.

        Inputs: bearer token, template and exact source bytes. Outputs: NDJSON rows
        with terminal completeness marker. Effects: isolated scratch source copy;
        no normalization, source mutation, model calls or sidecar output publication.
        """
        if self.path != "/extract":
            self.send_error(404)
            return
        actual = self.headers.get("Authorization", "")
        if not hmac.compare_digest(actual.encode(), ("Bearer " + TOKEN).encode()):
            self.send_error(401)
            return
        name = self.headers.get("X-Propria-Template", "")
        locator = self.headers.get("X-Propria-Source-Locator", "")
        size = int(self.headers.get("Content-Length", "0"))
        if name not in TEMPLATES or not 0 < size <= MAX_BYTES or len(locator) > 4096:
            self.send_error(422)
            return
        if name in {"sms_xml", "facebook_messenger_html", "generic_html_document"} and not WEBBED:
            self.send_error(503, "Retained Webbed extension is unavailable for this engine")
            return
        if not SLOTS.acquire(blocking=False):
            self.send_error(429)
            return
        directory = ROOT / "staging" / uuid.uuid4().hex
        directory.mkdir(parents=True, mode=0o700)
        source = directory / "source"
        started = False
        conn = None
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("incomplete original transfer")
            source.write_bytes(raw)
            sql = TEMPLATES[name].replace("__PROPRIA_SOURCE_URL__", str(source).replace("'", "''"))
            sql = sql.replace("b2://__PROPRIA_BUCKET__/__PROPRIA_FOLDER__/",
                              (locator.rsplit("/", 1)[0] + "/").replace("'", "''"))
            conn = connect()
            if name in {"sms_xml", "facebook_messenger_html", "generic_html_document"}:
                conn.execute("LOAD webbed")
            result = conn.execute(sql)
            columns = [col[0] for col in result.description]
            required = {"stored_bytes", "native_fields", "native_metadata"}
            if not required <= set(columns):
                raise ValueError("retained parser column contract differs")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            started = True
            count = output_bytes = 0
            while rows := result.fetchmany(128):
                for row in rows:
                    count += 1
                    line = json.dumps({"record": dict(zip(columns, row, strict=True))},
                                      ensure_ascii=False, allow_nan=False).encode() + b"\n"
                    output_bytes += len(line)
                    if count > MAX_ROWS or output_bytes > MAX_OUTPUT:
                        raise ValueError("bounded extraction exceeded; no completeness receipt")
                    self.wfile.write(line)
            self.wfile.write(json.dumps({"complete": True, "count": count,
                "duckdb_version": duckdb.__version__, "template": name,
                "template_sha256": hashlib.sha256(TEMPLATES[name].encode()).hexdigest(),
                "source_sha256": hashlib.sha256(raw).hexdigest(), "columns": columns}).encode()+b"\n")
        except Exception as exc:
            if started:
                self.wfile.write(json.dumps({"complete": False, "error_type":type(exc).__name__}).encode()+b"\n")
            else:
                self.send_error(422, "Retained template execution failed; existing parser remains available")
        finally:
            if conn is not None:
                conn.close()
            quarantine = ROOT / "to_be_deleted"
            quarantine.mkdir(exist_ok=True)
            directory.rename(quarantine / directory.name)
            SLOTS.release()


def main():
    """Start the owner-requested dedicated DuckDB 2.0 server with explicit authentication.

    Inputs: mounted server token and own storage. Output: Quack and ELT listeners.
    Effects: dedicated session/server only; no PG extension or production cutover.
    """
    global WEBBED
    if duckdb.__version__ != "2.0.0" or len(TOKEN) < 32:
        raise RuntimeError("Exact DuckDB 2.0.0 and mounted token required")
    ROOT.mkdir(parents=True, exist_ok=True)
    server = connect()
    server.execute("INSTALL quack; LOAD quack")
    try:
        server.execute("INSTALL webbed FROM community; LOAD webbed")
        WEBBED = True
    except Exception:
        print("Webbed unavailable: XML/HTML retain existing extraction route", flush=True)
    # Tailnet-only host binding; plaintext remains inside the encrypted tailnet.
    quoted = TOKEN.replace("'", "''")
    server.execute("CALL quack_serve('quack:0.0.0.0:9494', allow_other_hostname=true, "
                   "disable_ssl=true, token='" + quoted + "')")
    listener = ThreadingHTTPServer(("0.0.0.0", 9495), Handler)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=listener.shutdown).start())
    print("Dedicated DuckDB 2.0.0 ready: Quack 9494, retained ELT transport 9495", flush=True)
    listener.serve_forever()


if __name__ == "__main__":
    main()
