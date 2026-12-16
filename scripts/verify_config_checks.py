"""Regression checks from real Git history. Never execute the historical sources."""

from check_storage_config import check_source, function_bodies, git, violations


# Last deployed tree before the launcher addresses were removed.
REVISION = "09cef365c633544e21c962917ad2c2436102fb68"


def historical(path):
    if not check_source(path):
        raise SystemExit(f"Checker stopped covering {path}")
    return git("show", f"{REVISION}:{path}")


def main():
    cases = {
        "modules/Probata/probata/deploy/devbox/litellm-client.py": "model gateway URL literal",
        "scripts/surreal_inventory.py": "service URL fallback",
        "scripts/check_deploy_drift.py": "deployment host literal",
    }
    for path, expected in cases.items():
        if not any(message.startswith(expected) for line in historical(path).splitlines()
                   for message in violations(path, line)):
            raise SystemExit(f"Missed {expected} in {path}")

    copies = []
    for path in ("scripts/audit_coolify_exec_env.py", "scripts/stage_coolify_provider_env.py"):
        copies.extend(key for key, name, _ in function_bodies(historical(path).encode(), path)
                      if name == "load_dotenv")
    if len(copies) != 2 or copies[0] != copies[1]:
        raise SystemExit("Missed the copied environment reader")
    print("Detected all three historical configuration defects and the copied reader.")


if __name__ == "__main__":
    main()
