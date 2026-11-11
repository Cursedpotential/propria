"""Unit 1: select the packages in one container that the Brain has not processed.

Byline: Claude Code · Opus 5.5 · 2026-11-11
"""

from __future__ import annotations

from typing import Any

from server.ai_chat_pilot.models import PackageRef, Selection, StudioEndpoint
from server.ai_chat_pilot.transport import HttpError, join_url, request_json


def package_ref(summary: dict[str, Any]) -> PackageRef:
    """A ``PackageRef`` from one Container Studio package summary (``PackageSummary``)."""
    processing = summary.get("processing") or {}
    return PackageRef(
        package_id=str(summary["package_id"]),
        container_id=str(summary["container_id"]),
        kind=summary.get("kind"),
        title=summary.get("title"),
        platform=summary.get("platform"),
        record_pointer=summary.get("record_pointer"),
        source_uri=summary.get("source_uri"),
        brain_processed_at=processing.get("brain_processed_at"),
    )


def select_unprocessed(
    studio: StudioEndpoint,
    container_id: str,
    package_ids: list[str] | None = None,
    limit: int = 0,
) -> Selection:
    """List the packages in ``container_id`` with no ``brain_processed_at``, through Container Studio.

    Inputs: the Studio endpoint, one container id, optionally the owner-selected package ids, and ``limit`` (0 = all).
    Output: ``Selection`` with the packages to work in package-id order, plus every passed-over package with its
    reason (already stamped, not in this container, unknown). Side effects: none (read-only HTTP GETs).
    Pick it as the first step of a batch; the ONLY batch state is the per-package stamp, so a re-run after a crash
    selects exactly the packages that were not stamped, and re-processing a package means clearing its stamp.
    No content filter here: the conversation-level exclusion (plan Step 11) is deferred from the MVP.
    """
    skipped: list[dict[str, str]] = []
    chosen: list[PackageRef] = []
    if package_ids:
        for package_id in package_ids:
            try:
                doc = request_json(
                    "GET",
                    join_url(studio.base_url, studio.package_route.format(package_id=package_id), {"member_limit": 0}),
                    timeout_s=studio.timeout_s,
                )
            except HttpError as exc:
                if exc.status == 404:
                    skipped.append({"package_id": package_id, "reason": "unknown package"})
                    continue
                raise
            ref = package_ref(doc)
            if ref.container_id != container_id:
                skipped.append(
                    {"package_id": package_id, "reason": f"in container {ref.container_id}, not {container_id}"}
                )
            elif ref.brain_processed_at:
                skipped.append({"package_id": package_id, "reason": f"already stamped {ref.brain_processed_at}"})
            else:
                chosen.append(ref)
    else:
        after = ""
        while True:
            page = request_json(
                "GET",
                join_url(
                    studio.base_url,
                    studio.packages_route,
                    {
                        "container_id": container_id,
                        "processed": False,
                        "after": after or None,
                        "limit": studio.page_limit,
                    },
                ),
                timeout_s=studio.timeout_s,
            )
            for summary in page.get("packages", []):
                ref = package_ref(summary)
                if ref.brain_processed_at:  # the route filtered; a stamped row here is a route defect, never worked
                    skipped.append(
                        {"package_id": ref.package_id, "reason": f"already stamped {ref.brain_processed_at}"}
                    )
                else:
                    chosen.append(ref)
            after = page.get("next_cursor") or ""
            if not after or (limit and len(chosen) >= limit):
                break
    chosen.sort(key=lambda r: r.package_id)
    if limit:
        chosen = chosen[:limit]
    return Selection(container_id=container_id, packages=chosen, skipped=skipped)
