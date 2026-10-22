"""Inspect exact B2 version histories for the remaining known damaged placements.

Inputs: frozen run06 repair manifest and private server work directory.
Outputs: paginated version coverage and full-body format/hash observations.
Effects: B2 reads and exclusive receipt writes; no copies or catalog changes.
Choose before deciding whether an older original version can be recovered.
Byline: Codex / GPT-6 / 2026-10-07.
"""
import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import restoration_zero_repair_20261006 as repair

BASE = repair.ROOT / 'zero-repair-20261007-run06'


def versions(api, key):
    """List every exact-key version with both continuation markers and loop guards.

    Inputs: authorized reader and exact key. Outputs: versions and page count.
    Effects: metadata reads. Choose instead of a current-object-only listing.
    """
    payload = {'bucketId': api.bucket, 'prefix': key, 'maxFileCount': 1000}
    rows, seen, pages = [], set(), 0
    while True:
        request = urllib.request.Request(api.api + '/b2api/v3/b2_list_file_versions',
            data=json.dumps(payload).encode(), headers={
                'Authorization': api.token, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=60) as response:
            result = json.load(response)
        pages += 1
        rows.extend(r for r in result['files'] if r['fileName'] == key)
        name, file_id = result.get('nextFileName'), result.get('nextFileId')
        if not name or not name.startswith(key):
            return rows, pages
        marker = (name, file_id)
        if marker in seen or pages >= 1000:
            raise ValueError('version_pagination_incomplete')
        seen.add(marker)
        payload.update(startFileName=name, startFileId=file_id)


def scope(work):
    """Pin unresolved targets and exact histories, recording failed coverage explicitly.

    Inputs: completed run06 proofs. Outputs: scope.json. Effects: metadata reads.
    Choose before body validation; absent history alone is not unrecoverability.
    """
    receipt = repair.prior.read_json(BASE / 'temporal_receipt.json')
    if not receipt.get('completed'):
        raise ValueError('baseline_not_completed')
    manifest = BASE / 'repair_manifest.json'
    unresolved = [r for r in repair.prior.read_json(manifest)['rows']
                  if r['action'] != 'replace_absent']
    if len(unresolved) != 60:
        raise ValueError('baseline_scope_changed')
    api, rows = repair.RepairB2(), []
    for row in unresolved:
        key = row['damaged']['src_key']
        try:
            history, pages = versions(api, key)
            rows.append({'damaged': row['damaged'], 'versions': history,
                         'pages': pages, 'listing_status': 'complete'})
        except Exception as exc:
            rows.append({'damaged': row['damaged'], 'versions': [],
                         'listing_status': 'failed', 'error_type': type(exc).__name__})
    repair.prior.write_json(work / 'scope.json', {
        'at': repair.prior.stamp(), 'byline': 'Codex / GPT-6 / 2026-10-07',
        'baseline': str(manifest), 'baseline_sha256': repair.prior.digest(manifest),
        'coverage': 'Exact original keys only; aliases, archives and other stores separate',
        'rows': rows})


def validate(work):
    """Read bounded upload versions completely and validate supported formats.

    Inputs: pinned histories. Outputs: validation.json with explicit deferred bodies.
    Effects: VPS body reads, hashes and format decoding; never changes originals.
    Choose to find older good versions, not infer their original discovery dates.
    """
    scope_path = work / 'scope.json'
    api, checked, used = repair.RepairB2(), {}, 0
    rows = []
    for target in repair.prior.read_json(scope_path)['rows']:
        observations = []
        for version in target['versions']:
            file_id = version['fileId']
            if version['action'] != 'upload':
                observations.append({'version': version, 'status': 'non_payload_action'})
                continue
            if file_id not in checked:
                size = version['contentLength']
                check = {'version': version}
                if not 0 < size <= repair.MAX_BODY or used + size > repair.MAX_TOTAL:
                    check['status'] = 'unvalidated_budget'
                else:
                    used += size
                    try:
                        body = api.body(version)
                        check.update(repair.format_check(body, version['fileName']))
                        check.update(bytes_read=len(body), sha256=hashlib.sha256(body).hexdigest(),
                                     sha1=hashlib.sha1(body).hexdigest())
                    except Exception as exc:
                        check.update(status='unvalidated_error', error_type=type(exc).__name__)
                checked[file_id] = check
            observations.append(checked[file_id])
        rows.append({'damaged': target['damaged'], 'listing_status': target['listing_status'],
                     'checks': observations,
                     'good_variants': len({c['sha256'] for c in observations
                                           if c['status'] == 'verified_good'}),
                     'discovery_date': 'unknown', 'canonical_selection': 'unassessed'})
        repair.prior.write_json(work / ('checkpoint-' + str(len(rows)) + '.json'), rows[-1])
    repair.prior.write_json(work / 'validation.json', {
        'at': repair.prior.stamp(), 'byline': 'Codex / GPT-6 / 2026-10-07',
        'scope_sha256': repair.prior.digest(scope_path), 'bytes_budget_consumed': used,
        'unique_payload_versions': len(checked), 'rows': rows})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['scope', 'validate'])
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    if work.parent != repair.ROOT or not work.name.startswith('zero-repair-history-'):
        raise ValueError('invalid_work_directory')
    globals()[args.stage](work)
