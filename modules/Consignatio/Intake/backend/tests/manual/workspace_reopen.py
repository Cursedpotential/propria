"""Compose a new read-only browser run over the already completed private fixture.

Inputs: independently reviewed manifest/hash and a fresh assigned finite Linux slot.
Outputs: new retained browser, store/history and closure receipts. Effects: own temporary
workers/BFF/browser only, plus two requested own-Python outages. No seed, register, plan,
execute, workspace POST, DDL, image build, deletion, production cutover or automatic retry.
This source is a proposal until its exact manifest, image and runtime slot are assigned.
"""
import asyncio
import hashlib
import importlib.util
import json
import os
import re
import signal
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/var/tmp/propria-pivot-20261028/coexistence")
PRIVATE = Path("/data/probata/secrets/workspace-placement-test-20261028")
PYTHON = "/var/tmp/propria-pivot-20261028/venv/bin/python"
BROWSER_IMAGE = "sha256:0c2aa34d674197af334af48d7eb4bdb6d051b3a986cbef711d8eee8037ddc21b"
BFF_IMAGE = "sha256:fe6c3254ccd1b7fec58993ed1fc0fbd015f3a1bd962675dc3bbf833d8ab70d09"
BINARY_SHA = "2cf70b525b9388879c0759324183d4a2a6b7f3189f6f068c4bb177f948e8ddb5"
CONFIG_SHA = "37812635e2c93065d499b93b1fd2a7bbda0ecabc3007819ba65405e956b441f7"
API_SHA = "f717eefb8a20c45967ff546142596a1f382502c624b511f2ab59c883e0d31215"
LAUNCHER_SHA = "0f8707f422c032d259c2ef1beef42ed2c4ab21dc3cf249fec16713313eb5d637"
OWNED = []
EVENTS = []
launcher = None
run_root = None


def require(condition, message):
    """Reject a failed source/runtime invariant even when Python optimizations are enabled."""
    if not condition:
        raise RuntimeError(message)


def sealed(path, expected):
    """Read exact regular file bytes without following an unreviewed symbolic path.

    Inputs: path and SHA256. Output: verified bytes. Effects: read only; no repair.
    """
    path = Path(path)
    require(path.is_absolute() and stat.S_ISREG(path.lstat().st_mode), "regular absolute input required")
    require(not any(item.is_symlink() for item in (path, *path.parents)), "symbolic input path rejected")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "reviewed input bytes changed")
    return raw


def save(path, value):
    """Write an exclusive private proof without replacing any previous attempt."""
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)


