#!/usr/bin/env python3
"""Load retained whole-bucket observations and explicit completion receipts into the existing catalog.

Inputs: provider, bucket, rclone JSON array, optional command receipt and artifact directory.
Outputs: retained TSV/SQL/load receipt and catalog generation readback. Effects: additive catalog
rows and receipt-governed current views; no payload changes or artifact deletion. Choose for
inventory loading, never for registry classification, source integrity, or evidence promotion.
Byline: Codex GPT-6, 2026-10-06; replaces the October 2 line-oriented loader.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

DDL = r"""
\set ON_ERROR_STOP 1
SET statement_timeout='20min';
SET lock_timeout='30s';
BEGIN;
SELECT pg_advisory_xact_lock(81020261006);
CREATE TABLE IF NOT EXISTS si.si_bucket_objects (
 provider text NOT NULL, bucket text NOT NULL, key text NOT NULL, size bigint NOT NULL,
 sha1 text, md5 text, modtime timestamptz, listed_at timestamptz NOT NULL,object_version_id text,
 PRIMARY KEY(provider,bucket,listed_at,key));
DO $version$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('si.si_bucket_objects')
               AND attname='object_version_id' AND NOT attisdropped) THEN
  ALTER TABLE si.si_bucket_objects ADD COLUMN object_version_id text;
 END IF;
END $version$;
CREATE TABLE IF NOT EXISTS si.si_bucket_listing_receipts (
 provider text NOT NULL, bucket text NOT NULL, listed_at timestamptz NOT NULL,
 generation_id text NOT NULL UNIQUE, status text NOT NULL
 CHECK(status IN ('complete','empty','partial','failed','legacy_unverified')),
 scope text NOT NULL, object_count bigint NOT NULL, object_bytes numeric NOT NULL,
 raw_sha256 text, raw_bytes bigint, receipt jsonb NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(provider,bucket,listed_at));
-- Restored snapshots retain values; establish the published default needed for new receipts.
ALTER TABLE si.si_bucket_listing_receipts ALTER COLUMN recorded_at SET DEFAULT now();
COMMENT ON TABLE si.si_bucket_listing_receipts IS
 'Listing command and validation receipts; complete/empty whole_bucket generations alone supersede verified inventory. Historical rows remain legacy_unverified. Byline Codex 2026-10-06.';
INSERT INTO si.si_bucket_listing_receipts
 (provider,bucket,listed_at,generation_id,status,scope,object_count,object_bytes,receipt)
 SELECT provider,bucket,listed_at,'legacy:'||provider||':'||bucket||':'||listed_at::text,
 'legacy_unverified','whole_bucket',count(*),coalesce(sum(size),0),
 jsonb_build_object('status','legacy_unverified','reason','No verified completion receipt; timestamp is not completeness evidence','byline','Codex GPT-6 2026-10-06')
 FROM si.si_bucket_objects o WHERE NOT EXISTS
 (SELECT 1 FROM si.si_bucket_listing_receipts r WHERE r.provider=o.provider AND r.bucket=o.bucket AND r.listed_at=o.listed_at)
 GROUP BY provider,bucket,listed_at ON CONFLICT DO NOTHING;
DO $bootstrap$ BEGIN
IF to_regclass('si.si_bucket_inventory_current_receipts') IS NULL THEN
EXECUTE $view$ CREATE OR REPLACE VIEW si.si_bucket_inventory_current_receipts AS
 SELECT DISTINCT ON(provider,bucket) * FROM si.si_bucket_listing_receipts
 WHERE scope='whole_bucket' AND status IN ('complete','empty','legacy_unverified')
 ORDER BY provider,bucket,(status IN ('complete','empty')) DESC,listed_at DESC $view$;
EXECUTE $view$ CREATE OR REPLACE VIEW si.si_bucket_objects_current AS
 SELECT o.* FROM si.si_bucket_objects o JOIN si.si_bucket_inventory_current_receipts r
 USING(provider,bucket,listed_at) $view$;
COMMENT ON VIEW si.si_bucket_objects_current IS
 'Newest complete or verified-empty whole-bucket receipt; legacy_unverified fallback only until a verified generation exists. Failed/partial never supersede. See bucket_inventory_current_receipts for empty scopes and provenance.';
