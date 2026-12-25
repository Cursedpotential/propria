"""Run dedicated DuckDB 2.0/Quack and the retained bounded ELT template transport.

Inputs: existing extraction SQL generated from Go, and either exact original bytes or a
pinned object-store locator. Outputs: unchanged named native columns over NDJSON. Effects:
locator mode reads the source straight from object storage. SMS thread listing builds
an in-memory XML metadata projection for DuckDB. Byte mode streams the socket
to a temporary file that is deleted on close.
The caller persists results directly in hosted SurrealDB through a Temporal Activity.
"""

import hashlib
import hmac
import json
import os
import signal
import tempfile
import threading
import uuid
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import duckdb
from sms_xml_threads import TEMPLATE as SMS_THREADS_TEMPLATE, project as project_sms_threads

from holdings_http import (GATEWAY_OPERATIONS, GATEWAY_PREFIX, WORKBENCH_OPERATIONS, WORKBENCH_PREFIX,
                           SearchError, resolve_occurrence, serve_holdings)

ROOT = Path(os.environ.get("DUCKDB_ELT_ROOT", "/data/duckdb-elt"))
TEMPLATES = json.loads(Path(__file__).with_name("templates.json").read_text())
OPERATIONS_FILE = Path(__file__).with_name("operation_templates.json")
OPERATIONS = json.loads(OPERATIONS_FILE.read_text()) if OPERATIONS_FILE.exists() else {}
NATIVE_OPERATION = "native-chatgpt"
NATIVE_NUMBER_CONTRACT = "decimal-lexeme/v1"
NATIVE_TEMPLATES = {
    NATIVE_OPERATION: ("chatgpt_json_array", "entry.key"),
    "native-claude": ("claude_ai_export_json", "conversation.key"),
}
# Native operation SQL is adapted from the retained templates at point of use.
OPERATIONS.update(dict.fromkeys(NATIVE_TEMPLATES, ""))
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
HOLDINGS_WORKBENCH_TOKEN_FILE = os.environ.get("HOLDINGS_WORKBENCH_TOKEN_FILE", "")
HOLDINGS_ROOT_GRANTS_FILE = os.environ.get("HOLDINGS_ROOT_GRANTS_FILE", "")
HOLDINGS_GATEWAY_TOKEN_FILE = os.environ.get("HOLDINGS_GATEWAY_TOKEN_FILE", "")
HOLDINGS_GATEWAY_SUBJECT = os.environ.get("HOLDINGS_GATEWAY_SUBJECT", "")
HOLDINGS_OWNER_GATEWAY_TOKEN_FILE = os.environ.get("HOLDINGS_OWNER_GATEWAY_TOKEN_FILE", "")
HOLDINGS_OWNER_GATEWAY_SUBJECT = os.environ.get("HOLDINGS_OWNER_GATEWAY_SUBJECT", "")
HOLDINGS_RESOLVER_BINDINGS_FILE = os.environ.get("HOLDINGS_RESOLVER_BINDINGS_FILE", "")
HOLDINGS_CATALOG_LOCK = threading.Lock()
HOLDINGS_CATALOG = None
SLOTS = threading.BoundedSemaphore(2)
WEBBED = False


def _b2_credentials() -> dict[str, str] | None:
    """Read the mounted object-store credential once, for the locator read path.

    Inputs: DUCKDB_ELT_B2_CREDENTIALS_FILE, and DUCKDB_ELT_B2_BUCKETS for the buckets this
    server may read. The credential file is bucket-scoped and carries no bucket name, so an
    explicit allowlist keeps one mounted key from opening every bucket the account reaches.
    Output: {access_key_id, secret_access_key, endpoint_url, region, buckets}, or None when
    no usable credential is mounted. Effects: one file read at import; an absent credential
    leaves locator mode unavailable and byte mode unaffected.
    """
    path = os.environ.get("DUCKDB_ELT_B2_CREDENTIALS_FILE", "").strip()
    if not path:
        return None
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    required = ("access_key_id", "secret_access_key", "endpoint_url", "region")
    if any(not str(raw.get(key) or "").strip() for key in required):
        return None
    # The credential file may name its buckets; otherwise the deployment must.
    configured = raw.get("buckets") or ([raw["bucket"]] if raw.get("bucket") else [])
    if not configured:
        configured = os.environ.get("DUCKDB_ELT_B2_BUCKETS", "").split(",")
    buckets = [str(bucket).strip() for bucket in configured if str(bucket).strip()]
    if not buckets:
        return None
    return {
        **{key: str(raw[key]).strip() for key in required},
        "buckets": buckets,
    }


