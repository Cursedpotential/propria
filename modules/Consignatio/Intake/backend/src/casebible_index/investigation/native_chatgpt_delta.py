"""Publish sealed native ChatGPT Delta generations through the existing Activity worker."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import tempfile
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from temporalio import activity
from temporalio.exceptions import ApplicationError

_TABLE_NAMES = ("conversations", "mapping_nodes", "message_parts", "batch_manifest")
_SOURCE_FIELDS = (
    "source_occurrence_id",
    "source_version_id",
    "source_uri",
    "unit_id",
    "membership_revision",
    "processing_generation",
    "account_scope",
)
_COUNTS = ("conversations", "mapping_nodes", "message_parts")


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _location(uri, scheme):
    parsed = urlsplit(uri)
    key = parsed.path.strip("/")
    if parsed.scheme != scheme or not parsed.netloc or not key or parsed.query or parsed.fragment:
        raise ValueError(f"Expected a plain {scheme} bucket/key locator")
    if any(segment in {"", ".", ".."} for segment in key.split("/")) or "\\" in key or "%" in key:
        raise ValueError("Invalid object locator")
    return parsed.netloc, key


class _Runtime:
    """Bind Unity metadata, the registered source volume, and a disjoint derived root."""

    def __init__(self):
        import boto3
        from botocore.config import Config

        self.base = (
            os.environ["PROPRIA_NATIVE_CHATGPT_UNITY_URL"].rstrip("/") + "/api/2.1/unity-catalog"
        )
        self.volume = os.environ["PROPRIA_NATIVE_CHATGPT_UNITY_VOLUME"]
        self.catalog, self.schema, _ = self.volume.split(".")
        self.root = os.environ["PROPRIA_NATIVE_CHATGPT_DELTA_ROOT"].rstrip("/")
        self.bucket, self.root_key = _location(self.root, "s3")
        config_path = os.environ.get(
            "PROPRIA_NATIVE_CHATGPT_B2_CONFIG", "/run/secrets/casebible-b2.json"
        )
        self.config = json.loads(Path(config_path).read_text())
        self.client = boto3.client(
            "s3",
            endpoint_url=self.config["endpoint_url"],
            region_name=self.config["region"],
            aws_access_key_id=self.config["access_key_id"],
            aws_secret_access_key=self.config["secret_access_key"],
            aws_session_token=self.config.get("session_token"),
            config=Config(
                signature_version="s3v4",
                connect_timeout=8,
                read_timeout=30,
                s3={"addressing_style": "path"},
            ),
        )

    def unity(self, path, payload=None):
        """Read or register catalog metadata using the configured internal Unity API."""
        request = Request(
            self.base + path,
            data=_json(payload).encode() if payload is not None else None,
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=20) as response:
            return json.load(response)

    def source(self, source):
        """Open the exact original version only if the registered external volume covers it."""
        volume = self.unity("/volumes/" + quote(self.volume, safe="."))
        source_bucket, source_prefix = _location(volume["storage_location"], "s3")
        bucket, key = _location(source["source_uri"], "b2")
        if bucket != source_bucket or not key.startswith(source_prefix + "/"):
            raise ValueError("Source lies outside the registered Unity volume")
        if self.bucket == source_bucket and (
            self.root_key == source_prefix
            or self.root_key.startswith(source_prefix + "/")
            or source_prefix.startswith(self.root_key + "/")
        ):
            raise ValueError("Derived Delta storage overlaps the original source volume")
        version = source["source_version_id"]
        if not version or version == "null":
            raise ValueError("Source version is required")
        result = self.client.get_object(Bucket=bucket, Key=key, VersionId=version)
        if result.get("VersionId") != version:
            result["Body"].close()
            raise ValueError("Original version readback differs from the request")
        return result["Body"]

    def connect(self, *, remote=False):
        """Open a dedicated DuckDB session with optional derived-only object-store access."""
        import duckdb

        config = {"threads": 2, "memory_limit": "512MB"}
        if extensions := os.environ.get("PROPRIA_NATIVE_CHATGPT_DUCKDB_EXTENSIONS"):
            config["extension_directory"] = extensions
        db = duckdb.connect(":memory:", config=config)
        db.execute("LOAD delta")
        if remote:
            db.execute("LOAD httpfs")
            cfg = self.config
            endpoint = urlsplit(cfg["endpoint_url"])
            values = [
                cfg["access_key_id"],
                cfg["secret_access_key"],
                cfg["region"],
                endpoint.netloc,
                self.root + "/",
            ]
            key, secret, region, host, scope = [
                "'" + value.replace("'", "''") + "'" for value in values
            ]
            db.execute(
                f"CREATE SECRET (TYPE s3, KEY_ID {key}, SECRET {secret}, REGION {region}, "
                f"ENDPOINT {host}, URL_STYLE 'path', SCOPE {scope})"
            )
        return db

    def stage_manifest(self, key, version=None):
        """Open a staged manifest by version or recover its committed version on retry."""
        from botocore.exceptions import ClientError

        request = {"Bucket": self.bucket, "Key": key}
        if version:
            request["VersionId"] = version
        try:
            response = self.client.get_object(**request)
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404 and not version:
                return None
            raise
        actual = response.get("VersionId")
        with closing(response["Body"]) as body:
            manifest = json.load(body)
        if not actual or (version and actual != version):
            raise ValueError("Stage manifest version could not be verified")
        return manifest, actual


def _generation_key(generation):
    """Encode a generation as a storage identifier without changing its identity."""
    return hashlib.sha256(generation.encode()).hexdigest()


@contextmanager
def _generation_lock(key):
    """Serialize retries on the existing shared worker lock volume."""
    import fcntl

    lock_root = Path(os.environ["INTAKE_LOCK_DIR"])
    lock_root.mkdir(parents=True, exist_ok=True)
    with (lock_root / ("native-chatgpt-" + key + ".lock")).open("a+b") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def _stage_receipt(runtime, key, version, manifest):
    return {
        "generation_id": manifest["source"]["processing_generation"],
        "stage_manifest_uri": f"s3://{runtime.bucket}/{key}",
        "stage_manifest_version": version,
        "counts": {name: table["rows"] for name, table in manifest["tables"].items()},
    }


def _stage(source):
    from server.analysis.chatgpt_delta_generation import stage_chatgpt_delta

    if any(not isinstance(source.get(k), str) or not source[k].strip() for k in _SOURCE_FIELDS):
        raise ValueError("Native ChatGPT input requires exact source and membership pins")
    source = {key: source[key] for key in _SOURCE_FIELDS}
    runtime = _Runtime()
    generation = _generation_key(source["processing_generation"])
    prefix = f"{runtime.root_key}/{generation}"
    key = prefix + "/stage.json"
    with _generation_lock(generation):
        existing = runtime.stage_manifest(key)
        if existing is not None:
            manifest, version = existing
            if manifest["source"] != source:
                raise ValueError("Generation already belongs to a different source request")
            return _stage_receipt(runtime, key, version, manifest)
        attempt = prefix + "/sealed/" + uuid.uuid4().hex
        scratch = Path(tempfile.mkdtemp(prefix="native-chatgpt-"))
        output = scratch / "tables"
        output.mkdir()
        with closing(runtime.source(source)) as stream, runtime.connect() as db:
            tables = stage_chatgpt_delta(stream, source, output, db)
            for name, table in tables.items():
                table["location"] = f"s3://{runtime.bucket}/{attempt}/{name}"
                table["columns"] = db.execute(f"DESCRIBE {name}.{name}").fetchall()
            manifest = {"source": source, "tables": tables}
            path = (output / "batch_manifest").as_uri().replace("'", "''")
            db.execute(f"ATTACH '{path}' AS batch_manifest (TYPE delta)")
            db.execute("CREATE TABLE batch_manifest.batch_manifest (manifest_json VARCHAR)")
            db.execute("INSERT INTO batch_manifest.batch_manifest VALUES (?)", [_json(manifest)])
        # Each attempt gets fresh object names. Publish the Delta logs after data files.
        files = sorted(
            (p for p in output.rglob("*") if p.is_file()),
            key=lambda p: (p.parent.name == "_delta_log", p.as_posix()),
        )
        object_versions = {}
        for path in files:
            object_key = f"{attempt}/{path.relative_to(output).as_posix()}"
            with path.open("rb") as file:
                runtime.client.upload_fileobj(file, runtime.bucket, object_key)
            head = runtime.client.head_object(Bucket=runtime.bucket, Key=object_key)
            if not head.get("VersionId") or head["ContentLength"] != path.stat().st_size:
                raise ValueError("Staged Delta object failed exact length or version readback")
            object_versions[object_key] = head["VersionId"]
        manifest["object_versions"] = object_versions
        manifest["manifest_location"] = f"s3://{runtime.bucket}/{attempt}/batch_manifest"
        with runtime.connect(remote=True) as db:
            _verify_tables(db, manifest)
        result = runtime.client.put_object(
            Bucket=runtime.bucket,
            Key=key,
            Body=_json(manifest).encode(),
            ContentType="application/json",
        )
        if not result.get("VersionId"):
            raise ValueError("Stage manifest publication returned no immutable version")
        stored, version = runtime.stage_manifest(key, result["VersionId"])
        if stored != json.loads(_json(manifest)):
            raise ValueError("Stage manifest readback differs from staged publication")
        return _stage_receipt(runtime, key, version, stored)


def _verify_tables(db, manifest):
    for name, table in manifest["tables"].items():
        count = db.execute(
            "SELECT count(*) FROM delta_scan(?, version => ?)",
            [table["location"], table["delta_version"]],
        ).fetchone()[0]
        if count != table["rows"]:
            raise ValueError(f"Delta readback count differs for {name}")
    value = db.execute(
        "SELECT manifest_json FROM delta_scan(?, version => 1)", [manifest["manifest_location"]]
    ).fetchall()
    expected = {key: manifest[key] for key in ("source", "tables")}
    if value != [(_json(expected),)]:
        raise ValueError("Sealed Delta batch manifest failed readback")


def _metadata(runtime, generation, name, location, columns):
    """Register a sealed external table once and read its Unity identity and exact location back."""
    short_name = "native_" + generation + "_" + name
    full_name = f"{runtime.catalog}.{runtime.schema}.{short_name}"
    path = "/tables/" + quote(full_name, safe=".")
    type_map = {"VARCHAR": ("STRING", "string", "string"), "BIGINT": ("LONG", "bigint", "long")}
    expected_columns = []
    for position, (column, dtype, *_) in enumerate(columns):
        kind, sql, delta_type = type_map[dtype]
        expected_columns.append(
            {
                "name": column,
                "type_name": kind,
                "type_text": sql,
                "position": position,
                "nullable": True,
                "type_json": _json(
                    {"name": column, "type": delta_type, "nullable": True, "metadata": {}}
                ),
            }
        )
    try:
        registered = runtime.unity(path)
    except HTTPError as error:
        if error.code != 404:
            raise
        runtime.unity(
            "/tables",
            {
                "name": short_name,
                "catalog_name": runtime.catalog,
                "schema_name": runtime.schema,
                "table_type": "EXTERNAL",
                "data_source_format": "DELTA",
                "storage_location": location,
                "columns": expected_columns,
            },
        )
        registered = runtime.unity(path)
    if (
        registered["storage_location"].rstrip("/") != location
        or registered["data_source_format"] != "DELTA"
        or not registered.get("table_id")
    ):
        raise ValueError("Unity table conflicts with the sealed generation")
    if [(c["name"], c["type_name"]) for c in registered["columns"]] != [
        (c["name"], c["type_name"]) for c in expected_columns
    ]:
        raise ValueError("Unity table columns differ from the sealed generation")
    return full_name


def _register(receipt):
    runtime = _Runtime()
    generation = _generation_key(receipt["generation_id"])
    manifest_key = f"{runtime.root_key}/{generation}/stage.json"
    if (
        receipt["stage_manifest_uri"] != f"s3://{runtime.bucket}/{manifest_key}"
        or not receipt["stage_manifest_version"]
    ):
        raise ValueError("Stage receipt must name its exact derived manifest and version")
    with _generation_lock(generation):
        manifest, version = runtime.stage_manifest(manifest_key, receipt["stage_manifest_version"])
        if _stage_receipt(runtime, manifest_key, version, manifest) != receipt:
            raise ValueError("Stage receipt differs from its pinned manifest")
        for key, expected in manifest["object_versions"].items():
            if not key.startswith(f"{runtime.root_key}/{generation}/sealed/"):
                raise ValueError("Stage manifest object is outside the derived generation")
            latest = runtime.client.head_object(Bucket=runtime.bucket, Key=key)
            if latest.get("VersionId") != expected:
                raise ValueError("A staged Delta object has a different current provider version")
        with runtime.connect(remote=True) as db:
            _verify_tables(db, manifest)
        for name in _COUNTS:
            table = manifest["tables"][name]
            _metadata(runtime, generation, name, table["location"], table["columns"])
        # Publish the completed generation only after every required table has read back.
        table = _metadata(
            runtime,
            generation,
            "batch_manifest",
            manifest["manifest_location"],
            [("manifest_json", "VARCHAR")],
        )
    return {
        "generation_id": receipt["generation_id"],
        "manifest_table": table,
        "counts": receipt["counts"],
    }


def _projection_rows(receipt):
    """Yield manifest-selected Delta rows after checking every registered storage location."""
    runtime = _Runtime()
    generation = _generation_key(receipt["generation_id"])
    name_prefix = f"{runtime.catalog}.{runtime.schema}.native_{generation}_"
    if receipt["manifest_table"] != name_prefix + "batch_manifest":
        raise ValueError("Registered receipt names a different generation")
    sealed_root = f"{runtime.root}/{generation}/sealed/"

    def location(name):
        table = runtime.unity("/tables/" + quote(name_prefix + name, safe="."))
        value = table["storage_location"].rstrip("/")
        if (
            table["data_source_format"] != "DELTA"
            or not value.startswith(sealed_root)
            or not value.endswith("/" + name)
        ):
            raise ValueError("Unity table location is outside its sealed generation")
        return value

    with runtime.connect(remote=True) as db:
        rows = db.execute(
            "SELECT manifest_json FROM delta_scan(?, version => 1)", [location("batch_manifest")]
        ).fetchall()
        if len(rows) != 1:
            raise ValueError("Registered batch manifest must contain one row")
        manifest = json.loads(rows[0][0])
        if (
            manifest["source"]["processing_generation"] != receipt["generation_id"]
            or {name: table["rows"] for name, table in manifest["tables"].items()}
            != receipt["counts"]
        ):
            raise ValueError("Registered receipt differs from its Delta manifest")
        for name in _COUNTS:
            table = manifest["tables"][name]
            if location(name) != table["location"]:
                raise ValueError("Registered location differs from its Delta manifest")
            result = db.execute(
                "SELECT * FROM delta_scan(?, version => ?)",
                [table["location"], table["delta_version"]],
            )
            names = [column[0] for column in result.description]
            while batch := result.fetchmany(128):
                yield name, [dict(zip(names, values, strict=True)) for values in batch]


@activity.defn(name="stage_native_chatgpt_delta")
async def stage_native_chatgpt_delta(source: dict) -> dict:
    """Stage one versioned export into verified B2 Delta tables and return its manifest."""
    try:
        return await _working(_stage, source)
    except (ValueError, KeyError) as exc:
        raise ApplicationError(str(exc), type="NativeChatGPTInvalid", non_retryable=True) from None
    except Exception:
        raise ApplicationError(
            "Native ChatGPT staging failed; retry uses the same generation",
            type="NativeChatGPTStageFailed",
        ) from None


@activity.defn(name="register_native_chatgpt_delta")
async def register_native_chatgpt_delta(receipt: dict) -> dict:
    """Register the staged Delta tables and expose their verified batch manifest in Unity."""
    try:
        return await _working(_register, receipt)
    except (ValueError, KeyError) as exc:
        raise ApplicationError(str(exc), type="NativeChatGPTInvalid", non_retryable=True) from None
    except Exception:
        raise ApplicationError(
            "Native ChatGPT Unity registration failed", type="NativeChatGPTRegisterFailed"
        ) from None


async def _save_projection_receipt(store, record, output):
    """Publish completion while preserving previously frozen dispatch metadata."""
    await store._query("UPSERT $record MERGE $receipt;", {"record": record, "receipt": output})
    stored = (
        await store._query(
            "SELECT generation_id, projection_receipt_id, counts FROM ONLY $record;",
            {"record": record},
        )
    )[0]
    if stored != output:
        raise ValueError("Hosted projection receipt differs from readback")


@activity.defn(name="project_native_chatgpt_delta")
async def project_native_chatgpt_delta(receipt: dict) -> dict:
    """Project a Unity-published generation into hosted context with stable references."""
    from surrealdb import RecordID

    from .synapse_activity import graph_session

    generation = receipt["generation_id"]
    key = _generation_key(generation)
    output = {
        "generation_id": generation,
        "projection_receipt_id": key,
        "counts": receipt["counts"],
    }
    rows = _projection_rows(receipt)
    try:
        async with graph_session("native-chatgpt-export") as (store, _, _):
            await store._query(
                "DEFINE TABLE IF NOT EXISTS context_native_chatgpt SCHEMALESS; "
                "DEFINE TABLE IF NOT EXISTS context_native_chatgpt_receipt SCHEMALESS; "
                "DEFINE INDEX IF NOT EXISTS context_native_chatgpt_by_generation "
                "ON context_native_chatgpt "
                "FIELDS generation_id, kind;"
            )
            while page := await asyncio.to_thread(next, rows, None):
                kind, batch = page
                records = []
                for row in batch:
                    identity = _generation_key(
                        _json([generation, kind, row["native_json_pointer"]])
                    )
                    records.append(
                        {
                            "record": RecordID("context_native_chatgpt", identity),
                            "content": {
                                **row,
                                "generation_id": generation,
                                "kind": kind,
                                "context_only": True,
                            },
                        }
                    )
                await store._query(
                    "FOR $entry IN $rows { LET $record = $entry.record; "
                    "UPSERT $record CONTENT $entry.content; };",
                    {"rows": records},
                )
                activity.heartbeat(kind, batch[-1]["native_json_pointer"])
            for name, expected in receipt["counts"].items():
                result = (
                    await store._query(
                        "SELECT count() AS total FROM context_native_chatgpt "
                        "WHERE generation_id = $generation AND kind = $kind GROUP ALL;",
                        {"generation": generation, "kind": name},
                    )
                )[0]
                if (result[0]["total"] if result else 0) != expected:
                    raise ValueError(
                        "Hosted native generation count differs from the registered Delta batch"
                    )
            record = RecordID("context_native_chatgpt_receipt", key)
            await _save_projection_receipt(store, record, output)
        return output
    except (ValueError, KeyError) as exc:
        raise ApplicationError(str(exc), type="NativeChatGPTInvalid", non_retryable=True) from None
    except Exception:
        raise ApplicationError(
            "Native ChatGPT hosted projection failed", type="NativeChatGPTProjectionFailed"
        ) from None
    finally:
        await asyncio.to_thread(rows.close)


async def _working(function, value):
    """Heartbeat a blocking store operation without blocking the other worker activities."""
    task = asyncio.create_task(asyncio.to_thread(function, value))
    while True:
        done, _ = await asyncio.wait({task}, timeout=10)
        if done:
            return task.result()
        activity.heartbeat()


ACTIVITIES = [
    stage_native_chatgpt_delta,
    register_native_chatgpt_delta,
    project_native_chatgpt_delta,
]
