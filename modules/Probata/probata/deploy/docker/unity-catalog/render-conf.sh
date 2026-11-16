#!/bin/sh
# Byline: Claude Code · Opus 5.5 · 2026-11-09
# Writes the B2 settings into the host copy of Unity's server.properties
# (/data/unity-catalog/conf/server.properties, bind-mounted by deploy/unity-catalog.yaml).
# Reads /data/unity-catalog/secrets/b2.env (B2_S3_ACCESS_KEY_ID, B2_S3_SECRET_ACCESS_KEY,
# B2_REGION). Prints no secret values. Run on the Unity host as root, then restart the
# Coolify app so the server rereads the file.
# Unity OSS 0.7.0 has no endpoint property: clients set https://s3.us-west-004.backblazeb2.com.
set -eu
CONF=/data/unity-catalog/conf/server.properties
ENV=/data/unity-catalog/secrets/b2.env
[ -f "$CONF" ] && [ -f "$ENV" ] || { echo "missing $CONF or $ENV" >&2; exit 1; }
val() { sed -n "s/^$1=//p" "$ENV" | head -n1; }
set_prop() {  # key value
  if grep -q "^$1=" "$CONF"; then
    awk -v k="$1" -v v="$2" 'BEGIN{FS=OFS="="} $1==k {print k "=" v; next} {print}' "$CONF" > "$CONF.new"
  else
    cp "$CONF" "$CONF.new"; printf '%s=%s\n' "$1" "$2" >> "$CONF.new"
  fi
  mv "$CONF.new" "$CONF"
}
set_prop s3.bucketPath.0 s3://salem-data
set_prop s3.region.0 "$(val B2_REGION)"
set_prop s3.accessKey.0 "$(val B2_S3_ACCESS_KEY_ID)"
set_prop s3.secretKey.0 "$(val B2_S3_SECRET_ACCESS_KEY)"
set_prop storage-root.tables s3://salem-data/consignatio/casevault/containers
chown 100:101 "$CONF"; chmod 600 "$CONF"
grep -E '^(s3\.(bucketPath|region)\.0|storage-root\.tables)=' "$CONF"
echo "s3.accessKey.0 / s3.secretKey.0 set (values not printed)"
