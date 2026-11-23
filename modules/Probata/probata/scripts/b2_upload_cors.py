#!/usr/bin/env python3
"""Add the Workbench upload CORS rule to the salem-data bucket, keeping every other rule; dry run by default.

Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload). Matt, 2026-11-23 10:03: "I also need an upload button.
That will handle large file and directories and zips"; the plan he approved (10:24): the browser uploads straight to
B2 in parts, with a B2 CORS rule for the Workbench origin.

The browser only PUTs parts to presigned UploadPart URLs (the Platform API makes every other S3 call server side), so
the rule allows one operation, ``s3_put``, from one origin, lets the browser send ``content-type`` and read the ``ETag``
response header (CompleteMultipartUpload needs each part's ETag). This script uses B2's native ``b2_update_bucket``,
where ``s3_put`` is the operation name for the S3 PUT (B2 also offers S3 PutBucketCors, but rules set natively are not
returned by GetBucketCors and cannot be changed through S3, so one route is used). The script treats ``corsRules`` as
replacing the bucket's whole list (B2 documents that wording for lifecycle rules and bucket info, not for CORS; the
safe assumption): it reads the current rules, replaces only the rule with this name, keeps the rest, and writes with
``ifRevisionMatches`` so a concurrent change is refused instead of overwritten. The dry run prints both lists; check
``new_cors_rules`` against the bucket's existing rules before ``--apply``.

Run it on a server that holds the key (never on the desktop):

    python3 scripts/b2_upload_cors.py                      # dry run: the key's permissions, current and new rules
    python3 scripts/b2_upload_cors.py --apply              # write the merged rules

Credentials: ``--credentials PATH`` or ``OBJECT_STORES_JSON``'s ``b2`` path (the Platform API's
``/run/secrets/casebible-b2.json``: ``access_key_id`` is the B2 application key ID, ``secret_access_key`` the key).
No secret, token or signed URL is ever printed. The dry run also answers whether this key may write under
``uploads/`` (``writeFiles`` and a name prefix that covers it) and whether it may change the bucket
(``writeBuckets``, which ``--apply`` needs). Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

BUCKET = "salem-data"
UPLOAD_PREFIX = "uploads/"
AUTHORIZE = "https://api.backblazeb2.com/b2api/v3/b2_authorize_account"
RULE = {
    "corsRuleName": "propria-workbench-upload",
    "allowedOrigins": ["https://workbench.tilapia-skilift.ts.net"],
    "allowedOperations": ["s3_put"],
    "allowedHeaders": ["content-type"],
    "exposeHeaders": ["ETag"],
    "maxAgeSeconds": 3600,
}


def credentials(path: str | None) -> tuple[str, str]:
    """The B2 application key ID and key from the credential document (field names as the Platform API reads them)."""
    if not path:
        stores = json.loads(os.environ.get("OBJECT_STORES_JSON") or "{}")
        path = stores.get("b2")
    if not path:
        sys.exit("No credential file: pass --credentials or set OBJECT_STORES_JSON with a b2 path")
    with open(path, encoding="utf-8") as handle:
        document = json.load(handle)
    try:
        return str(document["access_key_id"]).strip(), str(document["secret_access_key"]).strip()
    except KeyError:
        sys.exit(f"{path} has no access_key_id / secret_access_key")


def call(url: str, *, token: str | None = None, basic: tuple[str, str] | None = None, body: dict | None = None) -> dict:
    """One B2 native API call; errors exit with B2's code and message (never the request headers)."""
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"),
                                     method="GET" if body is None else "POST")
    if basic:
        request.add_header("Authorization", "Basic " + base64.b64encode(":".join(basic).encode()).decode())
    if token:
        request.add_header("Authorization", token)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        try:
            detail = "{code}: {message}".format(**json.loads(detail))
        except (ValueError, KeyError):
            pass
        sys.exit(f"B2 answered {error.code} for {url.rsplit('/', 1)[-1]}: {detail}")


def merged(current: list[dict]) -> list[dict]:
    """The bucket's rules with RULE added or replaced by name; every other rule kept in order. Pure."""
    kept = [rule for rule in current if rule.get("corsRuleName") != RULE["corsRuleName"]]
    return kept + [RULE]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--credentials", help="B2 credential JSON (default: OBJECT_STORES_JSON's b2 path)")
    parser.add_argument("--apply", action="store_true", help="write the merged rules (default: dry run)")
    args = parser.parse_args(argv)

    auth = call(AUTHORIZE, basic=credentials(args.credentials))
    storage = (auth.get("apiInfo") or {}).get("storageApi") or {}
    # v3 puts the key's restrictions on storageApi itself (capabilities, bucketName, namePrefix); older answers nest
    # them under "allowed" with a "buckets" list.
    allowed = storage.get("allowed") or storage
    capabilities = sorted(allowed.get("capabilities") or [])
    buckets = ([b.get("name") for b in allowed.get("buckets") or []]
               or ([allowed["bucketName"]] if allowed.get("bucketName") else None))
    prefix = allowed.get("namePrefix")
    can_write_uploads = ("writeFiles" in capabilities and (buckets is None or BUCKET in buckets)
                         and (not prefix or UPLOAD_PREFIX.startswith(prefix)))
    print(json.dumps({"key": {"capabilities": capabilities, "buckets": buckets or "all", "name_prefix": prefix},
                      "can_write_uploads": can_write_uploads,
                      "can_update_bucket_cors": "writeBuckets" in capabilities}, indent=2))

    listed = call(storage["apiUrl"] + "/b2api/v3/b2_list_buckets", token=auth["authorizationToken"],
                  body={"accountId": auth["accountId"], "bucketName": BUCKET})
    found = [b for b in listed.get("buckets") or [] if b.get("bucketName") == BUCKET]
    if not found:
        sys.exit(f"Bucket {BUCKET} is not visible to this key")
    bucket = found[0]
    rules = merged(bucket.get("corsRules") or [])
    print(json.dumps({"bucket": BUCKET, "revision": bucket.get("revision"),
                      "current_cors_rules": bucket.get("corsRules") or [], "new_cors_rules": rules}, indent=2))
    if not args.apply:
        print("Dry run: nothing was changed. Re-run with --apply to write new_cors_rules.")
        return 0
    if "writeBuckets" not in capabilities:
        sys.exit("This key lacks writeBuckets; b2_update_bucket would be refused. Use a key with writeBuckets.")
    updated = call(storage["apiUrl"] + "/b2api/v3/b2_update_bucket", token=auth["authorizationToken"],
                   body={"accountId": auth["accountId"], "bucketId": bucket["bucketId"], "corsRules": rules,
                         "ifRevisionMatches": bucket["revision"]})
    print(json.dumps({"bucket": BUCKET, "revision": updated.get("revision"),
                      "cors_rules": updated.get("corsRules")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