B2 = _b2_credentials()
# The locator schemes this server reads directly. b2:// is translated to s3:// because
# httpfs speaks S3; the credential's bucket scope decides which secret applies.
LOCATOR_SCHEMES = ("s3://", "b2://")


def _locator_url(locator: str) -> str:
    """Translate a pinned locator into the s3:// URL DuckDB httpfs resolves.

    Inputs: one caller-supplied locator. Output: an s3:// URL. Effects: none. Refuses any
    scheme this server does not read directly, so a caller cannot make the server open an
    arbitrary local path or remote host on its behalf.
    """
    trimmed = locator.strip()
    if trimmed.startswith("b2://"):
        return "s3://" + trimmed[len("b2://") :]
    if trimmed.startswith("s3://"):
        return trimmed
    raise ValueError("locator mode reads s3:// and b2:// only")


def connect(*, memory_only=False):
    """Open one isolated extraction session with bounded memory and threads.

    Inputs: server configuration. Output: DuckDB connection. Effects: session only;
    choose per extraction so sources and temporary tables never leak between jobs. When
    an object-store credential is mounted, httpfs is loaded and one bucket-scoped S3
    secret per configured bucket is installed on this session, so a locator template
    resolves without any source bytes being staged here.
    """
    connection = duckdb.connect(
        config={
            "memory_limit": MEMORY_LIMIT,
            "threads": 2,
            "temp_directory": "" if memory_only else str(ROOT / "spill"),
        }
    )
    # Preserve retained SQL lambdas while changing the execution host/version.
    # DuckDB 2.0 otherwise rejects the existing arrow syntax before execution.
    connection.execute("SET lambda_syntax='ENABLE_SINGLE_ARROW'")
    if not memory_only and B2:
        try:
            connection.execute("LOAD httpfs")
        except Exception:
            return connection
        endpoint = B2["endpoint_url"]
        for index, bucket in enumerate(B2["buckets"]):
            host = endpoint.split("://", 1)[-1].rstrip("/")
            quoted = lambda value: value.replace("'", "''")  # noqa: E731 - one-line literal escape
            try:
                connection.execute(
                    f"CREATE OR REPLACE SECRET propria_b2_{index} (TYPE S3, KEY_ID '{quoted(B2['access_key_id'])}',"
                    f" SECRET '{quoted(B2['secret_access_key'])}', ENDPOINT '{quoted(host)}',"
                    f" REGION '{quoted(B2['region'])}', URL_STYLE 'path', SCOPE 's3://{quoted(bucket)}')"
                )
            except Exception:
                continue
    return connection


