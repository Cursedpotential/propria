"""The SurrealFS view of a container: one container.json and one <package_id>/package.json per nested package.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_

Writing through SurrealFS is proven live (``project_surrealfs`` on container_studio.workspace, 2026-11-11); this
covers the file layout and the record IDs each file carries.
"""
from __future__ import annotations

import json

from propria_containerkit.surrealfs_projection import projection_files


def test_projection_files_layout_and_record_ids():
    container = {"container_id": "ctr_a", "label": "Chats", "tags": ["ai-chat"]}
    packages = [{"package_id": "pkg_1", "container_id": "ctr_found", "owner_container_id": "ctr_a", "title": "t1"},
                {"package_id": "pkg_2", "container_id": "ctr_a", "owner_container_id": None, "title": "t2"}]
    files = projection_files(container, packages)
    assert sorted(files) == ["/containers/ctr_a/container.json", "/containers/ctr_a/pkg_1/package.json",
                             "/containers/ctr_a/pkg_2/package.json"]
    head = json.loads(files["/containers/ctr_a/container.json"])
    assert head["record"] == "container:ctr_a" and head["package_ids"] == ["pkg_1", "pkg_2"]
    one = json.loads(files["/containers/ctr_a/pkg_1/package.json"])
    assert one["record"] == "package:pkg_1" and one["container_record"] == "container:ctr_found"
    assert one["owner_record"] == "container:ctr_a"
    assert json.loads(files["/containers/ctr_a/pkg_2/package.json"])["owner_record"] is None
