"""Proposals: what an agent asks to create or adopt, held until Matt approves or rejects it.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; narrowing approve (``narrow_request``, ``approved_request`` on the
> row; owner 2026-11-13 02:17: "the point in the check boxes is to be able to modify and approve"): 2026-11-13;
> ``placement`` on an adoption proposal (where its files land, collisions flagged), 2026-11-13; block proposals
> (``validate_blocks``, ``approve_blocks``, ``blocks_of``), stored decisions and reminders for the Temporal approval
> workflow (owner 2026-11-15 23:58 and 2026-11-16 00:22, C1), 2026-11-16_

Since 2026-11-16 an approval is a decision Matt stores first (``record_decision``); where the host runs Temporal, a
``ContainerStudioProposalWorkflow`` waits for it with no timeout (a reminder every 24 hours) and carries it out as an
Activity, which records the outcome here with ``decide``. Existing rows of the older kinds stay readable and are shown
as blocks (``blocks_of``) without being rewritten.

Owner, 2026-11-11 23:31: agents may PROPOSE creating a container or adopting a package through a route; nothing takes
effect until Matt approves it, after reviewing the containers, packages and contents. His own create or adopt in the
UI is a proposal and its approval in one step (``membership_api`` calls the store directly, with ``approved_by``
'matt', after checking his identity). Proposals live in ``cs_proposal`` in the Studio working database; their shape
(``kind``, ``target``, ``request``, ``proposed_by``, ``state``, ``approved_by``) matches the platform store's
``proposal`` table so they can move there with the store. Recording or listing a proposal writes nothing to the
``container`` and ``package`` tables; approving one runs the same code a direct create or adopt runs.
"""

from __future__ import annotations

import json

from .membership import MembershipError, fingerprint, package_folder
from .workspace import digest_id, utcnow

# ``blocks`` (owner, 2026-11-16 00:22, C1: "Just add more blocks to it. Do it block based"): one proposal made of one
# container block (create a new container, or name an existing one) and any number of package blocks; one approval
# covers every block. See ``validate_blocks`` for the exact shape. Byline: Claude Code · Opus 5.5 · 2026-11-16.
KINDS = ("create_container", "adopt_packages", "edit_membership", "reassign_package", "blocks",
         # task studioproc (Matt 2026-11-16 10:30-10:31): a rename of an adopted container or its package folders goes
         # through Matt's approval too. There is no location-repair apply kind (task studio: "No apply").
         "rename")
# ``approving``: Matt's decision is stored and the run that carries it out has not finished yet (2026-11-16).
STATES = ("pending", "approving", "approved", "rejected", "failed")
OPEN_STATES = ("pending", "approving", "failed")
TABLE = "cs_proposal"


