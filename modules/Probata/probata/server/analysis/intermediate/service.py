"""Compose authorized adopted-package inputs into the existing intermediate boundary."""

from __future__ import annotations

import asyncio
from collections import Counter
from typing import Any

from server.analysis.intermediate.extraction import (
    _envelope,
    _ref,
    _span_object,
    fingerprint,
    recover_tangible_works,
    source_objects,
)
from server.analysis.intermediate.loaded import read_loaded_context
from server.analysis.intermediate.store import IntermediateStore
from server.analysis.intermediate.validation import validate_bundle
from server.contracts.intermediate import (
    CapturedInputSnapshot,
    ExternalObject,
    IntermediateBundle,
    parse_intermediate_record,
)
from server.contracts.intermediate_extraction import ExtractionContext, LoadedSelection
from server.contracts.intermediate_graph import RevisionRef


class IntermediateService:
    """Use the host's connected workspace, configured case and authenticated actor."""

    def __init__(self, workspace: Any, record_workspace: Any = None):
        self.workspace = workspace
        self._record_workspace = record_workspace

    @property
    def store(self) -> IntermediateStore:
        """Bind derived storage lazily; source preview never needs record-write credentials."""
        if self._record_workspace is None:
            from server.analysis.intermediate.connection import PlatformWorkspace

            self._record_workspace = PlatformWorkspace.from_environment()
        return IntermediateStore(self._record_workspace)

    def membership(self, container_id: str, package_id: str | None, revision: int | None = None) -> dict:
        """Verify an existing working container and optional adopted package/revision."""
        from propria_containerkit.membership import MembershipStore

        membership = MembershipStore(self.workspace)
        head = membership._head(container_id)
        current = head["membership_revision"]
        if revision is not None and current != revision:
            raise ValueError("Container membership changed; preview the current exact revision")
        bundle = membership.bundle(container_id, current)
        if package_id is not None:
            package = self.workspace.package_document(package_id, member_limit=5000)
            if not package or package.get("owner_container_id") != container_id:
                raise PermissionError("Package is not adopted into this container")
            bundle["selected_package"] = package
        return bundle

    def overview(self, container_id: str, *, matter_ref: str, actor: str) -> dict[str, Any]:
        """Join current Studio membership, verified retained context and saved intermediate outputs.

        Inputs: existing container and host-resolved actor/case. Output: bounded
        card projection with exact reader/publication links and separate phase
        receipts. Effects: current stores are read; no original or model calls,
        automatic publication, re-adoption, evidence step or schema preparation.
        """
        from server.analysis.intermediate.overview import publication_summary, read_package_context

        membership = self.membership(container_id, None)
        package_ids = {pin["package_id"] for pin in membership["packages"]}
        if len(package_ids) > 20:
            raise ValueError("Select a package to read context; container summary supports at most twenty packages")

        async def read_packages():
            return [
                await read_package_context(
                    actor=actor, matter_ref=matter_ref, container_id=container_id, package_id=package_id
                )
                for package_id in sorted(package_ids)
            ]

        packages = asyncio.run(read_packages())
        publications = self.store.list_publications(
            matter_ref=matter_ref, container_ref=container_id, package_ids=package_ids
        )
        return {
            "contract": "container-context-overview/v1",
            "container_id": container_id,
            "membership_revision": membership["membership_revision"],
            "packages": packages,
            "publications": {**publications, "items": [publication_summary(x) for x in publications["items"]]},
            "phase": "context",
            "evidence_promoted": False,
        }

    def recover_generation(
        self, package_id: str, *, matter_ref: str, actor: str, occurrence_id: str, version_id: str, generation_id: str
    ) -> dict[str, Any]:
        """Recover exact created works after canonical verification for one Temporal Activity.

        Inputs: trusted workflow actor/case and exact published generation pins.
        Output: small immutable publication references and actual record counts.
        Effects: bounded context-only publication; each window rechecks current
        membership and retained data. Loaded context remains readable on failure.
        No model, chunking, analytical inference or evidence operation is invoked.
        """
        from server.analysis.intermediate.overview import read_package_context
        from server.analysis.intermediate.agent import PlanRequest, plan_context

        package = self.workspace.package_document(package_id, member_limit=5000)
        if not package or not package.get("adopted"):
            raise PermissionError("Context products require a currently adopted package")
        container_id = package["owner_container_id"]
        membership = self.membership(container_id, package_id)
        pins = {"occurrence_id": occurrence_id, "version_id": version_id, "generation_id": generation_id}
        current = asyncio.run(
            read_package_context(
                actor=actor, matter_ref=matter_ref, container_id=container_id, package_id=package_id, generation_pins=pins
            )
        )
        generation = next(
            (
                value
                for value in current["generations"]
                if all(value["selection"].get(key) == item for key, item in pins.items())
            ),
            None,
        )
        if generation is None:
            raise LookupError("Exact verified generation is not published for the adopted package")
        if generation["source_kind"] != "ai_conversation":
            raise ValueError("This context-products operation currently supports retained AI conversations")
        publications: list[str] = []
        plans: list[dict[str, Any]] = []
        counts: Counter[str] = Counter()
        for conversation in generation["conversations"]:
            if conversation["text_count"] == 0:
                continue
            after = -1
            while True:
                if len(publications) >= 128:
                    raise ValueError(
                        "Created-work operation reached128 windows; retained context and saved windows remain available"
                    )
                loaded = LoadedSelection(
                    occurrence_id=occurrence_id,
                    version_id=version_id,
                    generation_id=generation_id,
                    conversation_id=conversation["conversation_id"],
                    after_ordinal=after,
                )
                prepared = self.prepare(
                    container_id,
                    package_id,
                    matter_ref=matter_ref,
                    actor=actor,
                    membership_revision=membership["membership_revision"],
                    loaded=loaded,
                )
                # No inference task has been selected before its corpus evaluation.
                # The real graph validates captured inputs and preserves mandatory
                # tangible-work recovery without inventing a model or CPU model route.
                plan = plan_context(
                    PlanRequest(snapshot=CapturedInputSnapshot.model_validate(prepared["snapshot"]), recipes=[])
                )
                if not plan["preserve_loaded_context"] or not plan["recover_tangible_works"]:
                    raise ValueError("Context plan cannot discard retained context or source-created works")
                plans.append(plan)
                saved = self.publish_prepared(prepared, expected_digest=prepared["preparation_digest"], actor=actor)
                publications.append(saved["publication_id"])
                counts.update(record["type"] for record in saved["bundle"]["records"])
                cursor = prepared["coverage"]["next_after_ordinal"]
                if cursor is None:
                    break
                if type(cursor) is not int or cursor <= after:
                    raise ValueError("Retained context window did not advance its source cursor")
                after = cursor
        return {
            "contract": "retained-context-products/v1",
            "status": "completed",
            "package_id": package_id,
            "container_id": container_id,
            **pins,
            "membership_revision": membership["membership_revision"],
            "publication_ids": publications,
            "counts": dict(counts),
            "model_calls": 0,
            "planner": "langgraph",
            "plan_count": len(plans),
            "plan_receipts": plans,
            "chunking": "not_run",
            "analysis": "not_run",
            "evidence_promoted": False,
        }

    def prepare(
        self,
        container_id: str,
        package_id: str,
        *,
        matter_ref: str,
        actor: str,
        membership_revision: int,
        loaded: LoadedSelection,
    ) -> dict[str, Any]:
        """Preview context extraction from an adopted package's verified loaded generation.

        Inputs are server-resolved actor/matter and a bounded source selection.
        Output is a validated candidate packet/input snapshot and preparation
        digest. Effects: authorized source/membership reads only; no model or
        store writes. Use publish separately for durable context publication.
        """
        membership = self.membership(container_id, package_id, membership_revision)
        read = asyncio.run(
            read_loaded_context(
                actor=actor, matter_ref=matter_ref, container_id=container_id, package_id=package_id, selection=loaded
            )
        )
        return prepare_resolved_context(read, membership, package_id=package_id, matter_ref=matter_ref, actor=actor)

    def publish_prepared(self, prepared: dict[str, Any], *, expected_digest: str, actor: str) -> dict[str, Any]:
        """Publish a freshly server-prepared extraction only if its reviewed pins match.

        Input is the internal prepare result, never a browser-authored source
        object list. Output is independent native readback. Effects: additive
        context records. This does not perform inference, promotion or release.
        """
        if prepared["preparation_digest"] != expected_digest:
            raise ValueError("Prepared source/record set changed; reopen the preview")
        if prepared.get("loaded_generation_verified") is not True:
            raise ValueError("Canonical publication requires the existing verified loaded generation")
        snapshot = CapturedInputSnapshot.model_validate(prepared["snapshot"])
        self.membership(snapshot.container_ref, None, snapshot.membership_revision)
        return self.store.publish(
            IntermediateBundle.model_validate(prepared["bundle"]),
            [ExternalObject.model_validate(x) for x in prepared["external"]],
            snapshot,
            actor=actor,
        )