def holdings_catalog():
    """Open a read-only Holdings connection on demand using the existing scoped S3 session."""
    global HOLDINGS_CATALOG
    with HOLDINGS_CATALOG_LOCK:
        if HOLDINGS_CATALOG is not None:
            return HOLDINGS_CATALOG
        from holdings import HoldingsCatalog, attach
        from yaml import safe_load

        dsn = Path(os.environ["HOLDINGS_POSTGRES_DSN_FILE"]).read_text(encoding="utf-8").strip()
        policy = safe_load(Path(os.environ["COPY_QUALITY_REGISTRY_FILE"]).read_text(encoding="utf-8"))
        index_path = Path(os.environ["HOLDINGS_INDEX_PATH"])
        relation = os.environ.get("HOLDINGS_CURRENT_RELATION")
        current_path = os.environ.get("HOLDINGS_CURRENT_DATA_PATH")
        if bool(relation) != bool(current_path) or not dsn:
            raise SearchError("unavailable")
        if current_path:
            data_path = current_path
        else:
            data_path = os.environ["HOLDINGS_DATA_PATH"]
            if not data_path or not index_path.is_dir() or (data_path.startswith("s3://") and B2 is None):
                raise SearchError("unavailable")
        connection = connect(memory_only=bool(current_path))
        try:
            attach(connection, dsn, data_path=data_path, override_data_path=bool(current_path),
                   metadata_schema=os.environ["HOLDINGS_METADATA_SCHEMA"], read_only=True)
            options = {"relation": relation} if relation else {}
            HOLDINGS_CATALOG = HoldingsCatalog(connection, index_path, **options,
                                               excluded_qualities=policy["copy_quality"]["excluded"])
        except Exception:
            connection.close()
            raise
        return HOLDINGS_CATALOG