def validate_blocks(request: dict) -> dict:
    """Check a block proposal's request and return it in its stored form; refuse anything malformed with 422.

    Shape (``kind`` ``blocks``)::

        {"request_key": str,
         "blocks": [
           {"block": "container", "mode": "create", "label": str, "basis_enumeration_id": str | null}
             | {"block": "container", "mode": "existing", "container_id": str, "expected_membership_revision": int},
           {"block": "package", "proposal_id": str, "proposal_revision": str, "label": str}
             | {"block": "selection", "selection_id": str, "enumeration_id": str, "root_id": str, "folder": str,
                "items": [...], "label": str | null, "package_format": str | null, "file_count": int}, ...]}

    A ``selection`` block (2026-11-21, Matt 01:23: any file or directory he selects) is a package made from files and
    folders he picked in Search or Browse, expanded by the route to include what depends on them
    (``selection.expand``) and recorded as one saved enumeration; its name and package type may be left for him to
    fill at approval. Exactly one container block, first. ``label`` on a create block is the container name the agent suggests (Matt's
    template, C4: ``SMS-K_KINZEL``); on a package block it is the suggested package and folder name
    (``SMS-KK-8102689630-021825``). Matt edits every name at approval. Package blocks name distinct packages and
    distinct folders; every package block carries its name (each package gets its own folder). Names must be valid as typed (``package_folder``; a container label is 1-512 characters);
    the template itself is not enforced. Pure. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    blocks = request.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        raise MembershipError("invalid_blocks", "A block proposal needs a container block and its package blocks", 422)
    head, packages = blocks[0], blocks[1:]
    if not isinstance(head, dict) or head.get("block") != "container":
        raise MembershipError("invalid_blocks", "The first block must be the container block", 422)
    if head.get("mode") == "create":
        if head.get("label") or not (head.get("name_suggestion") or {}).get("gaps"):
            _container_label(head.get("label"))  # a template gap is filled by Matt at approval (prefill_blocks)
    elif head.get("mode") == "existing":
        if not isinstance(head.get("container_id"), str) or not head["container_id"].strip():
            raise MembershipError("invalid_blocks", "An existing-container block names its container_id", 422)
        revision = head.get("expected_membership_revision")
        if type(revision) is not int or revision < 1:
            raise MembershipError("invalid_blocks", "An existing-container block names the revision it expects", 422)
    else:
        raise MembershipError("invalid_blocks", "A container block's mode is 'create' or 'existing'", 422)
    if head.get("mode") == "existing" and not packages:
        raise MembershipError("invalid_blocks", "Name at least one package block for an existing container", 422)
    seen, names = set(), set()
    for block in packages:
        if isinstance(block, dict) and block.get("block") == "selection":
            # A package from files and folders Matt selected (2026-11-21): expanded by the route before it is stored.
            sid = block.get("selection_id")
            for key in ("selection_id", "enumeration_id", "root_id"):
                if not isinstance(block.get(key), str) or not block[key]:
                    raise MembershipError("invalid_blocks", f"A selection block names its {key}", 422)
            if sid in seen:
                raise MembershipError("invalid_blocks", f"Selection {sid} appears in two blocks", 422)
            seen.add(sid)
            name = package_folder(block.get("label"))
            if name:
                if name.casefold() in names:
                    raise MembershipError("duplicate_package_name", f"Two package blocks share the name {name}", 422)
                names.add(name.casefold())
            continue
        if not isinstance(block, dict) or block.get("block") != "package":
            raise MembershipError("invalid_blocks", "Only the first block is a container block; the rest are packages",
                                  422)
        pid = block.get("proposal_id")
        if not isinstance(pid, str) or not pid or not isinstance(block.get("proposal_revision"), str):
            raise MembershipError("invalid_blocks", "A package block names proposal_id and proposal_revision", 422)
        if pid in seen:
            raise MembershipError("invalid_blocks", f"Package {pid} appears in two blocks", 422)
        seen.add(pid)
        name = package_folder(block.get("label"))
        if not name:
            # Every package gets its own folder, named. A name the template could not fill (``prefill_blocks``) is a
            # listed gap Matt fills at approval; a block with neither a name nor its gaps is refused.
            if (block.get("name_suggestion") or {}).get("gaps"):
                continue
            raise MembershipError("invalid_package_name", f"Package block {pid} needs its suggested name (label)", 422)
        if name.casefold() in names:
            raise MembershipError("duplicate_package_name", f"Two package blocks share the name {name}", 422)
        names.add(name.casefold())
    return request


def prefill_blocks(ws, request: dict) -> dict:
    """Fill each unnamed block of a block proposal from Matt's naming template, and attach what the template says.

    Task studioproc (Matt 2026-11-16 10:27-10:30): proposals pre-fill container and package names from detector
    metadata (``naming.suggest_for_package``: holder from the device or account, the identifier, the date). Each
    package block gets ``name_suggestion`` ``{value, gaps, inputs}`` and, when it has no ``label`` and the template is
    complete, ``label`` = the suggestion. A create-container block without a label takes the first package's container
    suggestion (its ``name_suggestion`` too). Missing inputs stay listed in ``gaps``; nothing is guessed. Labels an
    agent sent are kept as sent. Output: a new request (the input is not changed). Reads candidate rows only.
    Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    from .naming import suggest_for_package

    blocks = [dict(b) for b in request.get("blocks") or []]
    first = None
    for block in blocks[1:]:
        if block.get("block") != "package" or not block.get("proposal_id"):
            continue
        suggestion = suggest_for_package(ws, block["proposal_id"])
        block["name_suggestion"] = {"value": suggestion["package"]["value"], "gaps": suggestion["package"]["gaps"],
                                    "inputs": suggestion.get("inputs") or {}}
        if not block.get("label") and suggestion["package"]["value"]:
            block["label"] = suggestion["package"]["value"]
        first = first or suggestion
    head = blocks[0] if blocks else {}
    if head.get("block") == "container" and head.get("mode") == "create" and first is not None:
        head["name_suggestion"] = {"value": first["container"]["value"], "gaps": first["container"]["gaps"]}
        if not head.get("label") and first["container"]["value"]:
            head["label"] = first["container"]["value"]
    return {**request, "blocks": blocks}


def _container_label(value) -> str:
    """A container name as typed (surrounding spaces stripped) that passes the name guard; 422 otherwise. Pure.

    Guard (task studioproc, Matt 2026-11-16 10:29-10:30): ``naming.name_problem``: only ``A-Z a-z 0-9 _ -`` and at
    most ``naming.MAX_LENGTH`` characters.
    """
    from .naming import name_problem

    label = value.strip() if isinstance(value, str) else ""
    problem = name_problem(label)
    if problem:
        raise MembershipError("invalid_container_name", f"The container name {value!r} cannot be used: {problem}", 422,
                              name=value, reason=problem)
    return label


