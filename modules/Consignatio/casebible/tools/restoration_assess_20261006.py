"""Assess the pinned 33 identity gaps, four placements and retained metadata sample.

Inputs: allowlisted stage and new server output directory. Outputs: immutable
scope, exact-provider, bounded-format, comparison and readback receipts. Effects:
read-only catalog/B2 requests and derived files only; never chooses survivors or
changes sources. Choose after restoration_audit_20261005, before physical repair.
Byline: Codex, GPT-6, 2026-10-06.
"""
import argparse
import base64
import collections
import gzip
import hashlib
import importlib.util
import io
import json
import re
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path('/data/consignatio/restoration-audit-20261005')
PRIOR = ROOT / 'run03'
SPEC = importlib.util.spec_from_file_location('prior', ROOT / 'restoration_audit_20261005.py')
prior = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prior)
MAX_BODY = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024


def scope(work):
    """Pin prior evidence and export exact gap/source records; SELECT only, no new inventory."""
    pins = {name: prior.digest(PRIOR / name) for name in
            ('affected_groups.json', 'candidate_sample.json', 'restore_reconciliation.json', 'provider_readback.json')}
    expected = prior.read_json(PRIOR / 'manifest_receipt.json')['files']
    assert all(pins[name] == expected[name]['sha256'] for name in pins)
    groups = [r for r in prior.read_json(PRIOR / 'affected_groups.json') if r['sha1'] is None]
    assert len(groups) == 33
    checks = [r for r in prior.read_json(PRIOR / 'provider_readback.json')
              if r['status'] == 'restore_needs_review']
    assert len(checks) == 4
    trace = prior.read_json(ROOT / 'run01/four_later_quarantine_trace.json')['rows']
    assert len(trace) == 4
    def literals(values):
        """Quote fixed receipt-derived SQL literals; input strings, output literals, no effects."""
        return ','.join("'" + v.replace("'", "''") + "'" for v in sorted(set(values)))
    keys = literals([r['historic_kept_key'] for r in groups] + [r['canonical_key'] for r in groups])
    queries = {
        'gap_recorded_objects': "SELECT * FROM si.si_bucket_objects_current WHERE provider='b2' AND bucket='salem-data' AND key IN (" + keys + ")",
        'gap_occurrences': 'SELECT * FROM si.si_source_occurrences WHERE b2_key IN (' + keys + ') LIMIT 10001',
        'gap_versions': 'SELECT * FROM si.si_catalog_reconcile_object_versions WHERE object_key IN (' + keys + ') LIMIT 10001',
    }
    for name, sql in queries.items():
        rows = prior.pg_rows(sql)
        assert len(rows) < 10001, 'bounded catalog scope exceeded'
        prior.write_json(work / (name + '.json'), rows)
    prior.write_json(work / 'scope.json', {'at': prior.stamp(), 'host': 'ovh-files', 'inputs': pins,
                     'groups': groups, 'four_checks': checks, 'four_trace': trace,
                     'query_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k, v in queries.items()}})


def current(reader, key):
    """Read one exact visible B2 key; return record or explicit absence, no payload access."""
    result = reader.call('b2_list_file_names', {'bucketId': reader.bucket, 'prefix': key,
                         'startFileName': key, 'maxFileCount': 1})
    return next((r for r in result.get('files', []) if r['fileName'] == key and r.get('action') == 'upload'), None)


def provider(work):
    """Resolve only scoped current keys and exact versions; retain errors without broadening or writes."""
    evidence = prior.read_json(work / 'scope.json')
    reader = prior.MetadataB2()
    results = []
    requests = [('gap', r['historic_kept_key'], r) for r in evidence['groups']]
    requests += [('quarantine', r['quarantine_key'], r) for r in evidence['four_trace']]
    requests += [('twin', r['twin_key'], r) for r in evidence['four_trace']]
    for kind, key, original in requests:
        result = {'kind': kind, 'key': key, 'at': prior.stamp(), 'expected': original}
        try:
            visible = current(reader, key)
            result['visible'] = visible
            result['version'] = reader.call('b2_get_file_info', {'fileId': visible['fileId']}) if visible else None
            result['status'] = 'present' if visible else 'not_visible_at_exact_key'
        except Exception as exc:
            result.update(status='provider_failed', error_type=type(exc).__name__)
        results.append(result)
    prior.write_json(work / 'provider.json', results)


def parse_body(body):
    """Assess bounded JSON/ZIP/gzip syntax; return structure only, never assert package completeness."""
    if not body:
        return {'syntax': 'zero_byte', 'canonical_eligibility': 'ineligible'}
    if not any(body):
        return {'syntax': 'all_zero', 'canonical_eligibility': 'ineligible'}
    if body.startswith(b'PK'):
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            members = archive.infolist()
            if len(members) > 1000 or sum(m.file_size for m in members) > MAX_TOTAL:
                return {'syntax': 'archive_budget_exceeded', 'canonical_eligibility': 'unknown'}
            for member in members:
                if member.flag_bits & 1:
                    return {'syntax': 'encrypted_archive_unassessed', 'canonical_eligibility': 'unknown'}
            bad = archive.testzip()
            return {'syntax': 'zip_crc_failed' if bad else 'zip_crc_passed', 'members': len(members),
                    'canonical_eligibility': 'unknown', 'completeness': 'unassessed'}
    if body.startswith(b'\x1f\x8b'):
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as stream:
            expanded = stream.read(MAX_BODY + 1)
        if len(expanded) > MAX_BODY:
            return {'syntax': 'gzip_expansion_budget_exceeded', 'canonical_eligibility': 'unknown'}
        return {'syntax': 'gzip_decoded', 'inner': parse_body(expanded), 'canonical_eligibility': 'unknown'}
    try:
        value = json.loads(body.decode('utf-8-sig'))
        return {'syntax': 'json_parsed', 'root_type': type(value).__name__,
                'top_level_keys': sorted(value) if isinstance(value, dict) else [],
                'canonical_eligibility': 'unknown', 'drafts_schema': 'unassessed'}
    except (UnicodeError, ValueError):
        return {'syntax': 'unknown_format', 'nonzero': True, 'canonical_eligibility': 'unknown'}


def formats(work):
    """Read at most eight exact quarantine/twin bodies within 8MiB each and 32MiB total; derived evidence only."""
    rows = [r for r in prior.read_json(work / 'provider.json') if r['kind'] in ('quarantine', 'twin')]
    assert len(rows) == 8
    credentials = {}
    for line in Path('/data/consignatio/secrets/rclone-b2-intake.env').read_text().splitlines():
        match = re.match(r'^\s*(?:export\s+)?(RCLONE_CONFIG_B2_(?:ACCOUNT|KEY))\s*=\s*(.*?)\s*$', line)
        if match:
            credentials[match[1]] = match[2].strip('\"\'')
    token = credentials['RCLONE_CONFIG_B2_ACCOUNT'] + ':' + credentials['RCLONE_CONFIG_B2_KEY']
    req = urllib.request.Request('https://api.backblazeb2.com/b2api/v3/b2_authorize_account',
        headers={'Authorization': 'Basic ' + base64.b64encode(token.encode()).decode()})
    with urllib.request.urlopen(req, timeout=60) as response:
        auth = json.load(response)
    cache, results, total = {}, [], 0
    for row in rows:
        version = row.get('version')
        result = {'kind': row['kind'], 'key': row['key'], 'at': prior.stamp(), 'canonical_eligibility': 'unknown'}
        if not version:
            result['status'] = 'no_exact_visible_version'; results.append(result); continue
        fid, size = version['fileId'], version['contentLength']
        result.update(file_id=fid, expected_bytes=size)
        if fid in cache:
            result.update(cache[fid], reused_exact_version=True); results.append(result); continue
        if size > MAX_BODY or total + size > MAX_TOTAL:
            result['status'] = 'held_body_budget'; results.append(result); continue
        try:
            url = auth['apiInfo']['storageApi']['downloadUrl'] + '/b2api/v3/b2_download_file_by_id?' + urllib.parse.urlencode({'fileId': fid})
            req = urllib.request.Request(url, headers={'Authorization': auth['authorizationToken']})
            with urllib.request.urlopen(req, timeout=60) as response:
                body = response.read(min(size + 1, MAX_BODY, MAX_TOTAL-total))
            total += len(body)
            sha1 = hashlib.sha1(body).hexdigest()
            expected = version.get('fileInfo', {}).get('large_file_sha1') or version.get('contentSha1')
            result.update(bytes_read=len(body), sha1=sha1, sha256=hashlib.sha256(body).hexdigest())
            if len(body) != size or sha1 != expected:
                result['status'] = 'size_or_hash_mismatch'
            else:
                result.update(status='exact_body_read', assessment=parse_body(body))
        except Exception as exc:
            result.update(status='format_check_failed', error_type=type(exc).__name__)
        cache[fid] = {k: v for k, v in result.items() if k not in ('kind', 'key', 'at')}
        results.append(result)
    prior.write_json(work / 'formats.json', {'at': prior.stamp(), 'unique_bytes_read': total, 'rows': results,
                     'source_bodies_persisted': False, 'source_changes': 0})


def compare(work):
    """Compare retained observation provenance by source/scope; independent date/metadata winners remain unknown without valid units."""
    sample = prior.read_json(PRIOR / 'candidate_sample.json')
    groups = collections.defaultdict(list)
    for row in sample:
        groups[(row['b2_key'], row['size'])].append(row)
    comparisons = []
    for (key, size), rows in groups.items():
        sources = collections.Counter((r['source'], r['scope']) for r in rows)
        fields = collections.Counter(k for r in rows for k in (r.get('metadata') or {}))
        dates = []
        for r in rows:
            for field, value in (r.get('metadata') or {}).items():
                if re.search(r'date|time|created|modified', field, re.I):
                    dates.append({'source': r['source'], 'scope': r['scope'], 'path': r['path'],
                                  'field': field, 'raw': value, 'meaning': 'unassessed',
                                  'accepted_original_date': False})
        comparisons.append({'key': key, 'size': size, 'occurrences': len(rows),
             'source_scopes': [{'source': s, 'scope': p, 'rows': n} for (s, p), n in sorted(sources.items())],
             'metadata_fields': dict(fields), 'date_observations': dates,
             'verified_good_recorded': sum(r['integrity_status'] == 'verified_good' for r in rows),
             'unit_equivalence': 'unassessed', 'date_winner': None, 'metadata_winner': None,
             'reason': 'Need verified-good complete same-source units and interpreted original-date/substantive metadata evidence'})
    prior.write_json(work / 'sample_comparison.json', comparisons)
    provider_rows = prior.read_json(work / 'provider.json')
    gaps = [r for r in provider_rows if r['kind'] == 'gap']
    summary = {'at': prior.stamp(), 'host': 'ovh-files', 'gap_count': len(gaps),
       'gap_provider_status': dict(collections.Counter(r['status'] for r in gaps)),
       'gap_size_equal': sum(bool(r.get('version') and r['version']['contentLength'] == r['expected']['size']) for r in gaps),
       'gap_provider_sha1_available': sum(bool(r.get('version') and re.fullmatch('[0-9a-f]{40}',
            r['version'].get('fileInfo', {}).get('large_file_sha1') or r['version'].get('contentSha1', ''))) for r in gaps),
       'sample_groups': len(groups), 'sample_occurrences': len(sample), 'canonical_winners_selected': 0,
       'source_changes': 0, 'catalog_writes': 0, 'copy_operations': 0,
       'format_results': dict(collections.Counter(r.get('assessment', {}).get('syntax', r['status'])
              for r in prior.read_json(work / 'formats.json')['rows']))}
    prior.write_json(work / 'summary.json', summary)
    prior.write_json(work / 'manifest_receipt.json', {'at': prior.stamp(), 'files':
       {p.name: {'sha256': prior.digest(p), 'bytes': p.stat().st_size} for p in sorted(work.glob('*.json'))}})
    print(json.dumps(summary), flush=True)


def readback(work):
    """Verify derived artifact hashes and scope conservation; output terminal receipt without changing sources."""
    receipt = prior.read_json(work / 'manifest_receipt.json')
    for name, pin in receipt['files'].items():
        assert prior.digest(work / name) == pin['sha256'] and (work / name).stat().st_size == pin['bytes']
    summary = prior.read_json(work / 'summary.json')
    assert summary['gap_count'] == 33 and summary['sample_groups'] == 12 and summary['sample_occurrences'] == 30698
    prior.write_json(work / 'readback.json', {'at': prior.stamp(), 'host': 'ovh-files',
        'files_verified': len(receipt['files']), 'summary_sha256': prior.digest(work / 'summary.json'),
        'receipt_sha256': prior.digest(work / 'manifest_receipt.json'), 'source_changes': 0})


def main():
    """Execute one fixed assessment stage; inputs CLI, outputs receipts, no arbitrary commands or mutation routes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['scope', 'provider', 'formats', 'compare', 'readback'])
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    assert work.parent == ROOT and work.name.startswith('assess-20261006-')
    work.mkdir(exist_ok=True)
    globals()[args.stage](work)


if __name__ == '__main__':
    main()