def prepare_resolved_context(
    read: dict[str, Any],
    membership: dict[str, Any],
    *,
    package_id: str,
    matter_ref: str,
    actor: str,
) -> dict[str, Any]:
    """Build an immutable candidate packet from already resolved exact native turns.

    Inputs: actual source-reader output and authoritative membership. Output:
    pure validated packet/manifest. Effects: none. This is the testable common
    unit for the HTTP adapter and the future reference-only processing Activity.
    """
    container_id = membership["container_id"]
    turns = read["turns"]
    if read.get("loaded_generation_verified") is not True:
        raise ValueError("Use a verified retained generation; source preview cannot complete processing")
    basis = {
        "container": container_id,
        "package": package_id,
        "membership": membership["membership_revision"],
        "source_version": read["source_version_id"],
        "conversation": read["conversation_locator"],
        "turn_refs": [turn.ref.model_dump() for turn in turns],
        "operation_version": "elt-intermediate-v1",
    }
    generation = RevisionRef.model_validate(read["generation_ref"])
    basis["loaded_generation"] = generation.model_dump()
    snapshot_ref = _ref("snapshot", basis)
    context = ExtractionContext(
        matter_ref=matter_ref,
        container_ref=container_id,
        package_ref=package_id,
        generation_ref=generation,
        snapshot_ref=snapshot_ref,
        run_ref=_ref("operation", {**basis, "actor": actor}),
        author_ref=RevisionRef(item_id="actor:" + actor, revision_id="host-identity-v1"),
        conversation_ref=_ref("conversation", {"locator": read["conversation_locator"], "uri": read["source_uri"]}),
    )
    scope = {"matter_ref": matter_ref, "container_ref": container_id}
    external = source_objects(turns, context)
    external += [ExternalObject.model_validate({**value, **scope}) for value in read.get("native_times", [])]
    works = recover_tangible_works(turns, context)
    records = list(works["records"])
    spans = list(works["source_spans"])
    for turn in turns:
        if not turn.text:
            continue
        span = _span_object(turn, 0, len(turn.text), context)
        spans.append(span)
        native_time = next(
            (
                x["payload"]["native_value"]
                for x in read.get("native_times", [])
                if turn.statement_time_ref and x["ref"] == turn.statement_time_ref.model_dump()
            ),
            None,
        )
        data = _envelope(
            context,
            [span.ref],
            "account:" + turn.ref.item_id,
            {
                "type": "source_account",
                "payload": {
                    "speaker": turn.speaker or turn.role,
                    "source_kind": "message",
                    "content": turn.text,
                    "captured_at": str(native_time) if native_time is not None else None,
                    "external_locator": read["source_uri"] + "#" + turn.native_locator,
                    "synthetic": False,
                },
            },
            turn.statement_time_ref,
        )
        data["source_role"] = turn.role
        records.append(parse_intermediate_record(data))
    external += spans
    for ref, kind, payload in [
        (context.author_ref, "actor", {"subject": actor, "basis": "host_authenticated_identity"}),
        (context.generation_ref, "processing_generation", read["generation_payload"]),
        (
            context.run_ref,
            "processing_run",
            {"executor": "atomic_context_operation", "generation": generation.model_dump()},
        ),
        (
            context.conversation_ref,
            "conversation",
            {"locator": read["conversation_locator"], "source_uri": read["source_uri"]},
        ),
        (snapshot_ref, "knowledge_snapshot", {"coverage": "captured_input_set", "source_pin": read["source_pin"]}),
    ]:
        external.append(ExternalObject(ref=ref, kind=kind, payload=payload, **scope))
    unique: dict[tuple[str, str], ExternalObject] = {}
    for obj in external:
        key = (obj.ref.item_id, obj.ref.revision_id)
        if key in unique and unique[key] != obj:
            raise ValueError("Resolved source revision has conflicting representations")
        unique[key] = obj
    external = list(unique.values())
    snapshot = CapturedInputSnapshot(
        ref=snapshot_ref,
        **scope,
        package_refs=[package_id],
        membership_revision=membership["membership_revision"],
        generation_ref=generation,
        available_revision_refs=[x.ref for x in external if x.ref != snapshot_ref],
        native_temporal_pins={"source_pin": read["source_pin"]},
        limitations=[
            "Selected retained text window only; no full-corpus or actor-discovery-time replay",
            "Source spans address retained parser text; original native locators are preserved",
            "Attachment/structural rows are not text extractions; source-order does not resolve native conversation branches",
        ],
    )
    span_refs = [x.ref for x in external if x.kind == "source_span"]
    if not span_refs:
        raise ValueError("Selected conversation contains no supported source text")
    packet_id = _ref("packet", basis).item_id
    packet = parse_intermediate_record(
        _envelope(
            context,
            span_refs,
            packet_id,
            {
                "type": "conversation_analysis_packet",
                "processing": {
                    "run_id": context.run_ref.item_id,
                    "recipe_version": "elt-intermediate-v1",
                    "code_version": "elt-intermediate-v1",
                    "input_snapshot_ref": snapshot_ref.model_dump(),
                    "idempotency_key": fingerprint(basis),
                },
                "conversation_ref": context.conversation_ref.model_dump(),
                "context_span_refs": [x.model_dump() for x in span_refs],
                "extracted_record_refs": [{"item_id": x.item_id, "revision_id": x.revision_id} for x in records],
                "coverage": {
                    "included_source_refs": [x.ref.model_dump() for x in turns],
                    "search_or_selection_method": "Exact published DuckDB generation, native conversation and ordinal window",
                    "limitations": snapshot.limitations,
                },
                "outcome": "candidate_output",
            },
        )
    )
    records.append(packet)
    bundle = IntermediateBundle(records=records, external_refs=[x.ref for x in external])
    report = validate_bundle(bundle, external, snapshot)
    if not report.valid:
        raise ValueError("Prepared intermediate packet failed validation: " + str(report.model_dump()))
    result = {
        "bundle": bundle.model_dump(mode="json"),
        "external": [x.model_dump(mode="json") for x in external],
        "snapshot": snapshot.model_dump(mode="json"),
        "validation": report.model_dump(mode="json"),
        "conversation_count": read["conversation_count"],
        "coverage": read["coverage"],
        "loaded_generation_verified": True,
    }
    return {**result, "preparation_digest": fingerprint(result)}
