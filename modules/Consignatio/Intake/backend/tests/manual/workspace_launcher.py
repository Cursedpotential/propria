"""Run the reviewed API-only coexistence proof with owned-child shutdown and retained receipts.

Inputs: prebuilt fixture binary, exact source/config manifest and assigned Linux resource slot.
Outputs: runtime/stop receipt plus per-component logs. Effects: temporary fixture listeners,
real synthetic API operations and retained private state. Never runs a browser, builds images,
applies DDL, deletes files, stops another service or changes a production application.
"""

import hashlib
import json
import os
import secrets
import signal
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/var/tmp/propria-pivot-20261028/coexistence")
RUN_ROOT = ROOT
RESUME_RUN1 = False
PRIVATE = Path("/data/probata/secrets/workspace-placement-test-20261028")
IMAGE = "sha256:fe6c3254ccd1b7fec58993ed1fc0fbd015f3a1bd962675dc3bbf833d8ab70d09"
NAME = "pivot-workspace-coexistence-689b-r1"
PYTHON = "/var/tmp/propria-pivot-20261028/venv/bin/python"
children = []
logs = []
events = []
owned_container = None


def command(args, **kwargs):
    """Execute one finite preparation/readback command without logging secret arguments or output.

    Inputs: fixed argv. Output: completed result. Effects: the selected bounded command only.
    """
    return subprocess.run(args, check=True, capture_output=True, timeout=30, **kwargs)


def exclusive(path, data, uid=None):
    """Create one retained private file without overwriting any prior state.

    Inputs: exact owned path/bytes. Output: none. Effects: exclusive file creation and permissions.
    """
    with path.open("xb") as stream:
        stream.write(data)
    path.chmod(0o400)
    if uid is not None:
        os.chown(path, uid, uid)


def start(label, args, env):
    """Start one owned child group, recording its PID and Linux start time before further work.

    Inputs: fixed command/environment. Output: child. Effects: new process and retained log only.
    """
    log = (RUN_ROOT / (label + ".log")).open("xb")
    logs.append(log)
    child = subprocess.Popen(
        args, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
    )
    children.append(child)
    start_ticks = Path(f"/proc/{child.pid}/stat").read_text().split(")", 1)[1].split()[19]
    events.append({"start": label, "pid": child.pid, "start_ticks": start_ticks})
    return child


def wait_port(port, child, host="127.0.0.1"):
    """Wait at most thirty seconds for an owned loopback listener, failing on child exit.

    Inputs: port and owned child. Output: none. Effects: local TCP connection probes only.
    """
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError("owned component exited before readiness")
        try:
            with socket.create_connection((host, port), timeout=1):
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError("fixture listener readiness timed out")


def verify_retained_fixture(config):
    """Verify the sealed run-one inputs before resuming its unstarted API journey.

    Inputs: reviewed byte/owner/mode pins for the same eight fixture files and failed receipt.
    Output: none. Effects: reads only; rejects changed inputs or any prior journey dispatch.
    Pick only for the assigned mount-failure recovery, never to reseed or repair old state.
    """
    receipt_path = ROOT / "launcher-receipt.json"
    if hashlib.sha256(receipt_path.read_bytes()).hexdigest() != config["retained_receipt_sha256"]:
        raise RuntimeError("retained failure receipt changed")
    receipt = json.loads(receipt_path.read_text())
    if receipt["status"] != "failed" or any(
        event.get("start") == "journey" for event in receipt["events"]
    ) or (ROOT / "api-journey-receipt.json").exists():
        raise RuntimeError("this recovery requires an unstarted API journey")
    registration = ROOT / "registration.json"
    members = json.loads(registration.read_text())["members"]
    if len(members) != 2:
        raise RuntimeError("retained two-member fixture required")
    expected = {
        str(registration), str(PRIVATE / "fixture-placement-token"),
        str(PRIVATE / "fixture-acquisition-key"),
        *(str(ROOT / "bff-secrets" / name) for name in ("placement-token", "workspace-token", "b2.json")),
    }
    for member in members:
        digest = member["sha256"]
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise RuntimeError("retained original digest invalid")
        expected.add(str(ROOT / "uploads/objects/sha256" / digest[:2] / (digest + ".source")))
    if set(config["retained_fixture"]) != expected or len(expected) != 8:
        raise RuntimeError("complete retained fixture pins required")
    for name, pin in config["retained_fixture"].items():
        path = Path(name)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or any(parent.is_symlink() for parent in path.parents):
            raise RuntimeError("retained fixture must contain regular unlinked paths")
        actual = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size": info.st_size,
                  "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid, "gid": info.st_gid}
        if actual != pin:
            raise RuntimeError("retained fixture bytes or ownership changed")
    events.append({"retained_fixture_verified": len(expected), "seed_reused": True})


