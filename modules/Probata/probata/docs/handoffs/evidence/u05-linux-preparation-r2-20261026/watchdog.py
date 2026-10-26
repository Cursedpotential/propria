"""Independently stop only the captured U05 job if its supervisor dies or a budget fails.

Inputs: sealed spec and captured ownership receipt. Effects: durable monitoring and
exact-owned-container stop only. This process is launched solely by an authorized
supervisor after creation and before start; it never creates or removes anything.
"""
import argparse
import json
import os
import signal
import time
from pathlib import Path
from common import allocated_bytes, budget_errors, journal, verify_owned_identity, write_new
from supervisor import available_memory, command, docker_inspect, free_bytes


def process_start(pid):
    """Read Linux process start ticks to distinguish the supervisor from reused PIDs."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except FileNotFoundError:
        return None


def watch(stage):
    """Monitor stable resources and stop the captured job on failure; preserve receipts."""
    spec = json.loads((stage / "control/spec.json").read_text())
    binding = json.loads((stage / "proof/watchdog-input.json").read_text())
    cid = binding["container_id"]
    log = stage / "proof/watchdog.jsonl"
    failure = None

    def owned():
        """Read only the captured ID, requiring exact name, image and ownership labels."""
        value = docker_inspect(cid)
        expected = {"propria.owner": "U05", "propria.run_id": spec["run_id"],
                    "propria.plan_sha256": binding["plan_sha256"]}
        verify_owned_identity(value, cid, spec, expected)
        return value

    def interrupted(signum, _frame):
        """Route normal termination signals through the owned stop path."""
        raise InterruptedError(f"watchdog signal {signum}")

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, interrupted)
    try:
        owned()
        write_new(stage / "proof/watchdog-ready.json", dict(pid=os.getpid(), container_id=cid))
        while True:
            used, vanished = allocated_bytes(stage)
            values = dict(root_free=free_bytes("/srv"), data_free=free_bytes("/data"),
                          memory_available=available_memory(), workload_bytes=used + binding["inputs_bytes"],
                          vanished_volatile_entries=vanished)
            values["data_growth_bytes"] = max(0, binding["baseline_data_free"] - values["data_free"])
            values["elapsed_seconds"] = time.monotonic() - binding["started_monotonic"]
            journal(log, "sample", **values)
            if process_start(binding["supervisor_pid"]) != binding["supervisor_start_ticks"]:
                raise RuntimeError("supervisor process vanished or PID was reused")
            errors = budget_errors(spec, values)
            if errors:
                raise RuntimeError("; ".join(errors))
            current = owned()
            if (stage / "proof/watchdog-release.json").exists() and not current["State"]["Running"]:
                journal(log, "released_after_confirmed_stop", container_id=cid)
                return 0
            if current["State"]["Status"] in {"exited", "dead"}:
                journal(log, "container_stopped", container_id=cid, state=current["State"])
                return 0
            time.sleep(spec["sample_seconds"])
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        journal(log, "watchdog_failure", detail=failure)
        write_new(stage / "proof/watchdog-failure.json", dict(failure=failure, container_id=cid))
    finally:
        if failure:
            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(signum, signal.SIG_IGN)
            try:
                if owned()["State"]["Running"]:
                    try:
                        command(["docker", "stop", "--time", "10", cid], timeout=25)
                    except Exception:
                        if owned()["State"]["Running"]:
                            command(["docker", "kill", "--signal", "KILL", cid], timeout=20)
                if owned()["State"]["Running"]:
                    raise RuntimeError("stop unconfirmed")
                journal(log, "stopped_preserved", container_id=cid)
            except BaseException as error:
                journal(log, "manual_stop_required", container_id=cid, detail=str(error))
    return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True)
    arguments = parser.parse_args()
    raise SystemExit(watch(Path(arguments.stage)))
