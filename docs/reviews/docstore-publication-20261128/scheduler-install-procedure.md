# Install the existing Docstore publication schedule

Status: reviewed procedure prepared for the root release owner. This document does not record an installation. Run it only after the ordinary publication has a verified receipt and its worker has completed.

The installer uses the committed scheduler from `3564acf5b5ec81f216ecc2754ca844ed1da79a82`, verifies the reviewed SHA-256, preserves private backups, installs mode `0755`, and replaces only the exact existing daily entry. It preserves all other root crontab bytes. If the exact new line is already present, it is retained; duplicates or unexpected active uses of the entry point cause an abort.

The one approved entry is:

```cron
*/5 * * * * DOCSTORE_GIT_REPOSITORY=/data/probata/volumes/docstore-worker/git-source-cache.git /data/probata/bin/docstore-nightly.sh
```

Run the following Python as root on the existing VPS. Git reads committed objects only; the existing purpose-specific SSH key stays on the host. The script creates no checkout, branch, extra cron entry or service.

Use an exclusive writer window for the root crontab and this script. The two locks coordinate the publisher and worker; other root editors do not necessarily honor them. The read/check/write sequence is optimistic, not an atomic compare-and-swap. If an unrelated concurrent edit is detected, preserve the resulting matching installation and reconcile it explicitly from the private backup.

