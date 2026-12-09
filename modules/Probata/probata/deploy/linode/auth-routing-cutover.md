# Pending Logto-only public cutover

## Current authority

| Workload | Authoritative side | Other side |
| --- | --- | --- |
| Logto | OVH is live behind the existing public DNS and writes to source PostgreSQL 14 | Linode Logto is stopped. Its TLS and issuer checks passed again on the 17:36 Logto-only snapshot, which became historical when OVH resumed. |
| LiteLLM | Linode serves the existing private `svc:litellm` and writes to shared PostgreSQL 18 | OVH LiteLLM is stopped and its Tailscale advertisement is drained. OVH PostgreSQL 16 is retained for recovery. |
| OVH Platform API | The existing container still calls `http://100.72.169.40:4110/v1` | The active [temporary native OVH bridge](propria-litellm-ovh-bridge.service) forwards that tailnet-only address to the Linode-owned LiteLLM service over validated TLS. |

The paired 14:46 bundle and staged databases are retained for recovery. Treat the paired restore as completed and superseded. Replaying its LiteLLM archive would discard writes made on Linode after cutover. All remaining public work uses a **fresh Logto-only snapshot and restore**. Keep shared PostgreSQL and Linode LiteLLM running throughout.

Public Cloudflare DNS approval is pending. The earlier automatic review rejected the patch because it required an explicit user-authored instruction authorizing both public records. OVH was resumed while this approval is pending. Continue only after that approval and coordination with the ingress owner.

The 17:36 UTC Logto-only attempt also passed origin acceptance but was rejected by automatic public-DNS approval review. OVH resumed healthy and normal public discovery/admin checks passed. See the [fresh Logto-only receipt](../../../../../docs/receipts/2026-12-09-linode-logto-cutover.md). Obtain the exact public DNS approval before pausing source Logto again.

## Prepare while OVH Logto is live

1. Verify the two existing Linode TLS origin routes using the production hostnames off-DNS. Capture the live OVH issuer metadata and JWKS again and keep the public signing key set for comparison.
2. Make the reviewed scripts from this directory available on the VPS hosts. Use `coolify --context ionos` on the authenticated workstation. The context is under `%APPDATA%\coolify\config.json`; keep the token private.
3. Confirm Linode Logto is stopped, Linode LiteLLM is healthy, and the source PostgreSQL 14 container is healthy. Confirm the existing OVH Platform API still reaches the authenticated model list at its old endpoint through the bridge.

## Pause OVH Logto and take a fresh snapshot

Stop the Logto **application** within its existing OVH service. The PostgreSQL 14 sibling stays online.

```sh
coolify --context ionos service application stop otj5marmhwyfgwls7rnwq7n7 nwfoanuiytjz7qltvhpt3hdl
```

On OVH, export only `logto`. The exporter checks that the app is stopped and the database has no other client sessions. It writes and verifies a new private archive and role export, captures the relevant runtime config, and records source counts and checksums.

```sh
final_name="logto-final-$(date -u +%Y%m%dT%H%M%SZ)"
sudo bash /data/probata/deploy/linode/snapshot-auth-routing.sh "$final_name"
```

Pull the new directory over the existing Linode-to-OVH tailnet SSH connection. Verify the received `SHA256SUMS` manifest hash against the OVH receipt and run `sha256sum -c --quiet SHA256SUMS` in the private staging directory before publishing it. If the snapshot fails or the maintenance window expires, resume OVH Logto using the rollback steps below.

## Restore only Logto on Linode

Keep Linode LiteLLM and shared PostgreSQL running. Set `final_name` to the fresh Logto-only directory name. Confirm there are zero target `logto` client sessions, then retain the stale target Logto database under a unique name. Preserve its existing startup mount until any approved source config changes have been reviewed.

```sh
set -eu
umask 077
base=/data/probata/migration/linode-20261209
bundle="$base/$final_name"
case "$final_name" in logto-final-*) ;; *) exit 1 ;; esac
work=$(mktemp -d "$base/.logto-restore.XXXXXX")
scripts=/data/probata/deploy/linode
pg=probata-db-1rwrhnojdeu8fze8b724zeze
stamp=$(date -u +%Y%m%d_%H%M%S)
(cd "$bundle" && sha256sum -c --quiet SHA256SUMS)
python3 "$scripts/prepare-auth-roles.py" "$bundle" "$work/logto-roles-pg18.sql"
python3 "$scripts/prepare-auth-mounts.py" --logto-only "$bundle" "$work/mounts"
docker exec "$pg" psql -Xw -v ON_ERROR_STOP=1 -U propria_pg_admin -d postgres \
  -c "ALTER DATABASE logto RENAME TO logto_staged_$stamp"
docker exec -i "$pg" psql -Xw --single-transaction -v ON_ERROR_STOP=1 \
  -U propria_pg_admin -d postgres < "$work/logto-roles-pg18.sql" > "$work/roles.log" 2>&1
docker exec -i "$pg" pg_restore -w --exit-on-error --create \
  -U propria_pg_admin -d postgres < "$bundle/logto.dump" > "$work/logto.log" 2>&1
```

The role helper creates missing Logto roles and maps legacy grantors to the Linode bootstrap while preserving members and grant options. The archive restores database ownership and ACLs. Compare the regenerated Logto startup script with the current private mount using `cmp -s`. Apply an approved change only to the Logto script and retain its previous bytes and permissions.

Start **only Logto** within Linode's shared auth-routing service. Verify private discovery, source-matching JWKS, RLS for both tenant roles, and both TLS origins using the exact production hostnames.

```sh
coolify --context ionos service application start bpjfimuqjkqmjdutksizfwfu r72kbhwa664rmkjtiyktmelc
```

After acceptance, the ingress owner can apply the specifically approved public DNS changes to the existing issuer and admin records. Keep the original Host and forwarded HTTPS scheme, and the OAuth metadata rewrites. Verify normal public login entry, discovery and JWKS. Linode then becomes the only Logto writer. No LiteLLM data, advertisement, bridge or app lifecycle change is part of this cutover.

## Rollback and cleanup

Before Linode accepts public Logto writes, stop **only** target Logto and resume OVH Logto on its original PostgreSQL 14 database. Keep public DNS on OVH or restore the approved previous records. Leave Linode LiteLLM and the OVH bridge running.

```sh
coolify --context ionos service application stop bpjfimuqjkqmjdutksizfwfu r72kbhwa664rmkjtiyktmelc
coolify --context ionos service application start otj5marmhwyfgwls7rnwq7n7 nwfoanuiytjz7qltvhpt3hdl
```

After Linode has accepted public Logto writes, keep Linode Logto data authoritative and reconcile changes before resuming a writer elsewhere. The old OVH PostgreSQL 14 snapshot does not contain those writes.

LiteLLM has already accepted Linode writes. Recover private route failures against the Linode backend. If a later, separately authorized reverse migration moves LiteLLM data back, reconcile Linode writes first and stop `propria-litellm-ovh-bridge.service` before starting OVH LiteLLM on port 4110. Once the legacy caller moves or is retired, stop and disable the bridge, remove its exact `/etc/systemd/system/` unit file, reload systemd, and verify the legacy listener is gone.
