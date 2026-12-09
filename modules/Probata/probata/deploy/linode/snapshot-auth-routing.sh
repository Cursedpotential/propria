#!/usr/bin/env bash

# LiteLLM's authoritative database is on Linode. This exporter is Logto-only.
set -euo pipefail
umask 077

base=/data/probata/migration/linode-20261209
if [ "$#" -ne 1 ] || ! [[ "$1" =~ ^logto-final-[0-9]{8}T[0-9]{6}Z$ ]]; then
 printf 'Usage: bash snapshot-auth-routing.sh logto-final-YYYYMMDDTHHMMSSZ\n' >&2
 exit 1
fi
dest="$base/$1"
logapp=logto-otj5marmhwyfgwls7rnwq7n7
logdb=postgres-otj5marmhwyfgwls7rnwq7n7
install -d -m 0700 "$base"
if [ -e "$dest" ]; then
 printf 'Snapshot directory already exists: %s\n' "$dest" >&2
 exit 1
fi

require_logto_paused() {
 if [ "$(docker inspect --format '{{.State.Running}}' "$logapp")" != false ]; then
  printf 'The source Logto application must be stopped before export.\n' >&2
  return 1
 fi
}
require_logto_paused
session_query="SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND backend_type='client backend' AND pid<>pg_backend_pid()"
connections=$(docker exec "$logdb" sh -ceu 'exec psql -XwAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d logto -c "$1"' -- "$session_query")
if [ "$connections" != 0 ]; then
 printf 'Source Logto still has %s other client sessions.\n' "$connections" >&2
 exit 1
fi

stage=$(mktemp -d "$base/.logto-final.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
receipt="$stage/receipt.txt"
mkdir "$stage/config"
{
 printf 'Host: %s\n' "$(hostname)"
 printf 'Logto-only snapshot started UTC: %s\n' "$(date -u +%FT%TZ)"
 docker inspect --format 'Image {{.Name}}: {{.Config.Image}} {{.Image}}' "$logapp" "$logdb"
 printf 'The source Logto application was stopped and the database had zero other client sessions.\n'
} > "$receipt"

docker exec "$logdb" sh -ceu 'exec pg_dump -w --format=custom --create --quote-all-identifiers --username="$POSTGRES_USER" --dbname=logto' > "$stage/logto.dump"
docker exec "$logdb" sh -ceu 'exec pg_dumpall -w --roles-only --quote-all-identifiers --username="$POSTGRES_USER" --database=logto' > "$stage/logto-roles.sql"
docker exec -i "$logdb" pg_restore --list < "$stage/logto.dump" > "$stage/logto.toc"
docker exec -i "$logdb" pg_restore --file=/dev/null < "$stage/logto.dump"
docker inspect "$logapp" > "$stage/config/logto.container-inspect.json"
docker inspect "$logdb" > "$stage/config/logto-postgres.container-inspect.json"
for file in .env .coolify.logto.env docker-compose.yml; do
 install -D -m 0600 "/data/coolify/services/otj5marmhwyfgwls7rnwq7n7/$file" "$stage/config/logto/$file"
done
install -D -m 0600 /data/coolify/proxy/dynamic/propria-logto-oauth-metadata.yaml \
 "$stage/config/proxy/propria-logto-oauth-metadata.yaml"
docker exec -i "$logdb" sh -ceu 'exec psql -XwAt -v ON_ERROR_STOP=1 -F "|" -U "$POSTGRES_USER" -d logto' >> "$receipt" <<'SQL'
SELECT 'applications',count(*) FROM public.applications;
SELECT 'tenants',count(*) FROM public.tenants;
SELECT 'users',count(*) FROM public.users;
SELECT 'public-rls-policies',count(*) FROM pg_policies WHERE schemaname='public';
SQL
require_logto_paused
printf 'Verified Logto archive bytes: %s, TOC entries: %s, role definitions: %s\n' \
 "$(stat -c %s "$stage/logto.dump")" "$(grep -c '^[0-9].*;' "$stage/logto.toc")" \
 "$(grep -c '^CREATE ROLE ' "$stage/logto-roles.sql")" >> "$receipt"
printf 'Snapshot completed UTC: %s\n' "$(date -u +%FT%TZ)" >> "$receipt"
(cd "$stage" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum -c --quiet SHA256SUMS)
mv -T "$stage" "$dest"
trap - EXIT
printf 'Backup directory: %s\n' "$dest"
cat "$dest/receipt.txt"
sha256sum "$dest/SHA256SUMS"
