"""Preserve explicit ownership/privacy through bootstrap and automatic federation.

Applies source-anchored build-time changes to the pinned ContextForge package.
Only fully unscoped public/default legacy rows are eligible for admin assignment.
New federated children inherit operator-controlled gateway scope; automatic
refresh never replaces an existing child's explicit scope with upstream claims.
No production database mutation or token/RBAC change occurs in this script.
"""

from __future__ import annotations

import importlib.util
import ast
from pathlib import Path

from patch_resource_header import replace_once


BOOTSTRAP_OLD = '                    unassigned = db.query(resource_model).filter((resource_model.team_id.is_(None)) | (resource_model.owner_email.is_(None)) | (resource_model.visibility.is_(None))).all()\n'
BOOTSTRAP_NEW = '''                    # A missing team is valid for an owner-private resource. Never
                    # reclassify partially scoped private/team rows as public.
                    legacy_scope = (
                        resource_model.team_id.is_(None),
                        resource_model.owner_email.is_(None),
                        or_(resource_model.visibility.is_(None), resource_model.visibility == "public"),
                    )
                    unassigned = db.query(resource_model).filter(*legacy_scope).all()
'''

ROW_OLD = '''                    for resource in unassigned:
                        original_value = getattr(resource, field)
'''
ROW_NEW = '''                    for resource in unassigned:
                        # PostgreSQL: recheck and lock immediately before assignment
                        # so concurrent ownership/privacy updates win over migration.
                        # SQLite rechecks scope but does not provide FOR UPDATE locks.
                        resource = (
                            db.query(resource_model)
                            .filter(resource_model.id == resource.id, *legacy_scope)
                            .populate_existing()
                            .with_for_update()
                            .one_or_none()
                        )
                        if resource is None:
                            continue
                        original_value = getattr(resource, field)
'''


def patch_gateway(source: str) -> str:
    """Apply only creation inheritance and automatic-refresh scope preservation."""
    source = source.replace(
        "# Inherit team assignment from gateway; respect per-tool visibility if set",
        "# New federated children inherit operator-controlled gateway scope",
    )
    for kind in ("tools", "resources", "prompts"):
        source = source.replace(
            f"update_visibility: Whether to propagate gateway visibility to existing {kind}",
            "update_visibility: Legacy refresh hint; discovery preserves existing child scope",
        )
    source = replace_once(source,
        '                    r_team_id = getattr(r, "team_id", None) or team_id\n'
        '                    r_owner_email = getattr(r, "owner_email", None) or effective_owner\n'
        '                    r_visibility = getattr(r, "visibility", None) or visibility\n',
        '                    # Federated metadata is not authority to change operator-selected scope.\n'
        '                    r_team_id = team_id\n'
        '                    r_owner_email = effective_owner\n'
        '                    r_visibility = visibility\n',
        "initial resource scope")
    source = replace_once(source,
        '            visibility=getattr(tool, "visibility", None) or gateway.visibility,\n',
        '            visibility=gateway.visibility,  # operator-controlled new-child scope\n',
        "new tool scope")
    for kind in ("resource", "prompt"):
        # v1.1.2 already passes team_id and owner_email from the gateway; there only visibility changes.
        inherited = (
            f'                        visibility=getattr({kind}, "visibility", None) or gateway.visibility,\n'
            '                        team_id=gateway.team_id,\n'
            '                        owner_email=gateway.owner_email,\n'
        )
        if inherited in source:
            # Not replace_once: the patched resource and prompt blocks are identical text.
            if source.count(inherited) != 1:
                raise SystemExit(f"expected one new {kind} scope anchor, found {source.count(inherited)}")
            source = source.replace(inherited, inherited.replace(
                f'getattr({kind}, "visibility", None) or gateway.visibility,',
                'gateway.visibility,  # operator-controlled new-child scope'))
            continue
        old = (
            '                        created_by="system",\n'
            '                        created_via=created_via,\n'
            f'                        visibility=getattr({kind}, "visibility", None) or gateway.visibility,\n'
        )
        new = (
            '                        created_by="system",\n'
            '                        created_via=created_via,\n'
            f'                        # Inherit operator scope for this new {kind}.\n'
            '                        owner_email=gateway.owner_email,\n'
            '                        team_id=gateway.team_id,\n'
            '                        visibility=gateway.visibility,  # operator-controlled new-child scope\n'
        )
        source = replace_once(source, old, new, f"new {kind} scope")
    for kind in ("tool", "resource", "prompt"):
        upstream = "upstream_visibility" if kind == "resource" else f"upstream_{kind}_visibility"
        old = (
            f'                        if update_visibility and {upstream} is not None:\n'
            f'                            existing_{kind}.visibility = {upstream}\n'
        )
        new = (
            f'                        # Preserve existing {kind} ownership and visibility during discovery.\n'
            '                        # Explicit gateway policy updates are handled by their own API path.\n'
        )
        source = replace_once(source, old, new, f"existing {kind} scope")
    return source


def validate_creation_scope(source: str) -> None:
    """Verify each intended constructor changed, not merely an identical neighboring block."""
    module = ast.parse(source)
    service = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "GatewayService")
    for method, constructor in [("_create_db_tool", "DbTool"), ("_update_or_create_resources", "DbResource"), ("_update_or_create_prompts", "DbPrompt")]:
        functions = [node for node in service.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == method]
        if len(functions) != 1:
            raise SystemExit(f"expected one {method} method, found {len(functions)}")
        function = functions[0]
        calls = [node for node in ast.walk(function) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == constructor]
        if len(calls) != 1:
            raise SystemExit(f"expected one {constructor} constructor in {method}, found {len(calls)}")
        keywords = {keyword.arg: keyword.value for keyword in calls[0].keywords}
        for field in ("owner_email", "team_id", "visibility"):
            expression = keywords.get(field)
            if not (isinstance(expression, ast.Attribute) and isinstance(expression.value, ast.Name)
                    and expression.value.id == "gateway" and expression.attr == field):
                raise SystemExit(f"{method} does not inherit gateway.{field}")


def main() -> None:
    """Validate all pinned anchors and syntax before writing either patched module."""
    spec = importlib.util.find_spec("mcpgateway")
    package = Path(next(iter(spec.submodule_search_locations)))
    bootstrap = package / "bootstrap_db.py"
    gateway = package / "services" / "gateway_service.py"
    bootstrap_source = replace_once(bootstrap.read_text(encoding="utf-8"), BOOTSTRAP_OLD, BOOTSTRAP_NEW, "legacy orphan selection")
    bootstrap_source = replace_once(bootstrap_source, ROW_OLD, ROW_NEW, "legacy row recheck")
    bootstrap_source = bootstrap_source.replace(
        'No orphaned resources found - all resources have team assignments',
        'No fully unscoped public/default legacy resources require assignment',
    )
    gateway_source = patch_gateway(gateway.read_text(encoding="utf-8"))
    validate_creation_scope(gateway_source)
    compile(bootstrap_source, str(bootstrap), "exec")
    compile(gateway_source, str(gateway), "exec")
    bootstrap.write_text(bootstrap_source, encoding="utf-8")
    gateway.write_text(gateway_source, encoding="utf-8")
    print("Bootstrap and federation now preserve explicit ownership and private scope")


if __name__ == "__main__":
    main()
