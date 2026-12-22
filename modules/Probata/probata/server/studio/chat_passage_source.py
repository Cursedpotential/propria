"""Resolve approved P2 chat passages and reopen exact fields in a versioned Studio original."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import unquote, urlsplit

from fastapi import HTTPException
from propria_containerkit.locations import accepted_storage_schemes

from server.analysis.chat_claim_snapshot import snapshot_digest, write_snapshot
from server.context_chunks import package_plan as pp
from server.context_chunks.brain_handoff import BrainPlanPin, HandoffInputError, submitted_layout
from server.review.journal import PostgresDecisionJournal
from server.review.plan_routes import _open_store, read_plan, read_turn_texts
from server.studio.processing_input import ProcessingInput


class ApprovedPlanPending(HTTPException):
    def __init__(self):
        super().__init__(409, "This source has no applied, published P2 chat plan for the selected revision")


@dataclass
class ApprovedChatSource:
    pin: dict
    decision_id: str
    plan: dict
    chunks: dict
    exclusions: dict[str, str]
    member: dict
    registered: Any
    revision_link: str | None = field(default=None, repr=False)

    @property
    def extraction_binding(self) -> str:
        return snapshot_digest([self.pin, self.decision_id, self.member["source_ref"], self.member["b2_version"],
                                self.registered.matter_id, self.registered.metadata["container_id"]])

    @property
    def chunk_ids(self) -> list[str]:
        return list(self.chunks)


def _applied(member: dict, row: dict | None, workflow_id: str) -> bool:
    if not row:
        return False
    outcome, payload = row.get("outcome") or {}, row.get("payload") or {}
    return (
        member.get("output_state") == "current" and member.get("source_type") == "ai_chat"
        and row.get("pause") == "chunks" and row.get("delivery_state") == "applied" and row.get("is_test") is False
        and payload.get("approve") is True and not payload.get("reject")
        and outcome.get("outcome") in {"released", "rechunk_then_release"} and outcome.get("actor_kind") == "owner"
        and member.get("committed_by") == row.get("decision_id") == outcome.get("decision_id")
        and row.get("workflow_id") == workflow_id
        and row.get("target_key") == member.get("file_key") == outcome.get("file_key")
    )


def _pinned_length(registered, original: dict) -> int | None:
    """Compare sizes recorded for the B2 version that will actually be opened."""
    if original["b2_version"] == registered.provider_version_id and original["source_ref"] == registered.source_ref:
        placement_size = original.get("byte_length")
    else:
        placement_size = (original.get("location_receipt") or {}).get("size")
    registered_size = registered.metadata.get("byte_length")
    if registered_size is not None and placement_size is not None and registered_size != placement_size:
        return None
    size = registered_size if registered_size is not None else placement_size
    return size if type(size) is int and size >= 0 else None


def _same_source(registered, original: dict) -> bool:
    """Resolve a current placement or its recorded predecessor to the approved B2 object."""
    if original["b2_version"] == registered.provider_version_id and original["source_ref"] == registered.source_ref:
        return _pinned_length(registered, original) is not None
    # Moving a placed file assigns a new B2 key/version. The current placement
    # receipt keeps the exact source key/version it moved. Never substitute the
    # newer object's bytes or bind a historic citation by a shared filename.
    old = registered.metadata.get("package_member_metadata") or {}
    source = old.get("membership_source") or {}
    current = original.get("membership_source") or {}
    stable = ("observation_id", "source_occurrence_id")
    if not all(source.get(k) and source[k] == current.get(k) for k in stable):
        return False
    receipt = original.get("location_receipt") or {}
    uri = urlsplit(registered.source_ref)
    key = unquote(uri.path.lstrip("/"))
    # The receipt can name the pre-recovery object. Only the current, verified
    # placement is opened in reopen(). Never resolve a historical provider here.
    live = urlsplit(original["source_ref"])
    if live.scheme not in accepted_storage_schemes() or not live.netloc:
        return False
    prior_scheme = receipt.get("storage_scheme")
    if prior_scheme and prior_scheme != uri.scheme:
        return False
    if uri.scheme not in accepted_storage_schemes() and uri.scheme != "b2":
        return False
    return (receipt.get("package_id") == registered.unit_id
            and uri.netloc == receipt.get("bucket") and key == receipt.get("key")
            and registered.provider_version_id == receipt.get("b2_version")
            and _pinned_length(registered, original) is not None)


def _timestamp(value: Any) -> str | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return datetime.fromtimestamp(value, UTC).isoformat()
        except (ValueError, OverflowError, OSError):
            return None
    t = pp.parse_time(value)
    return t.isoformat() if t else None


def _token(key: str) -> str:
    return key.replace("~", "~0").replace("/", "~1")


@dataclass
class _Turn:
    key: str
    message_id: str
    position: int
    role: str
    author: str
    at: str | None
    fields: list[tuple[str, str]]
    parent: str | None = None
    children: tuple[str, ...] = ()
    branched: bool = False

    @property
    def text(self) -> str:
        return "\n".join(value for _, value in self.fields)


def _turns(doc: dict, base: str) -> dict[str, _Turn]:
    answer: dict[str, _Turn] = {}
    if isinstance(doc.get("mapping"), dict):
        nodes = doc["mapping"]
        for pos, (key, node) in enumerate(nodes.items()):
            msg = node.get("message") if isinstance(node, dict) else None
            if not isinstance(msg, dict):
                continue
            author = msg.get("author") or {}
            prefix = f"{base}/mapping/{_token(key)}/message/content/parts"
            fields = []
            for i, part in enumerate((msg.get("content") or {}).get("parts") or []):
                if isinstance(part, str):
                    fields.append((f"{prefix}/{i}", part))
                elif isinstance(part, dict) and isinstance(part.get("text"), str):
                    fields.append((f"{prefix}/{i}/text", part["text"]))
                else:
                    fields.append(("", ""))  # Native SQL preserves a separator for nontext parts.
            answer[key] = _Turn(key, msg.get("id") or key, pos, author.get("role") or "unknown",
                                author.get("name") or "", _timestamp(msg.get("create_time")), fields,
                                node.get("parent"), tuple(node.get("children") or []), True)
        return answer
    if not isinstance(doc.get("chat_messages"), list):
        raise HTTPException(409, "The pinned source has no supported native chat layout")
    messages = doc["chat_messages"]
    for pos, msg in enumerate(messages):
        key = msg.get("uuid") or msg.get("id")
        if not key or key in answer:
            raise HTTPException(409, "The native turn has no unique identity")
        prefix = f"{base}/chat_messages/{pos}"
        if isinstance(msg.get("text"), str) and msg["text"]:
            fields = [(prefix + "/text", msg["text"])]
        else:
            fields = [
                (f"{prefix}/content/{i}/text", b["text"]) if isinstance(b.get("text"), str) else ("", "")
                for i, b in enumerate(msg.get("content") or []) if isinstance(b, dict) and b.get("type") == "text"
            ]
        role = msg.get("sender") or "unknown"
        answer[key] = _Turn(key, key, pos, role, role, _timestamp(msg.get("created_at")), fields)
    return answer


def _source_conversations(stream, wanted: set[str]) -> dict[str, tuple[dict, str]]:
    """Read one native conversation at a time from the pinned export JSON."""
    import ijson

    first = stream.read(1)
    while first and first in b" \n\t\r":
        first = stream.read(1)
    stream.seek(0)
    if first == b"[":
        entries = ((obj, f"/{i}") for i, obj in enumerate(ijson.items(stream, "item", use_float=True)))
    elif first == b"{":
        entries = ((json.load(stream), ""),)
    else:
        raise HTTPException(409, "The pinned chat source is not a supported native JSON export")
    found = {}
    for obj, base in entries:
        cid = obj.get("conversation_id") or obj.get("id") or obj.get("uuid")
        if cid in wanted:
            if cid in found:
                raise HTTPException(409, "This source repeats a native conversation identity")
            found[cid] = (obj, base)
    if found.keys() != wanted:
        raise HTTPException(409, "An approved conversation cannot be found in the pinned source")
    return found


def _source_map(turn: _Turn, text: str, lo: int, hi: int, chunk_start: int, cid: str) -> list[dict]:
    joined = turn.text
    trim = 0
    if joined != text:
        # The Claude SQL strips edge whitespace only when using its block fallback.
        if (turn.branched or not turn.fields or "/content/" not in turn.fields[0][0]
                or joined.strip(" \t\n\r\f\v") != text):
            raise HTTPException(409, "The approved turn text differs from its native fields")
        trim = len(joined) - len(joined.lstrip(" \t\n\r\f\v"))
    result, cursor = [], -trim
    for pointer, raw in turn.fields:
        start, end = max(lo, cursor), min(hi, cursor + len(raw))
        if end > start and pointer:
            part = {"conversation_id": cid, "turn_id": turn.key, "field_pointer": pointer,
                    "author": turn.author, "role": turn.role, "start": start - cursor, "end": end - cursor,
                    "turn_start": start, "turn_end": end,
                    "chunk_start": chunk_start + start - lo, "chunk_end": chunk_start + end - lo,
                    "time": {"said_at": turn.at} if turn.at else {}}
            if raw[part["start"]:part["end"]] != text[start:end]:
                raise HTTPException(409, "The native field offset does not reproduce the approved words")
            result.append(part)
        cursor += len(raw) + 1
    return result


def _package_vault(workspace, package_id):
    from server.studio.cell_vault import CellVault

    package = workspace.package_summary(package_id)
    if package and package.get("adopted"):
        return CellVault(workspace, package["owner_container_id"], receipt_package=package_id)
    return None


def _recovered_placement(workspace, package_id: str, *, moved: bool | None = None, vault=None) -> dict | None:
    """Resolve a pre-Vault citation only through its committed relocation and exact recovery."""
    from propria_containerkit.membership import fingerprint
    from propria_containerkit.pins import primary_uri
    from propria_containerkit.placement import PlacementStore

    from server.studio.cell_vault import CellVault
    from server.studio.placement_locations import active_stores, recovered_locations, recovery_key

    vault = vault or _package_vault(workspace, package_id)
    if vault is None or (moved is not None and (package_id in vault.moves) != moved):
        return None
    cell = vault.cell
    move = vault.require_completed(package_id) if package_id in vault.moves else None
    rows = workspace._query(
        "SELECT plan_id, relocated_at FROM cs_audit WHERE kind = 'placement_relocation' "
        "AND container_id = $cell AND $package IN package_ids ORDER BY relocated_at DESC LIMIT 1;",
        {"cell": cell, "package": package_id},
    )
    if not rows:
        return None
    store = PlacementStore(workspace)
    plan = store.publication(rows[0]["plan_id"])
    if (plan["container_id"] != cell or plan["membership_revision"] != vault.revision
            or not plan["publication"] or not store.relocation(rows[0]["plan_id"])):
        raise HTTPException(409, "Reconcile the cited Package with its committed Cell revision before reopening.")
    recoveries = recovered_locations(store.membership, cell)
    stores = active_stores()
    members = []
    for association in vault.included_associations:
        if association.get("package_id") != package_id:
            continue
        aid, source = association["association_id"], association["source"]
        matches = [m for m in plan["publication"]["members"]
                   if m["package_id"] == package_id and aid in m["association_ids"]
                   and any(fingerprint(ref) == fingerprint(source) for ref in m["source_refs"])]
        if len(matches) != 1:
            raise HTTPException(409, "Reconcile the citation with a unique published Package member.")
        receipt = matches[0]
        loc = recoveries.get(recovery_key(aid, receipt["destination"], receipt["destination_version"]))
        if (not loc or (loc["storage_scheme"], loc["bucket"]) not in stores
                or loc["size"] != receipt["size"] or not loc.get("version") or not loc.get("sha256")
                or receipt.get("destination_sha256", loc["sha256"]) != loc["sha256"]):
            raise HTTPException(409, "Restore the cited original and verify its recovery receipt before reopening.")
        if move:
            item, = [item for item in move["members"] if aid in item["association_ids"]]
            verified = vault.verified[item["operation"]]
            if (verified["source"] != loc or item["sha256"] != loc["sha256"]
                    or item["size"] != loc["size"]):
                raise HTTPException(409, "The completed move does not match the approved recovery.")
        occurrence = workspace._read("cs_occurrence", source["observation_id"])
        members.append({
            "path": (occurrence or {}).get("path") or association.get("container_relative_path"),
            "membership_source": source, "location_receipt": receipt,
            "source_ref": primary_uri(loc["bucket"], loc["key"], scheme=loc["storage_scheme"]),
            "b2_version": loc["version"], "byte_length": loc["size"], "recovery_sha256": loc["sha256"],
        })
        if move:
            # For an exact citation, bind both ends of the verified relocation in one snapshot.
            previous = members[-1]
            members[-1] = dict(previous, predecessor=previous, completed_move=move, location_receipt=item,
                               source_ref=CellVault.uri(dict(item, library=move["library"])),
                               b2_version=item["commit"], byte_length=item["size"])
    if store.membership._head(cell)["membership_revision"] != vault.revision:
        raise HTTPException(409, "Cell membership changed during citation lookup. Reopen the claim.")
    return {"container_id": cell, "members": members}


class ChatPassageSource:
    def __init__(self, studio):
        self.studio = studio
        self.placements = ProcessingInput(studio)

    async def _candidates(self, package_id: str, expected_pin: dict | None):
        """Recover open approvals and completed receipts owned by this Package."""
        from casebible_index.investigation.package_process import RUN_PACKAGE_MEMO, WORKFLOW_NAME
        from server.temporal_bridge import BridgeError, connect
        from server.review.journal import TABLE
        from server.review.temporal_client import PROGRESS_QUERY
        from temporalio.service import RPCError, RPCStatusCode
        import psycopg

        journal = PostgresDecisionJournal.from_environment()
        if not os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE"):
            raise HTTPException(503, "Set PROPRIA_WORKSPACE_WORKFLOW_QUEUE to the Go workflow task queue")
        try:
            client = await connect()
        except BridgeError as exc:
            raise HTTPException(503, "Unable to reach the workflow service") from exc
        plan_ref = expected_pin.get("plan_ref") if expected_pin else None

        # A completed/terminated legacy execution can have published a P2 generation
        # even though its durable receipt only retained the source/generation tuple.
        # Resolve those pins from the *journaled run*, never a reused workflow ID.
        sql = f"""
            SELECT r.members, to_jsonb(d)
            FROM intake.package_process_receipt r JOIN {TABLE} d ON r.workflow_id = d.workflow_id
            WHERE r.package_id = %s AND d.pause = 'chunks' AND d.delivery_state = 'applied' AND NOT d.is_test
            ORDER BY d.decided_at DESC"""
        rows = []
        async with await psycopg.AsyncConnection.connect(journal._url) as conn:
            async with conn.cursor() as cur:
                await cur.execute(sql, (package_id,))
                rows = await cur.fetchall()

        async def progress_members(wid, rid):
            if not rid:
                return []
            try:
                progress = await client.get_workflow_handle(wid, run_id=rid).query(PROGRESS_QUERY)
            except RPCError as exc:
                if exc.status == RPCStatusCode.NOT_FOUND:
                    return []
                raise
            if progress.get("package_id") != package_id:
                return []
            return [dict(m, approval_store=progress.get("platform_store")) for m in progress.get("members", [])]

        def matches(member, row):
            return (not plan_ref or member.get("plan_ref") == plan_ref) and _applied(member, row, row["workflow_id"])

        seen = set()
        candidates = []
        for receipt, row in rows:
            wid, rid = row["workflow_id"], row["run_id"]
            members = [m for m in receipt if matches(m, row)]
            if not members:
                # Old process receipts hold paths, source pins and counts only.
                # Require that tuple to identify the exact member of the run.
                keys = ("path", "b2_version", "occurrence_id", "version_id", "generation_id")
                published = {tuple(m.get(k) for k in keys) for m in receipt}
                members = [m for m in await progress_members(wid, rid)
                           if matches(m, row) and tuple(m.get(k) for k in keys) in published]
            if members:
                seen.add((wid, rid, row["decision_id"]))
                for member in members:
                    candidates.append((member, row))

        # A still-running workflow may have released its P2 without a process receipt.
        runs = []
        async for run in client.list_workflows(f'WorkflowType="{WORKFLOW_NAME}" AND ExecutionStatus="Running"'):
            if (await run.memo()).get(RUN_PACKAGE_MEMO) == package_id:
                runs.append((run.start_time, run.id, run.run_id))
        for _, wid, rid in sorted(runs, reverse=True):
            for member in await progress_members(wid, rid):
                decision = member.get("committed_by")
                if not decision or (wid, rid, decision) in seen:
                    continue
                row = await journal.get(decision)
                if row and row["workflow_id"] == wid and row["run_id"] == rid and matches(member, row):
                    candidates.append((member, row))

        # A recently approved running workflow can supersede an older completed
        # run. Durable JSON receipts serialize timestamps; the journal's live
        # row contains a datetime. Compare both in UTC before picking a plan.
        def decision_order(pair):
            t = pair[1]["applied_at"]
            instant = datetime.fromisoformat(t) if isinstance(t, str) else t
            return instant.astimezone(UTC), pair[1]["decision_id"]

        for candidate in sorted(candidates, key=decision_order, reverse=True):
            yield candidate

    async def _revision(self, move, item):
        from server.studio.vault_delivery import member_redirect, transfer_redirect

        if self.studio.revisions.address:
            return transfer_redirect(await self.studio.revisions.path(move, item))
        return await member_redirect(move, item["operation"])

    async def _reopening_placement(self, package_id, *, prepare_delivery):

        workspace = self.studio.workspace
        vault = await asyncio.to_thread(_package_vault, workspace, package_id)
        if vault is None:
            return None, None
        move = vault.require_completed(package_id) if package_id in vault.moves else None
        originals = [m for m in (move or {}).get("members", [])
                     if m.get("association_ids") and m.get("role") == "original"]
        lookup = asyncio.to_thread(_recovered_placement, workspace, package_id, vault=vault)
        if not prepare_delivery or len(originals) != 1:
            return await lookup, None
        # Verify the live head alongside the relocation for one unambiguous original.
        # No bytes are fetched until approval, registration and citation checks pass.
        item, = originals
        recovered, link = await asyncio.gather(lookup, self._revision(move, item))
        return recovered, (item, link.headers["location"])

    async def approved(self, package_id: str, *, expected_pin: dict | None = None,
                       reopening: bool = False, prepare_delivery: bool = True) -> ApprovedChatSource:
        from contextlib import aclosing
        from casebible_index.platform_connection import configured_platform_store

        store_name = configured_platform_store(dict(os.environ))
        if expected_pin and (expected_pin.get("package_id") != package_id or not expected_pin.get("plan_ref")):
            raise HTTPException(409, "The citation is outside the selected Package")

        async def current_placement():
            # Studio connects in the background at startup. Share that readiness
            # task across readers without cancelling it when a browser disconnects.
            if self.studio.workspace is not None and not self.studio.workspace.documents_ready:
                task = self.studio._task
                if task is not None and not task.done():
                    await asyncio.wait({task}, timeout=20)
                if not self.studio.workspace.documents_ready:
                    raise HTTPException(503, "Studio is connecting to its workspace", headers={"Retry-After": "2"})
            if reopening and expected_pin and self.studio.workspace is not None:
                recovered, delivery = await self._reopening_placement(package_id, prepare_delivery=prepare_delivery)
                if recovered is not None:
                    return recovered, delivery
            return await self.placements.read(package_id), None

        async def registration(plan, member):
            async with self.studio.reader_context() as store:
                return await store.get_source(plan["matter_id"], member["occurrence_id"], member["version_id"])

        async def approvals():
            async with aclosing(self._candidates(package_id, expected_pin)) as rows:
                candidates = [row async for row in rows]
            # Read only a plan referenced by a real applied decision, never a client-supplied path.
            if reopening and expected_pin and candidates:
                first = candidates[0][0]
                pinned = await asyncio.to_thread(read_plan, store_name, first["plan_ref"], _open_store)
                return candidates, pinned, await registration(pinned[0], first)
            return candidates, None, None

        (placement, delivery), (candidates, pinned_plan, first_source) = await asyncio.gather(current_placement(), approvals())
        for member, decision in candidates:
            matching = [m for m in placement["members"] if m["path"] == member["path"]]
            if len(matching) != 1:
                continue
            original = matching[0]
            plan, revision = pinned_plan or await asyncio.to_thread(read_plan, store_name, member["plan_ref"], _open_store)
            receipt_pin = BrainPlanPin(
                platform_store=member.get("approval_store") or plan["platform_store"], matter_id=plan["matter_id"], package_id=package_id,
                file_key=member["file_key"], occurrence_id=member["occurrence_id"], version_id=member["version_id"],
                generation_id=member["generation_id"], plan_ref=member["plan_ref"],
                plan_revision=member["plan_store_revision"], plan_digest=member["plan_digest"],
            )
            try:
                layout = await asyncio.to_thread(submitted_layout, plan, revision, receipt_pin)
            except HandoffInputError:
                raise HTTPException(409, "The stored plan differs from the approved processing receipt") from None
            registered = (first_source if pinned_plan and member is candidates[0][0]
                          else await registration(plan, member))
            if (registered is None or registered.unit_id != package_id
                    or registered.provider_version_id != member["b2_version"]
                    or registered.metadata.get("container_id") != placement["container_id"]
                    or registered.metadata.get("path") != original["path"]):
                raise HTTPException(409, "The native source registration differs from its Studio placement")
            if (urlsplit(original["source_ref"]).scheme == "seafile"
                    and registered.source_ref != original["source_ref"]):
                previous = original.get("predecessor")
                if previous is None:
                    recovered = await asyncio.to_thread(
                        _recovered_placement, self.studio.workspace, package_id, moved=True,
                    )
                    matches = [m for m in (recovered or {}).get("members", [])
                               if m["path"] == original["path"]
                               and m["membership_source"] == original["membership_source"]
                               and m["location_receipt"] == original["location_receipt"]]
                    if len(matches) != 1:
                        continue
                    previous = matches[0]["predecessor"]
                if not _same_source(registered, previous):
                    continue
                original = dict(original, recovery_sha256=previous["recovery_sha256"])
            elif not _same_source(registered, original):
                continue
            pin = {"package_id": package_id, "occurrence_id": receipt_pin.occurrence_id,
                   "version_id": receipt_pin.version_id, "generation_id": receipt_pin.generation_id,
                   "plan_ref": receipt_pin.plan_ref, "plan_revision": revision, "plan_digest": receipt_pin.plan_digest,
                   "archive_member": registered.metadata.get("archive_member") or ""}
            if expected_pin and expected_pin != pin:
                continue
            chunks = {c["chunk_id"]: c for c in plan["chunks"]}
            exclusions = {c.chunk_id: "left behind in approved P2 plan" for c in layout if c.route_label == "leave_behind"}
            link = delivery[1] if delivery and delivery[0] is original["location_receipt"] else None
            return ApprovedChatSource(pin, decision["decision_id"], plan, chunks, exclusions, original, registered, link)
        raise ApprovedPlanPending()

    async def _vault_original(self, approved):
        """Open only the verified original selected by the completed move."""
        from server.studio.cell_vault import CellVault
        member = approved.member
        move = member.get("completed_move")
        if move is None:
            vault = await asyncio.to_thread(CellVault, self.studio.workspace, approved.registered.metadata["container_id"])
            move = vault.require_completed(approved.pin["package_id"])
        item = member["location_receipt"]
        if (item not in move["members"] or not item["association_ids"]
                or item["commit"] != member["b2_version"]
                or CellVault.uri(dict(item, library=move["library"])) != member["source_ref"]):
            raise HTTPException(409, "The approved chat moved during reopening. Refresh the Package.")
        location, approved.revision_link = approved.revision_link, None
        if not location:
            location = (await self._revision(move, item)).headers["location"]
        client = self.studio.vault_client()
        async with client.stream("GET", location) as stream:
            if stream.status_code != 200:
                raise HTTPException(502, "The Vault could not deliver the pinned conversation.")
            async for block in stream.aiter_bytes():
                yield block

    async def _original(self, a: ApprovedChatSource, wanted: set[str], *, export_hash=None) -> dict:
        """Read the exact B2 object or member. No source bytes are written to disk."""
        if not wanted:
            return {}
        uri = urlsplit(a.member["source_ref"])
        if (uri.scheme != "seafile" and uri.scheme not in accepted_storage_schemes()) or not uri.netloc:
            raise HTTPException(409, "The placed original has no supported versioned storage location")
        filesystem = self.studio.app.state.container_filesystem
        expected = a.member.get("recovery_sha256")
        if uri.scheme == "seafile":
            expected = a.member["location_receipt"]["sha256"]
        digest = hashlib.sha256() if expected else None
        with os.fdopen(os.memfd_create("approved-chat-original"), "w+b") as memory:
            from casebible_index.object_store import ObjectStoreError

            async def blocks():
                if uri.scheme == "seafile":
                    async for part in self._vault_original(a):
                        yield part
                    return
                async with filesystem.placement.object_store(uri.scheme, uri.netloc) as objects:
                    if objects.bucket != uri.netloc:
                        raise HTTPException(409, "The source bucket differs from its placement")
                    async for part in objects.stream(unquote(uri.path.lstrip("/")), version_id=a.member["b2_version"]):
                        yield part

            try:
                async for part in blocks():
                    memory.write(part)
                    if digest is not None:
                        digest.update(part)
                    if export_hash is not None:
                        export_hash.update(part)
            except (ObjectStoreError, FileNotFoundError) as exc:
                raise HTTPException(
                    409, "Check access to the pinned original and restore that exact version if missing."
                ) from exc
            if digest is not None and digest.hexdigest() != expected:
                raise HTTPException(409, "Restore the exact cited version. Its bytes differ from the recovery receipt.")
            if memory.tell() != _pinned_length(a.registered, a.member):
                raise HTTPException(409, "The pinned export byte count differs from its recorded source version")
            memory.seek(0)
            def load():
                member = a.pin["archive_member"]
                if member:
                    with zipfile.ZipFile(memory) as archive:
                        entries = [i for i in archive.infolist() if i.filename == member and not i.is_dir()]
                        if len(entries) != 1 or entries[0].file_size != a.registered.metadata.get("archive_member_bytes"):
                            raise HTTPException(409, "The original archive member differs from the registered source")
                        with archive.open(entries[0]) as source:
                            return _source_conversations(source, wanted)
                return _source_conversations(memory, wanted)
            return await asyncio.to_thread(load)

    async def _materialize(self, a: ApprovedChatSource, chunks: list[dict], *, export_hash=None) -> tuple[list[dict], dict]:

        ordinals = {n for c in chunks for n in c["turn_ordinals"]}
        if not ordinals:
            return [], {}
        turns = {t["ordinal"]: t for t in a.plan["turns"] if t["ordinal"] in ordinals}
        async def approved_texts():
            async with self.studio.reader_context() as store:
                return await read_turn_texts(store, a.plan, turns)

        texts, docs = await asyncio.gather(
            approved_texts(), self._original(a, {c["conversation_id"] for c in chunks}, export_hash=export_hash),
        )
        native = {cid: _turns(doc, base) for cid, (doc, base) in docs.items()}
        aliases = {}
        for cid, by_key in native.items():
            by_id = defaultdict(list)
            for t in by_key.values():
                for name in {t.key, t.message_id}:
                    by_id[name].append(t)
            aliases[cid] = by_id
        output = []
        for chunk in chunks:
            cid = chunk["conversation_id"]
            text, locations = pp.rebuild_chunk(chunk, texts)
            pieces = []
            for loc in locations:
                ordinal = loc["ordinal"]
                planned = turns[ordinal]
                matches = aliases[cid].get(planned["message_id"], [])
                if len(matches) != 1:
                    raise HTTPException(409, "An approved native turn is missing or ambiguous")
                turn = matches[0]
                pieces.extend(_source_map(turn, texts[ordinal], loc["turn_start"], loc["turn_end"], loc["chunk_start"], cid))
            if not pieces:
                raise HTTPException(409, "Approved passage contains no reopenable native text")
            output.append({"plan_pin": a.pin, "chunk_id": chunk["chunk_id"], "text": text, "pieces": pieces})
        return output, native

    async def passages(self, approved: ApprovedChatSource) -> tuple[list[dict], dict[str, str]]:
        chunks = [c for k, c in approved.chunks.items() if k not in approved.exclusions]
        rows, _ = await self._materialize(approved, chunks)
        return rows, approved.exclusions

    async def reopen(self, approved: ApprovedChatSource, chunk_id: str, *, exact_pieces: list[dict] | None = None,
                     include_neighbors: bool = False, export_hash=None) -> dict:
        chunk = approved.chunks.get(chunk_id)
        if chunk is None or chunk_id in approved.exclusions:
            raise HTTPException(404, "The selected chunk is outside the approved passage set")
        rows, native = await self._materialize(approved, [chunk], export_hash=export_hash)
        return self._reopen_materialized(approved, rows[0], native, exact_pieces, include_neighbors)

    @staticmethod
    def _reopen_materialized(approved, original, native, exact_pieces, include_neighbors):
        chunk_id = original["chunk_id"]
        selected = original["pieces"] if exact_pieces is None else exact_pieces
        if not selected:
            return {"plan_pin": approved.pin, "chunk_id": chunk_id, "pieces": [], "neighbors": []}
        pieces = []
        for selected_piece in selected:
            candidates = [p for p in original["pieces"] if
                          all(p[k] == selected_piece.get(k) for k in ("conversation_id", "turn_id", "field_pointer"))
                          and type(selected_piece.get("start")) is int and type(selected_piece.get("end")) is int
                          and p["start"] <= selected_piece["start"] < selected_piece["end"] <= p["end"]]
            if len(candidates) != 1:
                raise HTTPException(409, "The requested span does not resolve in the selected source")
            parent = candidates[0]
            lo, hi = selected_piece["start"], selected_piece["end"]
            begin = parent["chunk_start"] + lo - parent["start"]
            end = begin + hi - lo
            if selected_piece.get("chunk_start", begin) != begin or selected_piece.get("chunk_end", end) != end:
                raise HTTPException(409, "The source and chunk coordinates disagree")
            turn = native[parent["conversation_id"]][parent["turn_id"]]
            pieces.append({**parent, "start": lo, "end": hi, "chunk_start": begin, "chunk_end": end,
                           "turn_start": parent["turn_start"] + lo - parent["start"],
                           "turn_end": parent["turn_start"] + hi - parent["start"],
                           "text": original["text"][begin:end], "turn": turn.position})
        neighbors = []
        if include_neighbors:
            cid = approved.chunks[chunk_id]["conversation_id"]
            by_key = native[cid]
            matched = [by_key[p["turn_id"]] for p in pieces]
            first, last = matched[0], matched[-1]
            if first.branched:
                adjacent = [by_key.get(first.parent), by_key.get(last.children[0]) if len(last.children) == 1 else None]
            else:
                ordered = list(by_key.values())
                adjacent = [ordered[first.position - 1] if first.position > 0 else None,
                            ordered[last.position + 1] if last.position + 1 < len(ordered) else None]
            for side, t in zip(("before", "after"), adjacent, strict=True):
                if t is not None and t.key not in {p["turn_id"] for p in pieces}:
                    neighbors.append({"side": side, "conversation_id": cid, "turn_id": t.key, "turn": t.position,
                                      "author": t.author, "role": t.role, "at": t.at, "text": t.text})
        return {"plan_pin": approved.pin, "chunk_id": chunk_id, "pieces": pieces, "neighbors": neighbors}

    async def cache_extraction_windows(self, approved: ApprovedChatSource, run_id: str, citations: list[dict],
                                       rows: list[dict], native: dict, export_sha256: str) -> None:
        originals = {row["chunk_id"]: row for row in rows}
        metadata = {"source": approved.pin, "binding": approved.extraction_binding,
                    "export_sha256": export_sha256, "matter_id": approved.registered.matter_id,
                    "container_id": approved.registered.metadata["container_id"]}

        def windows():
            for citation in citations:
                row = originals[citation["chunk_id"]]
                yield citation, {**metadata, **self._reopen_materialized(
                    approved, row, native, citation["spans"], include_neighbors=True,
                )}

        await asyncio.to_thread(write_snapshot, run_id, windows())

    async def conversation(self, approved: ApprovedChatSource, chunk_id: str, pieces: list[dict]) -> dict:
        """Open the complete native conversation containing a resolved passage."""
        chunk = approved.chunks.get(chunk_id)
        if not chunk or chunk_id in approved.exclusions or not pieces:
            raise HTTPException(404, "The approved source passage is unavailable")
        cid = chunk["conversation_id"]
        doc, base = (await self._original(approved, {cid}))[cid]
        turns = _turns(doc, base)
        for piece in pieces:
            turn = turns.get(piece["turn_id"])
            field = dict(turn.fields).get(piece["field_pointer"]) if turn else None
            if (piece["conversation_id"] != cid or field is None
                    or not 0 <= piece["start"] < piece["end"] <= len(field)):
                raise HTTPException(409, "The citation no longer resolves in the pinned conversation")
        rows = []
        for t in turns.values():
            row = {"conversation_id": cid, "turn_id": t.key, "turn": t.position, "role": t.role,
                   "author": t.author, "at": t.at, "parent_id": t.parent, "child_ids": list(t.children),
                   "text": t.text}
            if t.branched:
                content = doc["mapping"][t.key]["message"].get("content") or {}
                row["content_type"] = content.get("content_type")
                parts = content.get("parts")
                if not isinstance(parts, list) or any(not isinstance(part, str) for part in parts):
                    # Preserve native code, assets and structured messages that a text preview cannot express.
                    row["native_content"] = content
                    if not t.text and isinstance(content.get("text"), str):
                        row["text"] = content["text"]
            rows.append(row)
        return {"source": approved.pin, "conversation_id": cid, "title": doc.get("title") or doc.get("name") or "",
                "turns": rows}