def holdings_lookup(operation, *, authorized_roots, authorized_subject=None, **request):
    """Dispatch curated scoped catalog operations and translate domain errors."""
    from holdings import HoldingsError

    try:
        if operation == "browse":
            from holdings_provider import browse

            return browse(authorized_roots, **request)
        catalog = holdings_catalog()
        if operation == "search":
            if os.environ.get("HOLDINGS_CURRENT_RELATION"):
                from holdings.elastic_projection import search
                with catalog.lock:
                    page = search(catalog, roots=authorized_roots, subject=authorized_subject, **request)
                engine = "elasticsearch"
            else:
                page = catalog.search(roots=authorized_roots, **request)
                engine = "tantivy"
            result = {"items": page["hits"], "next_cursor": page["next_cursor"], "engine": engine,
                      "coverage": page["coverage"], "generation": page["generation"]}
            if "stale_hits_omitted" in page:
                result["stale_hits_omitted"] = page["stale_hits_omitted"]
            return result
        if operation == "resolve":
            from holdings_provider import resolve_current

            return resolve_occurrence(catalog, roots=authorized_roots,
                                      bindings_file=HOLDINGS_RESOLVER_BINDINGS_FILE,
                                      current_lookup=resolve_current, **request)
        if operation == "plan_migration":
            from holdings_plan import plan_migration

            return plan_migration(catalog, roots=authorized_roots, **request)
        if operation == "read":
            from holdings_provider import read

            return read(catalog, authorized_roots, **request)
        if operation == "metadata" and request.get("observation_id"):
            from holdings_http import recorded_filestash_binding

            row = catalog.metadata(roots=authorized_roots, **request)
            return {**row, "read_binding": recorded_filestash_binding(row, HOLDINGS_RESOLVER_BINDINGS_FILE)}
        return getattr(catalog, operation)(roots=authorized_roots, **request)
    except HoldingsError as error:
        raise SearchError(error.code) from None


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
        body = json.dumps(
            {
                "version": duckdb.__version__,
                "templates": sorted(TEMPLATES),
                "operations": sorted(OPERATIONS),
                "max_source_bytes": None,
                "max_output_bytes": None,
                "max_rows": None,
                "max_operation_body_bytes": MAX_OPERATION_BYTES,
                "max_operation_rows": MAX_OPERATION_ROWS,
                "webbed": WEBBED,
                "result_destination": "hosted SurrealDB via caller",
            }
        ).encode()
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
        workbench_operation = self.path.removeprefix(WORKBENCH_PREFIX)
        if (self.path.startswith(WORKBENCH_PREFIX) and workbench_operation in WORKBENCH_OPERATIONS
                and HOLDINGS_WORKBENCH_TOKEN_FILE and HOLDINGS_ROOT_GRANTS_FILE):
            serve_holdings(self, operation=workbench_operation, token_file=HOLDINGS_WORKBENCH_TOKEN_FILE,
                           grants_file=HOLDINGS_ROOT_GRANTS_FILE, lookup=holdings_lookup)
            return
        owner_prefix = "/v1/holdings/owner-gateway/"
        owner_operation = self.path.removeprefix(owner_prefix)
        if (self.path.startswith(owner_prefix) and owner_operation in {"search", "metadata", "resolve"}
                and HOLDINGS_OWNER_GATEWAY_TOKEN_FILE and HOLDINGS_OWNER_GATEWAY_SUBJECT
                and HOLDINGS_ROOT_GRANTS_FILE
                and HOLDINGS_OWNER_GATEWAY_TOKEN_FILE != HOLDINGS_GATEWAY_TOKEN_FILE
                and HOLDINGS_OWNER_GATEWAY_SUBJECT != HOLDINGS_GATEWAY_SUBJECT):
            serve_holdings(self, operation=owner_operation, token_file=HOLDINGS_OWNER_GATEWAY_TOKEN_FILE,
                           grants_file=HOLDINGS_ROOT_GRANTS_FILE, lookup=holdings_lookup,
                           gateway_subject=HOLDINGS_OWNER_GATEWAY_SUBJECT)
            return
        holdings_operation = self.path.removeprefix(GATEWAY_PREFIX)
        if (holdings_operation in GATEWAY_OPERATIONS and self.path.startswith(GATEWAY_PREFIX)
                and HOLDINGS_GATEWAY_TOKEN_FILE and HOLDINGS_GATEWAY_SUBJECT and HOLDINGS_ROOT_GRANTS_FILE):
            serve_holdings(self, operation=holdings_operation, token_file=HOLDINGS_GATEWAY_TOKEN_FILE,
                           grants_file=HOLDINGS_ROOT_GRANTS_FILE, lookup=holdings_lookup,
                           gateway_subject=HOLDINGS_GATEWAY_SUBJECT)
            return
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
        # The catalog's own size and sha256 for the pinned object. The caller reads them
        # from casevault.index.files, so the bound check and the receipt's digest are real
        # even though this server never receives the bytes.
        pinned_size = self.headers.get("X-Propria-Source-Size", "").strip()
        pinned_sha256 = self.headers.get("X-Propria-Source-Sha256", "").strip().lower()
        source_version = self.headers.get("X-Propria-Source-Version") or None
        # Locator mode: the caller pins an object-store locator and sends no bytes, so
        # DuckDB reads the source directly from B2 and nothing is staged on this host.
        # The client asks for it explicitly, because the caller is the only party that
        # knows whether its source is already reachable at a locator.
        locator_mode = self.headers.get("X-Propria-Source-Mode", "") == "locator"
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(422)
            return
        templates = OPERATIONS if operation else TEMPLATES
        if name not in templates or len(locator) > 4096:
            self.send_error(422)
            return
        if pinned_sha256 and (len(pinned_sha256) != 64 or any(c not in "0123456789abcdef" for c in pinned_sha256)):
            self.send_error(422, "Pinned source sha256 must be 64 lowercase hex characters")
            return
        if locator_mode:
            if operation or not locator:
                self.send_error(422, "Locator mode needs a source locator and is not an operations route")
                return
            if B2 is None:
                self.send_error(
                    503, "Locator mode needs a mounted object-store credential (DUCKDB_ELT_B2_CREDENTIALS_FILE)"
                )
                return
            try:
                source_url = _locator_url(locator)
            except ValueError as error:
                self.send_error(422, str(error))
                return
            try:
                size = int(pinned_size)
            except ValueError:
                self.send_error(422, "Locator mode needs the catalog size (X-Propria-Source-Size)")
                return
            if size <= 0:
                self.send_error(422, "Locator source size must be positive")
                return
        elif size <= 0 or (operation and size > MAX_OPERATION_BYTES):
            self.send_error(422)
            return
        if name == SMS_THREADS_TEMPLATE and not locator_mode:
            self.send_error(422, "SMS thread listing requires a B2 locator")
            return
        if source_version is not None and (name != SMS_THREADS_TEMPLATE or not locator_mode):
            self.send_error(422, "An explicit B2 version is only supported for SMS thread listing")
            return
        if name in {"sms_xml", "facebook_messenger_html", "generic_html_document", SMS_THREADS_TEMPLATE} and not WEBBED:
            self.send_error(503, "Retained Webbed extension is unavailable for this engine")
            return
        if not SLOTS.acquire(blocking=False):
            self.send_error(429)
            return
        if operation:
            try:
                self.run_operation(operation, locator, size)
            finally:
                SLOTS.release()
            return
        if locator_mode:
            try:
                self.run_locator(name, source_url, locator, pinned_sha256, source_version)
            finally:
                SLOTS.release()
            return
        started = False
        conn = None
        source_file = None
        try:
            digest = hashlib.sha256()
            remaining = size
            # Keep the temporary source open through the complete query and
            # fetch; closing it earlier would unlink the file before DuckDB
            # opens or scans it. The finally block always removes it.
            source_file = tempfile.NamedTemporaryFile(
                mode="wb", delete=True, dir=str(ROOT), prefix="duckdb-source-"
            )
            while remaining:
                chunk = self.rfile.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise ValueError("incomplete original transfer")
                source_file.write(chunk)
                digest.update(chunk)
                remaining -= len(chunk)
            source_file.flush()
            source_path = source_file.name
            sql = templates[name].replace("__PROPRIA_SOURCE_URL__", source_path.replace("'", "''"))
            sql = sql.replace(
                "b2://__PROPRIA_BUCKET__/__PROPRIA_FOLDER__/", (locator.rsplit("/", 1)[0] + "/").replace("'", "''")
            )
            conn = connect()
            if name in {"sms_xml", "facebook_messenger_html", "generic_html_document", "human-lexical"}:
                conn.execute("LOAD webbed")
            if operation:
                parameters = prepare_operation(conn, name, source)
                result = conn.execute(sql, parameters) if parameters else conn.execute(sql)
            else:
                result = conn.execute(sql)
            columns = [col[0] for col in result.description]
            required = (
                {"record_ordinal", "extraction_status", "native_fields"}
                if name == "human-lexical"
                else {"address_kind", "normalized_address", "samples"}
                if name == "participant-aggregate"
                else {"stored_bytes", "native_fields", "native_metadata"}
            )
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
                    line = (
                        json.dumps(
                            {"record": dict(zip(columns, row, strict=True))}, ensure_ascii=False, allow_nan=False
                        ).encode()
                        + b"\n"
                    )
                    self.wfile.write(line)
            self.wfile.write(
                json.dumps(
                    {
                        "complete": True,
                        "count": count,
                        "duckdb_version": duckdb.__version__,
                        "template": name,
                        "template_sha256": hashlib.sha256(templates[name].encode()).hexdigest(),
                        "source_sha256": digest.hexdigest(),
                        "columns": columns,
                    }
                ).encode()
                + b"\n"
            )
        except Exception as exc:
            if started:
                self.wfile.write(json.dumps({"complete": False, "error_type": type(exc).__name__}).encode() + b"\n")
            else:
                self.send_error(422, "Selected extraction template execution failed")
        finally:
            try:
                if conn is not None:
                    conn.close()
            finally:
                try:
                    if source_file is not None:
                        source_file.close()
                finally:
                    SLOTS.release()

    def run_locator(self, name, source_url, locator, pinned_sha256, source_version=None):
        """Execute one retained template against an object-store locator and stream its rows.

        Inputs: template name, the s3:// URL DuckDB resolves, the caller's original
        locator for the receipt, and the catalog sha256 the caller pinned. Output: NDJSON
        rows plus a terminal count/template receipt. DuckDB normally reads the original
        through httpfs. SMS thread listing reads the requested B2 version and passes
        an in-memory metadata projection to Webbed. Its receipt includes that version.
        The receipt's source_sha256 is the caller's catalog value.
        """
        conn = None
        projection = None
        started = False
        try:
            if name == SMS_THREADS_TEMPLATE:
                projection = os.fdopen(os.memfd_create("sms-threads"), "w+b")
                project_sms_threads(source_url, B2, projection, version_id=source_version)
                projection.flush()
                source_url = f"/proc/self/fd/{projection.fileno()}"
            sql = TEMPLATES[name].replace("__PROPRIA_SOURCE_URL__", source_url.replace("'", "''"))
            if projection is not None:
                sql = sql.replace("__PROPRIA_XML_BYTES__", str(os.fstat(projection.fileno()).st_size))
            sql = sql.replace(
                "b2://__PROPRIA_BUCKET__/__PROPRIA_FOLDER__/", (locator.rsplit("/", 1)[0] + "/").replace("'", "''")
            )
            conn = connect(memory_only=projection is not None)
            if name in {"sms_xml", "facebook_messenger_html", "generic_html_document", SMS_THREADS_TEMPLATE}:
                conn.execute("LOAD webbed")
            result = conn.execute(sql)
            columns = [col[0] for col in result.description]
            if not {"stored_bytes", "native_fields", "native_metadata"} <= set(columns):
                raise ValueError("retained parser column contract differs")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            started = True
            count = 0
            while rows := result.fetchmany(128):
                for row in rows:
                    count += 1
                    line = (
                        json.dumps(
                            {"record": dict(zip(columns, row, strict=True))}, ensure_ascii=False, allow_nan=False
                        ).encode()
                        + b"\n"
                    )
                    self.wfile.write(line)
            self.wfile.write(
                json.dumps(
                    {
                        "complete": True,
                        "count": count,
                        "duckdb_version": duckdb.__version__,
                        "template": name,
                        "template_sha256": hashlib.sha256(TEMPLATES[name].encode()).hexdigest(),
                        "source_locator": locator,
                        **({"source_version": source_version} if source_version is not None else {}),
                        "source_sha256": pinned_sha256 or None,
                        "source_sha256_verified": "caller_catalog_pin",
                        "source_staged": False,
                        "columns": columns,
                    }
                ).encode()
                + b"\n"
            )
        except Exception as exc:
            if started:
                self.wfile.write(json.dumps({"complete": False, "error_type": type(exc).__name__}).encode() + b"\n")
            else:
                self.send_error(422, "Locator extraction failed")
        finally:
            if conn is not None:
                conn.close()
            if projection is not None:
                projection.close()

    def run_operation(self, name, locator, size):
        """Run an existing bounded operation in memory and stream its native rows.

        Inputs: authenticated operation, locator and bounded JSON body. Output:
        NDJSON records plus a terminal count/template receipt. Effects: isolated
        in-memory DuckDB state only; no original or result files, and no spill.
        Pick for native per-conversation ELT and the existing typed operations.
        """
        connection = None
        started = False
        try:
            self.connection.settimeout(300)
            body = self.rfile.read(size)
            if len(body) != size:
                raise ValueError("Incomplete operation transfer")
            payload = json.loads(body)
            native_template = NATIVE_TEMPLATES.get(name)
            sql = native_operation_sql(name) if native_template else OPERATIONS[name]
            connection = connect(memory_only=True)
            if name == "human-lexical":
                connection.execute("LOAD webbed")
            parameters = prepare_operation(connection, name, payload)
            native_input = (
                json.loads(payload["native_document"], parse_int=NumberLexeme, parse_float=NumberLexeme)
                if native_template
                else None
            )
            result = connection.execute(sql, parameters) if parameters else connection.execute(sql)
            columns = [column[0] for column in result.description]
            required = (
                {"stored_bytes", "native_fields", "native_metadata"}
                if native_template
                else {"record_ordinal", "extraction_status", "native_fields"}
                if name == "human-lexical"
                else {"address_kind", "normalized_address", "samples"}
            )
            if not required <= set(columns):
                raise ValueError("Retained operation column contract differs")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            started = True
            count = 0
            while rows := result.fetchmany(128):
                for row in rows:
                    record = dict(zip(columns, row, strict=True))
                    if native_template:
                        record = preserve_native_numbers(
                            record, native_input, name, payload["conversation_offset"]
                        )
                    self.wfile.write(
                        json.dumps({"record": record}, ensure_ascii=False, allow_nan=False).encode() + b"\n"
                    )
                    count += 1
            complete = {
                "complete": True,
                "count": count,
                "duckdb_version": duckdb.__version__,
                "template": name,
                "template_sha256": hashlib.sha256(sql.encode()).hexdigest(),
                "input_sha256": hashlib.sha256(body).hexdigest(),
                "columns": columns,
                "disk_staging": False,
            }
            if native_template:
                complete["columns"] = [*columns, "native_number_lexemes"]
                complete["native_number_contract"] = NATIVE_NUMBER_CONTRACT
                complete["canonical_template_sha256"] = hashlib.sha256(
                    TEMPLATES[native_template[0]].encode()
                ).hexdigest()
            self.wfile.write(json.dumps(complete).encode() + b"\n")
        except Exception as error:
            if started:
                self.wfile.write(json.dumps({"complete": False, "error_type": type(error).__name__}).encode() + b"\n")
            else:
                self.send_error(422, "Retained operation SQL or parameter contract failed")
        finally:
            if connection is not None:
                connection.close()


