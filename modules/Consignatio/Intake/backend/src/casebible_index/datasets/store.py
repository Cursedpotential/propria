"""Persist fresh dataset revisions as canonical JSON through actual SurrealFS.

Inputs: an authenticated filesystem and shared writer-lock factory. Outputs:
revision-pinned data and readback receipts. Effects: versioned derived JSON and
a small head catalog only; never reads old Intake data or mutates originals.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

from .models import (
    ArtifactCreate,
    ChunkCreate,
    ChunkUpdate,
    DatasetCreate,
    DatasetUpdate,
    DocumentCreate,
    DocumentUpdate,
    MetadataUpdate,
    RetrievalTest,
)

CONTRACT = "propria-datasets-v1"
MAX_BYTES = 16 * 1024 * 1024
MAX_DOCUMENTS = 2000
MAX_CHUNKS = 10000
MAX_ARTIFACTS = 1000
MAX_DATASETS = 1000
MAX_LOGS = 500


class DatasetError(RuntimeError):
    """Report a concrete operation failure with a safe API status.

    Inputs: message and HTTP status. Outputs: typed error. Effects: none;
    distinguish absence/conflict/unavailability instead of returning empty success.
    """

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def canonical(value: Any) -> str:
    """Encode lossless bounded native JSON for immutable payload comparison.

    Inputs: JSON-compatible value. Outputs: canonical text. Effects: none;
    use for persistence, digest checks and request identity.
    """
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def now() -> str:
    """Produce an actual operation timestamp in UTC.

    Inputs: none. Outputs: ISO timestamp. Effects: wall-clock read only; never
    use operation time as an inferred source occurrence or discovery time.
    """
    return datetime.now(UTC).isoformat()


def identifier(value: str) -> str:
    """Validate an application-owned ID before building a private filesystem path.

    Inputs: opaque ID. Outputs: unchanged validated ID. Effects: none; source
    occurrence IDs remain opaque values and are not treated as filesystem paths.
    """
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise DatasetError("Invalid dataset object identifier", 422)
    return value


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class DatasetStore:
    """Use a fresh actor-private filesystem root with immutable dataset revisions.

    Inputs: real SurrealFS, authenticated actor and DB-wide shared lock factory.
    Outputs: canonical payloads and metadata-only catalog. Effects: explicit
    versioned writes; callers must share the host lock volume across workers.
    """

    def __init__(self, fs, actor: str, lock: Callable, matter_id: str | None = None):
        self.fs = fs
        self.actor = identifier(actor)
        self.lock = lock
        self.matter_id = matter_id
        suffix = "/" + _hash(matter_id) if matter_id else ""
        self.root = f"/home/{self.actor}/datasets-v1{suffix}"

    async def _mkdir(self, path: str) -> None:
        current = ""
        for part in path.strip("/").split("/"):
            current += "/" + part
            if not await self.fs.exists(current):
                await self.fs.mkdir(current)

    async def _catalog(self) -> dict:
        path = self.root + "/catalog.json"
        if not await self.fs.exists(path):
            return {"contract": CONTRACT, "heads": {}}
        text = await self.fs.read_text(path)
        if len(text.encode()) > MAX_BYTES:
            raise DatasetError("Dataset catalog exceeds explicit storage bound", 413)
        value = json.loads(text)
        if value.get("contract") != CONTRACT or not isinstance(value.get("heads"), dict):
            raise DatasetError("Dataset catalog has an unsupported contract", 503)
        return value

    async def _load(self, dataset_id: str, catalog: dict | None = None, *, deleted=False) -> dict:
        identifier(dataset_id)
        if catalog is None:
            catalog = await self._catalog()
        head = catalog["heads"].get(dataset_id)
        if head is None or (head["status"] == "deleted" and not deleted):
            raise DatasetError("Dataset not found", 404)
        path = head["path"]
        if not path.startswith(f"{self.root}/{dataset_id}/revisions/") or not path.endswith(
            ".json"
        ):
            raise DatasetError("Stored dataset path differs from its authority", 503)
        text = await self.fs.read_text(path)
        if len(text.encode()) > MAX_BYTES or _hash(text) != head["sha256"]:
            raise DatasetError("Dataset payload readback differs from its revision", 503)
        value = json.loads(text)
        if (
            value.get("contract") != CONTRACT
            or value.get("id") != dataset_id
            or value.get("revision") != head["revision"]
            or value.get("actor") != self.actor
        ):
            raise DatasetError("Dataset payload identity differs", 503)
        return value

    async def _commit(self, value: dict, catalog: dict, operation: str, target: str) -> None:
        value["updated_at"] = now()
        value["logs"].append(
            {
                "id": uuid4().hex,
                "operation": operation,
                "target_id": target,
                "dataset_revision": value["revision"],
                "actor": self.actor,
                "at": value["updated_at"],
                "status": "succeeded",
            }
        )
        value["logs"] = value["logs"][-MAX_LOGS:]
        text = canonical(value)
        if len(text.encode()) > MAX_BYTES:
            raise DatasetError("Dataset revision exceeds explicit sixteen MiB bound", 413)
        path = f"{self.root}/{value['id']}/revisions/{value['revision']}-{uuid4().hex}.json"
        await self._mkdir(path.rsplit("/", 1)[0])
        await self.fs.write_text(path, text)
        if await self.fs.read_text(path) != text:
            raise DatasetError("New dataset payload did not pass readback", 503)
        catalog["heads"][value["id"]] = {
            "revision": value["revision"],
            "path": path,
            "sha256": _hash(text),
            "status": value["status"],
        }
        catalog_text = canonical(catalog)
        await self.fs.write_text(self.root + "/catalog.json", catalog_text)
        if await self.fs.read_text(self.root + "/catalog.json") != catalog_text:
            raise DatasetError("Dataset catalog did not pass readback", 503)

    async def mutate(
        self, dataset_id: str, expected: int, operation: str, target: str, change: Callable
    ) -> dict:
        """Apply one revision-checked mutation under the existing shared host lock.

        Inputs: exact dataset/revision and pure transformation. Outputs: saved
        snapshot. Effects: one immutable payload and head update; failures leave
        original source bytes untouched and never erase prior dataset revisions.
        """
        async with self.lock():
            catalog = await self._catalog()
            value = await self._load(dataset_id, catalog)
            if value["revision"] != expected:
                raise DatasetError("Dataset changed; reload its current revision")
            change(value)
            value["revision"] += 1
            await self._commit(value, catalog, operation, target)
            return value

    def summary(self, value: dict) -> dict:
        """Return dataset settings and active counts without copying derivative bodies.

        Inputs: canonical snapshot. Outputs: operator-facing dataset. Effects:
        none; choose list/detail responses instead of exporting private internals.
        """
        return {
            key: copy.deepcopy(value[key])
            for key in (
                "id",
                "name",
                "description",
                "revision",
                "status",
                "config",
                "metadata_fields",
                "created_at",
                "updated_at",
            )
        } | {
            "counts": {
                kind: sum(row.get("status") != "deleted" for row in value[kind].values())
                for kind in ("documents", "chunks", "artifacts")
            }
        }

    async def list_datasets(self, cursor: str | None = None, limit: int = 50) -> dict:
        """List only explicitly created datasets in this fresh actor scope.

        Inputs: bounded page/cursor. Outputs: dataset summaries. Effects: reads
        only; legacy context, unit catalog and historical Intake rows are never read.
        """
        catalog = await self._catalog()
        stamp = _hash(canonical(catalog))
        ids = sorted(key for key, head in catalog["heads"].items() if head["status"] != "deleted")
        offset = self._offset(cursor, stamp, "datasets", limit)
        items = [
            self.summary(await self._load(key, catalog)) for key in ids[offset : offset + limit]
        ]
        return {
            "items": items,
            "next_cursor": self._cursor(stamp, "datasets", offset + limit)
            if offset + limit < len(ids)
            else None,
        }

    async def create(self, body: DatasetCreate) -> dict:
        """Create an actually empty dataset without importing or reusing historical rows.

        Inputs: dataset labels/config. Outputs: persisted dataset summary. Effects:
        add-only revision plus head catalog; original/catalog authority is unchanged.
        """
        async with self.lock():
            catalog = await self._catalog()
            if len(catalog["heads"]) >= MAX_DATASETS:
                raise DatasetError("Dataset catalog reached its explicit bound", 413)
            key, timestamp = uuid4().hex, now()
            value = {
                "contract": CONTRACT,
                "actor": self.actor,
                "matter_id": self.matter_id,
                "id": key,
                "revision": 1,
                "status": "active",
                "name": body.name,
                "description": body.description,
                "config": body.config.model_dump(mode="json"),
                "created_at": timestamp,
                "updated_at": timestamp,
                "metadata_fields": [],
                "documents": {},
                "chunks": {},
                "artifacts": {},
                "logs": [],
            }
            await self._commit(value, catalog, "dataset.create", key)
            return self.summary(value)

    async def get(self, dataset_id: str) -> dict:
        """Read one dataset from its exact stored payload and verified head digest.

        Inputs: dataset ID. Outputs: summary. Effects: read only; absence is 404,
        storage failure is an error and never a fabricated empty dataset.
        """
        return self.summary(await self._load(dataset_id))

    async def update(self, dataset_id: str, body: DatasetUpdate) -> dict:
        """Persist settings without dispatching processing or changing original identity.

        Inputs: expected revision and patch. Outputs: new summary. Effects: one
        derived revision; configuration alone never marks a document as processed.
        """
        patch = body.model_dump(exclude_none=True, exclude={"expected_revision"}, mode="json")

        def change(value):
            if body.config is not None and any(
                row.get("active_run") for row in value["documents"].values()
            ):
                raise DatasetError(
                    "Cancel active runs before changing dataset processing configuration"
                )
            value.update(patch)

        value = await self.mutate(
            dataset_id,
            body.expected_revision,
            "dataset.update",
            dataset_id,
            change,
        )
        return self.summary(value)

    async def delete(self, dataset_id: str, expected: int) -> dict:
        """Remove a dataset from active use while retaining recoverable derived history.

        Inputs: dataset and displayed revision. Outputs: deleted summary. Effects:
        derived tombstone only; never deletes or relocates original bytes/catalog.
        """

        def change(value):
            if any(document.get("active_run") for document in value["documents"].values()):
                raise DatasetError("Cancel active processing runs before deleting this dataset")
            value.update(status="deleted")

        value = await self.mutate(
            dataset_id,
            expected,
            "dataset.delete",
            dataset_id,
            change,
        )
        return self.summary(value)

    @staticmethod
    def _row(value: dict, section: str, key: str) -> dict:
        identifier(key)
        row = value[section].get(key)
        if row is None or row.get("status") == "deleted":
            raise DatasetError(f"Dataset {section.rstrip('s')} not found", 404)
        return row

    @staticmethod
    def _cursor(stamp: str, section: str, offset: int) -> str:
        return base64.urlsafe_b64encode(canonical([stamp, section, offset]).encode()).decode()

    @staticmethod
    def _offset(cursor: str | None, stamp: str, section: str, limit: int) -> int:
        if type(limit) is not int or not 1 <= limit <= 200:
            raise DatasetError("Page size must be between 1 and 200", 422)
        if not cursor:
            return 0
        try:
            selected, kind, offset = json.loads(
                base64.b64decode(cursor, altchars=b"-_", validate=True)
            )
            if selected != stamp or kind != section or type(offset) is not int or offset < 0:
                raise ValueError()
            return offset
        except (ValueError, TypeError, UnicodeError):
            raise DatasetError("Cursor selection changed; reload this dataset", 409) from None

    async def page(
        self,
        dataset_id: str,
        section: str,
        *,
        cursor=None,
        limit=50,
        document_id: str | None = None,
    ) -> dict:
        """Page complete current records with cursors pinned to dataset revision/filter.

        Inputs: dataset, section, optional document and bounded page. Outputs:
        lossless rows and continuation. Effects: reads only; never silently truncates.
        """
        if section not in {"documents", "chunks", "artifacts", "logs"}:
            raise DatasetError("Unknown dataset section", 422)
        value = await self._load(dataset_id)
        if document_id:
            self._row(value, "documents", document_id)
        rows = value[section] if section == "logs" else list(value[section].values())
        rows = [
            row
            for row in rows
            if row.get("status") != "deleted"
            and (not document_id or row.get("document_id") == document_id)
        ]
        if section == "chunks":
            rows = [
                row for row in rows if value["documents"][row["document_id"]]["status"] != "deleted"
            ]
        if section == "artifacts":
            rows = [{key: field for key, field in row.items() if key != "content"} for row in rows]
        rows.sort(
            key=lambda row: (
                row.get("ordinal", 0),
                row.get("created_at", row.get("at", "")),
                row["id"],
            )
        )
        binding = f"{dataset_id}:{value['revision']}"
        scope = section + ":" + (document_id or "")
        offset = self._offset(cursor, binding, scope, limit)
        return {
            "revision": value["revision"],
            "items": copy.deepcopy(rows[offset : offset + limit]),
            "next_cursor": self._cursor(binding, scope, offset + limit)
            if offset + limit < len(rows)
            else None,
        }

    @staticmethod
    def _metadata(fields: list[dict], values: dict) -> None:
        schema = {field["name"]: field for field in fields}
        if any(key not in schema for key in values):
            raise DatasetError("Document metadata contains an undefined dataset field", 422)
        for name, field in schema.items():
            item = values.get(name)
            if item is None:
                if field["required"]:
                    raise DatasetError(f"Required metadata field is missing: {name}", 422)
                continue
            kind = field["type"]
            valid = (
                kind == "json"
                or (kind == "text" and isinstance(item, str))
                or (kind == "number" and type(item) in {int, float} and math.isfinite(item))
                or (kind == "boolean" and type(item) is bool)
            )
            if kind == "date" and isinstance(item, str):
                try:
                    date.fromisoformat(item)
                    valid = True
                except ValueError:
                    pass
            if not valid:
                raise DatasetError(f"Metadata type differs for field: {name}", 422)

    async def add_document(self, dataset_id: str, body: DocumentCreate) -> dict:
        """Register explicit lossless original membership without reading or copying bytes.

        Inputs: source/version pin and settings. Outputs: persisted document plus
        dataset revision. Effects: membership revision only; no parser execution.
        """
        key, timestamp = uuid4().hex, now()

        def change(value):
            if len(value["documents"]) >= MAX_DOCUMENTS:
                raise DatasetError("Dataset document bound reached", 413)
            if self.matter_id and body.source.matter_id != self.matter_id:
                raise DatasetError(
                    "Original matter differs from the server-approved case scope", 403
                )
            self._metadata(value["metadata_fields"], body.metadata)
            source = body.source.model_dump(mode="json")
            if any(
                row["source"] == source and row["status"] != "deleted"
                for row in value["documents"].values()
            ):
                raise DatasetError("This exact original is already a dataset member")
            value["documents"][key] = {
                "id": key,
                "dataset_id": dataset_id,
                "revision": 1,
                "name": body.name,
                "source": source,
                "enabled": True,
                "status": "registered",
                "parser_id": body.parser_id or value["config"]["parser_id"],
                "parser_config": body.parser_config or value["config"]["parser_config"],
                "metadata": body.metadata,
                "created_at": timestamp,
                "updated_at": timestamp,
                "generation_id": None,
                "active_run": None,
                "last_error": None,
            }

        value = await self.mutate(
            dataset_id, body.expected_revision, "document.create", key, change
        )
        return {"dataset_revision": value["revision"], "document": value["documents"][key]}

    async def update_document(self, dataset_id: str, key: str, body: DocumentUpdate) -> dict:
        """Change document options while keeping its original occurrence/version immutable.

        Inputs: exact membership, revision and options. Outputs: saved document.
        Effects: derived revision only; parser setting changes require an explicit run.
        """

        def change(value):
            row = self._row(value, "documents", key)
            if row.get("active_run") and any(
                field in body.model_fields_set for field in ("parser_id", "parser_config")
            ):
                raise DatasetError("Cancel the active run before changing parser settings")
            if body.metadata is not None:
                self._metadata(value["metadata_fields"], body.metadata)
            row.update(
                body.model_dump(exclude_none=True, exclude={"expected_revision"}, mode="json")
            )
            row.update(revision=row["revision"] + 1, updated_at=now())

        value = await self.mutate(
            dataset_id, body.expected_revision, "document.update", key, change
        )
        return {"dataset_revision": value["revision"], "document": value["documents"][key]}

    async def delete_document(self, dataset_id: str, key: str, expected: int) -> dict:
        """Remove active membership and its derived results without touching originals.

        Inputs: document and displayed dataset revision. Outputs: removal receipt.
        Effects: derived tombstones only; active runs must be cancelled first.
        """

        def change(value):
            row = self._row(value, "documents", key)
            if row.get("active_run"):
                raise DatasetError("Cancel the active processing run before removing this document")
            row.update(
                status="deleted", enabled=False, revision=row["revision"] + 1, updated_at=now()
            )
            for section in ("chunks", "artifacts"):
                for item in value[section].values():
                    if item.get("document_id") == key:
                        item["status"] = "deleted"

        value = await self.mutate(dataset_id, expected, "document.delete", key, change)
        return {"dataset_revision": value["revision"], "document": value["documents"][key]}

    async def add_chunk(self, dataset_id: str, body: ChunkCreate) -> dict:
        """Publish a source-pinned manual chunk as a new recoverable derived revision.

        Inputs: existing document, generation, locator and content. Outputs: chunk.
        Effects: new derived JSON only; original bytes/parser output are not rewritten.
        """
        key, timestamp = uuid4().hex, now()

        def change(value):
            document = self._row(value, "documents", body.document_id)
            if len(value["chunks"]) >= MAX_CHUNKS:
                raise DatasetError("Dataset chunk bound reached", 413)
            value["chunks"][key] = body.model_dump(exclude={"expected_revision"}, mode="json") | {
                "id": key,
                "source": document["source"],
                "revision": 1,
                "status": "active",
                "origin": "manual",
                "created_at": timestamp,
                "updated_at": timestamp,
            }

        value = await self.mutate(dataset_id, body.expected_revision, "chunk.create", key, change)
        return {"dataset_revision": value["revision"], "chunk": value["chunks"][key]}

    async def update_chunk(self, dataset_id: str, key: str, body: ChunkUpdate) -> dict:
        """Revise derived chunk text/options using both dataset and generation pins.

        Inputs: exact generation and displayed revision. Outputs: new chunk revision.
        Effects: immutable dataset version; old text remains available in its version.
        """

        def change(value):
            row = self._row(value, "chunks", key)
            self._row(value, "documents", row["document_id"])
            if row["generation_id"] != body.generation_id:
                raise DatasetError("Chunk generation changed; reload before editing")
            if body.content is not None and body.content != row["content"]:
                row.pop("embedding", None)
            row.update(
                body.model_dump(
                    exclude_none=True, exclude={"expected_revision", "generation_id"}, mode="json"
                )
            )
            row.update(revision=row["revision"] + 1, updated_at=now())

        value = await self.mutate(dataset_id, body.expected_revision, "chunk.update", key, change)
        return {"dataset_revision": value["revision"], "chunk": value["chunks"][key]}

    async def delete_chunk(self, dataset_id: str, key: str, expected: int, generation: str) -> dict:
        """Remove a chunk from active retrieval without deleting original or revision history.

        Inputs: dataset revision and exact chunk generation. Outputs: tombstone.
        Effects: derived revision only; a mismatched generation rejects the operation.
        """

        def change(value):
            row = self._row(value, "chunks", key)
            if row["generation_id"] != generation:
                raise DatasetError("Chunk generation changed; reload before removal")
            row.update(
                status="deleted", enabled=False, revision=row["revision"] + 1, updated_at=now()
            )

        value = await self.mutate(dataset_id, expected, "chunk.delete", key, change)
        return {"dataset_revision": value["revision"], "chunk": value["chunks"][key]}

    async def metadata(self, dataset_id: str) -> dict:
        """Read complete field definitions and active document values in dataset scope.

        Inputs: dataset ID. Outputs: schema and values. Effects: reads only;
        source native metadata remains separate under each document source pin.
        """
        value = await self._load(dataset_id)
        return {
            "revision": value["revision"],
            "fields": value["metadata_fields"],
            "document_values": [
                {"document_id": row["id"], "values": row["metadata"]}
                for row in value["documents"].values()
                if row["status"] != "deleted"
            ],
        }

    async def update_metadata(self, dataset_id: str, body: MetadataUpdate) -> dict:
        """Replace schema only when every active document remains type-valid.

        Inputs: expected revision and field definitions. Outputs: saved metadata.
        Effects: derived revision; invalid or orphaned values reject before writing.
        """
        fields = [field.model_dump(mode="json") for field in body.fields]

        def change(value):
            for row in value["documents"].values():
                if row["status"] != "deleted":
                    self._metadata(fields, row["metadata"])
            value["metadata_fields"] = fields

        await self.mutate(dataset_id, body.expected_revision, "metadata.update", dataset_id, change)
        return await self.metadata(dataset_id)

    async def retrieve(self, dataset_id: str, body: RetrievalTest) -> dict:
        """Run bounded lexical retrieval over this dataset's enabled chunk revisions.

        Inputs: query and explicit document subset. Outputs: deterministic BM25
        ranks, exact pins and complete scope. Effects: reads only; no global search,
        embedding call or keyword fallback for unsupported vector/hybrid requests.
        """
        value = await self._load(dataset_id)
        if body.include_disabled:
            raise DatasetError("Retrieval tests exclude disabled documents and chunks", 422)
        for key in body.document_ids:
            self._row(value, "documents", key)
        self._metadata(
            [field | {"required": False} for field in value["metadata_fields"]],
            body.metadata_filter,
        )
        selected = set(body.document_ids)
        rows = [
            row
            for row in value["chunks"].values()
            if row["status"] == "active"
            and row["enabled"]
            and (not selected or row["document_id"] in selected)
            and value["documents"][row["document_id"]]["enabled"]
            and value["documents"][row["document_id"]]["status"] != "deleted"
            and all(
                value["documents"][row["document_id"]]["metadata"].get(key) == field
                for key, field in body.metadata_filter.items()
            )
        ]

        def tokenize(text):
            return re.findall(r"\w+", text.casefold(), re.UNICODE)

        terms = set(tokenize(body.query))
        if not terms:
            raise DatasetError("Query contains no searchable terms", 422)
        tokens = [tokenize(row["content"] + " " + " ".join(row["keywords"])) for row in rows]
        average = sum(map(len, tokens)) / max(1, len(tokens))
        scores = []
        query_vector, model = None, None
        if body.mode in {"vector", "hybrid"} and rows:
            from .providers import embed_texts

            configured_models = {row.get("embedding", {}).get("model_id") for row in rows}
            if None in configured_models or len(configured_models) != 1:
                raise DatasetError(
                    "Every selected chunk must have the same actual embedding model", 409
                )
            model = next(iter(configured_models))
            vectors, actual_model = await embed_texts([body.query], model, query=True)
            if actual_model != model:
                raise DatasetError(
                    "Query embedding model differs from the selected generation", 409
                )
            query_vector = vectors[0]
        for row, words in zip(rows, tokens, strict=True):
            score = 0.0
            for term in terms:
                frequency = words.count(term)
                if frequency:
                    present = sum(term in document for document in tokens)
                    idf = math.log(1 + (len(rows) - present + 0.5) / (present + 0.5))
                    score += (
                        idf
                        * frequency
                        * 2.2
                        / (frequency + 1.2 * (0.25 + 0.75 * len(words) / max(1, average)))
                    )
            lexical = score
            cosine = None
            if query_vector is not None:
                embedding = row["embedding"]
                vector = embedding["vector"]
                if (
                    embedding.get("content_sha256") != _hash(row["content"])
                    or len(vector) != len(query_vector)
                    or not all(math.isfinite(x) for x in vector)
                ):
                    raise DatasetError(
                        "Selected chunk embedding revision or dimensions differ", 409
                    )
                qnorm = math.sqrt(sum(x * x for x in query_vector))
                vnorm = math.sqrt(sum(x * x for x in vector))
                if not qnorm or not vnorm:
                    raise DatasetError("Selected embedding has zero norm", 409)
                cosine = sum(a * b for a, b in zip(query_vector, vector, strict=True)) / (
                    qnorm * vnorm
                )
                score = (
                    cosine
                    if body.mode == "vector"
                    else (
                        body.vector_weight * ((cosine + 1) / 2)
                        + (1 - body.vector_weight) * (lexical / (1 + lexical))
                    )
                )
            if score > body.min_score:
                scores.append((score, row, lexical, cosine))
        scores.sort(key=lambda item: (-item[0], item[1]["id"]))
        hits = [
            {
                "chunk_id": row["id"],
                "document_id": row["document_id"],
                "content": row["content"],
                "score": score,
                "rank": index + 1,
                "generation_id": row["generation_id"],
                "chunk_revision": row["revision"],
                "locator": row["locator"],
                "source": row["source"],
                "metadata": row["metadata"],
                "keyword_score": lexical,
                "vector_score": cosine,
                "embedding_model_id": model,
            }
            for index, (score, row, lexical, cosine) in enumerate(scores[: body.top_k])
        ]
        return {
            "dataset_id": dataset_id,
            "revision": value["revision"],
            "mode": body.mode,
            "algorithm": {
                "keyword": "BM25 k1=1.2 b=0.75; Unicode word tokens",
                "vector": "cosine similarity",
                "hybrid": "weighted normalized BM25 plus cosine",
            }[body.mode],
            "query": body.query,
            "total": len(scores),
            "hits": hits,
            "complete": True,
            "candidate_count": len(rows),
        }

    async def add_artifact(self, dataset_id: str, body: ArtifactCreate) -> dict:
        """Retain one source-pinned artifact in the canonical dataset filesystem payload.

        Inputs: explicit source pins and bounded JSON content. Outputs: artifact.
        Effects: derived revision only; source-pin mismatch rejects publication.
        """
        key = uuid4().hex

        def change(value):
            if len(value["artifacts"]) >= MAX_ARTIFACTS:
                raise DatasetError("Dataset artifact bound reached", 413)
            pins = [pin.model_dump(mode="json") for pin in body.source_pins]
            allowed = [
                row["source"] for row in value["documents"].values() if row["status"] != "deleted"
            ]
            if any(pin not in allowed for pin in pins):
                raise DatasetError("Artifact source pins are outside dataset membership", 422)
            if (
                body.document_id
                and self._row(value, "documents", body.document_id)["source"] not in pins
            ):
                raise DatasetError("Artifact source pins do not include its document", 422)
            value["artifacts"][key] = body.model_dump(
                exclude={"expected_revision"}, mode="json"
            ) | {
                "id": key,
                "status": "active",
                "created_at": now(),
                "revision": 1,
                "content_sha256": _hash(canonical(body.content)),
            }

        value = await self.mutate(
            dataset_id, body.expected_revision, "artifact.create", key, change
        )
        return {"dataset_revision": value["revision"], "artifact": value["artifacts"][key]}

    async def artifact(self, dataset_id: str, artifact_id: str) -> dict:
        """Read the actual canonical artifact content with its source pins and digest.

        Inputs: dataset and artifact ID. Outputs: complete stored artifact. Effects:
        reads only; no arbitrary external paths or copied export are consulted.
        """
        value = await self._load(dataset_id)
        row = self._row(value, "artifacts", artifact_id)
        if row["content_sha256"] != _hash(canonical(row["content"])):
            raise DatasetError("Artifact content digest differs", 503)
        return row
