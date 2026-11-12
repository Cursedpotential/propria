# Byline: Claude Code · Opus 5.5 · 2026-11-12 (retired words out of error texts)
"""Read retained detector proposals without changing accepted membership or source files."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from .membership import MembershipError, MembershipStore, fingerprint


def _normalized(member: dict) -> dict:
    """Normalize optional fields omitted by the SDK, retaining every supplied metadata value."""
    return {"record_pointer": None, "sha256": None, "metadata": {}, **member}


def definition_changes(before: dict, after: dict) -> tuple[list[dict], list[str]]:
    """Compare exact stored definitions; do not infer physical absence, authority or freshness.

    Inputs: accepted and detected definitions. Outputs: stable member changes and
    changed top-level fields. No I/O. Exact URI/pointer/role groups prevent same-name
    files from collapsing; duplicate records remain distinct counted changes.
    """
    groups = [defaultdict(list), defaultdict(list)]
    for target, definition in zip(groups, (before, after)):
        for raw in definition.get("members", []):
            member = _normalized(raw)
            locator = (member["uri"], member.get("record_pointer"), member["role"])
            target[json.dumps(locator, ensure_ascii=False)].append(member)
    changes = []
    for locator in sorted(groups[0].keys() | groups[1].keys()):
        # Cancel exact matches first, then pair remaining values deterministically.
        left_values = {fingerprint(item): item for item in groups[0][locator]}
        right_values = {fingerprint(item): item for item in groups[1][locator]}
        left_counts = Counter(fingerprint(item) for item in groups[0][locator])
        right_counts = Counter(fingerprint(item) for item in groups[1][locator])
        remaining = [left_values[key] for key, count in sorted((left_counts - right_counts).items())
                     for _ in range(count)]
        right = [right_values[key] for key, count in sorted((right_counts - left_counts).items())
                 for _ in range(count)]
        for index in range(max(len(remaining), len(right))):
            old = remaining[index] if index < len(remaining) else None
            new = right[index] if index < len(right) else None
            kind = "changed" if old is not None and new is not None else "removed" if new is None else "added"
            value = {"kind": kind, "before": old, "after": new}
            changes.append({"change_id": fingerprint({"locator": locator, "ordinal": index, **value}), **value})
    fields = sorted(key for key in before.keys() | after.keys()
                    if key != "members" and before.get(key) != after.get(key))
    return sorted(changes, key=lambda item: item["change_id"]), fields


class MembershipProposals(MembershipStore):
    """Read package rescan history from existing cs_meta and immutable membership records."""

    def _package(self, package_id: str) -> dict:
        """Resolve a known package without authorizing it by folder or display name."""
        row = self.ws.get_package(package_id)
        if row is None:
            raise MembershipError("package_not_found", "Unknown saved package", 404)
        return row

    def _baseline(self, row: dict) -> tuple[dict, dict]:
        """Return the pinned accepted definition when available; no mutable rescan is substituted."""
        accepted_id = row.get("accepted_revision_id")
        reference = {"package_id": row["unit_id"], "current_package_revision": row.get("package_revision", 0),
                     "owner_container_id": row.get("owner_container_id"),
                     "membership_revision_id": accepted_id, "kind": "current_proposal"}
        if not accepted_id:
            return reference, row["payload"]
        header = self.ws._read("cs_membership_revision", accepted_id)
        if not header or header.get("state") != "committed":
            raise MembershipError("incomplete_revision", "Adopted package revision is unavailable", 503)
        package = json.loads(header["packages_json"]).get(row["unit_id"])
        if package is None:
            raise MembershipError("incomplete_revision", "Adopting revision does not contain this package", 503)
        reference.update(kind="accepted_revision", container_id=header["container_id"],
                         membership_revision=header["revision"],
                         accepted_package_revision=package["package_revision"])
        return reference, package["definition"]

    def list_rescans(self, package_id: str, after: str = "", limit: int = 250) -> dict:
        """Page retained proposal summaries for a package, without scanning source directories.

        Inputs: package, opaque cursor, page size. Output: observed saved proposals and
        next cursor. Read-only; a list is not an atomic snapshot of future rescans.
        """
        self._package(package_id)
        if not 1 <= limit <= 1000:
            raise MembershipError("invalid_page_size", "Page size must be 1–1000", 422)
        prefix = fingerprint({"rescan_package": package_id}) + ":"
        if after and not after.startswith(prefix):
            raise MembershipError("cursor_scope_mismatch", "Cursor belongs to another package")
        rows = self.ws._query("SELECT unit_id, payload, indexed_at FROM cs_meta "
                              "WHERE kind = 'package_proposal' AND package_id = $package "
                              "AND unit_id > $after ORDER BY unit_id LIMIT $limit;",
                              {"package": package_id, "after": after[len(prefix):] if after else "",
                               "limit": limit + 1})
        items = [{"rescan_proposal_id": row["unit_id"], "proposal_revision": fingerprint(row["payload"]),
                  "last_observed_at": row.get("indexed_at"),
                  "member_count": len(row["payload"].get("members", [])),
                  "label": row["payload"].get("group_key")} for row in rows[:limit]]
        return {"package_id": package_id, "proposals": items,
                "next_cursor": prefix + items[-1]["rescan_proposal_id"] if len(rows) > limit else None,
                "observation_basis": "retained_detector_proposals_not_source_inventory",
                "membership_modified": False, "source_files_modified": False}

    def compare(self, package_id: str, proposal_id: str, after: str = "", limit: int = 250) -> dict:
        """Compare a retained proposal with its accepted definition using revision-bound pages.

        Inputs: package/proposal IDs, optional cursor/limit. Output: exact baseline,
        fingerprints, counts and member changes. Read-only; removed means absent from
        this detector definition, never deleted from disk or excluded from context.
        """
        if not 1 <= limit <= 1000:
            raise MembershipError("invalid_page_size", "Page size must be 1–1000", 422)
        row = self._package(package_id)
        candidate = self.ws._read("cs_meta", proposal_id)
        if not candidate or candidate.get("kind") != "package_proposal" or candidate.get("package_id") != package_id:
            raise MembershipError("proposal_not_found", "Unknown rescan proposal for this package", 404)
        baseline, definition = self._baseline(row)
        proposed = candidate["payload"]
        changes, fields = definition_changes(definition, proposed)
        comparison_id = fingerprint({"baseline": baseline, "definition": definition, "proposal": proposed})
        prefix = comparison_id + ":"
        if after and not after.startswith(prefix):
            raise MembershipError("cursor_revision_mismatch", "Comparison changed; reload its first page")
        last = after[len(prefix):] if after else ""
        page = [item for item in changes if item["change_id"] > last][:limit + 1]
        return {"package_id": package_id, "rescan_proposal_id": proposal_id,
                "proposal_revision": fingerprint(proposed), "comparison_id": comparison_id,
                "baseline": baseline | {"definition_digest": fingerprint(definition)},
                "definition_fields": [{"field": field, "before": definition.get(field), "after": proposed.get(field)}
                                      for field in fields],
                "counts": {"baseline_members": len(definition.get("members", [])),
                           "proposed_members": len(proposed.get("members", [])),
                           **{kind: sum(item["kind"] == kind for item in changes)
                              for kind in ("added", "removed", "changed")}},
                "member_changes": page[:limit],
                "next_cursor": prefix + page[limit - 1]["change_id"] if len(page) > limit else None,
                "comparison_basis": "stored_definitions_only_no_provider_version_revalidation",
                "membership_modified": False, "source_files_modified": False}