class NumberLexeme(str):
    """Retain a JSON number's original spelling without converting it to a binary float."""


def preserve_native_numbers(
    row: dict, native_input: list | dict, operation: str = NATIVE_OPERATION, conversation_offset: int = 0
) -> dict:
    """Keep exact numeric values where retained DuckDB JSON canonicalization rounds them.

    Inputs: unchanged retained SQL row and its one raw input conversation. Output:
    the same columns plus relative JSON-pointer-to-number-lexeme companions.
    Effects: none. This is a structural precision repair, not a second field map.
    Consumers can restore Decimal values; original file bytes remain in B2.
    """
    metadata = json.loads(row["native_metadata"], parse_int=NumberLexeme, parse_float=NumberLexeme)
    if operation == "native-claude":
        conversation_index = int(metadata["conversation_index"]) - conversation_offset
        conversation = native_input[conversation_index] if isinstance(native_input, list) else native_input
        if row["record_status"] == "envelope":
            original = {key: value for key, value in conversation.items() if key != "chat_messages"}
        else:
            original = conversation["chat_messages"][int(metadata["message_index"])]
    else:
        original = native_input[0] if native_input else None
        key = metadata.get("mapping_key")
        if key is not None and isinstance(original, dict) and isinstance(original.get("mapping"), dict):
            original = original["mapping"].get(key)
        elif isinstance(original, dict) and isinstance(original.get("mapping"), dict):
            original = {k: v for k, v in original.items() if k != "mapping"}
    canonical = metadata.get("source_row")
    lexemes = {}
    stack = [(original, canonical, "")]
    while stack:
        source, converted, pointer = stack.pop()
        if isinstance(source, NumberLexeme):
            if (
                not isinstance(converted, NumberLexeme)
                or Decimal(source) != Decimal(converted)
                or Decimal(source) != Decimal(str(float(source)))
            ):
                lexemes[pointer] = str(source)
        elif isinstance(source, dict):
            target = converted if isinstance(converted, dict) else {}
            for field, value in source.items():
                escaped = field.replace("~", "~0").replace("/", "~1")
                stack.append((value, target.get(field), pointer + "/" + escaped))
        elif isinstance(source, list):
            target = converted if isinstance(converted, list) else []
            for index, value in enumerate(source):
                stack.append((value, target[index] if index < len(target) else None, pointer + "/" + str(index)))
    return {**row, "native_number_lexemes": lexemes}


