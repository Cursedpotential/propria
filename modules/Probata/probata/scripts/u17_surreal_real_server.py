"""Run the U17 real-server proof in one separately owned, retained VPS fixture.

Inputs: an absolute compiled sink-test binary, a new absolute proof directory,
and optionally the prior owned fixture proof directory for guarded resumption.
Outputs: target separation, real SQL receipts, process logs and stopped-state proof.
Effects: creates one internal network, two fresh volumes and one bounded container;
applies synthetic schema/data only after separation checks, then stops that container.
Pick only for the explicitly authorized ovh-files U17 proof, never canonical acceptance.
No image pulls, production mounts, deletion, host lifecycle or provider calls occur.
"""
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
import urllib.request

NAME = "u17-surreal-real-20261025"
IMAGE = "sha256:51baed8709f57f67dcf04b30e3177db846803fa9342dae2be58c6fa5f8d59843"
CANONICAL = "surreal-case-qkcbapa8ozh4ynda2u69055z-20261023T230949"


def command(*args):
    """Execute an explicit argv and return stdout; nonzero status stops the proof.

    Inputs are fixed command arguments; output is text. Effects belong to the named
    command. Use instead of shell evaluation; do not pass canonical credentials.
    """
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE).strip()


def save(root, name, value):
    """Exclusively create one JSON proof artifact, preserving any previous run.

    Inputs are the fixture directory/name/value; output none. Effects write only a
    new artifact. Pick for receipts rather than overwriting historical files.
    """
    with (root / name).open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    """Provision, exercise and stop the authorized synthetic server with target guards.

    Inputs are CLI binary/proof paths; output is exit status and retained receipts.
    Effects are bounded Docker resources and synthetic RPC calls; never reuse a
    pre-existing resource or fall back to a canonical endpoint on failure.
    """
    if socket.gethostname() != "ovh-files":
        raise RuntimeError("authorized ovh-files host required")
    binary, root = map(Path, sys.argv[1:3])
    previous = Path(sys.argv[3]) if len(sys.argv) == 4 else None
    if not binary.is_absolute() or not root.is_absolute() or not binary.is_file():
        raise RuntimeError("absolute existing binary and new proof directory required")
    root.mkdir(mode=0o700)
    image = json.loads(command("docker", "image", "inspect", IMAGE))[0]
    if image["Id"] != IMAGE:
        raise RuntimeError("installed immutable image differs")
    canonical = {"Id":command("docker", "inspect", CANONICAL,"--format","{{.Id}}"),"Mounts":json.loads(command("docker", "inspect", CANONICAL,"--format","{{json .Mounts}}"))}
    canonical_mounts = {m["Source"] for m in canonical["Mounts"]}
    if not previous and command("docker", "ps", "-a", "--filter", "name=" + NAME, "--format", "{{.ID}}"):
        raise RuntimeError("fixture container name already exists; preserve it")
    volumes = [NAME + "-data", NAME + "-logs"]
    network = NAME + "-internal"
    for kind, name in [("network", network), *(('volume', v) for v in volumes)]:
        if not previous and command("docker", kind, "ls", "--filter", "name=" + name, "--format", "{{.Name}}"):
            raise RuntimeError("fixture resource already exists; preserve it")
    with socket.socket() as check:
        check.bind(("127.0.0.1", 18477))
    root_password, db_password = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    if previous:
        prior = json.loads((previous/"target-separation-before-start.json").read_text())
        current = json.loads(command("docker","inspect",NAME))[0]
        if current["Id"] != prior["container_id"] or current["State"]["Running"] or current["Config"]["Labels"].get("u17.proof") != NAME:
            raise RuntimeError("resume requires the exact stopped owned fixture")
        root_password = (previous/"root-password").read_text().strip()
        db_password = (previous/"db-password").read_text().strip()
    for name, value in [("root-password", root_password), ("db-password", db_password), ("db-user", "u17_synthetic_writer")]:
        fd = os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(value + "\n")
    env = dict(os.environ, U17_REAL_RUN=NAME, U17_REAL_PROOF_DIR=str(root))

    def phase(name):
        """Run one separate sink-test process and retain its exact exit and log.

        Input is schema/project/cold; output none. Effects are those documented by
        the opt-in test. Cold launches a new OS process with no shared client state.
        """
        result = subprocess.run([str(binary), "-test.run=^TestContextGraphRealServer$", "-test.v", "-test.timeout=60s"], env=dict(env, U17_REAL_PHASE=name), capture_output=True, text=True, timeout=70)
        with (root / (name + ".log")).open("x") as stream:
            stream.write(result.stdout + result.stderr)
        save(root, name + "-process.json", {"exit": result.returncode, "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()})
        if result.returncode:
            raise RuntimeError(name + " phase failed; inspect retained synthetic log")

    phase("schema")
    if not previous:
        command("docker", "network", "create", "--internal", "--label", "u17.proof=" + NAME, network)
        for volume in volumes:
            command("docker", "volume", "create", "--label", "u17.proof=" + NAME, volume)
            info = json.loads(command("docker", "volume", "inspect", volume))[0]
            if any(Path(info["Mountpoint"]).iterdir()) or info["Mountpoint"] in canonical_mounts:
                raise RuntimeError("fixture volume is not new and empty")
    container = None
    try:
        container = prior["container_id"] if previous else command("docker", "create", "--pull=never", "--name", NAME,
            "--label", "u17.proof=" + NAME, "--network", network,
            "--publish", "127.0.0.1:18477:8000", "--restart=no", "--user", "0:0",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--pids-limit=128", "--cpus=1", "--memory=768m",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=32m",
            "--mount", "type=volume,source=" + volumes[0] + ",target=/data",
            "--mount", "type=volume,source=" + volumes[1] + ",target=/logs",
            IMAGE, "start", "surrealkv:/data/u17.db", "--bind", "0.0.0.0:8000",
            "--user", "u17_synthetic_root", "--pass", root_password,
            "--query-timeout", "10s", "--transaction-timeout", "15s", "--deny-net", "--log", "warn")
        info = json.loads(command("docker", "inspect", container))[0]
        net = json.loads(command("docker", "network", "inspect", network))[0]
        expected_ports = {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18477"}]}
        if (info["Id"] == canonical["Id"] or info["Image"] != IMAGE
            or info["HostConfig"]["PortBindings"] != expected_ports
            or set(info["NetworkSettings"]["Networks"]) != {network}
            or not net["Internal"] or not info["HostConfig"]["ReadonlyRootfs"]
            or info["HostConfig"]["RestartPolicy"]["Name"] != "no"
            or {m.get("Name") for m in info["Mounts"]} != set(volumes)
            or any(m["Type"] != "volume" or m["Source"] in canonical_mounts for m in info["Mounts"])):
            raise RuntimeError("target separation not established; no schema/data writes permitted")
        save(root, "target-separation-before-start.json", {"container_id":container,"name":NAME,"image_id":info["Image"],"image_repo_digests":image["RepoDigests"],"canonical_container_id":canonical["Id"],"canonical_mount_sources":sorted(canonical_mounts),"fixture_mounts":info["Mounts"],"network_id":net["Id"],"internal_network":net["Internal"],"port_bindings":info["HostConfig"]["PortBindings"],"read_only_root":True,"fresh_empty_volumes":not bool(previous),"resume_from":str(previous) if previous else None,"canonical_resources_modified":False,"image_pulled":False})
        command("docker", "start", container)
        active = json.loads(command("docker","inspect",container))[0]
        address = active["NetworkSettings"]["Networks"][network]["IPAddress"]
        net = json.loads(command("docker","network","inspect",network))[0]
        if not ipaddress.ip_address(address).is_private or set(net["Containers"]) != {container}:
            raise RuntimeError("exclusive private fixture network required")
        endpoint = "http://" + address + ":8000"
        save(root,"target-separation-active.json",{"container_id":container,"name":NAME,"image_id":IMAGE,"endpoint":endpoint,"network_id":net["Id"],"exclusive_internal_network":True})
        version = command("docker", "exec", container, "/surreal", "version")
        if not version.startswith("3.2.4+"):
            raise RuntimeError("unexpected server version")
        save(root,"server-version.json",{"version":version,"image_id":IMAGE})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for attempt in range(30):
            try:
                with opener.open(endpoint + "/health",timeout=1) as response:
                    if response.status == 200: break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("isolated private server did not become healthy")

        def query(sql, variables=None, database=False):
            """Apply explicit fixture SQL only after Docker target separation has passed.

            Inputs are synthetic SQL/bindings and auth scope; output is decoded RPC.
            Effects target the inspected isolated private endpoint. Root is only for bootstrap;
            all schema and sink operations use the fresh DATABASE test principal.
            """
            user, password = ("u17_synthetic_writer", db_password) if database else ("u17_synthetic_root", root_password)
            headers = {"Content-Type":"application/json", "Accept":"application/json", "Authorization":"Basic " + base64.b64encode((user+":"+password).encode()).decode()}
            if database:
                headers.update({"surreal-ns":"fct","surreal-db":"analysis","surreal-auth-ns":"fct","surreal-auth-db":"analysis"})
            request = urllib.request.Request(endpoint+"/rpc",data=json.dumps({"id":1,"method":"query","params":[sql,variables or {}]}).encode(),headers=headers)
            with opener.open(request,timeout=20) as response:
                result = json.load(response)
            if result.get("error") or any(r.get("status") != "OK" for r in result.get("result",[])):
                safe = json.dumps(result).replace(root_password,"[synthetic credential]").replace(db_password,"[synthetic credential]")
                raise RuntimeError("synthetic RPC failed: " + safe)
            return result

        # DEFINE USER requires a string literal here, not a bound parameter.
        # JSON quoting safely encodes our generated synthetic password as a strand.
        query("DEFINE NAMESPACE IF NOT EXISTS fct; USE NS fct; DEFINE DATABASE IF NOT EXISTS analysis; USE DB analysis; DEFINE USER IF NOT EXISTS u17_synthetic_writer ON DATABASE PASSWORD " + json.dumps(db_password) + " ROLES OWNER;")
        result = query((root/"schema.surql").read_text(),database=True)
        save(root,"schema-applied.json",{"statement_count":len(result["result"]),"all_ok":True,"database":"fct/analysis","synthetic_identity":"u17_synthetic_writer"})
        env.update(ANALYSIS_SURREAL_URL=endpoint,ANALYSIS_SURREAL_NAMESPACE="fct",ANALYSIS_SURREAL_DATABASE="analysis",ANALYSIS_SURREAL_AUTH_LEVEL="database",ANALYSIS_SURREAL_USER_FILE=str(root/"db-user"),ANALYSIS_SURREAL_PASSWORD_FILE=str(root/"db-password"))
        phase("project")
        phase("cold")
        print("Real SurrealQL project and separate-process cold proof PASS")
    finally:
        if container:
            current = json.loads(command("docker","inspect",container))[0]
            if current["Config"]["Labels"].get("u17.proof") != NAME or current["Id"] == canonical["Id"]:
                raise RuntimeError("refusing lifecycle action on an unowned container")
            logs = subprocess.run(["docker","logs",container],capture_output=True,text=True)
            with (root/"server.log").open("x") as stream:
                stream.write((logs.stdout+logs.stderr).replace(root_password,"[synthetic credential]").replace(db_password,"[synthetic credential]"))
            command("docker","stop","--time=15",container)
            stopped = json.loads(command("docker","inspect",container))[0]
            save(root,"stopped-state.json",{"container_id":container,"status":stopped["State"]["Status"],"running":stopped["State"]["Running"],"mounts_retained":stopped["Mounts"],"network_retained":network,"deleted_resources":[]})


if __name__ == "__main__":
    main()
