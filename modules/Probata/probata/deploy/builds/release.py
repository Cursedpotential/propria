"""Run with Python 3 on a Git client. Only the two SSH hosts build or store outputs."""
import argparse
import json
import tarfile
import os
from pathlib import Path
import re
import shlex
import subprocess as sp

ROOT = "modules/Probata/probata/"
BUILD = ROOT + "deploy/builds/"


def ssh(name):
    host = os.environ[name]
    if not re.fullmatch(r"[A-Za-z0-9_@.:-]+", host) or host.startswith("-"):
        raise ValueError("Use a configured SSH alias")
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=12", "-o", "ServerAliveInterval=30"]
    if os.environ.get(name + "_KEY"):
        cmd.extend(["-i", os.environ[name + "_KEY"]])
    return cmd + [host]


def git(*args):
    return sp.check_output(["git", *args]).decode().strip()


def stream_blobs(rev, paths, destination):
    """Read Git blobs directly. Archive checkout filters can rewrite bytes on Windows."""
    listing = sp.check_output(["git", "ls-tree", "-rz", rev, "--", *paths])
    with sp.Popen(["git", "cat-file", "--batch"], stdin=sp.PIPE, stdout=sp.PIPE) as git_files:
        with tarfile.open(fileobj=destination, mode="w|gz") as archive:
            for row in listing.rstrip(b"\0").split(b"\0"):
                header, filename = row.split(b"\t", 1)
                mode, kind, oid = header.split()
                name = filename.decode("utf-8")
                base = Path(name).name.lower()
                if kind != b"blob" or mode not in (b"100644", b"100755") or base.startswith(".env") or base.endswith((".key", ".pem", ".p12", ".env")):
                    raise ValueError("Unexpected input " + name)
                git_files.stdin.write(oid + b"\n")
                git_files.stdin.flush()
                returned, obj_type, size = git_files.stdout.readline().split()
                if returned != oid or obj_type != kind:
                    raise ValueError("Unexpected Git object")
                info = tarfile.TarInfo(name)
                info.mode = int(mode, 8) & 0o777
                info.size = int(size)
                archive.addfile(info, git_files.stdout)
                if git_files.stdout.read(1) != b"\n":
                    raise ValueError("Unexpected Git object boundary")
        git_files.stdin.close()
        if git_files.wait():
            raise RuntimeError("Git object stream failed")


def compile_image(component, rev, tag):
    recipe = BUILD + component + ".Dockerfile"
    paths = [ROOT + p for p in json.loads(git("show", rev + ":" + BUILD + "inputs.json"))[component]]
    if not paths or any(not p.startswith(ROOT + "modules/") or ".." in Path(p).parts for p in paths):
        raise ValueError("Compiler paths must stay under the module tree")
    if os.environ["BUILD_HOST"] == os.environ["RUNTIME_HOST"]:
        raise ValueError("Use separate compile and runtime hosts")
    build = ["docker", "buildx", "build", "--builder", os.environ["BUILD_INSTANCE"],
             "--platform", "linux/amd64", "--progress", "plain", "-f", recipe,
             "--build-arg", "BUILD_MEMORY=" + os.environ["BUILD_GO_MEMORY"],
             "--build-arg", "WEB_HEAP_MB=" + os.environ["BUILD_WEB_HEAP_MB"],
             "--label", "org.opencontainers.image.revision=" + rev,
             "--output", "type=docker,dest=" + component + "-" + rev + ".part",
             "-t", tag, "-"]
    stem = component + "-" + rev
    script = f"""set -eu
umask 077
mkdir -p ~/.cache/propria-build
cd ~/.cache/propria-build
exec 9>build.lock
flock -n 9 || exit 75
test "$(awk '/^MemAvailable:/ {{print $2}}' /proc/meminfo)" -ge {int(os.environ['BUILD_MIN_FREE_MIB']) * 1024}
test "$(df -Pk /var/lib/docker | tail -1 | awk '{{print $4}}')" -ge {int(os.environ['BUILD_MIN_DISK_GIB']) * 1048576}
{shlex.join(build)} > {stem}.log 2>&1 || {{ tail -12 {stem}.log; exit 1; }}
mv {stem}.part {stem}.tar
sha256sum {stem}.tar
"""
    with sp.Popen(ssh("BUILD_HOST") + [script], stdin=sp.PIPE) as builder:
        try:
            stream_blobs(rev, [*paths, recipe], builder.stdin)
        finally:
            builder.stdin.close()
        if builder.wait():
            raise RuntimeError("Remote build failed")


def deliver(component, rev, tag):
    """Check the archive at both ends before loading a uniquely tagged image."""
    base = component + "-" + rev
    remote = ssh("BUILD_HOST")
    runtime = ssh("RUNTIME_HOST")
    name = "~/.cache/propria-build/" + base + ".tar"
    digest = sp.check_output(remote + ["sha256sum " + name], text=True).split()[0]
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("missing digest")
    receive = f"""set -eu
umask 077
mkdir -p ~/.cache/propria-build
cd ~/.cache/propria-build
exec 9>receive.lock
flock -n 9 || exit 75
test "$(df -Pk /var/lib/docker | tail -1 | awk '{{print $4}}')" -ge {int(os.environ['RUNTIME_MIN_DISK_GIB']) * 1048576}
cat > {base}.part
echo '{digest}  {base}.part' | sha256sum -c -
if docker image inspect {tag} >/dev/null 2>&1; then
 echo "Existing tag. Check the previous receipt before resuming." >&2
 exit 1
fi
docker load --input {base}.part
test "$(docker image inspect {tag} -f '{{{{index .Config.Labels "org.opencontainers.image.revision"}}}}')" = '{rev}'
docker image inspect {tag} -f '{{{{.Id}}}}'
mv {base}.part {base}.tar
"""
    with sp.Popen(remote + ["cat " + name], stdout=sp.PIPE) as archive:
        sp.run(runtime + [receive], stdin=archive.stdout, check=True)
        if archive.wait():
            raise RuntimeError("Remote read failed")
    print("Archive SHA-256", digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("compile", "deliver"))
    parser.add_argument("component", choices=("worker", "api"))
    parser.add_argument("revision", help="full reviewed commit on main")
    command = parser.parse_args()
    rev = command.revision
    if not re.fullmatch("[0-9a-f]{40}", rev) or git("rev-parse", "--verify", rev + "^{commit}") != rev:
        parser.error("pass a verified full commit")
    git("merge-base", "--is-ancestor", rev, "origin/main")
    tag = f"propria-{command.component}-compiled:{rev}"
    function = compile_image if command.operation == "compile" else deliver
    function(command.component, rev, tag)
    print(tag)


if __name__ == "__main__":
    main()
