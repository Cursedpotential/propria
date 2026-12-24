"""Regression checks from real Git history. Never execute the historical sources."""

from check_storage_config import check_source, function_bodies, git, violations
from pathlib import Path


# Last deployed tree before the launcher addresses were removed.
REVISION = "09cef365c633544e21c962917ad2c2436102fb68"


def historical(path):
    if not check_source(path):
        raise SystemExit(f"Checker stopped covering {path}")
    return git("show", f"{REVISION}:{path}")


def main():
    viewer = Path("modules/Probata/probata/modules/forks/sbv/frontend/src")
    reader = (viewer / "components/MessageThread.jsx").read_text(encoding="utf-8")
    tables = (viewer / "PlatformMessages.jsx").read_text(encoding="utf-8")
    if (tables.count("<MessageThread ") != 2 or "messagesUrl=" not in tables or "timelineUrl=" not in tables
            or reader.count("axios.get(timelineUrl || messagesUrl,") != 1
            or any(reader.count(f'aria-label="{label} page"') != 1 for label in ("First", "Previous", "Next", "Last"))):
        raise SystemExit("RAW and normalized messages must use one page request and one pager")
    # The native SBV fallback remains required until authenticated replacement acceptance.
    probata = Path("modules/Probata/probata")
    dockerfile = (probata / "Dockerfile").read_text(encoding="utf-8")
    api = (probata / "server/api/main.py").read_text(encoding="utf-8")
    if ("AS sbvbuild" not in dockerfile or "workspace-tokens.css" not in dockerfile
            or "COPY --from=sbvbuild" not in dockerfile or 'app.mount("/sbv"' not in api):
        raise SystemExit("Required native SBV build, theme and static reader must remain available")
    runtime_ignore = probata / "deploy/linode/platform-api.linode.Dockerfile.dockerignore"
    if "!modules/Probata/probata/deploy/service-port-registry.json" not in runtime_ignore.read_text(encoding="utf-8").splitlines():
        raise SystemExit("Linode runtime context must include the centralized service registry")
    web = probata / "modules/workbench/web/src"
    if (web / "lib/surrealdb-client.ts").exists() or "surrealdb-client" in (
        web / "app/unit-workspace/tanstack-message-viewer.tsx"
    ).read_text(encoding="utf-8"):
        raise SystemExit("Message viewer authentication must stay in the Platform API")
    for source in viewer.rglob("*.jsx"):
        if "import.meta.env.VITE_API_URL" in source.read_text(encoding="utf-8"):
            raise SystemExit(f"{source}: use the shared SBV API base")
    cases = {
        "modules/Probata/probata/deploy/devbox/litellm-client.py": "model gateway URL literal",
        "scripts/surreal_inventory.py": "service URL fallback",
        "scripts/check_deploy_drift.py": "deployment host literal",
    }
    for path, expected in cases.items():
        if not any(message.startswith(expected) for line in historical(path).splitlines()
                   for message in violations(path, line)):
            raise SystemExit(f"Missed {expected} in {path}")

    # The old live Geo adapter etched deployment targets into generated schemas.
    geo_path = "modules/geospatial-intelligence/hosted/adapter.py"
    if not check_source(geo_path):
        raise SystemExit("Checker stopped covering Geo hosted adapter")
    old_geo = git("show", "33652f763eace6d50f399f0b3b399a9c6c8013cf:" + geo_path)
    if sum(message.startswith("fixed database scope schema") for line in old_geo.splitlines()
           for message in violations(geo_path, line)) < 2:
        raise SystemExit("Missed the two historical fixed target schema definitions")
    copies = []
    for path in ("scripts/audit_coolify_exec_env.py", "scripts/stage_coolify_provider_env.py"):
        copies.extend(key for key, name, _ in function_bodies(historical(path).encode(), path)
                      if name == "load_dotenv")
    if len(copies) != 2 or copies[0] != copies[1]:
        raise SystemExit("Missed the copied environment reader")
    print("Detected historical configuration defects, fixed Geo target schemas, and the copied reader.")


if __name__ == "__main__":
    main()
