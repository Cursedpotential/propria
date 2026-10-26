"""Prepare and supervise exactly one parent-authorized U05 Linux verification job.

Nothing runs without --execute plus a separate parent approval of the sealed plan
and explicit heavy-work slot release. No pull, install, removal, cleanup, managed
service changes or host lifecycle operations are provided by this helper.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from common import allocated_bytes, budget_errors, digest, emergency_journal, inventory, journal, verify_owned_identity, verify_source, write_new

WB = "modules/Probata/probata/modules/workbench"
PLAN_SHA_PLACEHOLDER = "PARENT_APPROVED_PLAN_SEAL_SHA256"


def command(argv, timeout=30):
    """Run one bounded host command and return stdout; never invoke a shell."""
    result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, timeout=timeout, check=False)
    if result.returncode:
        raise RuntimeError(f"{argv[0:2]} exited {result.returncode}: {result.stderr[-2000:]}")
    return result.stdout


def docker_inspect(identity, kind="container"):
    """Read exactly one Docker object without printing unrelated configuration."""
    return json.loads(command(["docker", kind, "inspect", identity], timeout=5))[0]


def available_memory():
    """Read host MemAvailable in bytes, not the job cgroup or swap headroom."""
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable missing")


def free_bytes(path):
    """Read usable filesystem capacity for one fixed path."""
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def verify_approval(inputs, approval_path):
    """Require a current, explicit parent execution approval of every sealed input."""
    approval = json.loads(Path(approval_path).read_text())
    seal_path = inputs / "plan-seal.json"
    if approval.get("execution_authorized") is not True or approval.get("heavy_slot_released") is not True:
        raise ValueError("parent execution and heavy-work slot releases are both required")
    if approval.get("approved_plan_sha256") != digest(seal_path):
        raise ValueError("parent approval does not match the sealed plan")
    deadline = datetime.fromisoformat(approval["valid_until_utc"].replace("Z", "+00:00"))
    remaining = (deadline - datetime.now(timezone.utc)).total_seconds()
    if not 0 < remaining <= 7200 or not approval.get("slot_receipt"):
        raise ValueError("fresh bounded approval and a slot receipt are required")
    seal = json.loads(seal_path.read_text())
    present = {path.relative_to(inputs).as_posix() for path in inputs.rglob("*") if path.is_file() or path.is_symlink()}
    if present != set(seal["files"]) | {"plan-seal.json"}:
        raise ValueError("input bundle has missing or unsealed files")
    for name, expected in seal["files"].items():
        if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts:
            raise ValueError("invalid sealed input path")
        path = inputs / name
        if path.is_symlink() or digest(path) != expected:
            raise ValueError(f"sealed input mismatch: {name}")
    spec = json.loads((inputs / "spec.json").read_text())
    if approval.get("parent_thread") != spec["parent_thread"] or approval.get("run_id") != spec["run_id"]:
        raise ValueError("wrong execution owner or run")
    if inputs != Path(spec["inputs"]) or inputs.resolve() != inputs:
        raise ValueError("input location does not match the reviewed root-filesystem path")
    if os.stat(inputs).st_dev != os.stat("/").st_dev or os.stat("/srv").st_dev != os.stat("/").st_dev:
        raise ValueError("inputs and stage parent must use the root filesystem")
    if os.stat(inputs).st_dev == os.stat("/data").st_dev:
        raise ValueError("workload inputs must not reside on /data")
    return spec, approval, digest(seal_path)


def mounts(spec):
    """Return the complete explicit bind allowlist; no anonymous volumes are permitted."""
    for field in ("stage", "node_dependency_host", "python_dependency_host"):
        value = spec[field]
        path = PurePosixPath(value)
        if not path.is_absolute() or str(path) != value or "\\" in value or ".." in path.parts:
            raise ValueError(f"noncanonical Linux path: {field}")
    stage = PurePosixPath(spec["stage"])
    web = "/job/source/" + WB + "/web"
    rows = [(stage / "source", "/job/source", False), (stage / "control", "/job/control", False),
            (stage / "proof", "/job/proof", True), (stage / "home", "/job/home", True),
            (stage / "tmp", "/tmp", True), (stage / "shm", "/dev/shm", True),
            (stage / "cache", "/job/cache", True),
            (stage / "cache/node_modules", web + "/node_modules", True),
            (stage / "out/dist", web + "/dist", True),
            (stage / "out/storybook-static", web + "/storybook-static", True),
            (PurePosixPath(spec["node_dependency_host"]), "/deps/node", False),
            (PurePosixPath(spec["python_dependency_host"]), "/deps/python", False)]
    return [dict(source=str(source), target=target, writable=writable) for source, target, writable in rows]


def create_arguments(spec, image, plan_sha):
    """Construct the single no-pull job command and clean inherited image environment."""
    declared = sorted((image["Config"].get("Volumes") or {}).keys())
    if declared != spec["image_volumes"]:
        raise ValueError("unexpected image volumes; requires reviewed explicit binds")
    mapping = mounts(spec)
    if not set(declared).issubset({row["target"] for row in mapping}):
        raise ValueError("unbound image volume would allocate an anonymous volume")
    env = {item.split("=", 1)[0]: "" for item in image["Config"].get("Env", [])}
    env.update(spec["environment"])
    labels = {"propria.owner": "U05", "propria.run_id": spec["run_id"], "propria.plan_sha256": plan_sha}
    argv = ["docker", "create", "--pull=never", "--name", spec["container_name"], "--read-only",
            "--network=none", "--ipc=none", "--cgroupns=private", "--log-driver=none", "--no-healthcheck",
            "--user", f"{spec['uid']}:{spec['gid']}", "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true", "--cpus", str(spec["cpus"]),
            "--memory", str(spec["memory_bytes"]), "--memory-swap", str(spec["memory_bytes"]),
            "--pids-limit", str(spec["pids"]), "--workdir", "/job/source/" + WB + "/web",
            "--entrypoint", "/usr/bin/env"]
    for key, value in sorted(env.items()):
        argv += ["--env", key + "=" + value]
    for key, value in sorted(labels.items()):
        argv += ["--label", key + "=" + value]
    for row in mapping:
        value = f"type=bind,src={row['source']},dst={row['target']},bind-propagation=rprivate"
        if not row["writable"]:
            value += ",readonly"
        argv += ["--mount", value]
    # env -i prevents image defaults (including VNC/password settings) reaching the runner.
    args = ["-i"] + [key + "=" + value for key, value in sorted(spec["environment"].items())]
    args += ["/usr/bin/python3.12", "/job/control/runner.py"]
    argv += [spec["image"]] + args
    return argv, env, labels, args


def create_preview(spec, image, plan_sha=PLAN_SHA_PLACEHOLDER):
    """Describe the exact generated command/config using host-independent Linux paths."""
    argv, env, labels, args = create_arguments(spec, image, plan_sha)
    return dict(status="prepared only; not invoked", image_volumes_observed=image["Config"].get("Volumes"),
                inherited_image_env_keys=[item.split("=", 1)[0] for item in image["Config"].get("Env", [])],
                create_argv=argv, mounts=mounts(spec), expected_env=env, labels=labels,
                runner_argv=args, docker_metadata_allowance_bytes=spec["data_growth_limit_bytes"])


def verified_create_preview(spec, image, plan_sha, reviewed):
    """Require exact sealed-preview equality except the two explicit plan-label placeholders."""
    expected = copy.deepcopy(reviewed)
    token = "propria.plan_sha256=" + PLAN_SHA_PLACEHOLDER
    if expected["labels"].get("propria.plan_sha256") != PLAN_SHA_PLACEHOLDER or expected["create_argv"].count(token) != 1:
        raise ValueError("reviewed plan-label placeholder is missing or ambiguous")
    expected["labels"]["propria.plan_sha256"] = plan_sha
    expected["create_argv"][expected["create_argv"].index(token)] = "propria.plan_sha256=" + plan_sha
    actual = create_preview(spec, image, plan_sha)
    if actual != expected:
        raise ValueError("generated command/config differs from the sealed reviewed preview")
    return actual


def create_reviewed_container(spec, image, plan_sha, reviewed, executor=command, audit=None):
    """Dispatch create only after exact generated/sealed-preview equality; require no watchdog yet."""
    actual = verified_create_preview(spec, image, plan_sha, reviewed)
    if audit is not None:
        audit(actual["create_argv"])
    return executor(actual["create_argv"], timeout=60).strip()


def start_with_live_watchdog(container_id, container_state, watchdog, ready_file, failure_file,
                             executor=command, audit=None):
    """Dispatch start only for the created job with its ready watchdog still alive.

    Inputs: captured job state, watchdog process and its bound readiness/failure receipts.
    Effects: one start command after all guards; absent, failed or exited monitors forbid it.
    Pick only at pre-start, never for the earlier pre-create resource admission.
    """
    if container_state.get("Status") != "created" or container_state.get("Running") is not False:
        raise RuntimeError("pre-start requires the captured container still in created state")
    if watchdog is None or watchdog.poll() is not None:
        raise RuntimeError("pre-start requires a live watchdog")
    if failure_file.exists():
        raise RuntimeError("pre-start watchdog failure receipt exists")
    ready = json.loads(ready_file.read_text())
    if ready.get("container_id") != container_id or ready.get("pid") != watchdog.pid:
        raise RuntimeError("pre-start watchdog readiness does not match this job/process")
    argv = ["docker", "start", container_id]
    if audit is not None:
        audit(argv)
    # Check again immediately at dispatch, after readiness I/O and durable command logging.
    if watchdog.poll() is not None or failure_file.exists():
        raise RuntimeError("watchdog was lost or failed before start dispatch")
    return executor(argv, timeout=30)


def verify_container(actual, spec, expected_env, labels, args):
    """Reject unexpected image, identity, mounts, privilege, network or resource settings."""
    config, host = actual["Config"], actual["HostConfig"]
    required = {"ReadonlyRootfs": True, "NetworkMode": "none", "IpcMode": "none",
                "Memory": spec["memory_bytes"], "MemorySwap": spec["memory_bytes"],
                "NanoCpus": spec["cpus"] * 1000000000, "PidsLimit": spec["pids"],
                "Privileged": False, "PublishAllPorts": False, "CgroupnsMode": "private"}
    for key, value in required.items():
        if host.get(key) != value:
            raise ValueError(f"container mismatch: {key}")
    if actual["Image"] != spec["image"] or actual["Name"] != "/" + spec["container_name"]:
        raise ValueError("wrong container image/name")
    if config["User"] != f"{spec['uid']}:{spec['gid']}" or config["Entrypoint"] != ["/usr/bin/env"] or config["Cmd"] != args:
        raise ValueError("wrong UID or entrypoint/command")
    if config["WorkingDir"] != "/job/source/" + WB + "/web":
        raise ValueError("wrong working directory")
    if dict(item.split("=", 1) for item in config.get("Env", [])) != expected_env:
        raise ValueError("unexpected inherited environment")
    if any(config.get("Labels", {}).get(key) != value for key, value in labels.items()):
        raise ValueError("wrong ownership labels")
    if host["LogConfig"]["Type"] != "none" or host.get("PortBindings") or host.get("Binds"):
        raise ValueError("unexpected log/port/legacy binds")
    if host.get("PidMode") or host.get("UTSMode") or host.get("Devices") or host.get("DeviceRequests"):
        raise ValueError("unexpected host namespace or device access")
    if host.get("CapDrop") != ["ALL"] or host.get("CapAdd") or host.get("SecurityOpt") != ["no-new-privileges:true"]:
        raise ValueError("wrong capability or privilege boundary")
    if config.get("Healthcheck", {}).get("Test") != ["NONE"]:
        raise ValueError("image healthcheck was not disabled")
    expected = sorted((row["source"], row["target"], row["writable"]) for row in mounts(spec))
    got = sorted((row["Source"], row["Destination"], row["RW"]) for row in actual["Mounts"])
    if got != expected or any(row["Type"] != "bind" or row.get("Propagation") != "rprivate" for row in actual["Mounts"]):
        raise ValueError("unexpected or anonymous mount")
    if any(row["writable"] and not PurePosixPath(row["source"]).is_relative_to(PurePosixPath(spec["stage"])) for row in mounts(spec)):
        raise ValueError("writable workload mount escapes owned root stage")


def prepare_stage(inputs, spec, manifest):
    """Create a new owned stage from sealed raw Git bytes; preserve all previous trees."""
    stage = Path(spec["stage"])
    stage.mkdir(mode=0o755, exist_ok=False)
    for folder in ["control", "source", "proof", "home", "home/runtime", "home/config", "home/data",
                   "tmp", "shm", "cache/node_modules", "cache/npm", "cache/xdg", "out/dist", "out/storybook-static"]:
        path = stage / folder
        path.mkdir(parents=True, exist_ok=True)
        os.chown(path, spec["uid"], spec["gid"])
    os.chmod(stage / "home/runtime", 0o700)
    os.chmod(stage / "tmp", 0o1777)
    os.chmod(stage / "shm", 0o1777)
    for name in ["common.py", "runner.py", "spec.json"]:
        shutil.copyfile(inputs / name, stage / "control" / name)
    shutil.copyfile(inputs / "payload/source-manifest.json", stage / "control/source-manifest.json")
    with (stage / "control/pytest.ini").open("x") as stream:
        stream.write("[pytest]\n")
    entries = {entry["path"]: entry for entry in manifest["files"]}
    with tarfile.open(inputs / "payload/source.tar", "r:") as archive:
        members = archive.getmembers()
        if len(members) != len(entries) or {member.name for member in members} != set(entries):
            raise ValueError("tar membership differs from raw Git manifest")
        for member in members:
            if member.name.startswith("/") or ".." in PurePosixPath(member.name).parts:
                raise ValueError("unsafe archive path")
            entry = entries[member.name]
            path = stage / "source" / member.name
            path.parent.mkdir(parents=True, exist_ok=True)
            if entry["mode"] == "120000":
                if not member.issym() or PurePosixPath(member.linkname).is_absolute() or ".." in PurePosixPath(member.linkname).parts:
                    raise ValueError("unreviewed archive link")
                path.symlink_to(member.linkname)
            else:
                if not member.isfile():
                    raise ValueError("nonfile archive member")
                with archive.extractfile(member) as source, path.open("xb") as target:
                    shutil.copyfileobj(source, target)
                path.chmod(0o755 if entry["mode"] == "100755" else 0o644)
    verify_source(stage / "source", manifest)
    for folder in ("dist", "storybook-static", "node_modules"):
        (stage / "source" / WB / "web" / folder).mkdir(exist_ok=True)
    node_modules = stage / "cache/node_modules"
    for entry in Path(spec["node_dependency_host"]).iterdir():
        if entry.name not in {".cache", ".vite", ".vite-temp"}:
            (node_modules / entry.name).symlink_to("/deps/node/" + entry.name, target_is_directory=entry.is_dir())
    for name in (".cache", ".vite", ".vite-temp"):
        path = node_modules / name
        path.mkdir()
        os.chown(path, spec["uid"], spec["gid"])
    return stage


def supervise(inputs, approval_path):
    """Enforce budgets, capture the exact ID, and stop only the owned job on every exit."""
    if sys.platform != "linux" or os.geteuid() != 0:
        raise ValueError("execution is restricted to the approved Linux host root")
    spec, approval, plan_sha = verify_approval(inputs, approval_path)
    if command(["hostname"]).strip() != spec["host"] or digest("/etc/machine-id") != spec["machine_id_sha256"]:
        raise ValueError("wrong authorized host")
    for path, field in (("/srv", "root_uuid"), ("/data", "data_uuid")):
        if command(["findmnt", "-n", "-o", "UUID", "-T", path]).strip() != spec[field]:
            raise ValueError("wrong reserved filesystem")
    stage = Path(spec["stage"])
    if os.path.lexists(stage) or stage.parent.resolve() != Path("/srv"):
        raise ValueError("stage exists or is not the reviewed absent path")
    if command(["docker", "container", "ls", "--all", "--filter", "name=^/" + spec["container_name"] + "$", "--format", "{{.ID}}"] ).strip():
        raise ValueError("container name already exists; no reuse")
    image = docker_inspect(spec["image"], "image")
    if image["Id"] != spec["image"] or image.get("Architecture") != "amd64" or image.get("Os") != "linux":
        raise ValueError("wrong cached image")
    argv, expected_env, labels, args = create_arguments(spec, image, plan_sha)
    reviewed = json.loads((inputs / "reviewed-create-command.json").read_text())
    verified_create_preview(spec, image, plan_sha, reviewed)
    manifest = json.loads((inputs / "payload/source-manifest.json").read_text())
    if manifest["commit"] != spec["source_commit"] or digest(inputs / "payload/source.tar") != manifest["archive_sha256"]:
        raise ValueError("source pin/archive mismatch")
    baseline_data = free_bytes("/data")
    if free_bytes("/srv") < spec["root_reserve_bytes"] + spec["workload_limit_bytes"]:
        raise ValueError("insufficient root reservation")
    if baseline_data < spec["data_reserve_bytes"] + spec["data_growth_limit_bytes"]:
        raise ValueError("insufficient Docker metadata reservation")
    if available_memory() < spec["start_memory_bytes"]:
        raise ValueError("start requires at least 8 GiB MemAvailable")
    # Fail closed before any Docker lifecycle or stage allocation if pinned dependencies drifted.
    dependency_before = {}
    for name in ("node", "python"):
        actual = inventory(spec[name + "_dependency_host"])
        if {key: actual[key] for key in ("entries", "files", "sha256")} != spec["dependency_inventories"][name]:
            raise ValueError(f"pre-allocation dependency drift: {name}")
        dependency_before[name] = actual
    try:
        stage = prepare_stage(inputs, spec, manifest)
    except BaseException as error:
        if stage.is_dir():
            write_new(stage / "preparation-failure.json", dict(error=f"{type(error).__name__}: {error}",
                       preserved_stage=str(stage), container_created=False))
        raise
    events = stage / "proof/supervisor.jsonl"
    cid = None
    watchdog = None
    failure = None
    started = time.monotonic()
    inputs_size = allocated_bytes(inputs)[0]
    image_fingerprint = hashlib.sha256(json.dumps(image, sort_keys=True).encode()).hexdigest()
    write_new(stage / "proof/approval-readback.json", approval)
    for name, actual in dependency_before.items():
        write_new(stage / "proof" / f"host-{name}-before.json", actual)
    journal(events, "prepared", image=spec["image"], image_inspect_sha256=image_fingerprint,
            plan_sha256=plan_sha, baseline_data_free=baseline_data, source_archive=manifest["archive_sha256"])

    def sample(start=False):
        """Durably sample stable filesystem/memory counters and bound all owned writes."""
        used, vanished = allocated_bytes(stage)
        row = dict(root_free=free_bytes("/srv"), data_free=free_bytes("/data"),
                   memory_available=available_memory(), workload_bytes=used + inputs_size,
                   vanished_volatile_entries=vanished, elapsed_seconds=time.monotonic() - started)
        row["data_growth_bytes"] = max(0, baseline_data - row["data_free"])
        journal(events, "sample", **row)
        if (stage / "proof/watchdog-failure.json").exists():
            raise RuntimeError("independent watchdog reported failure")
        if watchdog is not None and watchdog.poll() is not None:
            # Normal completion is allowed only after this captured job is confirmed stopped.
            state = own_inspect()["State"] if cid else None
            if not state or state["Running"] or state["Status"] not in {"exited", "dead"}:
                raise RuntimeError("watchdog exited before the captured job was confirmed stopped")
        errors = budget_errors(spec, row, start=start)
        if start and datetime.now(timezone.utc) >= datetime.fromisoformat(approval["valid_until_utc"].replace("Z", "+00:00")):
            errors.append("parent approval expired before create/start")
        if errors:
            raise RuntimeError("; ".join(errors))

    def own_inspect():
        """Verify exact captured ID and immutable ownership before a stop action."""
        current = docker_inspect(cid)
        verify_owned_identity(current, cid, spec, labels)
        return current

    def stop_owned():
        """Stop and verify only the captured job, preserving the stopped container."""
        if cid is None:
            return
        current = own_inspect()
        if current["State"]["Running"]:
            emergency_journal(events, "stop_requested", container_id=cid)
            try:
                command(["docker", "stop", "--time", "10", cid], timeout=25)
            except Exception as error:
                emergency_journal(events, "stop_error", detail=str(error), container_id=cid)
                if own_inspect()["State"]["Running"]:
                    command(["docker", "kill", "--signal", "KILL", cid], timeout=20)
        if own_inspect()["State"]["Running"]:
            raise RuntimeError("owned container remains running; manual stop required")
        emergency_journal(events, "stopped_preserved", container_id=cid)

    def interrupted(signum, _frame):
        """Convert handled host signals into the same exact-container stop path."""
        raise InterruptedError(f"supervisor signal {signum}")

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, interrupted)
    try:
        sample(start=True)
        try:
            result = create_reviewed_container(spec, image, plan_sha, reviewed,
                        audit=lambda generated: journal(events, "create_command", argv=generated))
            journal(events, "create_exit", exit_code=0, stdout=result)
            if not re.fullmatch(r"[0-9a-f]{64}", result):
                raise RuntimeError("create returned no exact container ID")
            cid = result
        except Exception as create_error:
            journal(events, "create_exit_unconfirmed", detail=str(create_error), name=spec["container_name"])
            # A timed-out Docker client may have created the job. Recover only this exact
            # unique name and matching labels; never retry creation or stop another job.
            try:
                uncertain = docker_inspect(spec["container_name"])
                if uncertain["Name"] == "/" + spec["container_name"] and all(uncertain["Config"].get("Labels", {}).get(k) == v for k, v in labels.items()):
                    cid = uncertain["Id"]
                    journal(events, "recovered_create_id", container_id=cid)
            finally:
                raise
        write_new(stage / "proof/container-id.json", dict(id=cid, name=spec["container_name"], plan_sha256=plan_sha))
        actual = own_inspect()
        verify_container(actual, spec, expected_env, labels, args)
        write_new(stage / "proof/container-config-before.json", actual)
        start_ticks = Path(f"/proc/{os.getpid()}/stat").read_text().rsplit(")", 1)[1].split()[19]
        write_new(stage / "proof/watchdog-input.json", dict(container_id=cid, plan_sha256=plan_sha,
                  supervisor_pid=os.getpid(), supervisor_start_ticks=start_ticks,
                  baseline_data_free=baseline_data, inputs_bytes=inputs_size, started_monotonic=started))
        watchdog_log = (stage / "proof/watchdog-process.log").open("xb")
        watchdog = subprocess.Popen([sys.executable, "-B", str(inputs / "watchdog.py"), "--stage", str(stage)],
                         stdin=subprocess.DEVNULL, stdout=watchdog_log, stderr=subprocess.STDOUT,
                         env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}, start_new_session=True)
        watchdog_log.close()
        for _ in range(100):
            if watchdog.poll() is not None:
                raise RuntimeError("watchdog failed before job start")
            if (stage / "proof/watchdog-ready.json").exists():
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("watchdog did not become ready")
        sample(start=True)
        start_output = start_with_live_watchdog(cid, own_inspect()["State"], watchdog,
                         stage / "proof/watchdog-ready.json", stage / "proof/watchdog-failure.json",
                         audit=lambda generated: journal(events, "start_command", argv=generated))
        journal(events, "start_exit", exit_code=0, stdout=start_output.strip(), container_id=cid)
        while True:
            sample()
            current = own_inspect()
            if not current["State"]["Running"]:
                write_new(stage / "proof/container-exit.json", current["State"])
                if current["State"]["ExitCode"] != 0 or current["State"].get("OOMKilled"):
                    raise RuntimeError("job container failed or was OOM killed")
                result = json.loads((stage / "proof/runner-result.json").read_text())
                if result.get("ok") is not True or len(result.get("commands", [])) != 6:
                    raise RuntimeError("runner did not complete all six required commands")
                break
            time.sleep(spec["sample_seconds"])
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        journal(events, "supervisor_failure", detail=failure)
    finally:
        # Do not let a second handled signal bypass stopping the captured container.
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, signal.SIG_IGN)
        try:
            stop_owned()
            if watchdog is not None:
                write_new(stage / "proof/watchdog-release.json", dict(container_id=cid, stop_confirmed=True))
        except BaseException as error:
            failure = (failure or "") + f"; STOP UNCONFIRMED: {error}"
            journal(events, "manual_stop_required", container_id=cid, detail=str(error))
        if watchdog is not None:
            try:
                watchdog.wait(timeout=35)
            except subprocess.TimeoutExpired:
                failure = (failure or "") + "; watchdog did not exit after owned stop"
                journal(events, "watchdog_exit_unconfirmed", pid=watchdog.pid)
        try:
            verify_source(stage / "source", manifest)
            for name in ("node", "python"):
                actual = inventory(spec[name + "_dependency_host"])
                write_new(stage / "proof" / f"host-{name}-after.json", actual)
                if {k: actual[k] for k in ("entries", "files", "sha256")} != spec["dependency_inventories"][name]:
                    raise ValueError(f"post-run dependency drift: {name}")
            after_image = docker_inspect(spec["image"], "image")
            after_hash = hashlib.sha256(json.dumps(after_image, sort_keys=True).encode()).hexdigest()
            if after_hash != image_fingerprint:
                raise ValueError("image inspect identity changed")
            if cid:
                actual = own_inspect()
                verify_container(actual, spec, expected_env, labels, args)
                write_new(stage / "proof/container-config-after.json", actual)
            write_new(stage / "proof/output-inventory.json", inventory(stage / "out"))
            journal(events, "postcheck", image_inspect_sha256=after_hash)
            sample()
        except BaseException as error:
            failure = (failure or "") + f"; postcheck: {error}"
            journal(events, "postcheck_failure", detail=str(error))
        write_new(stage / "proof/supervisor-result.json", dict(ok=failure is None, failure=failure,
                  container_id=cid, preserved_stage=str(stage), plan_sha256=plan_sha))
    return 0 if failure is None else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--approval", required=True)
    options = parser.parse_args()
    if not options.execute:
        parser.error("preparation only: --execute plus separate parent approval is required")
    sys.exit(supervise(Path(options.inputs), options.approval))