def native_operation_sql(operation=NATIVE_OPERATION):
    """Bind one unchanged native conversation to its retained field mapping.

    Inputs: the deployed retained template. Output: parameterized equivalent SQL
    and an explicit export-position parameter. Effects: none. Marker checks fail
    at this operation when the canonical template changes; no second field map.
    """
    source = "SELECT content::JSON AS document FROM read_text('__PROPRIA_SOURCE_URL__')"
    template_name, ordinal_key = NATIVE_TEMPLATES[operation]
    ordinal = f"try_cast({ordinal_key} AS BIGINT) AS conversation_index"
    template = TEMPLATES[template_name]
    if template.count(source) != 1 or template.count(ordinal) != 1:
        raise ValueError("Native input adapter requires the current retained template markers")
    return template.replace(source, "SELECT $native_document::JSON AS document", 1).replace(
        ordinal, f"try_cast({ordinal_key} AS BIGINT) + $conversation_offset AS conversation_index", 1
    )


def prepare_operation(connection, name, source):
    """Bind one retained lexical or participant template without accepting SQL.

    Inputs: authenticated JSON operation and isolated connection. Outputs: named
    lexical parameters or a typed participant input table. Effects: session-local
    table only; choose for callers whose existing parser output is not a source file.
    """
    body = source if isinstance(source, dict) else json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        raise ValueError("operation body must be an object")
    if name in NATIVE_TEMPLATES:
        if (
            set(body) != {"native_document", "conversation_offset"}
            or not isinstance(body["native_document"], str)
            or type(body["conversation_offset"]) is not int
            or body["conversation_offset"] < 0
        ):
            raise ValueError("Native conversation operation requires exact input and export offset")
        return body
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
        if (
            not isinstance(row, dict)
            or set(row) != {"id", "record_ordinal", "occurred_at", "normalized_payload"}
            or not isinstance(row["id"], str)
            or not row["id"]
            or type(row["record_ordinal"]) is not int
            or not isinstance(row["normalized_payload"], dict)
        ):
            raise ValueError("participant message contract differs")
    connection.execute(
        """CREATE TEMP TABLE participant_input AS
        SELECT json_extract_string(value, '$.id') AS id,
          CAST(json_extract(value, '$.record_ordinal') AS BIGINT) AS record_ordinal,
          CAST(json_extract_string(value, '$.occurred_at') AS TIMESTAMPTZ) AS occurred_at,
          json_extract(value, '$.normalized_payload') AS normalized_payload
        FROM json_each(CAST(? AS JSON), '$.messages')""",
        [json.dumps(body, ensure_ascii=False)],
    )
    return None


def main():
    """Start the owner-requested dedicated DuckDB 2.0 server with explicit authentication.

    Inputs: mounted server token and own storage. Output: Quack and ELT listeners.
    Effects: dedicated session/server only; no PG extension or production cutover.
    """
    global WEBBED
    if duckdb.__version__.split(".", 1)[0] != "2" or len(TOKEN) < 32:
        raise RuntimeError("DuckDB 2.x and mounted token required")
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
    server.execute(
        "CALL quack_serve('quack:0.0.0.0:9494', allow_other_hostname=true, disable_ssl=true, token='" + quoted + "')"
    )
    listener = ThreadingHTTPServer(("0.0.0.0", 9495), Handler)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=listener.shutdown).start())
    print("Dedicated DuckDB 2.0.0 ready: Quack 9494, retained ELT transport 9495", flush=True)
    listener.serve_forever()


if __name__ == "__main__":
    main()
