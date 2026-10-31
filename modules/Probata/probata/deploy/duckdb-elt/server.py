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
OPERATIONS_FILE = Path(__file__).with_name("operation_templates.json")
OPERATIONS = json.loads(OPERATIONS_FILE.read_text()) if OPERATIONS_FILE.exists() else {}
# Extraction (/extract) has NO size, row or output caps (owner, ADR-0101 section 10: "no arbitrary size caps, files
# stream"): the original streams from the socket to a scratch file in 1 MiB chunks, DuckDB reads that file with its
# 1 GB memory limit and spills to disk, and rows stream back as they are produced. The only real bounds are the
# scratch disk and the caller's own timeout. The one remaining explicit bound is the operations route below, whose
# JSON body is decoded whole in memory by prepare_operation.
MAX_OPERATION_BYTES = 64 * 1024 * 1024
# DuckDB's working-memory ceiling per extraction session. It is a tuning knob, not a size cap: it spills to disk,
# but one very large JSON row (a multi-megabyte conversation) must fit in memory, so raise it together with the
# container limit (compose.yaml mem_limit, shared by SLOTS concurrent sessions) when a real export needs more.
MEMORY_LIMIT = os.environ.get("DUCKDB_ELT_MEMORY_LIMIT", "1GB")
MAX_OPERATION_ROWS = 1000000
TOKEN = Path(os.environ["DUCKDB_ELT_TOKEN_FILE"]).read_text().strip()
SLOTS = threading.BoundedSemaphore(2)
WEBBED = False


