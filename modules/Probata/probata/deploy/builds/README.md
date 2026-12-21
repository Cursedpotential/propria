# Building Propria without compiling on the runtime host

Read [the deployment record](../../../../../docs/planning/2026-12-16-build-and-worker-memory.md) and inspect the current Coolify queues and UTC build times first. The dedicated Intel builder is `hetzner-x86`. On December 21 it compiled the Workbench bundle twice. The old `hetzner-ts` builder was retired after its cache and settings were transferred to Intel. Use the Intel host for both compilation and artifact delivery so the lock and archive refer to the same machine. The existing Linode Docker daemon assembles the final image from its private base, runtime Python sources and the verified compiler output. Only tracked compiler inputs travel to Hetzner. Nothing here requires a registry, a chat transcript or a database dump.

### December 21 migration and rollback

Moved compilation to hetzner-x86. Verified two Workbench builds and the running Intel builder. The retired BuildKit cache and original settings are in ~/.cache/propria-build/control-archive/ on Intel. Sender, receiver and disk SHA-256 matched for propria-compile0-20261221.tar.zst. A full tar listing passed with both cache metadata files. Only after verification, removed the stopped propria-compile builder under the control build lock. Free bytes on hetzner-ts rose from 20,405,432,320 to 35,488,743,424. Usage fell from 74% to 54%. The separate live Intel cache was untouched. To recover the older cache, use control-builder.json to recreate the stopped builder with the recorded options and restore the archive to its empty state volume with ownership, ACLs and xattrs preserved. Do not unpack over a running builder.

### Operator setup

Use an up-to-date Git client with Python 3, SSH and existing authorized host aliases. Keep SSH keys outside the tree. On Windows use PowerShell. Set BUILD_HOST to the Hetzner alias and RUNTIME_HOST to the Linode alias in the environment. The optional BUILD_HOST_KEY and RUNTIME_HOST_KEY point to identity files. Resolve both hostnames before proceeding. Verify Coolify, identity and the database are healthy, the builder is the only compiler, both hosts have enough available memory and disk, and no competing release is in flight.

```powershell
$env:BUILD_HOST = 'hetzner-x86'
$env:BUILD_INSTANCE = 'propria-compile'
$env:BUILD_GO_MEMORY = '640MiB'
$env:BUILD_WEB_HEAP_MB = '1480'
$env:BUILD_MIN_FREE_MIB = '3000'
$env:BUILD_MIN_DISK_GIB = '16'
$env:RUNTIME_MIN_DISK_GIB = '8'
git fetch --no-tags origin main
$rev = git rev-parse origin/main
git ls-remote origin refs/heads/main
$script = 'modules/Probata/probata/deploy/builds/release.py'
python $script compile worker $rev
# Check exit code, archive hash and builder memory.events before delivery.
python $script deliver worker $rev
```

Run from repository root with the reviewed script from main. Use release.py from e1232108d or later. It reads the original Git blobs with cat-file. A Windows checkout or git archive can convert line endings and invalidate the manifest. A stale checkout can pipe the exact script from `git show "origin/main:$script"` to `python - compile worker $rev` or `python - deliver worker $rev`. Repeat with `api` for Workbench and SBV. Use the full SHA printed by Git. A single remote lock prevents simultaneous worker and API compiles. Exit 75 means another owner holds the lock. Do not bypass the lock. Recheck host health before and after each build. Stop if the builder's OOM counters increase.

For a machine restart use `docker buildx inspect propria-compile --bootstrap` on the builder and verify its limits. The initial setup used the following command on Hetzner. Recreate only if the named builder is missing.

```sh
set -eu
name=propria-compile
d="$HOME/.cache/propria-build"
umask 077
mkdir -p "$d"
if ! docker buildx inspect "$name" >/dev/null 2>&1; then
 printf '%s\n' '[worker.oci]' '  max-parallelism = 1' '  gc = true' '  reservedSpace = "2GB"' '  maxUsedSpace = "14GB"' '  minFreeSpace = "15GB"' > "$d/buildkitd.toml"
 docker buildx create --name "$name" --driver docker-container --driver-opt memory=2g,memory-swap=2g,cpu-quota=150000,cpu-period=100000,restart-policy=no --buildkitd-config "$d/buildkitd.toml" --bootstrap
else docker buildx inspect "$name" --bootstrap | head -12; fi
docker inspect --format '{{.Name}} {{.State.Status}} memory={{.HostConfig.Memory}} quota={{.HostConfig.CpuQuota}}' "buildx_buildkit_${name}0"
docker exec "buildx_buildkit_${name}0" sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max; grep parallelism /etc/buildkit/buildkitd.toml'
```

### Release and rollback

1. Record both running image IDs and deployment IDs. Keep the old runtime image under a unique rollback tag. Verify the delivered archive digest, loaded image ID and revision label. Both hosts use private files under `~/.cache/propria-build/`. Check the log or tar there after a lost SSH session. A partial file is never a receipt.
2. Set the existing worker app's build variable `PROFFER_WORKER_COMPILED_IMAGE` or the API app's `PLATFORM_API_COMPILED_IMAGE` to the exact printed tag through Coolify. Enable **both build time and runtime** on this non-secret tag. Coolify interpolates the Compose build arguments again when it starts the service. Preserve base pins, mounts, secrets and other app settings. Confirm the exact tag and both flags by readback. Check main against the selected input revision for each path in inputs.json and the matching recipe. Changes to any compiled inputs require a fresh build and pin. A server-only change can use the same pin. A change to input scope also requires the matching Linode Dockerfile ignore file. The runtime build checks every path and byte, including removed and added files.
3. Deploy the existing Coolify app from main once. Verify the deployment SHA, runtime asset hashes, Temporal poller and the saved Workbench assessment with its exact source windows. Release the other component separately. The script deliberately cannot approve case data or deploy services.
4. On a pre-cutover failure leave the old service in place. For a runtime regression restore the last checked runtime image through that same Coolify application, or restore the matching source revision and previous build pin together. Check pollers, saved data and other services again. Do not discard rollback images or retry a review action.
