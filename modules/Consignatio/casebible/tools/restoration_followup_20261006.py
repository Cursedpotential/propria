"""Reconcile large-object historical hashes and identify bounded unknown formats.

Inputs: fixed completed assessment and historical hash receipts. Outputs: pinned
hash comparisons, format observations and independent readback. Effects: bounded
server B2 reads and new derived files only. Choose after assessment run01; no
canonical promotion, catalog mutation, copy, deletion or large-object rehash.
Byline: Codex, GPT-6, 2026-10-06.
"""
import argparse
import collections
import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path('/data/consignatio/restoration-audit-20261005')
BASE = ROOT / 'assess-20261006-run01'
spec = importlib.util.spec_from_file_location('assessment', ROOT / 'restoration_assess_20261006.py')
assessment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assessment)
prior = assessment.prior


def proofs(work):
    """Match only 33 fixed keys to retained hash receipts; key-only observations never become exact-version proof."""
    pins = prior.read_json(BASE / 'manifest_receipt.json')['files']
    for name in ('provider.json', 'scope.json'):
        assert prior.digest(BASE / name) == pins[name]['sha256']
    rows = prior.read_json(BASE / 'provider.json')
    prior.write_json(work / 'provider.json', rows)
    retained = ROOT / 'run03/hash_results.json'
    assert prior.digest(retained) == prior.read_json(ROOT / 'run03/manifest_receipt.json')['files']['hash_results.json']['sha256']
    hashes = prior.read_json(retained)
    index = {r['object_key']: r for r in hashes['rows']}
    versions = prior.read_json(BASE / 'gap_versions.json')
    by_key = {r['object_key']: r for r in versions}
    occurrences = prior.read_json(BASE / 'gap_occurrences.json')
    results = []
    for row in rows:
        if row['kind'] != 'gap':
            continue
        proof = index.get(row['key'])
        version = row.get('version') or {}
        historic = by_key.get(row['key']) or {}
        match = bool(proof and proof['status'] == 'ok' and
                     int(proof['size_expected']) == int(proof['size_read']) == row['expected']['size'])
        source_checks = []
        for source in occurrences:
            if source['b2_key'] not in (row['key'], row['expected']['canonical_key']) or source['size'] != row['expected']['size']:
                continue
            kind = (source['native_hash_kind'] or '').lower().replace('-', '')
            expected_hash = (source['native_hash'] or '').lower()
            observed_hash = proof.get(kind) if proof and kind in ('sha256', 'sha1', 'md5') else None
            source_checks.append({'source': source['source'], 'scope': source['scope'], 'path': source['path'],
                'native_hash_kind': kind, 'native_hash': expected_hash,
                'historical_stream_hash_matches': bool(observed_hash and expected_hash == observed_hash.lower()),
                'hash_comparable': bool(observed_hash and expected_hash)})
        results.append({'key': row['key'], 'size': row['expected']['size'],
            'current_version_id': version.get('fileId'), 'current_uploaded_at': version.get('uploadTimestamp'),
            'historical_catalog_version_matches': version.get('fileId') == historic.get('file_id'),
            'historical_full_stream_key_hash_matches_size': match, 'hash_receipt': proof,
            'source_hash_comparisons': source_checks,
            'hash_receipt_version_binding': 'absent_key_only_reader',
            'canonical_eligibility': 'unknown', 'format_and_package': 'unassessed'})
    prior.write_json(work / 'hash_reconciliation.json', {'at': prior.stamp(), 'rows': results,
        'source': str(retained), 'source_sha256': prior.digest(retained),
        'original_hash_results_path': hashes['path'], 'original_hash_results_sha256': hashes['sha256']})


original_parser = assessment.parse_body