def connect():
    """Open one isolated extraction session with bounded memory and threads.

    Inputs: server configuration. Output: DuckDB connection. Effects: session only;
    choose per extraction so sources and temporary tables never leak between jobs.
    """
    connection = duckdb.connect(config={"memory_limit": MEMORY_LIMIT, "threads": 2,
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
                           "operations": sorted(OPERATIONS),
                           "max_source_bytes": None, "max_output_bytes": None, "max_rows": None,
                           "max_operation_body_bytes": MAX_OPERATION_BYTES,
                           "max_operation_rows": MAX_OPERATION_ROWS,
                           "webbed": WEBBED, "result_destination": "hosted SurrealDB via caller"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """Execute one unchanged selected template and stream every native column.

        Inputs: bearer token, template, a Content-Length and exact source bytes of any size.
        Outputs: NDJSON rows with a terminal completeness marker that carries the SHA-256 of
        the bytes received. Effects: isolated scratch source copy (disk is the only bound);
        no normalization, source mutation, model calls or sidecar output publication.
        """
        operation = self.path.removeprefix("/operations/") if self.path.startswith("/operations/") else None
        if self.path != "/extract" and operation not in OPERATIONS:
            self.send_error(404)
            return
        actual = self.headers.get("Authorization", "")
        if not hmac.compare_digest(actual.encode(), ("Bearer " + TOKEN).encode()):
            self.send_error(401)
            return
        name = operation or self.headers.get("X-Propria-Template", "")
        locator = self.headers.get("X-Propria-Source-Locator", "")
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(422)
            return
        templates = OPERATIONS if operation else TEMPLATES
        # Only the operations route is bounded (its JSON body is decoded whole); /extract streams any size.
        if name not in templates or size <= 0 or (operation and size > MAX_OPERATION_BYTES) or len(locator) > 4096:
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
            digest = hashlib.sha256()
            remaining = size
            with source.open("xb") as output:
                while remaining:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise ValueError("incomplete original transfer")
                    output.write(chunk)
                    digest.update(chunk)
                    remaining -= len(chunk)
            sql = templates[name].replace("__PROPRIA_SOURCE_URL__", str(source).replace("'", "''"))
            sql = sql.replace("b2://__PROPRIA_BUCKET__/__PROPRIA_FOLDER__/",
                              (locator.rsplit("/", 1)[0] + "/").replace("'", "''"))
            conn = connect()
            if name in {"sms_xml", "facebook_messenger_html", "generic_html_document", "human-lexical"}:
                conn.execute("LOAD webbed")
            if operation:
                parameters = prepare_operation(conn, name, source)
                result = conn.execute(sql, parameters) if parameters else conn.execute(sql)
            else:
                result = conn.execute(sql)
            columns = [col[0] for col in result.description]
            required = ({"record_ordinal", "extraction_status", "native_fields"}
                        if name == "human-lexical" else
                        {"address_kind", "normalized_address", "samples"}
                        if name == "participant-aggregate" else
                        {"stored_bytes", "native_fields", "native_metadata"})
            if not required <= set(columns):
                raise ValueError("retained parser column contract differs")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            started = True
            count = 0
            while rows := result.fetchmany(128):
                for row in rows:
                    count += 1
                    line = json.dumps({"record": dict(zip(columns, row, strict=True))},
                                      ensure_ascii=False, allow_nan=False).encode() + b"\n"
                    self.wfile.write(line)
            self.wfile.write(json.dumps({"complete": True, "count": count,
                "duckdb_version": duckdb.__version__, "template": name,
                "template_sha256": hashlib.sha256(templates[name].encode()).hexdigest(),
                "source_sha256": digest.hexdigest(), "columns": columns}).encode()+b"\n")
        except Exception as exc:
            if started:
                self.wfile.write(json.dumps({"complete": False, "error_type":type(exc).__name__}).encode()+b"\n")
            else:
                self.send_error(422, "Selected extraction template execution failed")
        finally:
            if conn is not None:
                conn.close()
            quarantine = ROOT / "to_be_deleted"
            quarantine.mkdir(exist_ok=True)
            directory.rename(quarantine / directory.name)
            SLOTS.release()


def prepare_operation(connection, name, source):
    """Bind one retained lexical or participant template without accepting SQL.

    Inputs: authenticated JSON operation and isolated connection. Outputs: named
    lexical parameters or a typed participant input table. Effects: session-local
    table only; choose for callers whose existing parser output is not a source file.
    """
    body = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        raise ValueError("operation body must be an object")
    if name == "human-lexical":
        expected = {"lexemes", "source_ref", "provider_version_id", "source_version_ref"}
        if set(body) != expected or not isinstance(body["lexemes"], list):
            raise ValueError("lexical operation contract differs")
        if any(not isinstance(body[key], str) or not body[key] for key in expected - {"lexemes"}):
            raise ValueError("lexical source pins are required")
        return {**body, "lexemes": json.dumps(body["lexemes"], ensure_ascii=False, allow_nan=False)}
    if name != "participant-aggregate" or set(body) != {"generation_id", "messages"}:
        raise ValueError("unknown operation contract")
    uuid.UUID(body["generation_id"])
    if not isinstance(body["messages"], list) or len(body["messages"]) > MAX_OPERATION_ROWS:
        raise ValueError("participant input exceeds complete generation bound")
    for row in body["messages"]:
        if (not isinstance(row, dict) or
                set(row) != {"id", "record_ordinal", "occurred_at", "normalized_payload"} or
                not isinstance(row["id"], str) or not row["id"] or
                type(row["record_ordinal"]) is not int or
                not isinstance(row["normalized_payload"], dict)):
            raise ValueError("participant message contract differs")
    connection.execute("""CREATE TEMP TABLE participant_input AS
        SELECT json_extract_string(value, '$.id') AS id,
          CAST(json_extract(value, '$.record_ordinal') AS BIGINT) AS record_ordinal,
          CAST(json_extract_string(value, '$.occurred_at') AS TIMESTAMPTZ) AS occurred_at,
          json_extract(value, '$.normalized_payload') AS normalized_payload
        FROM json_each(CAST(? AS JSON), '$.messages')""", [json.dumps(body, ensure_ascii=False)])
    return None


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
