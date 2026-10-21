"""Check the Sources transport against Go enums and unresolved preparation slots."""

import asyncio
import os
import re
from pathlib import Path
from typing import get_args

import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from app.runtime.placement import router
from app.types.placement import Member, RegisterUnit, UnitEdit

from test_placement import install_backend


def test_boundary_values_match_go_and_sources_editor_exactly():
    """Compare actual Go boundary constants with Python and TypeScript declarations.

    Input: integrated Go source or explicit isolated-branch source path. Output: exact
    enum agreement. Effects: bounded source reads; choose to catch cross-client wire drift.
    """
    probata = Path(__file__).resolve().parents[4]
    service = Path(os.environ.get("PLACEMENT_GO_SERVICE_SOURCE", str(probata / "modules/engine/placement/service.go")))
    if not service.is_file():
        pytest.skip("Go placement source is absent on this sources-only branch; set PLACEMENT_GO_SERVICE_SOURCE or run after integration")
    go = service.read_text(encoding="utf-8")
    body = re.search(r"func validBoundary\(\w+ string\) bool\s*\{([^}]+)\}", go)
    assert body, "The Go boundary validator must remain directly inspectable by this contract check"
    go_values = set(re.findall(r'==\s*"([^\"]+)"', body.group(1)))
    assert go_values == {"independent", "atomic-package"}
    assert set(get_args(RegisterUnit.model_fields["boundary"].annotation)) == go_values
    edit_literal = next(item for item in get_args(UnitEdit.model_fields["boundary"].annotation) if get_args(item))
    assert set(get_args(edit_literal)) == go_values
    web = probata / "modules/workbench/web/src"
    client = (web / "lib/placement-client.ts").read_text(encoding="utf-8")
    declaration = re.search(r'boundary:\s*([^;]+);', client)
    assert declaration
    assert set(re.findall(r'"([^\"]+)"', declaration.group(1))) == go_values
    panel = (web / "components/sources/source-placement-panel.tsx").read_text(encoding="utf-8")
    assert '<option value="independent">' in panel
    assert '<option value="atomic-package">' in panel
    assert "independent_source" not in panel and "atomic_package" not in panel


@pytest.mark.parametrize("alias", ["independent_source", "atomic_package"])
def test_incompatible_boundary_values_are_rejected_without_aliases(alias):
    with pytest.raises(ValidationError):
        UnitEdit(unit_id="unit-1", expected_revision=1, boundary=alias, decision_ref="owner-decision")


def test_required_missing_slot_preserves_zero_fields_and_never_starts_processing(monkeypatch):
    """Register preparation-only missing membership without fabricating pins or starting work."""
    calls = install_backend(monkeypatch, {"unit_id": "unit-1", "boundary": "atomic-package"})
    slot = {"member_id": "missing-companion", "native_path": "native/attachments/missing.bin", "required": True, "sha256": "", "bytes": 0, "source": {}}
    received = {"member_id": "primary", "native_path": "native/data.xml", "required": True, "sha256": "a" * 64, "bytes": 11,
                "source": {"provider": "upload", "bucket": "", "key": "a" * 64, "version_id": "a" * 64},
                "acquisition_provenance": {"kind": "new-upload", "acquisition_id": "acq-1", "acquisition_ref": "upload://" + "a" * 64, "validation_ref": "server-signed-proof"}}
    request = {
        "unit_id": "unit-1", "unit_slug": "unit-1", "identity_ref": "acquisition:acq-1",
        "identity_provenance": {"kind": "new-upload", "acquisition_id": "acq-1", "acquisition_ref": "upload://" + "a" * 64, "validation_ref": "server-signed-proof"},
        "content_version": "content-1", "boundary": "atomic-package", "category": "exports",
        "decision_ref": "owner declared required companion", "members": [received, slot],
    }
    app = FastAPI()
    app.include_router(router, prefix="/api/proffer")

    async def exercise():
        """Send one actual preparation route request; all backend work is captured and synthetic."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/proffer/placement/units", json=request)
            assert response.status_code == 201
    asyncio.run(exercise())
    assert [call[1] for call in calls] == ["/reference-import/placement/units"]
    forwarded = next(member for member in calls[0][2]["json"]["members"] if member["member_id"] == "missing-companion")
    assert forwarded["required"] is True
    assert forwarded["member_id"] == slot["member_id"] and forwarded["native_path"] == slot["native_path"]
    assert forwarded["sha256"] == "" and forwarded["bytes"] == 0
    assert forwarded["source"] == {"provider": "", "bucket": "", "key": "", "version_id": ""}
    assert not any("start" in call[1] or "execute" in call[1] or "admission" in call[1] for call in calls)


def test_received_member_coordinates_are_not_normalized_into_a_missing_slot():
    """Preserve received pins for Go validation instead of silently waiving malformed locations."""
    member = Member(member_id="received", native_path="native/data.xml", required=True,
                    sha256="a" * 64, bytes=11, source={"provider": "upload", "bucket": "", "key": "", "version_id": "pin"})
    forwarded = member.model_dump(mode="json", exclude_none=True)
    assert forwarded["sha256"] == "a" * 64 and forwarded["bytes"] == 11
    assert forwarded["source"] == {"provider": "upload", "bucket": "", "key": "", "version_id": "pin"}