def validate_rename(request: dict) -> dict:
    """Check a rename proposal's request and return it; 422 for anything malformed. Pure.

    Shape (``kind`` ``rename``, target = the container ID): ``{"request_key", "expected_membership_revision": int,
    "container_label"?: str, "packages"?: [{"package_id", "label"}]}``. At least one name; every name passes the name
    guard; package names differ ignoring case. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    revision = request.get("expected_membership_revision")
    if type(revision) is not int or revision < 1:
        raise MembershipError("invalid_rename", "Name the membership revision the rename expects", 422)
    if request.get("container_label") is not None:
        _container_label(request["container_label"])
        if request["container_label"] != request["container_label"].strip():
            raise MembershipError("invalid_container_name", "A container name has no surrounding spaces", 422)
    seen = set()
    for item in request.get("packages") or []:
        if not isinstance(item, dict) or not item.get("package_id"):
            raise MembershipError("invalid_rename", "Each package rename names package_id and label", 422)
        name = package_folder(item.get("label"))
        if not name or name != item.get("label"):
            raise MembershipError("invalid_package_name", f"Package {item['package_id']} needs a name with no "
                                  "surrounding spaces", 422)
        if name.casefold() in seen:
            raise MembershipError("duplicate_package_name", f"Two packages share the name {name}", 422)
        seen.add(name.casefold())
    if request.get("container_label") is None and not seen:
        raise MembershipError("invalid_rename", "A rename names a new container name or package names", 422)
    return request


def approve_rename(request: dict, selection: dict | None) -> dict:
    """Apply the names Matt typed on the approval page to a rename proposal; never adds a package. Pure.

    Selection ``blocks``: ``{"block": "container", "label"}`` and ``{"block": "package", "proposal_id", "label"}``
    (the page's shape; ``proposal_id`` is the package ID). Output: the request to run, validated again.
    """
    out = {**request, "packages": [dict(p) for p in request.get("packages") or []]}
    by_id = {p["package_id"]: p for p in out["packages"]}
    for edit in (selection or {}).get("blocks") or []:
        if not isinstance(edit, dict):
            raise MembershipError("invalid_approval", "Each approved block is an object", 422)
        if edit.get("block") == "container" and "label" in edit:
            out["container_label"] = edit["label"].strip() if isinstance(edit["label"], str) else edit["label"]
        elif edit.get("block") == "package" and "label" in edit:
            pid = edit.get("proposal_id")
            if pid not in by_id:
                raise MembershipError("not_in_proposal", f"Not part of this rename: {pid}", 422, packages=[pid])
            by_id[pid]["label"] = edit["label"].strip() if isinstance(edit["label"], str) else edit["label"]
    return validate_rename(out)



def block_id(block: dict) -> str | None:
    """The key of one package-like block: ``proposal_id`` for a candidate, ``selection_id`` for a selection. Pure."""
    return block.get("selection_id") if block.get("block") == "selection" else block.get("proposal_id")


def _package_format(value, types) -> str:
    """The registry ID Matt chose (an ID or alias), or 422 / 503; ``types`` is a ``PackageTypes``. Pure after read."""
    if types is None or not types.list()["configured"]:
        raise MembershipError("package_types_unavailable", "The package type list is not configured on this host", 503)
    chosen = types.resolve(value)
    if chosen is None:
        raise MembershipError("invalid_package_format", f"Not a package type in the format registry: {value!r}", 422,
                              package_format=value)
    return chosen


def approve_blocks(request: dict, selection: dict | None, known_files: dict[str, dict] | None = None,
                   types=None) -> dict:
    """Apply Matt's approval to a block proposal and return exactly what will run; never widen it.

    Detector output is only candidates until Matt decides (owner 2026-11-16 02:05). At approval he may take files out
    of a package, split a candidate into two packages, merge candidates into one package, make the whole export one
    package, or package at a higher folder level, then name each result, before the one approval runs.

    HARD RULES enforced here, with a clear refusal (owner 2026-11-16, ``docs/OWNER-RULES.md`` top): (1) never split a
    file: one file always stays whole in one package; (2) never rip apart a dependent file structure: a file and the
    folders that depend on it (an SMS XML with its ``attachments/`` folder, an HTML export with its
    attachments folder, a thread folder with its media) stay in the same package
    (``membership.check_package_boundaries``).

    Inputs: the stored request (``validate_blocks`` shape) and the approve body's ``blocks``, any of:
    ``{"block": "container", "label": str}``; ``{"block": "package", "proposal_id": str, "label": str, "adopt": bool,
    "exclude_member_ids": [str]}`` (rename, untick the package, untick files); ``{"block": "compose", "label": str,
    "member_ids": [str]}`` (a new package made of files from any of the proposal's packages: a split, a merge, the
    whole export, or everything under a higher folder; its files leave the candidates they came from). A block he did
    not send is approved as proposed. File keys are the proposal's ``blocks[].files[].member_id``. He may not add a
    file or package the proposal does not name, change which existing container is used, or rename an existing
    container (renaming is not built). ``known_files``: package ID -> {member key -> ``{"path", "uri"}``}, read from
    the proposal; without it the file checks and the two hard rules cannot run, so the route always passes it.

    Selection blocks (2026-11-21) take ``{"block": "selection", "selection_id": str, "label": str, "package_format":
    str, "adopt": bool, "exclude_member_ids": [str]}``, keyed by ``selection_id`` in ``known_files`` too. A package
    block may also carry ``package_format``. ``package_format`` is the package type Matt chose, a format registry ID
    or alias (``types``: a ``package_types.PackageTypes``); it is stored as the registry ID. A kept selection block
    needs a name and a type; a candidate keeps its detector's format when he chose none.

    Output: the effective request: the container label resolved, each kept candidate with its label and every file it
    no longer holds in ``exclude_member_ids``, candidates left with no file dropped, and ``compose`` blocks appended.
    Raises MembershipError 422 for anything the proposal does not name, a bad or duplicate name, a file in two new
    packages, a hard-rule violation, or nothing left to do. Pure. Byline: Claude Code · Opus 5.5 · 2026-11-16;
    selection blocks and ``package_format``: 2026-11-21.
    """
    from .membership import check_package_boundaries

    edits = list((selection or {}).get("blocks") or [])
    head = dict(request["blocks"][0])
    packages = {block_id(b): dict(b) for b in request["blocks"][1:]}
    known = known_files or {}
    owner_of = {key: pid for pid, keys in known.items() for key in keys}
    kept = dict.fromkeys(packages, True)
    composes: list[dict] = []
    for edit in edits:
        if not isinstance(edit, dict):
            raise MembershipError("invalid_approval", "Each approved block is an object", 422)
        if edit.get("block") == "container":
            if "label" in edit:
                if head.get("mode") != "create":
                    raise MembershipError("rename_not_built", "An existing container cannot be renamed here", 422)
                head["label"] = _container_label(edit.get("label"))
            continue
        if edit.get("block") == "compose":
            name = package_folder(edit.get("label"))
            if not name:
                raise MembershipError("invalid_package_name", "Name the new package", 422)
            ids = edit.get("member_ids")
            if not isinstance(ids, list) or not ids or not all(isinstance(m, str) and m for m in ids):
                raise MembershipError("invalid_approval", "A new package names its files (member_ids)", 422)
            unknown = sorted(set(ids) - set(owner_of))
            if unknown:
                raise MembershipError("not_in_proposal", "These files are not part of this proposal", 422,
                                      member_ids=unknown)
            composes.append({"block": "compose", "label": name, "member_ids": sorted(set(ids))})
            continue
        pid = block_id(edit)
        if edit.get("block") not in ("package", "selection") or pid not in packages \
                or packages[pid].get("block") != edit.get("block"):
            raise MembershipError("not_in_proposal", f"Not part of this proposal: {pid}", 422, packages=[pid])
        if "label" in edit:
            packages[pid]["label"] = package_folder(edit.get("label"))
        if edit.get("package_format") is not None:
            packages[pid]["package_format"] = _package_format(edit["package_format"], types)
        if edit.get("adopt") is False:
            kept[pid] = False
        excluded = edit.get("exclude_member_ids")
        if excluded is not None:
            if not isinstance(excluded, list) or not all(isinstance(m, str) and m for m in excluded):
                raise MembershipError("invalid_approval", "exclude_member_ids is a list of file keys", 422)
            unknown = sorted(set(excluded) - set(known.get(pid, {}))) if known_files is not None else []
            if unknown:
                raise MembershipError("not_in_package", "These files are not members of the package", 422,
                                      package_id=pid, member_ids=unknown)
            packages[pid]["exclude_member_ids"] = sorted(set(excluded))
    # Files a new package takes leave the candidate they came from; a candidate left with nothing is dropped.
    moved = {key for block in composes for key in block["member_ids"]}
    if sum(len(block["member_ids"]) for block in composes) != len(moved):
        raise MembershipError("file_split", "A file is listed in two new packages; a file stays whole in one package",
                              422)
    for pid, block in packages.items():
        gone = (set(block.get("exclude_member_ids") or []) | (moved & set(known.get(pid, {})))) if known else \
            set(block.get("exclude_member_ids") or [])
        if gone:
            block["exclude_member_ids"] = sorted(gone)
        if known.get(pid) and gone >= set(known[pid]):
            kept[pid] = False
    if head.get("mode") == "create":
        if not head.get("label"):
            gaps = (head.get("name_suggestion") or {}).get("gaps") or []
            raise MembershipError("name_required", "Type the container name" + (
                f" (the template is missing: {', '.join(gaps)})" if gaps else ""), 422)
        head["label"] = _container_label(head.get("label"))
    for pid, block in packages.items():
        if kept[pid] and not block.get("label"):
            gaps = (block.get("name_suggestion") or {}).get("gaps") or []
            raise MembershipError("name_required", f"Type the package and folder name for {pid}" + (
                f" (the template is missing: {', '.join(gaps)})" if gaps else ""), 422, package_id=pid)
        if kept[pid] and block.get("block") == "selection":
            if not block.get("package_format"):
                raise MembershipError("package_format_required", f"Choose the package type for {block['label']}",
                                      422, package_id=pid)
            block["package_format"] = _package_format(block["package_format"], types)
    blocks =[head] + [block for pid, block in packages.items() if kept[pid]] + composes
    if head.get("mode") == "existing" and len(blocks) == 1:
        raise MembershipError("nothing_to_approve", "No package is left to approve; reject the proposal instead", 422)
    names = [b.get("label") for b in blocks[1:] if b.get("label")]
    if len(names) != len(set(names)):
        raise MembershipError("duplicate_package_name", "Two packages cannot share a folder name", 422)
    if known_files is not None:
        result: dict[str, set[str]] = {}
        for block in blocks[1:]:
            if block["block"] == "compose":
                result[block["label"]] = set(block["member_ids"])
            else:
                keep = set(known.get(block_id(block), {})) - set(block.get("exclude_member_ids") or [])
                result[block.get("label") or block_id(block)] = keep
        files = {key: info for keys in known.values() for key, info in keys.items()}
        check_package_boundaries(result, files)
    return {**request, "blocks": blocks}


def blocks_of(kind: str, target: str, request: dict) -> list[dict]:
    """Read any proposal, old or new, as blocks so one page template renders all of them (read-only, pure).

    ``blocks``: the stored blocks. ``create_container``: one create block. ``adopt_packages``: an existing-container
    block plus one package block per pin. ``edit_membership`` and ``reassign_package`` have no package to preview: one
    ``change`` block carrying the request, which the page shows with the containers it names. Stored rows are never
    rewritten. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    if kind == "blocks":
        return [dict(b) for b in request.get("blocks") or []]
    if kind == "create_container":
        return [{"block": "container", "mode": "create", "label": request.get("label"),
                 "basis_enumeration_id": request.get("basis_enumeration_id")}]
    if kind == "adopt_packages":
        return [{"block": "container", "mode": "existing", "container_id": target,
                 "expected_membership_revision": request.get("expected_membership_revision")}] + [
            {"block": "package", "proposal_id": pin.get("proposal_id"), "proposal_revision": pin.get("proposal_revision"),
             "label": pin.get("label")} for pin in request.get("packages") or []]
    if kind == "rename":
        # Old names are read by the page from the container and its packages; these blocks carry the new ones.
        return [{"block": "rename", "target": "container", "container_id": target,
                 "expected_membership_revision": request.get("expected_membership_revision"),
                 "label": request.get("container_label")}] + [
            {"block": "rename", "target": "package", "container_id": target, "proposal_id": item.get("package_id"),
             "label": item.get("label")} for item in request.get("packages") or []]
    return [{"block": "change", "kind": kind, "target": target, "request": request}]


def narrow_request(kind: str, request: dict, selection: dict | None) -> dict | None:
    """Narrow a proposal's stored request to what Matt kept; never widen it.

    Inputs: the proposal ``kind``, its stored ``request`` and Matt's ``selection`` from the approve body:
    ``packages`` (the pinned package IDs to keep; None keeps all) and ``member_decisions`` (exclude only, each naming
    an association or entry the stored request includes). Output: the narrowed request, or None when the selection
    changes nothing (approve as proposed). The kept packages keep their pinned fingerprints, so the adoption's own
    drift checks still apply; a changed request gets its own request key so it never collides with the original's.
    Raises MembershipError 422 for anything the stored request does not contain, for an include, for a narrowing of
    a kind other than ``adopt_packages``, and for an empty subset (reject the proposal instead). Pure.
    """
    selection = selection or {}
    keep = selection.get("packages")
    decisions = list(selection.get("member_decisions") or [])
    if keep is None and not decisions:
        return None
    if kind != "adopt_packages":
        raise MembershipError("invalid_narrowing", "Only a package adoption can be approved in part", 422)
    pins = list(request.get("packages") or [])
    narrowed = dict(request)
    if keep is not None:
        pinned = {pin.get("proposal_id") for pin in pins}
        unknown = sorted(set(keep) - pinned)
        if unknown:
            raise MembershipError("not_in_proposal", f"Not part of this proposal: {', '.join(unknown)}", 422,
                                  packages=unknown)
        if not keep:
            raise MembershipError("nothing_to_approve", "No package is left to approve; reject the proposal instead",
                                  422)
        narrowed["packages"] = [pin for pin in pins if pin.get("proposal_id") in set(keep)]
    if decisions:
        current = [dict(d) for d in request.get("member_decisions") or []]
        for decision in decisions:
            if decision.get("decision") != "exclude":
                raise MembershipError("invalid_narrowing", "An approval can only exclude, never include", 422)
            ref = ("association_id", decision.get("association_id")) if decision.get("association_id") \
                else ("entry_id", decision.get("entry_id"))
            match = [d for d in current if ref[1] and d.get(ref[0]) == ref[1] and d.get("decision") == "include"]
            if not match:
                raise MembershipError("not_in_proposal", f"The proposal does not include {ref[0]} {ref[1]}", 422)
            for d in match:
                d["decision"] = "exclude"
        narrowed["member_decisions"] = current
    if narrowed == request:
        return None
    narrowed["request_key"] = f"{request.get('request_key')}~{fingerprint(narrowed)[:16]}"
    return narrowed


class ProposalStore:
    """Record, list, approve and reject proposals in ``cs_proposal`` on the workspace connection."""

    def __init__(self, workspace):
        self.ws = workspace

    def propose(self, kind: str, target: str, request: dict, *, proposed_by: str) -> dict:
        """Record one proposal; the same proposer, kind, target and request key give the same proposal back.

        Inputs: ``kind`` (one of KINDS), ``target`` (container or package ID; empty for create_container), the
        request body the direct route takes (with its ``request_key``) and the proposer's identity. Output: the
        proposal row (``state`` 'pending'). Effects: one ``cs_proposal`` row; nothing else changes. A request key
        reused for a different body is refused (409).
        """
        if kind not in KINDS:
            raise MembershipError(
                "invalid_proposal", f"Proposal kind must be one of {', '.join(KINDS)}", 422
            )
        key = request.get("request_key")
        if not isinstance(key, str) or not key.strip() or not proposed_by.strip():
            raise MembershipError(
                "invalid_proposal", "A request key and the proposer's identity are required", 422
            )
        # The fingerprint is of the request as sent, so a retry with the same body replays; the stored request is the
        # one with the template's names filled in (task studioproc, 2026-11-16).
        digest = fingerprint({"kind": kind, "target": target, "request": request})
        if kind == "blocks":
            request = prefill_blocks(self.ws, request)
            validate_blocks(request)
        elif kind == "rename":
            validate_rename(request)
        pid = "prop_" + digest_id("proposal", kind, target, key, proposed_by)
        old = self.ws._read(TABLE, pid)
        if old:
            if old.get("fingerprint") != digest:
                raise MembershipError(
                    "idempotency_key_reused", "Request key already names a different proposal"
                )
            return self.ws._strip(old) | {"idempotent": True}
        row = {
            "unit_id": pid,
            "proposal_id": pid,
            "kind": kind,
            "target": target,
            "request_json": json.dumps(request, sort_keys=True, ensure_ascii=False),
            "fingerprint": digest,
            "proposed_by": proposed_by,
            "proposed_at": utcnow(),
            "state": "pending",
        }
        self.ws._query("CREATE $r CONTENT $doc;", {"r": self.ws._rid(TABLE, pid), "doc": row})
        return row | {"idempotent": False}

    def get(self, proposal_id: str) -> dict | None:
        """One proposal with its request decoded, or None. Read-only.

        An ``adopt_packages`` proposal also carries ``placement``: where each file of each package would land in the
        container (``MembershipStore.adoption_placement``, the same path rule adoption uses) and any collisions, so
        Matt sees the layout before he approves (owner, 2026-11-13 08:22: "No subfolders"). If it cannot be computed,
        ``placement_error`` says why and the proposal is still returned.
        """
        row = self.ws._read(TABLE, proposal_id)
        if not row:
            return None
        row = self.ws._strip(row)
        out = row | _decoded(row)
        out["blocks"] = blocks_of(out.get("kind") or "", out.get("target") or "", out.get("request") or {})
        pins = [{"proposal_id": b.get("proposal_id"), "proposal_revision": b.get("proposal_revision"),
                 "label": b.get("label")} for b in out["blocks"] if b.get("block") == "package"]
        if pins:
            from .membership import MembershipStore
            try:
                out["placement"] = MembershipStore(self.ws).adoption_placement(out.get("target") or "",
                                                                               {**(out.get("request") or {}),
                                                                                "packages": pins})
            except Exception as exc:  # the proposal stays readable; the reason is shown instead of the layout
                out["placement"] = []
                out["placement_error"] = f"{type(exc).__name__}: {exc}"
            from .package_types import sniffed_format
            for block in out["blocks"]:
                if block.get("block") == "package":
                    block["files"] = [p for p in out["placement"] if p.get("package_id") == block.get("proposal_id")]
                    # The detector's format, so the package type selector starts on it (one field: package_format).
                    candidate = self.ws.get_package(block.get("proposal_id") or "") or {}
                    block["sniffed_format"] = sniffed_format(candidate.get("payload"))
        for block in out["blocks"]:
            if block.get("block") == "selection":
                block["files"] = selection_files(self.ws, block)
        return out

    def selection_preview_unit(self, proposal_id: str, selection_id: str) -> dict | None:
        """Read the exact saved selection as a viewer unit, without re-enumerating the vault."""
        from .selection import enumeration_files

        row = self.ws._read(TABLE, proposal_id)
        if not row:
            return None
        request = _decoded(row).get("request") or {}
        for block in blocks_of(row.get("kind") or "", row.get("target") or "", request):
            if block.get("block") == "selection" and block.get("selection_id") == selection_id:
                prefix = block.get("folder") or ""
                files = enumeration_files(self.ws, block["enumeration_id"])
                return {"payload": {"members": [{"path": "/".join(filter(None, (prefix, f.get("path")))),
                        "uri": f.get("uri"), "metadata": {"size": (f.get("payload") or {}).get("size")}}
                        for f in files if f.get("path") and f.get("uri")]}}
        return None

    def record_decision(self, proposal_id: str, decision: dict) -> dict:
        """Store Matt's decision on a proposal before anything runs; the run reads it back by ``decision_id``.

        Inputs: the proposal ID and the decision (``decision_id``, ``action`` 'approve' or 'reject', ``decided_by``,
        ``approved_request`` for an approval). Output: the updated row. Effects: the ``cs_proposal`` row only: the
        decision is appended to ``decisions_json`` (every decision is kept, so the record outlives the run),
        ``decision_id`` names the latest, and an approval moves the row to ``approving``. Only a pending, approving or
        failed proposal takes a decision (409 otherwise). Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        row = self.get(proposal_id)
        if row is None:
            raise MembershipError("proposal_not_found", "Unknown proposal", 404)
        if row["state"] not in OPEN_STATES:
            raise MembershipError("proposal_decided", f"This proposal is already {row['state']}")
        decisions = json.loads(row.get("decisions_json") or "[]") + [decision | {"decided_at": utcnow()}]
        stored = _stored(row) | {"decisions_json": json.dumps(decisions, sort_keys=True, ensure_ascii=False),
                                 "decision_id": decision["decision_id"]}
        if decision.get("action") == "approve":
            stored["state"] = "approving"
        self.ws._query("UPSERT $r CONTENT $doc;", {"r": self.ws._rid(TABLE, proposal_id), "doc": stored})
        return stored | _decoded(stored)

    def decision(self, proposal_id: str, decision_id: str) -> tuple[dict, dict]:
        """The proposal row and one of its stored decisions, by ID; MembershipError 404 when either is missing."""
        row = self.get(proposal_id)
        if row is None:
            raise MembershipError("proposal_not_found", "Unknown proposal", 404)
        for item in json.loads(row.get("decisions_json") or "[]"):
            if item.get("decision_id") == decision_id:
                return row, item
        raise MembershipError("decision_not_found", "No stored decision has that ID on this proposal", 404,
                              decision_id=decision_id)

    def note(self, proposal_id: str, **fields) -> dict:
        """Record workflow facts on the row (``workflow``, ``reminders``, ``last_reminded_at``, ``progress``).

        Effects: the ``cs_proposal`` row only; never changes ``state`` or a decision. Byline: Claude Code · Opus 5.5 ·
        2026-11-16.
        """
        row = self.get(proposal_id)
        if row is None:
            raise MembershipError("proposal_not_found", "Unknown proposal", 404)
        stored = _stored(row) | fields
        self.ws._query("UPSERT $r CONTENT $doc;", {"r": self.ws._rid(TABLE, proposal_id), "doc": stored})
        return stored | _decoded(stored)

    def remind(self, proposal_id: str) -> dict:
        """Count one 24-hour reminder on a proposal still waiting for Matt; a decided proposal is left alone.

        Output: ``{proposal_id, state, reminders, last_reminded_at, waiting}``. Effects: the row's ``reminders`` and
        ``last_reminded_at`` while it is open. A push notification is later (owner, 2026-11-16 C6: "send links for
        now"). Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        row = self.get(proposal_id)
        if row is None:
            raise MembershipError("proposal_not_found", "Unknown proposal", 404)
        if row["state"] not in OPEN_STATES:
            return {"proposal_id": proposal_id, "state": row["state"], "reminders": row.get("reminders") or 0,
                    "last_reminded_at": row.get("last_reminded_at"), "waiting": False}
        stored = self.note(proposal_id, reminders=(row.get("reminders") or 0) + 1, last_reminded_at=utcnow())
        return {"proposal_id": proposal_id, "state": stored["state"], "reminders": stored["reminders"],
                "last_reminded_at": stored["last_reminded_at"], "waiting": True}

    def list(self, *, state: str | None = None, after: str = "", limit: int = 100) -> dict:
        """A page of proposals ordered by ID, optionally of one state. Read-only."""
        if state is not None and state not in STATES:
            raise MembershipError("invalid_state", f"State must be one of {', '.join(STATES)}", 422)
        if not 1 <= limit <= 500:
            raise MembershipError("invalid_page_size", "Page size must be 1-500", 422)
        tests, variables = ["unit_id > $after"], {"after": after, "limit": limit + 1}
        if state:
            tests.append("state = $state")
            variables["state"] = state
        rows = (
            self.ws._query(
                f"SELECT * FROM {TABLE} WHERE "
                + " AND ".join(tests)
                + " ORDER BY unit_id LIMIT $limit;",
                variables,
            )
            or []
        )
        items = []
        for r in rows[:limit]:
            item = self.ws._strip(r) | _decoded(r)
            item["blocks"] = blocks_of(item.get("kind") or "", item.get("target") or "", item.get("request") or {})
            items.append(item)
        return {
            "proposals": items,
            "next_cursor": items[-1]["proposal_id"] if len(rows) > limit else None,
        }

    def decide(
        self,
        proposal_id: str,
        *,
        state: str,
        decided_by: str,
        result: dict | None = None,
        error: dict | None = None,
        approved_request: dict | None = None,
    ) -> dict:
        """Record Matt's decision on a proposal: approved (with the result), rejected, or failed (with the error).

        Only a pending, approving or failed proposal can be decided; an approved or rejected one is final (409). Effects: the
        ``cs_proposal`` row only. ``approved_by`` is 'matt' for an approval, as the platform store requires.
        ``approved_request`` is what Matt approved when he narrowed the proposal; the original stays in
        ``request_json``, so the row shows both.
        """
        row = self.get(proposal_id)
        if row is None:
            raise MembershipError("proposal_not_found", "Unknown proposal", 404)
        if row["state"] not in OPEN_STATES:
            raise MembershipError("proposal_decided", f"This proposal is already {row['state']}")
        update = {
            "state": state,
            "decided_by": decided_by,
            "decided_at": utcnow(),
            "approved_by": "matt" if state == "approved" else None,
            "result": result,
            "error": error,
        }
        if approved_request is not None:
            update["approved_request_json"] = json.dumps(approved_request, sort_keys=True, ensure_ascii=False)
        stored = _stored(row) | update
        self.ws._query(
            "UPSERT $r CONTENT $doc;", {"r": self.ws._rid(TABLE, proposal_id), "doc": stored}
        )
        return stored | _decoded(stored)


def selection_files(ws, block: dict) -> list[dict]:
    """The files of a selection block, in the shape candidate blocks show (read-only).

    One row per file of the block's saved enumeration: ``{package_id, member_id, source_path, source_uri,
    container_relative_path, dependent, size}``. ``member_id`` is the ``cs_occurrence`` key an approval unticks;
    ``source_path`` is root-relative (the block's ``folder`` plus the row's path), so the dependency check sees real
    neighbours; ``dependent`` is True for a file that came in because a selected item depends on it; the container path
    is where it lands under the block's name (``membership.container_path``). Byline: Claude Code · Opus 5.5 ·
    2026-11-21.
    """
    from .membership import _placement_path
    from .naming import dated_package_layout
    from .selection import enumeration_files

    rows = enumeration_files(ws, block["enumeration_id"])
    folder = block.get("folder") or ""
    chosen = [(i.get("path") or "").strip("/") for i in block.get("items") or []]
    paths = [r.get("path") for r in rows]
    label = block.get("label") or ""
    layout = dated_package_layout({"members": rows, "package_format": block.get("package_format")}, label)
    package_folder, destinations = layout or (label or None, None)
    out = []
    for row in rows:
        rooted = "/".join(p for p in (folder, row.get("path") or "") if p)
        out.append({"package_id": block.get("selection_id"), "member_id": row["unit_id"], "source_path": rooted,
                    "source_uri": row.get("uri"), "size": (row.get("payload") or {}).get("size"),
                    "dependent": not any(rooted == c or rooted.startswith(c + "/") for c in chosen),
                    "container_relative_path": _placement_path(row.get("path"), paths, package_folder, destinations)})
    return out


# Keys ``get`` adds for reading; they are never written back to the row.
_READ_ONLY = ("request", "approved_request", "decisions", "blocks", "placement", "placement_error", "idempotent")


def _stored(row: dict) -> dict:
    """The row as stored: without the decoded and derived keys ``get`` adds. Pure."""
    return {k: v for k, v in row.items() if k not in _READ_ONLY}


def _decoded(row: dict) -> dict:
    """The stored request, what Matt approved when he changed it, and his stored decisions, as objects."""
    out = {"request": json.loads(row.get("request_json") or "{}")}
    if row.get("approved_request_json"):
        out["approved_request"] = json.loads(row["approved_request_json"])
    if row.get("decisions_json"):
        out["decisions"] = json.loads(row["decisions_json"])
    return out
