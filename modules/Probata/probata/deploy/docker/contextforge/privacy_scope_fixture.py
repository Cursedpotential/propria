"""Exercise pinned bootstrap and federation scope code against a disposable real DB.

Run only in a network-disabled VPS fixture using DATABASE_URL below and tmpfs /tmp.
Fixture accounts are passwordless example-domain records, not production identities.
No production user, database, profile, token, permission or membership is modified.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import secrets

DATABASE = "sqlite:////tmp/privacy-scope-fixture.db"
ADMIN = "admin@example.com"
OWNER = "owner@example.com"
OTHER = "delegate@example.com"
ADMIN_TEAM = "a" * 32
OWNER_TEAM = "b" * 32


def scope(row):
    """Return only authorization metadata for exact before/after comparisons."""
    return row.owner_email, row.team_id, row.visibility


async def run() -> None:
    """Run real ORM/bootstrap/refresh checks, including a second bootstrap pass."""
    if os.environ.get("DATABASE_URL") != DATABASE or not __debug__:
        raise SystemExit("Fixture isolation/assertion guard failed")
    if Path("/tmp/privacy-scope-fixture.db").exists():
        raise SystemExit("Fixture DB already exists; refusing to reset it")
    os.environ["PLATFORM_ADMIN_EMAIL"] = ADMIN
    os.environ["GATEWAY_ASYNC_LIFECYCLE_ENABLED"] = "true"
    for name in ("PLATFORM_ADMIN_PASSWORD", "DEFAULT_USER_PASSWORD", "BASIC_AUTH_PASSWORD"):
        os.environ.setdefault(name, "Aa1!" + secrets.token_urlsafe(32))

    from mcpgateway.bootstrap_db import bootstrap_resource_assignments
    from mcpgateway.db import Base, EmailTeam, EmailUser, Gateway, Prompt, Resource, SessionLocal, Tool, engine
    from mcpgateway.schemas import GatewayUpdate, PromptCreate, ResourceCreate
    from mcpgateway.services.gateway_service import GatewayService
    from mcpgateway.services.prompt_service import PromptService
    from mcpgateway.services.resource_service import ResourceService
    from mcpgateway.services.tool_service import ToolService

    Base.metadata.create_all(engine)
    checks = {}
    with SessionLocal() as db:
        db.add_all([EmailUser(email=ADMIN, password_hash=None, is_admin=True, is_active=True),
                    EmailUser(email=OWNER, password_hash=None, is_admin=False, is_active=True),
                    EmailUser(email=OTHER, password_hash=None, is_admin=False, is_active=True)])
        db.commit()
        db.add_all([EmailTeam(id=ADMIN_TEAM, name="Fixture admin team", slug="fixture-admin", created_by=ADMIN, is_personal=True, is_active=True),
                    EmailTeam(id=OWNER_TEAM, name="Fixture owner team", slug="fixture-owner", created_by=OWNER, is_personal=True, is_active=True)])
        db.commit()
        cases = {
            "private_owner_without_team": (OWNER, None, "private"),
            "private_missing_owner": (None, None, "private"),
            "partial_team": (None, OWNER_TEAM, "team"),
            "owned_public_without_team": (OWNER, None, "public"),
            # PUBLIC is the current schema's default for legacy unscoped rows.
            "fully_unscoped_legacy_public": (None, None, "public"),
        }
        initial = {}
        for name, values in cases.items():
            row = Prompt(name=name, original_name=name, template="fixture", argument_schema={},
                         owner_email=values[0], team_id=values[1], visibility=values[2], created_by="system")
            db.add(row)
            db.flush()
            initial[name] = (row.id, scope(row), row.name)
        db.commit()
    for round_number in range(2):
        with engine.connect() as connection:
            await bootstrap_resource_assignments(connection)
        with SessionLocal() as db:
            for name, (row_id, old_scope, old_name) in initial.items():
                row = db.get(Prompt, row_id)
                if name == "fully_unscoped_legacy_public":
                    assert scope(row) == (ADMIN, ADMIN_TEAM, "public")
                else:
                    assert scope(row) == old_scope and row.name == old_name
                checks[f"bootstrap_{round_number}_{name}"] = True

    # Exercise the actual helpers called by normal federation refresh after its
    # network discovery phase. No service method or database operation is mocked.
    service = GatewayService.__new__(GatewayService)
    with SessionLocal() as db:
        gateway = Gateway(id="c" * 32, name="fixture_gateway", slug="fixture-gateway",
                          url="https://fixture.example.com/mcp", transport="STREAMABLEHTTP", enabled=True,
                          capabilities={"tools": {}, "resources": {}, "prompts": {}},
                          owner_email=OWNER, team_id=OWNER_TEAM, visibility="private")
        db.add(gateway)
        db.commit()
        upstream_scope = {"owner_email": OTHER, "team_id": ADMIN_TEAM, "visibility": "public"}
        resource = ResourceCreate(uri="fixture://document", name="fixture_resource", mime_type="text/plain", content="", description="first", **upstream_scope)
        prompt = PromptCreate(name="fixture_prompt", template="fixture", arguments=[], description="first", **upstream_scope)
        tools, errors = service._validate_tools([{"name": "fixture_tool", "description": "first",
                                                "inputSchema": {"type": "object", "properties": {}}, **upstream_scope}])
        assert not errors and len(tools) == 1
        tool = tools[0]
        created = {
            "resource": service._update_or_create_resources(db, [resource], gateway, "fixture"),
            "prompt": service._update_or_create_prompts(db, [prompt], gateway, "fixture"),
            "tool": service._update_or_create_tools(db, [tool], gateway, "fixture"),
        }
        for kind, rows in created.items():
            assert len(rows) == 1, f"No new {kind} returned"
            db.add_all(rows)
        db.commit()
        for kind, rows in created.items():
            assert scope(rows[0]) == (OWNER, OWNER_TEAM, "private"), kind
            checks[f"new_{kind}_inherits_gateway_scope"] = True

        private_resource = created["resource"][0]
        private_prompt = created["prompt"][0]
        private_tool = created["tool"][0]
        assert await ResourceService._check_resource_access(None, db, private_resource, OWNER, [OWNER_TEAM]) is True
        assert await ResourceService._check_resource_access(None, db, private_resource, OTHER, [OWNER_TEAM]) is False
        assert await PromptService._check_prompt_access(None, db, private_prompt, OWNER, [OWNER_TEAM]) is True
        assert await PromptService._check_prompt_access(None, db, private_prompt, OTHER, [OWNER_TEAM]) is False
        payload = {"owner_email": private_tool.owner_email, "team_id": private_tool.team_id, "visibility": private_tool.visibility}
        assert await ToolService._check_tool_access(None, db, payload, OWNER, [OWNER_TEAM]) is True
        assert await ToolService._check_tool_access(None, db, payload, OTHER, [OWNER_TEAM]) is False
        checks["real_owner_nonowner_access_guards_unchanged"] = True

        # Existing child overrides belong to the operator, not the upstream.
        for rows in created.values():
            rows[0].owner_email, rows[0].team_id, rows[0].visibility = OTHER, ADMIN_TEAM, "private"
        db.commit()
        resource.description = prompt.description = tool.description = "metadata changed"
        for update_visibility in (False, True):
            assert service._update_or_create_resources(db, [resource], gateway, "fixture", update_visibility=update_visibility) == []
            assert service._update_or_create_prompts(db, [prompt], gateway, "fixture", update_visibility=update_visibility) == []
            assert service._update_or_create_tools(db, [tool], gateway, "fixture", update_visibility=update_visibility) == []
            db.commit()
            for kind, rows in created.items():
                db.refresh(rows[0])
                assert scope(rows[0]) == (OTHER, ADMIN_TEAM, "private"), kind
                checks[f"existing_{kind}_override_preserved_{update_visibility}"] = True
        ids = {kind: rows[0].id for kind, rows in created.items()}

    with engine.connect() as connection:
        await bootstrap_resource_assignments(connection)
    with SessionLocal() as db:
        for kind, model in [("resource", Resource), ("prompt", Prompt), ("tool", Tool)]:
            assert scope(db.get(model, ids[kind])) == (OTHER, ADMIN_TEAM, "private")
            checks[f"refreshed_{kind}_survives_bootstrap"] = True

    # The real explicit operator path remains capable of narrowing inherited
    # PUBLIC scope. Its supported asynchronous mode avoids contacting any upstream.
    operator = GatewayService()
    with SessionLocal() as db:
        gateway = db.get(Gateway, "c" * 32)
        gateway.visibility = "public"
        for kind, model in [("tool", Tool), ("prompt", Prompt)]:
            row = db.get(model, ids[kind])
            row.owner_email, row.team_id, row.visibility = OWNER, OWNER_TEAM, "public"
        db.commit()
        await operator.update_gateway(db, gateway.id, GatewayUpdate(visibility="private"), user_email=OWNER,
                                      modified_by=OWNER, modified_via="fixture")
        db.expire_all()
        assert db.get(Gateway, gateway.id).visibility == "private"
        assert scope(db.get(Resource, ids["resource"])) == (OTHER, ADMIN_TEAM, "private")
        for kind, model in [("tool", Tool), ("prompt", Prompt)]:
            assert scope(db.get(model, ids[kind])) == (OWNER, OWNER_TEAM, "private")
        checks["explicit_operator_narrowing_still_works"] = True
        checks["explicit_operator_preserves_existing_private_override"] = True
        teams_before = {kind: db.get(model, ids[kind]).team_id for kind, model in [("resource", Resource), ("tool", Tool), ("prompt", Prompt)]}
        await operator.transfer_gateway_ownership(db, gateway.id, target_owner_email=OTHER, actor_email=ADMIN)
        db.expire_all()
        for kind, model in [("resource", Resource), ("tool", Tool), ("prompt", Prompt)]:
            assert scope(db.get(model, ids[kind])) == (OTHER, teams_before[kind], "private")
        checks["explicit_owner_transfer_without_team_preserves_private_scope"] = True
    await operator._http_client.aclose()
    print(json.dumps({"passed": len(checks), "failed": 0, "checks": checks,
                      "scope": "actual pinned ORM/bootstrap/federation helpers with isolated fixture records and trusted principal contexts",
                      "sqlite_concurrency_claim": False,
                      "production_data_used": False, "human_oauth_tested": False}), flush=True)


if __name__ == "__main__":
    asyncio.run(run())