def module(path, name):
    """Load an already byte-verified local helper; never run its command entrypoint."""
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def verify(config):
    """Validate immutable old receipts/source, new driver and image prerequisite before starts.

    Inputs: proposed manifest sealed by caller. Output: original r2 configuration.
    Effects: file/image/port reads only. No retained-failure recovery or reseeding path exists.
    """
    require(sys.platform == "linux" and os.geteuid() == 0, "assigned Linux host required")
    require(config["scope"] == "retained-workspace-get-browser-v1", "wrong runtime scope")
    require(re.fullmatch(r"/var/tmp/propria-pivot-20261028/browser-reopen-[a-z0-9-]+", config["run_root"]), "new private run root required")
    require(not Path(config["run_root"]).exists(), "attempt directory already exists")
    baseline = json.loads(sealed(ROOT / "reviewed-launch-r2.json", CONFIG_SHA))
    require(json.loads(sealed(ROOT / "api-journey-receipt.json", API_SHA))["status"] == "passed", "successful original API result required")
    require(json.loads(sealed(ROOT / "attempt-r2/launcher-receipt.json", LAUNCHER_SHA))["status"] == "passed", "successful original closure required")
    require(baseline["files"][baseline["go_binary"]] == BINARY_SHA, "original prebuilt Go binary required")
    for name, digest in baseline["files"].items():
        sealed(name, digest)
    actual = {baseline["go_binary"]}
    for folder in (baseline["source_root"], baseline["static_root"]):
        for path in Path(folder).rglob("*"):
            require(not path.is_symlink(), "source/static symbolic link rejected")
            if path.is_file():
                actual.add(str(path))
    require(actual == set(baseline["files"]), "complete original source/static closure required")
    for dependency in baseline["python_dependencies"]:
        for name, digest in dependency["files"].items():
            sealed(name, digest)
    require(len(baseline["retained_fixture"]) == 8, "all retained fixture pins required")
    for name, expected in baseline["retained_fixture"].items():
        raw = sealed(name, expected["sha256"])
        info = Path(name).stat()
        require({"sha256": hashlib.sha256(raw).hexdigest(), "size": info.st_size,
                 "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid, "gid": info.st_gid} == expected,
                "retained fixture ownership changed")
    drivers = Path(config["driver_root"])
    names = {"workspace_reopen.py", "workspace_reopen_state.py", "workspace_browser.mjs",
             "workspace_browser_lifecycle.mjs", "verify_workspace_journey.py"}
    require(set(config["driver_files"]) == names and Path(__file__).resolve() == (drivers / "workspace_reopen.py").resolve(), "exact separate driver closure required")
    require(config["driver_files"]["verify_workspace_journey.py"] == "b3bb7b521f987288d4c72a89a1e9923a7c3a58cf1b8a1725fb0e161fe36386fd", "exact independently verified store reader required")
    require({path.name for path in drivers.iterdir()} == names, "unexpected new driver input")
    require(not drivers.is_symlink() and drivers.is_dir()
            and (drivers.stat().st_mode & 0o005) == 0o005, "browser-readable reviewed driver directory required")
    for name, digest in config["driver_files"].items():
        sealed(drivers / name, digest)
        require((drivers / name).stat().st_mode & 0o004, "browser-readable reviewed driver files required")
    require(config["image_probe_sha256"] == "97f918e0c05fb2b59c24e8c4df44bc2c78b6378b514bbcd737ce1f22e0adc83a", "exact completed prerequisite receipt required")
    image_receipt = json.loads(sealed(config["image_probe_path"], config["image_probe_sha256"]))
    require(image_receipt["status"] == "passed" and image_receipt["image"] == BROWSER_IMAGE
            and image_receipt["image_identity"]["Id"] == BROWSER_IMAGE
            and image_receipt["closure"]["running"] is False and image_receipt["closure"]["exit_code"] == 0,
            "image prerequisite result or closure changed")
    probe = image_receipt["probe"]
    require(probe["failures"] == [] and probe["browser_launched"] is False, "successful metadata-only image probe required")
    for name, digest in {"/usr/bin/node": "fde6a4bf8d0562f7751d1a2d6cb9b417c4cfe107bbcb0aa3e9a24e125e348f48",
                         "/opt/google/chrome/chrome": "6c792041b07547a662e1b17974d1dc34a3db630379b45d9d89ddd7e3e68cc587"}.items():
        require(probe["binaries"][name]["sha256"] == digest, "candidate executable differs")
    # Bind to the assigned outer budget; Docker children have separate limits below.
    group = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::", 1)[1].lstrip("/")
    require((group / "memory.max").read_text().strip() == "1610612736", "outer memory budget must be 1536MiB")
    require((group / "memory.swap.max").read_text().strip() == "0", "outer swap must be disabled")
    require((group / "pids.max").read_text().strip() == "192", "outer task budget must be 192")
    quota, period = (group / "cpu.max").read_text().split()
    require(quota != "max" and int(quota) == int(period), "outer CPU budget must be one CPU")
    return baseline


def token():
    """Obtain the same normal machine grant without logging or mounting credential material.

    Inputs: existing private Authentik file. Output: in-memory JWT. Effects: one bounded
    HTTPS OAuth request to the exact existing IdP; never retries or follows redirects.
    """
    import httpx
    values = {}
    for line in Path("/data/probata/secrets/devbox/authentik-machine.env").read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator and key.startswith("AUTHENTIK_"):
            values[key] = value.strip().strip('"').strip("'")
    require(values["AUTHENTIK_TOKEN_URL"] in {
        "https://authentik.tilapia-skilift.ts.net/application/o/token/",
        "https://auth.int.mitechconsult.com/application/o/token/",
    }, "unreviewed identity endpoint")
    with httpx.Client(timeout=10, follow_redirects=False) as client:
        response = client.post(values["AUTHENTIK_TOKEN_URL"], data={"grant_type": "client_credentials",
            "client_id": values["AUTHENTIK_CLIENT_ID"], "username": values["AUTHENTIK_USERNAME"],
            "password": values["AUTHENTIK_APP_PASSWORD"], "scope": "openid profile"})
    require(response.status_code == 200, "normal machine authentication unavailable")
    result = response.json()["access_token"]
    require(isinstance(result, str) and len(result) < 32700, "bounded machine grant required")
    return result


def container(name, image, args):
    """Create exactly one labeled container and immediately retain ownership for cleanup.

    Inputs: reviewed immutable image and explicit flags. Output: new CID. Effects: container
    create only; no pull, entrypoint execution or reuse of retained CIDs.
    """
    import secrets
    require(not launcher.command(["docker", "ps", "-aq", "--filter", "name=^/" + name + "$"]).stdout.strip(), "container name already exists")
    require(launcher.command(["docker", "image", "inspect", "--format", "{{.Id}}", image]).stdout.decode().strip() == image, "exact existing image unavailable")
    nonce = secrets.token_hex(16)
    cid = launcher.command(["docker", "create", "--pull=never", "--name", name,
                            "--label", "propria.fixture.owner=" + nonce, *args, image,
                            *CONTAINER_COMMANDS[name.rsplit("-", 1)[1]]]).stdout.decode().strip()
    require(re.fullmatch(r"[0-9a-f]{64}", cid), "exact creation response required")
    # Store returned identity before inspect so a failed readback remains a concrete cleanup duty.
    owned = {"id": cid, "name": name, "image": image, "nonce": nonce, "created": None}
    OWNED.append(owned)
    state = json.loads(launcher.command(["docker", "inspect", cid]).stdout)[0]
    require(state["Name"] == "/" + name and state["Image"] == image and state["Config"]["Labels"].get("propria.fixture.owner") == nonce, "new container identity mismatch")
    owned["created"] = state["Created"]
    EVENTS.append({"created_container": cid, "name": name, "image": image, "created": state["Created"]})
    save(run_root / (name.rsplit("-", 1)[1] + "-identity.json"), owned)
    return cid


CONTAINER_COMMANDS = {
    "bff": ["-c", "import signal,uvicorn; signal.alarm(900); uvicorn.run('main:app',host='127.0.0.1',port=18800,access_log=False)"],
    "browser": ["/driver/workspace_browser.mjs"],
}


def stop_child(child):
    """Stop only the owned Python process group for one controlled outage, preserving logs."""
    require(child in launcher.children and child.poll() is None, "owned active Python child required")
    os.killpg(child.pid, signal.SIGTERM)
    try:
        child.wait(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait(timeout=5)
    try:
        os.killpg(child.pid, 0)
    except ProcessLookupError:
        EVENTS.append({"owned_python_stopped": child.pid, "group_absent": True})
        return
    raise RuntimeError("owned Python group closure unverified")


def close_containers():
    """Independently stop only exact newly created CIDs, retaining containers and evidence."""
    failed = False
    for item in reversed(OWNED):
        try:
            state = json.loads(launcher.command(["docker", "inspect", item["id"]]).stdout)[0]
            require(state["Name"] == "/" + item["name"] and state["Image"] == item["image"]
                    and state["Config"]["Labels"].get("propria.fixture.owner") == item["nonce"]
                    and (item["created"] is None or state["Created"] == item["created"]), "captured container identity changed")
            launcher.command(["docker", "stop", "--time", "10", item["id"]])
            state = json.loads(launcher.command(["docker", "inspect", item["id"]]).stdout)[0]
            require(not state["State"]["Running"], "owned container remains running")
            EVENTS.append({"stopped_container": item["id"], "running": False})
        except Exception as error:
            failed = True
            EVENTS.append({"stop_failed": item["id"], "error_type": type(error).__name__})
    require(not failed, "owned container closure incomplete")


async def state_readback(helpers, label):
    """Retain independent exact PG/Surreal/B2 and Temporal reads, before or after this run."""
    store, history = helpers
    histories = await asyncio.wait_for(history.capture(run_root / (label + "-temporal")), 90)
    result = await asyncio.wait_for(store.verify(), 180)
    save(run_root / (label + "-stores.json"), result)
    require(result["status"] == "passed" and result["api_receipt_sha256"] == API_SHA, "independent store verification failed")
    return {"stores": result, "histories": histories}


def run(config, baseline):
    """Start the frozen application and real browser without invoking a write API.

    Inputs: verified closure and assigned budget. Output: browser exit and exact unchanged
    persistent-state proof. Effects: own temporary listeners/idle private workers and outages.
    """
    global launcher, run_root
    source = Path(baseline["source_root"])
    backend = source / "modules/Consignatio/Intake/backend"
    api = source / "modules/Probata/probata/modules/workbench/api"
    drivers = Path(config["driver_root"])
    launcher = module(backend / "tests/manual/workspace_launcher.py", "retained_launcher")
    helpers = (module(drivers / "verify_workspace_journey.py", "retained_store_reader"),
               module(drivers / "workspace_reopen_state.py", "retained_history_reader"))
    run_root = Path(config["run_root"])
    run_root.mkdir(mode=0o700)
    launcher.RUN_ROOT = run_root
    before = asyncio.run(state_readback(helpers, "before"))
    after = None
    failure = None
    try:
        for host, port in (("100.91.190.107", 18791), ("127.0.0.1", 18765), ("127.0.0.1", 18800)):
            with socket.socket() as sock:
                sock.bind((host, port))
        for name, uid in (("bff-state", 10001), ("proof", 1000), ("fixture", 1000)):
            path = run_root / name
            path.mkdir(mode=0o700)
            os.chown(path, uid, uid)
        launcher.exclusive(run_root / "fixture/api-journey-receipt.json", sealed(ROOT / "api-journey-receipt.json", API_SHA), uid=1000)
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/root", "PYTHONDONTWRITEBYTECODE": "1", "GOMAXPROCS": "2", "GOMEMLIMIT": "512MiB",
            "SOURCE_PLACEMENT_DATABASE_URL_FILE": str(PRIVATE / "writer-dsn"),
            "SOURCE_PLACEMENT_BUCKET": "salem-data", "SOURCE_PLACEMENT_PREFIX": "validation/propria-pivot-20261028/SourceCorpus",
            "SOURCE_OBJECT_DIR": str(ROOT / "uploads"), "SOURCE_PLACEMENT_SCRATCH_ROOT": str(ROOT / "si_scratch"),
            "SOURCE_PLACEMENT_MAX_BYTES": "1048576", "OBJECT_STORES_JSON": '{"b2":"/data/probata/secrets/casebible-b2.json"}',
            "TEMPORAL_ADDRESS": "100.91.190.107:7233", "TEMPORAL_NAMESPACE": "default"}
        go = launcher.start("go", [baseline["go_binary"]], env)
        launcher.wait_port(18791, go, "100.91.190.107")
        env.update({"PYTHONPATH": str(backend / "src"), "PROPRIA_WORKSPACE_ENDPOINT": "ws://100.91.190.107:8472/rpc",
            "PROPRIA_WORKSPACE_NAMESPACE": "intake", "PROPRIA_WORKSPACE_DATABASE": "workspaces_fixture_20261028",
            "PROPRIA_WORKSPACE_USERNAME": "workspace_fixture", "PROPRIA_WORKSPACE_PASSWORD_FILE": str(PRIVATE / "surreal-password"),
            "PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE": str(PRIVATE / "workspace-service-token"),
            "PROPRIA_WORKSPACE_LOCK_DIR": "/var/tmp/propria-pivot-20261028/coexistence-locks",
            "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": "pivot-surrealfs-proof-20261028-689b-go",
            "TEMPORAL_TASK_QUEUE": "pivot-surrealfs-proof-20261028-689b-python",
            "PROFFER_PLACEMENT_URL": "http://100.91.190.107:18791",
            "PROFFER_PLACEMENT_SERVICE_TOKEN_FILE": str(PRIVATE / "fixture-placement-token")})
        python_argv = [PYTHON, str(backend / "tests/manual/workspace_coexistence.py")]
        python = launcher.start("python-initial", python_argv, env)
        launcher.wait_port(18765, python)
        bff_env = {"PYTHONDONTWRITEBYTECODE": "1", "STATIC_DIR": "/fixture-static", "LANCEDB_PATH": "/tmp/lancedb",
            "PROFFER_STARTER_URL": "http://100.91.190.107:18791", "PROFFER_SERVICE_TOKEN_FILE": "/fixture-secrets/placement-token",
            "PROPRIA_WORKSPACE_URL": "http://127.0.0.1:18765", "PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE": "/fixture-secrets/workspace-token",
            "SOURCE_ROOTS_JSON": '[{"id":"fixture","label":"Retained synthetic sources","url":"b2://salem-data/validation/propria-pivot-20261028/SourceCorpus/"}]',
            "OBJECT_STORES_JSON": '{"b2":"/fixture-secrets/b2.json"}', "TRUSTED_TAILSCALE_SERVE_PROXY_CIDRS": "127.0.0.1/32",
            "TAILNET_AUTH_BYPASS_ENABLED": "false", "MACHINE_JWT_AUDIENCE": "propria-workbench-api", "MACHINE_JWT_ALLOWED_GROUPS": "propria-machines",
            "MACHINE_JWT_ISSUERS": "https://authentik.tilapia-skilift.ts.net/application/o/workbench-api/,https://auth.int.mitechconsult.com/application/o/workbench-api/",
            "MACHINE_JWT_JWKS_URL": "https://authentik.tilapia-skilift.ts.net/application/o/workbench-api/jwks/"}
        flags = ["--network", "host", "--read-only", "--user", "10001:10001", "--memory", "768m", "--memory-swap", "768m", "--cpus", "0.5", "--pids-limit", "64"]
        for key, value in bff_env.items():
            flags += ["-e", key + "=" + value]
        for host, target in ((api, "/app:ro"), (baseline["static_root"], "/fixture-static:ro"),
                             (run_root / "bff-state", "/tmp"), (ROOT / "bff-secrets", "/fixture-secrets:ro")):
            flags += ["-v", str(host) + ":" + target]
        flags += ["--entrypoint", "python"]
        name = run_root.name
        bff_cid = container(name + "-bff", BFF_IMAGE, flags)
        bff = launcher.start("bff", ["docker", "start", "-a", bff_cid], env)
        launcher.wait_port(18800, bff)
        browser_cid = container(name + "-browser", BROWSER_IMAGE, ["--network", "host", "--read-only",
            "--user", "1000:1000", "--memory", "1536m", "--memory-swap", "1536m", "--cpus", "1", "--pids-limit", "192", "--shm-size", "256m",
            "--interactive", "--init", "-v", str(drivers) + ":/driver:ro", "-v", str(run_root / "fixture") + ":/fixture:ro",
            "-v", str(run_root / "proof") + ":/proof", "--entrypoint", "/usr/bin/node"])
        # stdin is a pipe owned by this invocation; the JWT never enters argv/env/log/mounts.
        log = (run_root / "browser.log").open("xb")
        launcher.logs.append(log)
        browser = subprocess.Popen(["docker", "start", "-a", "-i", browser_cid], env=env,
            stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        launcher.children.append(browser)
        launcher.events.append({"start": "browser", "pid": browser.pid,
            "start_ticks": Path(f"/proc/{browser.pid}/stat").read_text().split(")", 1)[1].split()[19]})
        browser.stdin.write(json.dumps({"token": token()}).encode())
        browser.stdin.close()
        steps = [(action, width) for width in (1440, 390) for action in ("stop", "start")]
        done = 0
        deadline = time.monotonic() + 660
        while browser.poll() is None:
            require(time.monotonic() < deadline, "browser composition deadline reached")
            for index, (action, width) in enumerate(steps):
                marker = run_root / "proof" / f"{action}-{width}.request.json"
                if index >= done and marker.exists():
                    require(index == done and stat.S_ISREG(marker.lstat().st_mode), "outage marker out of order")
                    require(marker.stat().st_size < 128 and json.loads(marker.read_text()) == {"action": action, "width": width}, "invalid outage marker")
                    if action == "stop":
                        stop_child(python)
                    else:
                        python = launcher.start("python-recovery-" + str(width), python_argv, env)
                        launcher.wait_port(18765, python)
                    launcher.exclusive(run_root / "proof" / f"{action}-{width}.ack.json", b"done", uid=1000)
                    EVENTS.append({"outage_action": action, "width": width, "python_pid": python.pid})
                    done += 1
            require(go.poll() is None and bff.poll() is None, "owned dependency exited unexpectedly")
            time.sleep(0.2)
        require(browser.returncode == 0 and done == len(steps), "real browser journey failed or incomplete")
        browser_result = json.loads((run_root / "proof/browser-receipt.json").read_text())
        require(browser_result["status"] == "passed", "browser receipt did not pass")
    except Exception as error:
        failure = type(error).__name__ + ": " + str(error)[:512]
    finally:
        # A failed browser does not excuse missing state/closure evidence.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            close_containers()
        except Exception as error:
            failure = failure or "container closure: " + type(error).__name__
        try:
            launcher.finish_owned()
        except Exception as error:
            failure = failure or "process closure: " + type(error).__name__
        try:
            after = asyncio.run(state_readback(helpers, "after"))
            require(after == before, "persisted fixture changed during read-only browser")
            for name, pin in baseline["retained_fixture"].items():
                sealed(name, pin["sha256"])
        except Exception as error:
            failure = failure or "state readback: " + type(error).__name__
        save(run_root / "composition-receipt.json", {"status": "failed" if failure else "passed",
            "failure": failure, "events": EVENTS, "process_events": launcher.events,
            "same_persisted_state": after == before, "request_scope": "GET/HEAD/OPTIONS only",
            "fixture_reseeded": False, "production_deployed": False})
    require(failure is None, "retained fixture browser failed; receipts preserved")


def interrupted(signum, frame):
    """Route termination through the composition's bounded owned cleanup and readback."""
    raise RuntimeError("assigned browser run interrupted")


if __name__ == "__main__":
    os.umask(0o077)
    require(len(sys.argv) == 3 and re.fullmatch(r"[0-9a-f]{64}", sys.argv[2]), "reviewed manifest and exact SHA256 required")
    proposed = json.loads(sealed(sys.argv[1], sys.argv[2]))
    original = verify(proposed)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    run(proposed, original)