END IF;
IF NOT EXISTS(SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('si.si_bucket_objects_current')
              AND attname='object_version_id' AND NOT attisdropped) THEN
EXECUTE $view$ CREATE OR REPLACE VIEW si.si_bucket_objects_current AS
 SELECT o.* FROM si.si_bucket_objects o JOIN si.si_bucket_inventory_current_receipts r
 USING(provider,bucket,listed_at) $view$;
END IF;
END $bootstrap$;
"""


def literal(value: str) -> str:
    """Quote a SQL literal; input text, output quoted text, no effects; use for generated receipt SQL."""
    return "'" + value.replace("'", "''") + "'"


def pg_text(value: str) -> str:
    """Escape COPY text; input Unicode, output escaped text, no effects; choose for object keys."""
    return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def digest(path: Path) -> tuple[str, int]:
    """Hash retained bytes; input path, output SHA256/length, read-only; choose for raw-listing identity."""
    h, length = hashlib.sha256(), 0
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
            length += len(chunk)
    return h.hexdigest(), length


def json_array(path: Path):
    """Validate a complete JSON array incrementally; input path, output objects, read-only; reject truncation/trailing junk."""
    def unique_object(pairs):
        """Reject duplicate JSON fields; input field pairs, output map, no effects; choose strict listing decoding."""
        result = {}
        for key,value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON field')
            result[key] = value
        return result

    def reject_constant(value):
        """Reject nonstandard numeric constants; input token, raises validation failure, no effects; choose strict JSON."""
        raise ValueError('Nonstandard JSON constant: '+value)

    decoder = json.JSONDecoder(object_pairs_hook=unique_object,parse_constant=reject_constant)
    with path.open(encoding='utf-8-sig') as stream:
        buf, eof = '', False

        def refill():
            """Read another bounded chunk; input stream closure, output EOF state, advances stream; parser-only helper."""
            nonlocal buf, eof
            chunk = stream.read(65536)
            eof = not chunk
            buf += chunk

        def whitespace():
            """Consume array whitespace; input buffer closure, output stripped buffer, reads chunks; parser-only helper."""
            nonlocal buf
            while True:
                buf = buf.lstrip()
                if buf or eof:
                    return
                refill()

        whitespace()
        if not buf.startswith('['):
            raise ValueError('Listing must be a JSON array')
        buf = buf[1:]
        whitespace()
        if not buf.startswith(']'):
            while True:
                while True:
                    try:
                        obj, end = decoder.raw_decode(buf)
                        break
                    except json.JSONDecodeError:
                        if eof:
                            raise ValueError('Malformed or truncated listing') from None
                        if len(buf) > 16 * 1024 * 1024:
                            raise ValueError('Object exceeds bounded JSON parser limit')
                        refill()
                yield obj
                buf = buf[end:]
                whitespace()
                if buf.startswith(']'):
                    break
                if not buf.startswith(','):
                    raise ValueError('Missing JSON array separator')
                buf = buf[1:]
                whitespace()
                if buf.startswith(']'):
                    raise ValueError('Trailing JSON comma')
        buf = buf[1:]
        whitespace()
        if buf:
            raise ValueError('Trailing content after listing')


def prepare(provider: str, bucket: str, listing: Path, command: dict | None, work: Path) -> dict:
    """Validate a listing and retain load artifacts; inputs scope/paths/command receipt, output receipt, writes derived artifacts only."""
    work.mkdir(parents=True, exist_ok=True)
    raw_hash, raw_bytes = digest(listing)
    count, size, error, version_ids = 0, 0, None, 0
    seen = set()
    try:
        with (work / 'objects.tsv').open('x', encoding='utf-8', newline='\n') as out:
            for obj in json_array(listing):
                if not isinstance(obj, dict) or not isinstance(obj.get('Path'), str) or not obj['Path'] or '\x00' in obj['Path']:
                    raise ValueError('Missing/invalid object path')
                if obj.get('IsDir', False) or type(obj.get('Size')) is not int or not 0 <= obj['Size'] <= 9223372036854775807:
                    raise ValueError('Not a files-only listing with nonnegative sizes')
                if obj['Path'] in seen:
                    raise ValueError('Duplicate object key in listing')
                seen.add(obj['Path'])
                hashes = obj.get('Hashes') or {}
                if not isinstance(hashes, dict):
                    raise ValueError('Invalid hash map')
                if any(not isinstance(value,str) and value is not None for value in hashes.values()):
                    raise ValueError('Invalid hash value type')
                hashes = {name.lower().replace('-',''):value for name,value in hashes.items()}
                values = [obj['Path'], str(obj['Size'])]
                for name, length in [('sha1', 40), ('md5', 32)]:
                    value = hashes.get(name) or ''
                    if value and (not isinstance(value, str) or not re.fullmatch('[a-fA-F0-9]{' + str(length) + '}', value)):
                        raise ValueError('Invalid provider hash')
                    values.append(value.lower())
                modtime = obj.get('ModTime') or ''
                if not isinstance(modtime, str):
                    raise ValueError('Invalid modification time')
                if modtime:
                    dt.datetime.fromisoformat(modtime.replace('Z', '+00:00'))
                values.append(modtime)
                version_id=obj.get('ID')
                if version_id is not None and (not isinstance(version_id,str) or '\x00' in version_id or len(version_id)>4096):
                    raise ValueError('Invalid provider object version ID')
                version_id=version_id or ''
                values.append(version_id)
                version_ids += bool(version_id)
                out.write('\t'.join(pg_text(v) for v in values) + '\n')
                count += 1
                size += obj['Size']
    except (ValueError, UnicodeError, TypeError, AttributeError) as exc:
        error = str(exc)
    status = 'legacy_unverified'
    if command:
        required = ('command', 'started_at', 'ended_at', 'exit_code', 'scope', 'provider', 'bucket', 'raw_sha256', 'raw_bytes')
        valid = all(k in command for k in required)
        valid = valid and command['provider'] == provider and command['bucket'] == bucket
        valid = valid and command['scope'] == 'whole_bucket' and command['raw_sha256'] == raw_hash and command['raw_bytes'] == raw_bytes
        argv = command.get('command', [])
        # Preserve the actual audited argv: the protected config flag and recursive
        # synonym do not narrow scope. Only explicit whole-bucket remote aliases pass.
        rest = list(argv) if isinstance(argv, list) else []
        valid = valid and bool(rest) and rest.pop(0) == 'rclone'
        if rest[:1] == ['--config']:
            rest.pop(0)
            valid = valid and bool(rest) and rest.pop(0).startswith('/')
        valid = valid and bool(rest) and rest.pop(0) == 'lsjson'
        remotes = ('b2native-full', 'b2') if provider == 'b2' else ('r2',)
        targets = {remote + ':' + bucket for remote in remotes}
        valid = valid and any(flag in rest for flag in ('-R', '--recursive'))
        valid = valid and all(flag in rest for flag in ['--files-only', '--hash'])
        valid = valid and sum(token in targets for token in rest) == 1
        allowed_flags = {'-R','--recursive','--files-only','--hash','--fast-list','--no-mimetype','--no-modtime'}
        value_flags = {'--contimeout','--timeout','--retries','--low-level-retries'}
        while rest:
            token = rest.pop(0)
            if token in value_flags:
                if not rest or not re.fullmatch('[0-9]+[smh]?',rest.pop(0)):
                    valid = False
            elif token not in allowed_flags and token not in targets:
                valid = False  # A filtered/prefix/unknown command cannot certify a whole bucket.
        try:
            start = dt.datetime.fromisoformat(command['started_at'].replace('Z', '+00:00'))
            end = dt.datetime.fromisoformat(command['ended_at'].replace('Z', '+00:00'))
            valid = valid and start.tzinfo is not None and end >= start and type(command['exit_code']) is int
        except (KeyError, ValueError, TypeError):
            valid = False
        if not valid:
            error = 'Command receipt scope, time, command or raw identity validation failed'
        status = ('empty' if count == 0 else 'complete') if valid and command['exit_code'] == 0 else ('partial' if count else 'failed')
    if error:
        status = 'failed'
    listed_at = dt.datetime.fromtimestamp(listing.stat().st_mtime, dt.timezone.utc).isoformat()
    if command and command.get('started_at'):
        try:
            parsed_start = dt.datetime.fromisoformat(command['started_at'].replace('Z','+00:00'))
            if parsed_start.tzinfo is not None:
                listed_at = parsed_start.isoformat()
        except (ValueError, TypeError):
            pass  # Preserve invalid source evidence in the failed receipt, with a usable observation time.
    # Generation identity includes the observation time; same bytes on a later run remain a fresh observation.
    identity = hashlib.sha256((provider + '\0' + bucket + '\0' + listed_at + '\0' + raw_hash).encode()).hexdigest()
    result = dict(provider=provider, bucket=bucket, listed_at=listed_at, generation_id=identity,
                  status=status, scope='whole_bucket', object_count=count, object_bytes=size,
                  raw_sha256=raw_hash, raw_bytes=raw_bytes, command_receipt=command,
                  object_version_ids=version_ids,
                  parser_error=error, listing_path=str(listing), artifacts=str(work),
                  execution_host=os.uname().nodename if hasattr(os, 'uname') else 'fixture-host',
                  byline='Codex GPT-6 2026-10-06')
    (work / 'validation.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


def load_sql(receipt: dict, tsv: Path) -> str:
    """Build atomic additive loading SQL; input receipt/TSV, output SQL, reads artifact; use after validation on server."""
    r = receipt
    where = 'provider=' + literal(r['provider']) + ' AND bucket=' + literal(r['bucket']) + ' AND listed_at=' + literal(r['listed_at']) + '::timestamptz'
    sql = DDL + "\nCREATE TEMP TABLE bo_in(key text PRIMARY KEY,size bigint,sha1 text,md5 text,modtime text,object_version_id text) ON COMMIT DROP;\n"
    if not r['parser_error']:
        # Feed COPY through stdin; no container temporary file and no cleanup/deletion route.
        sql += '\\copy bo_in FROM STDIN WITH (FORMAT text)\n' + tsv.read_text(encoding='utf-8') + '\\.\n'
        sql += "DO $$ BEGIN IF EXISTS(SELECT 1 FROM si.si_bucket_listing_receipts WHERE "+where+' AND (generation_id IS DISTINCT FROM '+literal(r['generation_id'])+' OR raw_sha256 IS DISTINCT FROM '+literal(r['raw_sha256'])+' OR raw_bytes IS DISTINCT FROM '+str(r['raw_bytes'])+")) THEN RAISE EXCEPTION 'Retained raw identity mismatch'; END IF; END $$;\n"
        sql += 'INSERT INTO si.si_bucket_objects(provider,bucket,key,size,sha1,md5,modtime,listed_at,object_version_id) SELECT ' + literal(r['provider']) + ',' + literal(r['bucket']) + ',key,size,nullif(sha1,\'\'),nullif(md5,\'\'),nullif(modtime,\'\')::timestamptz,' + literal(r['listed_at']) + ',nullif(object_version_id,\'\') FROM bo_in ON CONFLICT DO NOTHING;\n'
        sql += "DO $$ BEGIN IF EXISTS(SELECT key,size,sha1,md5,modtime FROM si.si_bucket_objects WHERE " + where + " EXCEPT SELECT key,size,nullif(sha1,''),nullif(md5,''),nullif(modtime,'')::timestamptz FROM bo_in) OR (SELECT count(*) FROM si.si_bucket_objects WHERE " + where + ') <> ' + str(r['object_count']) + " THEN RAISE EXCEPTION 'Generation collision or row mismatch'; END IF; END $$;\n"
        sql += "DO $$ BEGIN IF EXISTS(SELECT 1 FROM si.si_bucket_objects o JOIN bo_in i USING(key) WHERE "+where+" AND o.object_version_id IS NOT NULL AND o.object_version_id IS DISTINCT FROM nullif(i.object_version_id,'')) THEN RAISE EXCEPTION 'Provider object version mismatch'; END IF; END $$;\n"
        sql += "UPDATE si.si_bucket_objects o SET object_version_id=nullif(i.object_version_id,'') FROM bo_in i WHERE o.key=i.key AND "+where+" AND o.object_version_id IS NULL AND nullif(i.object_version_id,'') IS NOT NULL AND EXISTS(SELECT 1 FROM si.si_bucket_listing_receipts r WHERE r.provider=o.provider AND r.bucket=o.bucket AND r.listed_at=o.listed_at AND r.scope='whole_bucket' AND r.status IN ('complete','empty') AND r.generation_id="+literal(r['generation_id'])+' AND r.raw_sha256='+literal(r['raw_sha256'])+' AND r.raw_bytes='+str(r['raw_bytes'])+");\n"
        sql += "DO $$ BEGIN IF EXISTS(SELECT key,object_version_id FROM si.si_bucket_objects WHERE "+where+" EXCEPT SELECT key,nullif(object_version_id,'') FROM bo_in) THEN RAISE EXCEPTION 'Provider version backfill validation failed'; END IF; END $$;\n"
    values = [literal(r[k]) for k in ['provider', 'bucket', 'listed_at', 'generation_id', 'status', 'scope']]
    values += [str(r['object_count']), str(r['object_bytes']), literal(r['raw_sha256']), str(r['raw_bytes']), literal(json.dumps(r)) + '::jsonb']
    sql += 'INSERT INTO si.si_bucket_listing_receipts(provider,bucket,listed_at,generation_id,status,scope,object_count,object_bytes,raw_sha256,raw_bytes,receipt) VALUES (' + ','.join(values) + ') ON CONFLICT DO NOTHING;\n'
    sql += "DO $$ BEGIN IF NOT EXISTS(SELECT 1 FROM si.si_bucket_listing_receipts WHERE " + where + ' AND generation_id=' + literal(r['generation_id']) + ' AND status=' + literal(r['status']) + ") THEN RAISE EXCEPTION 'Receipt collision'; END IF; END $$;\nCOMMIT;\n"
    # Keep the Superindex's fast tree/search copy in step with the new listing (2026-11-04,
    # si_catalog_current_20261104.sql). Skipped where that object does not exist yet.
    sql += "DO $$ BEGIN IF to_regprocedure('si.si_refresh_catalog_current()') IS NOT NULL THEN PERFORM si.si_refresh_catalog_current(); END IF; END $$;\n"
    sql += "SELECT json_build_object('provider',provider,'bucket',bucket,'listed_at',listed_at,'status',status,'objects',object_count,'bytes',object_bytes,'generation_id',generation_id) FROM si.si_bucket_listing_receipts WHERE " + where + ';\n'
    return sql


def catalog_container() -> str:
    """Discover the one live Case Bible container; no inputs, output name, read-only Docker query; refuse ambiguity."""
    names = subprocess.check_output(['docker', 'ps', '--format', '{{.Names}}'], text=True).splitlines()
    found = [n for n in names if n.startswith('casebible-pg-')]
    if len(found) != 1:
        raise RuntimeError('Expected exactly one running casebible-pg container')
    return found[0]


def main() -> int:
    """Load one retained inventory into the existing server catalog.

    Inputs: provider, bucket, raw listing, command receipt and artifact directory. Outputs: bounded generation receipt.
    Effects: additive catalog/derived-artifact writes on the VPS. Choose as the catalog-loading Activity subprocess.
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('provider', choices=['b2', 'r2'])
    ap.add_argument('bucket')
    ap.add_argument('listing', type=Path)
    ap.add_argument('--receipt', type=Path)
    ap.add_argument('--artifacts', type=Path, required=True)
    ap.add_argument('--prepare-only', action='store_true')
    args = ap.parse_args()
    command = json.loads(args.receipt.read_text()) if args.receipt else None
    receipt = prepare(args.provider, args.bucket, args.listing, command, args.artifacts)
    sql = load_sql(receipt, args.artifacts / 'objects.tsv')
    (args.artifacts / 'load.sql').write_text(sql, encoding='utf-8')
    if not args.prepare_only:
        with (args.artifacts / 'load.sql').open() as stream, (args.artifacts / 'load.log').open('x') as log:
            result = subprocess.run(['docker', 'exec', '-i', catalog_container(), 'psql', '-X', '-U', 'postgres', '-d', 'casebible', '-Atq', '-v', 'ON_ERROR_STOP=1'], stdin=stream, stdout=log, stderr=log)
        if result.returncode:
            print(json.dumps({'status':'load_failed','artifacts':str(args.artifacts)}))
            return result.returncode
    print(json.dumps({k:receipt[k] for k in ['provider','bucket','listed_at','generation_id','status','object_count','object_bytes','raw_sha256','artifacts']}))
    return 1 if receipt['status'] in ('failed', 'partial') else 0


if __name__ == '__main__':
    sys.exit(main())
