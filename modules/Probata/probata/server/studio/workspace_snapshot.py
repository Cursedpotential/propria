"""Resolve an adopted package and its exact finalized Studio placement for workspace publication."""

from fastapi import HTTPException


def read_workspace_catalog(workspace, store, package_id: str, revision: str, receipt_id: str, *, vault=None) -> dict:
    """Read the current adopted package, frozen plan and both placement audits without moving a source."""
    from propria_containerkit.membership import fingerprint
    from propria_containerkit.pins import primary_uri
    from propria_containerkit.placement import validate_publication

    from .placement import _completed_packages, vault_location

    package = workspace.package_document(package_id, member_limit=5000)
    if not package or not package.get("adopted"):
        raise HTTPException(404, "Studio package is not adopted")
    if package.get("members_truncated"):
        raise HTTPException(409, "Studio package exceeds the complete workspace member limit")
    container_id = package["owner_container_id"]
    container = workspace.container_document(container_id)
    # The public PackageReceipt names the relocation audit, while saved workspaces use its plan.
    audit = workspace._read("cs_audit", receipt_id)
    plan_id = receipt_id
    if audit and audit.get("kind") == "placement_relocation" and audit.get("unit_id") == receipt_id:
        linked_plan = audit.get("plan_id")
        if not isinstance(linked_plan, str) or not linked_plan:
            raise HTTPException(409, "Studio relocation receipt has no placement plan")
        plan_id = linked_plan
    plan = store.get(plan_id)
    if (
        not container
        or str(container["container"]["membership_revision"]) != revision
        or plan["container_id"] != container_id
    ):
        raise HTTPException(409, "Studio placement does not match the package's current membership revision")

    bundle = store.membership.bundle(container_id, plan["membership_revision"])
    if (
        bundle["membership_revision_id"] != plan["membership_revision_id"]
        or bundle["membership_digest"] != plan["membership_digest"]
        or bundle["manifest_digest"] != plan["manifest_digest"]
        or fingerprint({key: value for key, value in bundle.items() if key != "manifest_digest"})
        != plan["manifest_digest"]
    ):
        raise HTTPException(409, "Studio placement frozen membership differs from the adopted revision")
    associations = {
        item["association_id"]: item
        for item in bundle["included_associations"] if item.get("package_id") == package_id
    }
    if not associations:
        raise HTTPException(409, "Studio package has no included members in the placement revision")

    if str(plan["membership_revision"]) != revision:
        # A later Cell revision can add unrelated packages. The selected Package
        # must retain the exact source pins and paths from its placement receipt.
        _, entries, _ = store.membership.snapshot(container_id, int(revision))
        current_associations = {
            item["association_id"]: item for item in entries
            if item.get("package_id") == package_id and item.get("decision") == "include"
        }
        if current_associations != associations:
            raise HTTPException(409, "Package files changed after placement. Review its current placement.")

    publication = plan["publication"]
    relocation = store.relocation(plan_id)
    if (
        not publication
        or publication.get("contract") != "container-studio.placement-publication/v1"
        or not relocation
        or relocation.get("kind") != "placement_relocation"
        or relocation.get("plan_id") != plan_id
        or receipt_id not in (plan_id, relocation.get("unit_id"))
        or relocation.get("container_id") != container_id
        or package_id not in relocation.get("package_ids", [])
        or plan["status"].get("relocation_receipt_id") != relocation.get("unit_id")
    ):
        raise HTTPException(409, "Studio placement has no matching publication and relocation receipt")
    validate_publication(plan, publication)

    relocated = {row["member_index"]: row for row in relocation["members"]}
    if len(relocated) != len(publication["members"]) or len(relocated) != len(relocation["members"]):
        raise HTTPException(409, "Studio relocation does not cover its published receipt")
    current = {(member.get("uri"), member.get("version_id")) for member in package["members"]}
    moves, _ = _completed_packages(workspace, container_id, int(revision), package_id, vault=vault)
    if package_id not in moves:
        raise HTTPException(409, "Cell move incomplete")
    move = moves[package_id]
    pins = {aid: vault_location(move, item) for item in move["members"] for aid in item["association_ids"]}
    members = []
    seen = set()
    for index, row in enumerate(publication["members"]):
        selected = associations.keys() & set(row["association_ids"])
        if not selected:
            continue
        audit = relocated.get(index, {})
        provider = row.get("storage_scheme") or "b2"
        uri = primary_uri(row["bucket"], row["destination"], scheme=provider)
        if (
            not row["destination"].startswith(plan["home"])
            or package_id not in audit.get("package_ids", [])
            or audit.get("path") != row["path"]
            or audit.get("key") != row["key"]
            or audit.get("source_version") != row["b2_version"]
            or audit.get("destination") != row["destination"]
            or audit.get("destination_version") != row["destination_version"]
            or audit.get("uri") != uri
            or (uri, row["destination_version"]) not in current
        ):
            raise HTTPException(409, "Studio relocation does not match a current adopted package member")
        for association_id in row["association_ids"]:
            if association_id not in selected:
                continue
            association = associations[association_id]
            source = association["source"]
            if association_id in seen or source not in row["source_refs"]:
                raise HTTPException(409, "Studio placement member differs from its frozen source association")
            occurrence = workspace._read("cs_occurrence", source["observation_id"])
            native_locator = (occurrence or {}).get("path") or association.get("container_relative_path")
            if not native_locator:
                raise HTTPException(409, "Studio placement member has no recorded path")
            location = pins[association_id]
            seen.add(association_id)
            members.append({
                "member_id": association_id,
                "source_ref": source["source_occurrence_id"],
                # Older Studio adoptions have no source-version record. Their frozen
                # received B2 version remains an exact reference to the recorded occurrence.
                "source_version_ref": source.get("source_version_id") or row["b2_version"],
                "source_kind": package.get("kind") or "unresolved",
                "identity_domain": "container_studio",
                "native_locator": native_locator,
                "byte_length": location["size"],
                "originals": [{
                    "provider": location["storage_scheme"], "bucket": location["bucket"], "key": location["key"],
                    "provider_version_id": location["version"],
                }],
                "received_source": {
                    "provider": provider, "bucket": row["bucket"], "key": row["key"],
                    "provider_version_id": row["b2_version"],
                },
            })
    if seen != associations.keys():
        raise HTTPException(409, "Studio placement does not cover every included package member")
    return {
        "_move": move,
        "unit_id": package_id,
        "revision": revision,
        "member_revision": revision,
        # The frozen membership manifest digest identifies the selected member set; per-object versions stay below.
        "content_version": plan["manifest_digest"],
        "acceptance_state": "accepted",
        "authority_kind": "container_studio_placement_receipt",
        "studio_receipt_ref": plan_id,
        "unit_metadata": {
            "container_id": container_id,
            "membership_revision_id": plan["membership_revision_id"],
            "placement_plan_digest": plan["plan_digest"],
            "publication_receipt_id": plan["status"]["publication_receipt_id"],
            "relocation_receipt_id": relocation["unit_id"],
        },
        "missing_member_refs": [],
        "members": members,
    }
