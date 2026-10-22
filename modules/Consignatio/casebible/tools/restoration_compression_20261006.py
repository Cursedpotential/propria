"""Validate bounded compression envelopes for the four quarantine cases and alternatives.

Inputs: pinned assessment versions and fixed stage. Outputs: decompression,
syntax and readback receipts; never persists decoded source text. Effects: small
server B2 reads and derived files only. Choose after format follow-up identifies
compression; envelope success never establishes complete source units.
Byline: Codex, GPT-6, 2026-10-06.
"""
import argparse
import ctypes
import ctypes.util
import importlib.util
import json
import collections
import hashlib
import zlib
from pathlib import Path

ROOT = Path('/data/consignatio/restoration-audit-20261005')
spec = importlib.util.spec_from_file_location('followup', ROOT / 'restoration_followup_20261006.py')
followup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(followup)
prior = followup.prior
LIMIT = followup.assessment.MAX_BODY


def zstd_decode(body):
    """Decode one size-declared Zstandard frame with an 8MiB ceiling; output bytes only in memory."""
    lib = ctypes.CDLL(ctypes.util.find_library('zstd'))
    lib.ZSTD_getFrameContentSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.ZSTD_getFrameContentSize.restype = ctypes.c_ulonglong
    lib.ZSTD_findFrameCompressedSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.ZSTD_findFrameCompressedSize.restype = ctypes.c_size_t
    lib.ZSTD_decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    lib.ZSTD_decompress.restype = ctypes.c_size_t
    lib.ZSTD_isError.argtypes = [ctypes.c_size_t]
    lib.ZSTD_isError.restype = ctypes.c_uint
    source = ctypes.create_string_buffer(body)
    size = lib.ZSTD_getFrameContentSize(source, len(body))
    if size > LIMIT:
        raise ValueError('unknown_or_excessive_frame_size')
    frame_size = lib.ZSTD_findFrameCompressedSize(source, len(body))
    if lib.ZSTD_isError(frame_size) or frame_size != len(body):
        raise ValueError('incomplete_or_multiple_frames')
    target = ctypes.create_string_buffer(max(size, 1))
    result = lib.ZSTD_decompress(target, size, source, len(body))
    if lib.ZSTD_isError(result) or result != size:
        raise ValueError('zstd_decode_failed')
    return target.raw[:size]


def identify(body):
    """Verify zlib/Zstandard envelope and decoded syntax within bounds; retain failures as unknown eligibility."""
    compressed = None
    if body.startswith(bytes.fromhex('28b52ffd')):
        compressed = 'zstandard'
    elif len(body) >= 2 and body[0] & 15 == 8 and (body[0] * 256 + body[1]) % 31 == 0:
        compressed = 'zlib'
    if not compressed:
        return followup.original_parser(body)
    result = {'compression': compressed, 'canonical_eligibility': 'unknown', 'unit_completeness': 'unassessed'}
    try:
        if compressed == 'zlib':
            decoder = zlib.decompressobj()
            decoded = decoder.decompress(body, LIMIT + 1)
            if len(decoded) > LIMIT or not decoder.eof or decoder.unconsumed_tail or decoder.unused_data:
                raise ValueError('incomplete_extra_or_excessive_zlib_stream')
        else:
            decoded = zstd_decode(body)
        inner = followup.original_parser(decoded)
        result.update(syntax='compression_envelope_verified', decoded_bytes=len(decoded), inner=inner)
        if inner['syntax'] == 'json_parsed':
            value = json.loads(decoded.decode('utf-8-sig'))
            if isinstance(value, dict):
                result['native_observations'] = {k: value[k] for k in ('uuid', 'createdAt', 'modifiedAt', 'changeTag') if k in value}
                result['date_interpretation'] = 'raw_native_fields_not_yet_validated_as_original_date'
                actions = value.get('actions')
                result['actions_is_array'] = isinstance(actions, list)
                if isinstance(actions, list):
                    result['actions_count'] = len(actions)
                    result['all_actions_are_objects'] = all(isinstance(a, dict) for a in actions)
                result['decoded_sha256'] = hashlib.sha256(decoded).hexdigest()
    except (ValueError, zlib.error, OSError) as exc:
        result.update(syntax='compression_validation_failed', error_type=type(exc).__name__)
        if type(exc) is ValueError:
            result['reason'] = str(exc)
    return result


def readback(work):
    """Pin native observation results and verify derived files; raw dates remain uninterpreted and no winners selected."""
    hashes = prior.read_json(work / 'hash_reconciliation.json')['rows']
    formats_result = prior.read_json(work / 'formats.json')
    rows = formats_result['rows']
    assert len(hashes) == 33 and len(rows) == 8
    summary = {'at': prior.stamp(), 'host': 'ovh-files', 'groups': len(hashes),
       'historical_full_hash_size_matches': sum(r['historical_full_stream_key_hash_matches_size'] for r in hashes),
       'current_matches_historical_catalog_version': sum(r['historical_catalog_version_matches'] for r in hashes),
       'historical_group_bytes': sum(r['size'] for r in hashes),
       'groups_with_native_hash_match': sum(any(x['historical_stream_hash_matches'] for x in r['source_hash_comparisons']) for r in hashes),
       'hash_receipts_bind_exact_version': False,
       'small_body_bytes_read': formats_result['unique_bytes_read'],
       'format_results': dict(collections.Counter(r.get('assessment', {}).get('syntax', r['status']) for r in rows)),
       'quarantine_json_with_native_fields': sum(r['kind']=='quarantine' and bool(r.get('assessment', {}).get('native_observations')) for r in rows),
       'quarantine_action_counts': [r.get('assessment', {}).get('actions_count') for r in rows if r['kind']=='quarantine'],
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
    """Run one fixed compression follow-up stage; exclusive server receipts, no arbitrary processing or source writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['proofs', 'formats', 'readback'])
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    assert work.parent == ROOT and work.name.startswith('compression-20261006-')
    work.mkdir(exist_ok=True)
    followup.identify = identify
    if args.stage == 'readback':
        readback(work)
    else:
        getattr(followup, args.stage)(work)


if __name__ == '__main__':
    main()