```python
import datetime, fcntl, hashlib, json, os, stat, subprocess, tempfile, uuid
from pathlib import Path

STATE = Path("/data/probata/volumes/docstore-worker")
CACHE = STATE / "git-source-cache.git"
TARGET = Path("/data/probata/bin/docstore-nightly.sh")
COMMIT = "3564acf5b5ec81f216ecc2754ca844ed1da79a82"
REPO_PATH = "modules/Probata/probata/deploy/docstore-nightly.sh"
EXPECTED_SHA = "174aba33cd977c97846e28938af4d178e1c6336acc382249737c1f9117476d08"
OLD = b"15 8 * * * /data/probata/bin/docstore-nightly.sh"
NEW = b"*/5 * * * * DOCSTORE_GIT_REPOSITORY=/data/probata/volumes/docstore-worker/git-source-cache.git /data/probata/bin/docstore-nightly.sh"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_cron():
    result = subprocess.run(["crontab", "-l"], capture_output=True)
    if result.returncode:
        raise RuntimeError("Expected existing root crontab could not be read")
    return result.stdout

def install_cron(data):
    result = subprocess.run(["crontab", "-"], input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError("Root crontab installation failed")

def replace_script(data, mode, uid, gid):
    fd, temporary = tempfile.mkstemp(prefix=".docstore-nightly-", dir=TARGET.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.fchmod(handle.fileno(), mode)
            os.fchown(handle.fileno(), uid, gid)
        os.replace(temporary, TARGET)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

if os.geteuid() != 0:
    raise RuntimeError("Run this installation as root")
os.umask(0o077)
if not STATE.is_dir() or not TARGET.is_file() or TARGET.is_symlink():
    raise RuntimeError("Expected state directory and regular existing entry point required")

# Keep both the schedule and worker idle while their entry point is installed.
locks = []
for name in ("source-publisher-schedule.lock", "sync.lock"):
    handle = (STATE / name).open("a+")
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    locks.append(handle)

publication = json.loads((STATE / "publications/latest.json").read_bytes())
worker = json.loads((STATE / "latest-run.json").read_bytes())
pending = STATE / "pending-enrichment.json"
if (publication.get("state") != "verified"
        or worker.get("sync") != "execution_finished"
        or worker.get("cdc_verified") is not True
        or (pending.exists() and json.loads(pending.read_bytes()))):
    raise RuntimeError("Ordinary publication must finish and verify before schedule installation")

git_env = dict(os.environ)
git_env["GIT_SSH_COMMAND"] = (
    "ssh -i /data/probata/secrets/docstore-git/id_ed25519 "
    "-o IdentitiesOnly=yes -o BatchMode=yes "
    "-o StrictHostKeyChecking=yes -o ConnectTimeout=15"
)
def git(*args):
    return subprocess.check_output(["git", "-C", str(CACHE), *args], env=git_env)
if git("rev-parse", "--is-bare-repository").strip() != b"true":
    raise RuntimeError("Expected approved bare source cache")
if git("remote", "get-url", "origin").strip() != b"git@github.com:Cursedpotential/propria.git":
    raise RuntimeError("Unexpected source repository")
source = git("show", COMMIT + ":" + REPO_PATH)
if sha(source) != EXPECTED_SHA:
    raise RuntimeError("Committed scheduler hash does not match reviewed source")

before_cron = read_cron()
lines = before_cron.splitlines(keepends=True)
active = [line.rstrip(b"\r\n") for line in lines
          if not line.lstrip().startswith(b"#") and b"/data/probata/bin/docstore-nightly.sh" in line]
if active not in ([OLD], [NEW]):
    raise RuntimeError("Expected exactly the known old entry or the already-installed new entry")
after_cron = b"".join(
    NEW + (b"\r\n" if line.endswith(b"\r\n") else b"\n" if line.endswith(b"\n") else b"")
    if line.rstrip(b"\r\n") == OLD else line
    for line in lines
)
def others(data):
    return b"".join(line for line in data.splitlines(keepends=True)
                    if line.rstrip(b"\r\n") not in (OLD, NEW))
if others(before_cron) != others(after_cron):
    raise RuntimeError("Unrelated crontab content would change")

before_script = TARGET.read_bytes()
before_stat = TARGET.stat()
already_installed = (
    before_script == source and stat.S_IMODE(before_stat.st_mode) == 0o755
    and before_stat.st_uid == 0 and before_stat.st_gid == 0
    and before_cron == after_cron
)
if already_installed:
    print(json.dumps({"state": "already_installed", "script_sha256": EXPECTED_SHA,
                      "mode": "0755", "active_entry_count": 1,
                      "other_entries_sha256": sha(others(before_cron))}))
    raise SystemExit(0)

backup_root = STATE / "scheduler-install-backups"
backup_root.mkdir(mode=0o700, exist_ok=True)
os.chmod(backup_root, 0o700)
stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
backup = backup_root / (stamp + "-" + uuid.uuid4().hex[:8])
backup.mkdir(mode=0o700)
for name, data in (("docstore-nightly.sh.before", before_script),
                   ("root-crontab.before", before_cron),
                   ("root-crontab.after", after_cron)):
    (backup / name).write_bytes(data)
    os.chmod(backup / name, 0o600)
metadata = {"source_commit": COMMIT, "script_before_sha256": sha(before_script),
            "script_before_mode": oct(stat.S_IMODE(before_stat.st_mode)),
            "script_before_uid": before_stat.st_uid, "script_before_gid": before_stat.st_gid,
            "crontab_before_sha256": sha(before_cron),
            "crontab_after_sha256": sha(after_cron),
            "other_entries_sha256": sha(others(before_cron))}
(backup / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")

try:
    if read_cron() != before_cron:
        raise RuntimeError("Crontab changed concurrently; installation aborted")
    replace_script(source, 0o755, 0, 0)
    if read_cron() != before_cron:
        raise RuntimeError("Crontab changed concurrently; installation aborted")
    if after_cron != before_cron:
        install_cron(after_cron)
    if read_cron() != after_cron or sha(TARGET.read_bytes()) != EXPECTED_SHA:
        raise RuntimeError("Installation readback did not match")
    final_stat = TARGET.stat()
    if stat.S_IMODE(final_stat.st_mode) != 0o755 or final_stat.st_uid or final_stat.st_gid:
        raise RuntimeError("Installed script ownership or mode did not match")
except Exception as failure:
    # Revert only our exact crontab write. Preserve any concurrent third-party edit.
    current_cron = read_cron()
    if current_cron == after_cron and current_cron != before_cron:
        install_cron(before_cron)
        current_cron = read_cron()
    if current_cron == before_cron:
        if TARGET.read_bytes() == source:
            replace_script(before_script, stat.S_IMODE(before_stat.st_mode),
                           before_stat.st_uid, before_stat.st_gid)
            rollback_state = "rolled_back_to_verified_before_state"
        else:
            rollback_state = "concurrent_script_edit_preserved_reconciliation_required"
    else:
        # The new cron line may still be present alongside the other writer's
        # edit. Keep its installed script; never pair that line with the old job.
        rollback_state = "concurrent_crontab_edit_preserved_installation_retained_reconciliation_required"
    (backup / "failure.json").write_text(json.dumps({
        "error_type": type(failure).__name__, "rollback_state": rollback_state,
        "crontab_sha256": sha(current_cron), "script_sha256": sha(TARGET.read_bytes())
    }, indent=2) + "\n")
    raise RuntimeError("Scheduler installation failed: " + rollback_state) from failure

receipt = {**metadata, "state": "installed", "script_sha256": EXPECTED_SHA,
           "mode": "0755", "owner": "root:root", "active_entry_count": 1,
           "other_entries_preserved": True, "private_backup": str(backup)}
(backup / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt))
```

## Acceptance and private backups

The installer checks exact bytes, root ownership, mode and the single cron entry. Its private backup directory holds the prior script, original complete crontab and proposed complete crontab. Keep those backup contents on the host; only their digests and the bounded installation receipt belong in the Git-safe operational evidence.

After installation, let cron produce the next event. First observe the verified unchanged-commit skip. Then publish the final reviewed evidence commit and let the same cron entry ingest that new commit. Record the scheduled publication ID, exact worker run, source attribution and retrieval readback. A manually triggered publisher is not evidence of scheduled activity.

If any step fails, preserve the failed receipt and diagnose the exact error. Do not add a second cron job or reset tracking. The installer has not been executed as part of this preparation.

