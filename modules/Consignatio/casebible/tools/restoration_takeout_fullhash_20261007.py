"""Prove complete original Takeout ZIP coverage through exact native B2 versions.

Inputs: sixteen source occurrences, pinned archive-native-ID receipt and existing source hashes.
Outputs: full SHA1/SHA256/MD5, source metadata brackets and independent per-part checkpoints.
Side effects: read-only B2 streams, two previously unhashed R2 streams and private VPS receipts.
Choose with the existing HistoryWorkflow to avoid copying the already-preserved 171-GB set again.
Byline: Codex GPT-6 2026-10-07.
"""
import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

ARCHIVE = Path('/data/consignatio/archive-pairing-20261007-run01/takeout-set-members-receipt.json')
ARCHIVE_SHA = 'be77eba96dce112a5c861085a519ae60c04d2f21539b2c0d4ff88a60f91d9f98'
BASE = Path('/data/consignatio/r2-hashledger-preservation-20261007-run03/base-stage.py')
BASE_SHA = '0c886cb21f0d23149c378b69565e22313f7e5f0be97cf8f6252d7845b61add4c'


def digest_stream(stream, expected):
    """Consume a complete stream while enforcing its exact expected byte count.

    Inputs: file-like body and expected size. Outputs: size/SHA1/SHA256/MD5. Effects: reads only.
    Choose streaming over whole-file allocation for original multi-gigabyte containers.
    """
    hashes = {k: hashlib.new(k) for k in ('sha1', 'sha256', 'md5')}
    size = 0
    while chunk := stream.read(4 * 1024 * 1024):
        size += len(chunk)
        if size > expected:
            raise ValueError('body exceeds pinned size')
        for h in hashes.values():
            h.update(chunk)
    if size != expected:
        raise ValueError('body truncated')
    return {'size': size, **{k: h.hexdigest() for k, h in hashes.items()}}


def source_stat(row):
    """Read the exact R2 occurrence's native listing metadata without per-object custom metadata scans.

    Inputs: bucket/key. Outputs: size/hash identity record. Effects: one metadata read.
    Choose before and after any newly required R2 body read.
    """
    return json.loads(subprocess.check_output(['rclone', 'lsjson', '--stat', '--hash', '--no-modtime', 'r2:' + row['bucket'] + '/' + row['key']], text=True))


def api_reader():
    """Reuse the existing restricted native B2 reader and its private authorization path.

    Inputs: existing server configuration. Outputs: native reader. Effects: authorization reads only.
    Choose exact file-ID downloads rather than name-only GETs; credentials never enter receipts.
    """
    from restoration_zero_repair_20261006 import RepairB2
    return RepairB2()


def scope(work):
    """Bind all sixteen source occurrences to the unchanged original native B2 archive set.

    Inputs: frozen manifest and original archive receipt. Outputs: scope.json with exact versions.
    Effects: metadata reads only. Choose before complete-container hashing.
    """
    raw = ARCHIVE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA:
        raise ValueError('original archive receipt changed')
    archive = json.loads(raw)
    rows = json.loads((work / 'part-source-manifest.json').read_text())
    pins = {r['Name']: r for r in archive['before']}
    if len(rows) != 16 or len({r['key'] for r in rows}) != 16 or sum(r['size'] for r in rows) != 171046261269:
        raise ValueError('archive source scope changed')
    api = api_reader()
    for row in rows:
        name = row['key'].rsplit('/', 1)[-1]
        pin = pins[name]
        key = archive['prefix'] + '/' + name
        visible = api.visible(key)
        if not visible or visible['fileId'] != pin['ID'] or visible['contentLength'] != row['size'] or pin['Size'] != row['size']:
            raise ValueError('original B2 version no longer visible')
        row.update(b2_key=key, b2_version=visible, r2_before=source_stat(row))
        if row['r2_before']['Size'] != row['size']:
            raise ValueError('R2 source size changed')
    with (work / 'scope.json').open('x') as f:
        json.dump({'byline': 'Codex GPT-6 2026-10-07', 'archive_receipt_sha256': ARCHIVE_SHA, 'rows': rows, 'new_source_body_reads': sum(not r['source_sha1'] for r in rows)}, f)


def validate(work):
    """Hash the sixteen immutable B2 containers, reading only missing R2 source hashes anew.

    Inputs: exact-version scope. Outputs: complete per-part coverage and resumable checkpoints.
    Effects: at most two concurrent VPS streams; no payload caches, copies or source writes.
    Choose before deciding a large ZIP set is missing or requires another cloud transfer.
    """
    if hashlib.sha256(BASE.read_bytes()).hexdigest() != BASE_SHA:
        raise ValueError('existing streaming helper changed')
    spec = importlib.util.spec_from_file_location('frozen_streaming_stage', BASE)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    scoped = json.loads((work / 'scope.json').read_text())
    api = api_reader()

    def part(row):
        """Prove one pinned archive version against its accepted or freshly obtained source digest.

        Inputs: one source/version row. Outputs: coverage checkpoint. Effects: bounded source/B2 reads.
        Choose within the two-stream container-validation pool.
        """
        name = row['key'].rsplit('/', 1)[-1]
        checkpoint = work / (name + '.fullhash.json')
        if checkpoint.exists():
            prior = json.loads(checkpoint.read_text())
            if prior.get('status') == 'verified_full_body' and prior['b2_version']['fileId'] == row['b2_version']['fileId'] and api.visible(row['b2_key'])['fileId'] == row['b2_version']['fileId']:
                return prior
        result = {**row, 'byline': 'Codex GPT-6 2026-10-07'}
        try:
            expected = row['source_sha1']
            if not expected:
                source = base.stream_hash('r2:' + row['bucket'] + '/' + row['key'])
                after = source_stat(row)
                if source['size'] != row['size'] or row['r2_before'] != after:
                    raise ValueError('R2 source metadata changed across full stream')
                result.update(source_observed=source, r2_after=after)
                expected = source['sha1']
            version = row['b2_version']
            url = api.download + '/b2api/v3/b2_download_file_by_id?' + urllib.parse.urlencode({'fileId': version['fileId']})
            request = urllib.request.Request(url, headers={'Authorization': api.token})
            with urllib.request.urlopen(request, timeout=180) as response:
                if response.status != 200 or response.headers.get('X-Bz-File-Id') != version['fileId'] or int(response.headers.get('Content-Length', '-1')) != row['size']:
                    raise ValueError('native version/body headers differ')
                observed = digest_stream(response, row['size'])
            after = api.visible(row['b2_key'])
            if not after or after['fileId'] != version['fileId']:
                raise ValueError('visible destination version changed')
            result.update(observed=observed, b2_after=after, source_sha1=expected,
                          status='verified_full_body' if observed['sha1'] == expected else 'source_digest_mismatch')
        except Exception as exc:
            result.update(status='held_validation_error', error_type=type(exc).__name__, error=str(exc)[:500])
        with checkpoint.open('w') as f:
            json.dump(result, f)
        return result

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(part, scoped['rows']))
    result = {'byline': 'Codex GPT-6 2026-10-07', 'rows': results, 'objects': len(results),
              'verified_objects': sum(r['status'] == 'verified_full_body' for r in results),
              'verified_bytes': sum(r['size'] for r in results if r['status'] == 'verified_full_body'),
              'limits': 'Complete container coverage only; account/export pairing and extracted-member completeness remain separate.'}
    with (work / 'validation.json').open('x') as f:
        json.dump(result, f)
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['scope', 'validate'])
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    {'scope': scope, 'validate': validate}[args.stage](args.work)