def identify(body):
    """Identify syntax and fixed magic bytes without exposing text; never infer usability from a marker."""
    result = original_parser(body)
    if result['syntax'] != 'unknown_format':
        return result
    result['first_16_bytes_hex'] = body[:16].hex()
    signatures = {
        'jpeg': body.startswith(bytes.fromhex('ffd8ff')),
        'png': body.startswith(bytes.fromhex('89504e470d0a1a0a')),
        'pdf': body.startswith(b'%PDF-'), 'bplist': body.startswith(b'bplist00'),
        'sqlite': body.startswith(b'SQLite format 3'), 'iso_bmff': body[4:8] in (b'ftyp', b'moov', b'mdat', b'free'),
        'ole': body.startswith(bytes.fromhex('d0cf11e0a1b11ae1')),
        'rtf': body.startswith(bytes.fromhex('7b5c727466')),
    }
    result['markers'] = [k for k, v in signatures.items() if v]
    for encoding in ('utf-8-sig', 'utf-16'):
        try:
            text = body.decode(encoding)
        except UnicodeError:
            continue
        if text.lstrip().startswith(('{', '[')):
            try:
                value = json.loads(text)
                result.update(syntax='json_parsed', encoding=encoding, root_type=type(value).__name__)
                return result
            except ValueError:
                pass
        if text.lstrip().startswith('<'):
            try:
                root = ET.fromstring(text)
                result.update(syntax='xml_parsed', encoding=encoding, root_tag=root.tag)
                return result
            except ET.ParseError:
                pass
        if encoding == 'utf-8-sig':
            result['utf8_decodable'] = True
            result['text_character_count'] = len(text)
    return result


def formats(work):
    """Repeat only pinned small body reads with broader syntax recognition; retain hash checks and fixed budgets."""
    assessment.parse_body = identify
    assessment.formats(work)


def readback(work):
    """Verify follow-up conservation and pin every result; outputs completion receipt, no source changes."""
    hashes = prior.read_json(work / 'hash_reconciliation.json')['rows']
    formats_result = prior.read_json(work / 'formats.json')
    assert len(hashes) == 33 and len(formats_result['rows']) == 8
    summary = {'at': prior.stamp(), 'host': 'ovh-files', 'groups': 33,
       'historical_full_hash_size_matches': sum(r['historical_full_stream_key_hash_matches_size'] for r in hashes),
       'current_matches_historical_catalog_version': sum(r['historical_catalog_version_matches'] for r in hashes),
       'historical_group_bytes': sum(r['size'] for r in hashes),
       'groups_with_native_hash_match': sum(any(x['historical_stream_hash_matches'] for x in r['source_hash_comparisons']) for r in hashes),
       'hash_receipts_bind_exact_version': False,
       'small_body_bytes_read': formats_result['unique_bytes_read'],
       'format_results': dict(collections.Counter(r.get('assessment', {}).get('syntax', r['status']) for r in formats_result['rows'])),
       'marker_results': dict(collections.Counter(m for r in formats_result['rows'] for m in r.get('assessment', {}).get('markers', []))),
       'source_changes': 0, 'copy_operations': 0, 'catalog_writes': 0, 'winners_selected': 0}
    prior.write_json(work / 'summary.json', summary)
    files = {p.name: {'sha256': prior.digest(p), 'bytes': p.stat().st_size} for p in sorted(work.glob('*.json'))}
    prior.write_json(work / 'manifest_receipt.json', {'files': files})
    for name, pin in prior.read_json(work / 'manifest_receipt.json')['files'].items():
        assert prior.digest(work / name) == pin['sha256'] and (work / name).stat().st_size == pin['bytes']
    prior.write_json(work / 'readback.json', {'at': prior.stamp(), 'files_verified': len(files),
        'summary_sha256': prior.digest(work / 'summary.json'), 'receipt_sha256': prior.digest(work / 'manifest_receipt.json')})
    print(json.dumps(summary), flush=True)


def main():
    """Run one allowlisted follow-up operation; inputs CLI, outputs exclusive receipts, effects scoped above."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['proofs', 'formats', 'readback'])
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    assert work.parent == ROOT and work.name.startswith('followup-20261006-')
    work.mkdir(exist_ok=True)
    globals()[args.stage](work)


if __name__ == '__main__':
    main()