def run():
    """Verify a reviewed closure then execute only the API journey in the retained fixture.

    Inputs: reviewed-launch.json with absolute source/static/binary paths and SHA256 files.
    Output: successful driver exit. Effects: explicit scoped children and synthetic data only.
    """
    global owned_container
    if sys.platform != "linux" or os.geteuid() != 0:
        raise RuntimeError("assigned Linux fixture host required")
    config = json.loads((ROOT / ("reviewed-launch-r2.json" if RESUME_RUN1 else "reviewed-launch.json")).read_text())
    # This file is an execution receipt input, not a product authentication/approval flag.
    for raw_path, expected in config["files"].items():
        path = Path(raw_path)
        if (
            not path.is_absolute()
            or path.is_symlink()
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise RuntimeError("reviewed source closure mismatch")
    source = Path(config["source_root"])
    backend = source / "modules/Consignatio/Intake/backend"
    api = source / "modules/Probata/probata/modules/workbench/api"
    binary = Path(config["go_binary"])
    static = Path(config["static_root"])
    required = {str(binary)}
    for tree in (source, static):
        if not tree.is_absolute() or not tree.is_dir() or tree.is_symlink():
            raise RuntimeError("reviewed source/static directory required")
        for path in tree.rglob("*"):
            if path.is_symlink():
                raise RuntimeError("source/static closure contains a symbolic link")
            if path.is_file():
                required.add(str(path))
    if set(config["files"]) != required:
        raise RuntimeError("reviewed manifest must cover every source/static file and binary")
    if str(binary) not in config["files"] or str(static / "index.html") not in config["files"]:
        raise RuntimeError("binary and built static closure required")
    if (
        command(["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE])
        .stdout.decode()
        .strip()
        != IMAGE
    ):
        raise RuntimeError("reviewed existing image unavailable")
    if command(["docker", "ps", "-aq", "--filter", f"name=^/{NAME}$"]).stdout.strip():
        raise RuntimeError("retained container name already exists")
    if (RUN_ROOT / "bff.cid").exists():
        raise RuntimeError("retained container receipt already exists")
    addresses = [("100.91.190.107", 18791), ("127.0.0.1", 18765), ("127.0.0.1", 18800)]
    for host, port in addresses:
        with socket.socket() as probe:
            probe.bind((host, port))
    events.append({"preflight": "source/image/name/ports verified", "addresses": addresses})
    if RESUME_RUN1:
        verify_retained_fixture(config)
    else:
        exclusive(PRIVATE / "fixture-placement-token", secrets.token_hex(32).encode())
        exclusive(PRIVATE / "fixture-acquisition-key", secrets.token_bytes(32))
        for name in ("uploads", "scratch", "bff-state", "bff-secrets"):
            (ROOT / name).mkdir(mode=0o700)
        os.chown(ROOT / "bff-state", 10001, 10001)
        (ROOT / "bff-secrets").chmod(0o711)
        for source_file, name in (
            (PRIVATE / "fixture-placement-token", "placement-token"),
            (PRIVATE / "workspace-service-token", "workspace-token"),
            (Path("/data/probata/secrets/casebible-b2.json"), "b2.json"),
        ):
            exclusive(ROOT / "bff-secrets" / name, source_file.read_bytes(), uid=10001)
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": "/root",
        "PYTHONDONTWRITEBYTECODE": "1",
        "GOMAXPROCS": "2",
        "GOMEMLIMIT": "512MiB",
    }
    env.update(
        {
            "SOURCE_PLACEMENT_DATABASE_URL_FILE": str(PRIVATE / "writer-dsn"),
            "SOURCE_PLACEMENT_BUCKET": "salem-data",
            "SOURCE_PLACEMENT_PREFIX": "validation/propria-pivot-20261028/SourceCorpus",
            "SOURCE_OBJECT_DIR": str(ROOT / "uploads"),
            "SOURCE_PLACEMENT_SCRATCH_ROOT": str(ROOT / "si_scratch"),
            "SOURCE_PLACEMENT_MAX_BYTES": "1048576",
            "OBJECT_STORES_JSON": '{"b2":"/data/probata/secrets/casebible-b2.json"}',
            "TEMPORAL_ADDRESS": "100.91.190.107:7233",
            "TEMPORAL_NAMESPACE": "default",
        }
    )
    if not RESUME_RUN1:
        command([str(binary), "seed"], env=env)
    go = start("go", [str(binary)], env)
    wait_port(18791, go, "100.91.190.107")
    env.update(
        {
            "PYTHONPATH": str(backend / "src"),
            "PROPRIA_WORKSPACE_ENDPOINT": "ws://100.91.190.107:8472/rpc",
            "PROPRIA_WORKSPACE_NAMESPACE": "intake",
            "PROPRIA_WORKSPACE_DATABASE": "workspaces_fixture_20261028",
            "PROPRIA_WORKSPACE_USERNAME": "workspace_fixture",
            "PROPRIA_WORKSPACE_PASSWORD_FILE": str(PRIVATE / "surreal-password"),
            "PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE": str(PRIVATE / "workspace-service-token"),
            "PROPRIA_WORKSPACE_LOCK_DIR": "/var/tmp/propria-pivot-20261028/coexistence-locks",
            "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": "pivot-surrealfs-proof-20261028-689b-go",
            "TEMPORAL_TASK_QUEUE": "pivot-surrealfs-proof-20261028-689b-python",
            "PROFFER_PLACEMENT_URL": "http://100.91.190.107:18791",
            "PROFFER_PLACEMENT_SERVICE_TOKEN_FILE": str(PRIVATE / "fixture-placement-token"),
        }
    )
    python = start("python", [PYTHON, str(backend / "tests/manual/workspace_coexistence.py")], env)
    wait_port(18765, python)
    bff_env = {
        "PYTHONDONTWRITEBYTECODE": "1",
        "STATIC_DIR": "/fixture-static",
        "LANCEDB_PATH": "/tmp/lancedb",
        "PROFFER_STARTER_URL": "http://100.91.190.107:18791",
        "PROFFER_SERVICE_TOKEN_FILE": "/fixture-secrets/placement-token",
        "PROPRIA_WORKSPACE_URL": "http://127.0.0.1:18765",
        "PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE": "/fixture-secrets/workspace-token",
        "SOURCE_ROOTS_JSON": '[{"id":"fixture","label":"Retained synthetic sources","url":"b2://salem-data/validation/propria-pivot-20261028/SourceCorpus/"}]',
        "OBJECT_STORES_JSON": '{"b2":"/fixture-secrets/b2.json"}',
        "TRUSTED_TAILSCALE_SERVE_PROXY_CIDRS": "127.0.0.1/32",
        "TAILNET_AUTH_BYPASS_ENABLED": "false",
        "MACHINE_JWT_AUDIENCE": "propria-workbench-api",
        "MACHINE_JWT_ALLOWED_GROUPS": "propria-machines",
        "MACHINE_JWT_ISSUERS": "https://authentik.tilapia-skilift.ts.net/application/o/workbench-api/,https://auth.int.mitechconsult.com/application/o/workbench-api/",
        "MACHINE_JWT_JWKS_URL": "https://authentik.tilapia-skilift.ts.net/application/o/workbench-api/jwks/",
    }
    owner_nonce = secrets.token_hex(16)
    args = [
        "docker",
        "create",
        "--pull=never",
        "--name",
        NAME,
        "--label",
        "propria.fixture.owner=" + owner_nonce,
        "--network",
        "host",
        "--read-only",
        "--user",
        "10001:10001",
        "--memory",
        "768m",
        "--cpus",
        "0.5",
        "--pids-limit",
        "64",
    ]
    for key, value in bff_env.items():
        args += ["-e", key + "=" + value]
    for host, target in (
        (api, "/app:ro"),
        (static, "/fixture-static:ro"),
        (ROOT / "bff-state", "/tmp"),
        (ROOT / "bff-secrets", "/fixture-secrets:ro"),
    ):
        args += ["-v", f"{host}:{target}"]
    args += [
        "--entrypoint",
        "python",
        IMAGE,
        "-c",
        "import signal,uvicorn; signal.alarm(900); "
        "uvicorn.run('main:app',host='127.0.0.1',port=18800,access_log=False)",
    ]
    # Only the exact successful create response grants stop authority to this invocation.
    # A retained cidfile is output, never input to cleanup ownership.
    cid = command(args, env=env).stdout.decode().strip()
    state = json.loads(command(["docker", "inspect", cid]).stdout)[0]
    if (
        state["Image"] != IMAGE
        or state["Config"]["Labels"].get("propria.fixture.owner") != owner_nonce
    ):
        raise RuntimeError("new container creation identity unverified")
    owned_container = {"id": cid, "created": state["Created"], "nonce": owner_nonce}
    events.append({"created_container": cid, "created": state["Created"]})
    exclusive(RUN_ROOT / "bff.cid", cid.encode())
    bff = start("bff", ["docker", "start", "-a", cid], env)
    wait_port(18800, bff)
    driver = start("journey", [PYTHON, str(backend / "tests/manual/workspace_journey.py")], env)
    if driver.wait(timeout=660) != 0:
        raise RuntimeError("journey failed; inspect retained safe receipt")


def stop_owned():
    """Stop only the captured container and child groups, retaining artifacts and proving closure.

    Inputs: this run's CID/PIDs. Output: stop events. Effects: owned termination/wait only.
    """
    failed = False
    try:
        if owned_container is not None:
            cid = owned_container["id"]
            state = json.loads(command(["docker", "inspect", cid]).stdout)[0]
            if (
                state["Name"] != "/" + NAME
                or state["Image"] != IMAGE
                or state["Created"] != owned_container["created"]
                or state["Config"]["Labels"].get("propria.fixture.owner")
                != owned_container["nonce"]
            ):
                raise RuntimeError("owned container identity mismatch; no stop attempted")
            command(["docker", "stop", "--time", "10", cid])
            running = json.loads(command(["docker", "inspect", cid]).stdout)[0]["State"]["Running"]
            events.append({"stop_container": cid, "running": running})
            failed = running
    except Exception as error:
        failed = True
        events.append({"container_stop_failure": type(error).__name__})
    for child in reversed(children):
        try:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)
            try:
                os.killpg(child.pid, 0)
            except ProcessLookupError:
                absent = True
            else:
                absent = False
            events.append(
                {"stop_pid": child.pid, "returncode": child.returncode, "group_absent": absent}
            )
            failed = failed or not absent
        except Exception as error:
            failed = True
            events.append({"stop_pid": child.pid, "failure_type": type(error).__name__})
    for log in logs:
        log.close()
    if failed:
        raise RuntimeError("owned runtime closure is unverified")


def interrupted(signum, frame):
    """Route assigned-run termination through the same owned shutdown and receipt path."""
    raise RuntimeError("fixture run interrupted")


def finish_owned():
    """Defer repeated termination signals while closing every independently owned child.

    Inputs: this invocation's captured ownership. Output: closure or explicit error.
    Effects: temporary signal deferral and bounded owned cleanup, never retained-CID adoption.
    """
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    stop_owned()


if __name__ == "__main__":
    # Caller must first place this command in the reviewed finite cgroup/slot.
    if sys.argv[1:] == ["--resume-run1"]:
        RESUME_RUN1 = True
        RUN_ROOT = ROOT / "attempt-r2"
        NAME = "pivot-workspace-coexistence-689b-r2"
        RUN_ROOT.mkdir(mode=0o700)
    elif sys.argv[1:]:
        raise SystemExit("only the explicit --resume-run1 recovery is supported")
    outcome = "failed"
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    with (RUN_ROOT / "launcher-receipt.json").open("x", encoding="utf-8") as receipt:
        try:
            run()
            outcome = "passed"
        except Exception as error:
            events.append({"failure_type": type(error).__name__, "message": str(error)[:2048]})
        finally:
            try:
                finish_owned()
            except Exception as error:
                outcome = "failed"
                events.append({"stop_failure_type": type(error).__name__})
            json.dump({"status": outcome, "events": events}, receipt, indent=2)
    print("fixture launcher " + outcome + "; retained receipts available")
    raise SystemExit(0 if outcome == "passed" else 1)
