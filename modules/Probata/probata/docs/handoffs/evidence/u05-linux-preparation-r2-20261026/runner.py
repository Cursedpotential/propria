"""Run the once-only U05 verification sequence inside the explicitly authorized job.

Inputs: read-only sealed controls/source/dependencies. Outputs: durable command,
inventory and output receipts. Effects: writes only explicit root-filesystem binds.
No database assignment, installation, screenshot, or service lifecycle is performed.
"""
import json
import os
import resource
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from common import digest, inventory, journal, verify_source, write_new

CONTROL = Path("/job/control")
PROOF = Path("/job/proof")
SOURCE = Path("/job/source")
WORKBENCH = SOURCE / "modules/Probata/probata/modules/workbench"


def snapshot(spec, manifest, label):
    """Verify runtime, raw source and complete dependency inventories at a boundary."""
    result = dict(source=verify_source(SOURCE, manifest), runtime={}, dependencies={})
    for path, expected in spec["runtime_sha256"].items():
        actual = digest(path)
        if actual != expected:
            raise ValueError(f"runtime mismatch: {path}")
        result["runtime"][path] = actual
    for name in ("node", "python"):
        actual = inventory("/deps/" + name)
        write_new(PROOF / f"{name}-{label}.json", actual)
        summary = {key: actual[key] for key in ("entries", "files", "sha256")}
        if summary != spec["dependency_inventories"][name]:
            raise ValueError(f"dependency mismatch: {name}")
        result["dependencies"][name] = summary
    write_new(PROOF / f"snapshot-{label}.json", result)
    return result


def check_sql_skips(path):
    """Require the eight real PostgreSQL cases to remain skipped in the scoped run."""
    cases = ET.parse(path).getroot().iter("testcase")
    names = ("test_dense_anchor_and_bidirectional_roundtrip", "test_foreign_and_absent_anchor_fail",
             "test_boundary_anchor_and_single_row_window", "test_full_paging_preserves_ties_ordinals_and_direction")
    selected = [case for case in cases if "test_imported_window_pg" in case.attrib.get("classname", "")
                and any(case.attrib["name"].split("[", 1)[0] == name for name in names)]
    if len(selected) != 8 or any(case.find("skipped") is None for case in selected):
        raise ValueError("the eight real PostgreSQL cases must remain skipped")


def main():
    """Execute each approved command once and preserve failure and post-run evidence."""
    spec = json.loads((CONTROL / "spec.json").read_text())
    manifest = json.loads((CONTROL / "source-manifest.json").read_text())
    if os.getuid() != spec["uid"] or os.getgid() != spec["gid"]:
        raise ValueError("wrong job identity")
    if any(key.startswith("WB_U05_") for key in os.environ):
        raise ValueError("database and inherited U05 switches are forbidden")
    cgroup = {name: Path("/sys/fs/cgroup", name).read_text().strip()
              for name in ("memory.max", "memory.swap.max", "pids.max", "cpu.max")}
    quota, period = cgroup["cpu.max"].split()
    if (cgroup["memory.max"] != str(spec["memory_bytes"]) or cgroup["memory.swap.max"] != "0"
            or cgroup["pids.max"] != str(spec["pids"]) or quota == "max"
            or int(quota) != spec["cpus"] * int(period)):
        raise ValueError("kernel cgroup limits differ from the reviewed job")
    write_new(PROOF / "cgroup-readback.json", cgroup)
    # Bound any single output file; aggregate disk and memory guards belong to host supervisor.
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024 * 1024, 128 * 1024 * 1024))
    environment = dict(spec["environment"])
    environment["PYTHONPATH"] = str(WORKBENCH / "api")
    web, api = WORKBENCH / "web", WORKBENCH / "api"
    commands = [
        ("lint", ["/usr/bin/npm", "run", "lint"], web),
        ("default-smoke", ["/usr/bin/npm", "run", "smoke"], web),
        ("storybook", ["/usr/bin/npm", "run", "build-storybook"], web),
        ("reader-render", ["/usr/bin/node", "--test", "src/components/read/read-render.test.mjs"], web),
        ("api", ["/deps/python/bin/python", "-m", "pytest", "-c", "/job/control/pytest.ini", "--noconftest",
                 "-p", "no:cacheprovider", "-q", "--junitxml=/job/proof/api.xml",
                 "tests/test_imported.py", "tests/test_imported_facade_compatibility.py",
                 "tests/test_imported_window_pg.py", "tests/test_u05_pg_assignment.py"], api),
        ("browser", ["/usr/bin/node", "smoke/sbv-paging.browser.mjs"], web),
    ]
    failure = None
    completed = []
    try:
        snapshot(spec, manifest, "before")
        for name, command, cwd in commands:
            env = dict(environment)
            if name == "browser":
                env.update(SMOKE_BROWSER="/opt/google/chrome/chrome", U05_PROOF_DIR="/job/proof/browser")
            if name != "browser" and "SMOKE_BROWSER" in env:
                raise ValueError("default checks must not activate browser smoke")
            journal(PROOF / "commands.jsonl", "command_start", name=name, command=command,
                    cwd=str(cwd), environment=env)
            # Detached children are contained by the job cgroup; any timeout exits the runner
            # and the host supervisor stops the exact captured container, not just this CLI.
            with (PROOF / f"{name}.log").open("xb") as log:
                process = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                           stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    code = process.wait(timeout=spec["command_timeout_seconds"])
                except subprocess.TimeoutExpired:
                    journal(PROOF / "commands.jsonl", "command_timeout", name=name, pid=process.pid)
                    raise
                log.flush()
                os.fsync(log.fileno())
            result = dict(name=name, command=command, exit_code=code,
                          output_sha256=digest(PROOF / f"{name}.log"))
            journal(PROOF / "commands.jsonl", "command_exit", **result)
            completed.append(result)
            if code:
                raise RuntimeError(f"{name} exited {code}")
            if name == "api":
                check_sql_skips(PROOF / "api.xml")
        browser = json.loads((PROOF / "browser/browser.json").read_text())
        if browser.get("transportFailures") or not browser.get("interceptions"):
            raise ValueError("browser guard receipt incomplete")
        if not all(row["allowed"] for row in browser["interceptions"]):
            raise ValueError("browser attempted a forbidden request")
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        journal(PROOF / "commands.jsonl", "failure", detail=failure)
    finally:
        # On a command failure exit immediately: host stops remaining children. The host
        # inventories preserved output and dependencies after the container is stopped.
        if failure is None:
            try:
                snapshot(spec, manifest, "after")
            except BaseException as error:
                failure = f"postcheck {type(error).__name__}: {error}"
        write_new(PROOF / "runner-result.json", dict(ok=failure is None, failure=failure, commands=completed))
    return 0 if failure is None else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BaseException as error:
        if isinstance(error, SystemExit):
            raise
        journal(PROOF / "commands.jsonl", "runner_fatal", detail=f"{type(error).__name__}: {error}")
        raise
