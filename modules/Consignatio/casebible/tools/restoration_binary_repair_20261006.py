"""Reconstruct two proven zero DLL versions from one pinned official vendor wheel.

Inputs: six fixed stages and private VPS work directory. Outputs: exclusive
receipts and retained vendor artifacts. Effects: bounded reads; replace adds B2
versions only. Choose for source-linked vendor reconstruction, never historical
version identification, canonical selection, package installation or execution.
Byline: Codex, GPT-6, 2026-10-06.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import struct
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import restoration_audit_20261005 as prior
from restoration_zero_repair_20261006 import RepairB2

ROOT = Path('/data/consignatio/restoration-audit-20261005')
PREFIX = ('consignatio/casevault/Recovered/_Incoming/r2-preservation-20261006/'
          'casebible-quarantine/onedrive/Case Bible/Archives/_TECH_ASSETS/'
          'timeline_analyzer/flet_env/Lib/site-packages/')
WHEEL = 'flet_desktop-0.80.2-py3-none-win_amd64.whl'
URL = ('https://files.pythonhosted.org/packages/21/7b/'
       'c6b7a9cee63aabed49b3bdafba2f712a4d33cc039cf7d868bb36460bbad5/' + WHEEL)
WHEEL_SHA = 'dfb3d77e7d356a0fd6f84dc6e126a87e84cd9d52d4988616089af73b26f6ccab'
WHEEL_KEY = PREFIX + '_restoration_sources/' + WHEEL
RELEASE = 'https://pypi.org/project/flet-desktop/0.80.2/'
DLLS = {
 'flet_desktop/app/flet/flutter_windows.dll': (18512384, 'ee8d0243b2aa541205d568ad73da75c8322da29d850de1c84b88d99ea07eccf6'),
 'flet_desktop/app/flet/libmpv-2.dll': (29764622, 'd5f0694b08c124e785d858d00082f3e3b158dd9138bfc48c0382bf1eb443a5fc'),
}
CONTEXT = {
 'flet_desktop/__init__.py': (8830, '3dc9b44dad60070c7a7d7f61252d5751631db4bb9044fbdffe2187e8418e9bad'),
 'flet_desktop/version.py': (13, 'd1e3e63bf09a93ca3effa1ef1a78bb6564d69a6f42f0c6f3f126a616bb7eacbc'),
}
MAX_WHEEL = 200 * 1024 * 1024
MAX_EXPAND = 512 * 1024 * 1024


def sha(data):
    """Hash complete input bytes; output SHA256, no effects, choose for content identity."""
    return hashlib.sha256(data).hexdigest()


def retained(path, data):
    """Retain verified bytes exclusively or reuse identical bytes; input path/body, output none.

    Effects: new private derived file only; conflicting or partial files remain
    untouched. Choose for retry-safe retained artifacts, never source overwrite.
    """
    if path.exists():
        if path.stat().st_size != len(data) or prior.digest(path) != sha(data):
            raise ValueError('retained_artifact_conflict')
        return
    with path.open('xb') as stream:
        stream.write(data)


def pe_check(data):
    """Validate bounded AMD64 DLL headers and raw sections without loading code.

    Inputs: complete PE bytes. Output: header evidence. Effects: memory parsing
    only. Choose for structural corroboration after pinned vendor hashes.
    """
    if len(data) < 64 or data[:2] != b'MZ':
        raise ValueError('pe_dos_header')
    offset = struct.unpack_from('<I', data, 60)[0]
    if offset < 64 or offset + 24 > len(data) or data[offset:offset+4] != b'PE\0\0':
        raise ValueError('pe_signature')
    machine, count, _, _, _, opt_size, flags = struct.unpack_from('<HHIIIHH', data, offset+4)
    opt = offset + 24
    if machine != 0x8664 or not 1 <= count <= 96 or not flags & 0x2000:
        raise ValueError('pe_machine_sections_or_dll')
    if opt_size < 112 or opt + opt_size + 40*count > len(data):
        raise ValueError('pe_header_bounds')
    if struct.unpack_from('<H', data, opt)[0] != 0x20b:
        raise ValueError('pe_optional_magic')
    headers = struct.unpack_from('<I', data, opt+60)[0]
    if not opt + opt_size + 40*count <= headers <= len(data):
        raise ValueError('pe_size_headers')
    spans = []
    for index in range(count):
        section = opt + opt_size + 40*index
        size, start = struct.unpack_from('<II', data, section+16)
        if size:
            if start < headers or start + size > len(data):
                raise ValueError('pe_section_bounds')
            spans.append((start, start+size))
    spans.sort()
    if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise ValueError('pe_overlapping_raw_sections')
    if not spans:
        raise ValueError('pe_no_raw_sections')
    return {'machine':'AMD64', 'dll':True, 'sections':count,
            'check':'DOS_PE_optional_header_and_raw_section_bounds; never_executed'}


def inspect_wheel(data):
    """Validate full wheel CRCs, hashed RECORD members and the four source-linked members.

    Inputs: pinned whole-wheel bytes. Outputs: member checks and two DLL bodies.
    Effects: bounded in-memory decompression only. Choose before any extraction
    or upload; never install or execute any archive member.
    """
    if not 0 < len(data) <= MAX_WHEEL or sha(data) != WHEEL_SHA:
        raise ValueError('wheel_identity')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
        names = [m.filename for m in items]
        if len(items) > 10000 or len(set(names)) != len(names):
            raise ValueError('zip_ambiguous_members')
        if sum(m.file_size for m in items) > MAX_EXPAND:
            raise ValueError('zip_expansion_budget')
        if any(m.flag_bits & 1 or m.filename.startswith('/') or '..' in m.filename.split('/')
               or '\\' in m.filename for m in items):
            raise ValueError('zip_unsafe_member')
        record = 'flet_desktop-0.80.2.dist-info/RECORD'
        rows = list(csv.reader(io.StringIO(archive.read(record).decode('utf-8'))))
        if any(len(r) != 3 for r in rows) or len({r[0] for r in rows}) != len(rows):
            raise ValueError('record_ambiguous_rows')
        records = {r[0]:r for r in rows}
        if set(records) != {m.filename for m in items if not m.is_dir()}:
            raise ValueError('record_member_coverage')
        checks, bodies, hashed = {}, {}, 0
        for member in items:
            body = archive.read(member)  # Reads to EOF and validates native ZIP CRC.
            if member.is_dir():
                continue
            _, encoded, size = records[member.filename]
            if encoded:
                algorithm, expected = encoded.split('=', 1)
                if algorithm != 'sha256' or int(size) != len(body):
                    raise ValueError('record_algorithm_or_size')
                actual = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b'=').decode()
                if actual != expected:
                    raise ValueError('record_hash')
                hashed += 1
            elif member.filename != record or size:
                raise ValueError('record_unhashed_member')
            if member.filename in DLLS or member.filename in CONTEXT:
                expected_size, expected_hash = (DLLS | CONTEXT)[member.filename]
                if len(body) != expected_size or sha(body) != expected_hash:
                    raise ValueError('known_member_identity')
                checks[member.filename] = {'size':len(body), 'sha256':sha(body), 'record_verified':True}
                if member.filename in DLLS:
                    checks[member.filename]['pe'] = pe_check(body)
                    bodies[member.filename] = body
        if set(checks) != set(DLLS | CONTEXT):
            raise ValueError('required_member_missing')
    return {'members':len(items), 'hashed_record_members':hashed, 'all_crc_verified':True,
            'expanded_bytes':sum(m.file_size for m in items), 'checks':checks}, bodies


def exact_body(b2, version, limit):
    """Read one exact B2 ID through EOF; inputs pinned metadata and limit, output verified bytes.

    Effects: authenticated read only. Choose for wheel and old/new body checks;
    provider SHA1 and exact length are mandatory, never infer bytes from metadata.
    """
    size = version['contentLength']
    if not 0 < size <= limit:
        raise ValueError('exact_body_budget')
    url = b2.download + '/b2api/v3/b2_download_file_by_id?' + urllib.parse.urlencode({'fileId':version['fileId']})
    request = urllib.request.Request(url, headers={'Authorization':b2.token})
    with urllib.request.urlopen(request, timeout=180) as response:
        data = response.read(size+1)
    checksum = version.get('fileInfo', {}).get('large_file_sha1') or version.get('contentSha1')
    if len(data) != size or hashlib.sha1(data).hexdigest() != checksum:
        raise ValueError('exact_version_size_or_sha1')
    return data


def scope(work):
    """Pin four fixed current source versions; input work, output scope receipt, read-only B2.

    Choose to establish exact source identity before integrity; fail on missing
    or wrong-size members rather than broadening the scope.
    """
    b2, rows = RepairB2(), {}
    for name, (size, _) in (DLLS | CONTEXT).items():
        current = b2.visible(PREFIX+name)
        if not current:
            raise ValueError('required_source_absent')
        version = b2.call('b2_get_file_info', {'fileId':current['fileId']})
        if version['fileName'] != PREFIX+name or version['contentLength'] != size:
            raise ValueError('source_scope_identity')
        rows[name] = version
    prior.write_json(work/'scope.json', {'at':prior.stamp(), 'versions':rows,
        'source_identity':'onedrive/Case Bible/Archives/_TECH_ASSETS/timeline_analyzer/flet_env',
        'vendor_url':URL, 'release_url':RELEASE, 'vendor_sha256':WHEEL_SHA,
        'historical_version':'not uniquely known; preserved version.py is blank',
        'support':'same-env init/version match 0.80.2 RECORD; init also matches 0.80.1; 0.80.1 DLL sizes differ',
        'selection':'vendor reconstruction; not oldest/richest/canonical selection'})


def integrity(work):
    """Prove exact old DLLs are all zero and context matches; input scope, output integrity receipt.

    Effects: four bounded B2 reads only. Choose before acquiring/replacing vendor
    bytes; no source changes and no trusting catalog or historical zero claims.
    """
    versions = prior.read_json(work/'scope.json')['versions']
    if set(versions) != set(DLLS | CONTEXT):
        raise ValueError('scope_members')
    b2, rows = RepairB2(), {}
    for name, (size, expected) in (DLLS | CONTEXT).items():
        version = versions[name]
        if version['fileName'] != PREFIX+name or version['contentLength'] != size:
            raise ValueError('scope_identity')
        data = exact_body(b2, version, size)
        if name in DLLS and any(data):
            raise ValueError('damaged_member_not_all_zero')
        if name in CONTEXT and sha(data) != expected:
            raise ValueError('same_environment_context_mismatch')
        rows[name] = {'size':len(data), 'sha256':sha(data),
                      'sha1':hashlib.sha1(data).hexdigest(), 'all_zero':not any(data),
                      'file_id':version['fileId']}
    prior.write_json(work/'integrity.json', {'at':prior.stamp(), 'rows':rows,
        'scope_sha256':prior.digest(work/'scope.json')})


def acquire(work):
    """Download and retain the single pinned official wheel; input work, output artifact receipt.

    Effects: HTTPS download up to 200MiB and new private artifact; never installs
    or executes. Choose only after exact damaged/context integrity passes.
    """
    proof = prior.read_json(work/'integrity.json')
    if proof['scope_sha256'] != prior.digest(work/'scope.json'):
        raise ValueError('scope_changed')
    path = work/WHEEL
    if path.exists():
        if not 0 < path.stat().st_size <= MAX_WHEEL or prior.digest(path) != WHEEL_SHA:
            raise ValueError('retained_wheel_conflict')
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=180) as response:
            if response.geturl() != URL:
                raise ValueError('vendor_redirect')
            data = response.read(MAX_WHEEL+1)
        if not 0 < len(data) <= MAX_WHEEL or sha(data) != WHEEL_SHA:
            raise ValueError('vendor_wheel_hash_or_budget')
        retained(path, data)
    prior.write_json(work/'acquire.json', {'at':prior.stamp(), 'url':URL,
        'sha256':sha(data), 'size':len(data), 'artifact':WHEEL})


def package(work):
    """Check complete vendor package and retain two validated DLLs; input wheel, output package receipt.

    Effects: bounded parsing and private writes only. Choose before uploads;
    full wheel remains the atomic source unit and DLLs are never executed.
    """
    prior.read_json(work/'acquire.json')
    proof, bodies = inspect_wheel((work/WHEEL).read_bytes())
    for name, data in bodies.items():
        retained(work/Path(name).name, data)
    prior.write_json(work/'package.json', {'at':prior.stamp(), 'wheel_sha256':WHEEL_SHA, **proof})


def upload_fixed(b2, name, data, damaged_id=None):
    """Upload only one of three fixed artifacts after current-ID comparison; output new B2 version.

    Inputs: fixed wheel/DLL member, verified bytes, pinned damaged ID for DLLs.
    Effects: one new version, no hides/deletes. Choose only inside replace; it
    refuses other keys and hashes. B2 has no conditional-write API, so a concurrent
    writer after the last comparison remains a race detected by readback.
    """
    if name == WHEEL:
        key, expected = WHEEL_KEY, WHEEL_SHA
        mime = 'application/zip'
    elif name in DLLS and damaged_id:
        key, expected = PREFIX+name, DLLS[name][1]
        mime = 'application/octet-stream'
    else:
        raise ValueError('upload_not_allowlisted')
    if sha(data) != expected:
        raise ValueError('upload_body_identity')
    request = urllib.request.Request(b2.api+'/b2api/v3/b2_get_upload_url',
        data=json.dumps({'bucketId':b2.bucket}).encode(),
        headers={'Authorization':b2.token, 'Content-Type':'application/json'})
    with urllib.request.urlopen(request, timeout=60) as response:
        upload = json.load(response)
    current = b2.visible(key)  # Last network operation before the direct upload.
    if (damaged_id and (not current or current['fileId'] != damaged_id)) or (not damaged_id and current):
        raise ValueError('destination_changed_before_upload')
    headers = {'Authorization':upload['authorizationToken'], 'X-Bz-File-Name':urllib.parse.quote(key, safe='/'),
        'Content-Type':mime, 'Content-Length':str(len(data)), 'X-Bz-Content-Sha1':hashlib.sha1(data).hexdigest(),
        'X-Bz-Info-restoration-kind':'source-linked-vendor-reconstruction',
        'X-Bz-Info-vendor-wheel-sha256':WHEEL_SHA, 'X-Bz-Info-member-sha256':expected}
    if damaged_id:
        headers['X-Bz-Info-damaged-file-id'] = urllib.parse.quote(damaged_id, safe='')
    request = urllib.request.Request(upload['uploadUrl'], data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def replace(work):
    """Add pinned wheel and two new DLL versions with immediate exclusive operation receipts.

    Inputs: scope/integrity/package receipts. Output: three operation receipts.
    Effects: fixed B2 uploads only, preserving damaged versions and their original
    metadata in scope. Choose after review; failures remain retained and stop the
    stage. Verified prior operation receipts can be reused without new versions.
    """
    scope_doc = prior.read_json(work/'scope.json')
    proof = prior.read_json(work/'integrity.json')
    prior.read_json(work/'package.json')
    if proof['scope_sha256'] != prior.digest(work/'scope.json'):
        raise ValueError('scope_changed')
    # Revalidate retained source files before any mutation, including full wheel.
    inspect_wheel((work/WHEEL).read_bytes())
    b2 = RepairB2()
    for name in [WHEEL, *DLLS]:
        key = WHEEL_KEY if name == WHEEL else PREFIX+name
        expected = WHEEL_SHA if name == WHEEL else DLLS[name][1]
        data = (work/(WHEEL if name == WHEEL else Path(name).name)).read_bytes()
        if sha(data) != expected:
            raise ValueError('retained_body_changed')
        receipt_path = work/('replace-'+Path(name).name+'.json')
        if receipt_path.exists():
            receipt = prior.read_json(receipt_path)
            if receipt['status'] != 'complete' or receipt['key'] != key:
                raise ValueError('prior_operation_incomplete')
            current = b2.visible(key)
            if not current or current['fileId'] != receipt['version']['fileId']:
                raise ValueError('prior_operation_current_changed')
            version = b2.call('b2_get_file_info', {'fileId':current['fileId']})
            if sha(exact_body(b2, version, MAX_WHEEL)) != expected:
                raise ValueError('prior_operation_body_changed')
            continue
        result = {'at':prior.stamp(), 'key':key, 'sha256':expected}
        try:
            current = b2.visible(key)
            if name == WHEEL and current:
                version = b2.call('b2_get_file_info', {'fileId':current['fileId']})
                if sha(exact_body(b2, version, MAX_WHEEL)) != WHEEL_SHA:
                    raise ValueError('occupied_wheel_differs')
                result.update(status='complete', action='reused_verified', version=version)
            else:
                damaged_id = None
                if name in DLLS:
                    old = scope_doc['versions'][name]
                    damaged_id = old['fileId']
                    if not current or current['fileId'] != damaged_id or not proof['rows'][name]['all_zero']:
                        raise ValueError('pinned_zero_current_changed')
                version = upload_fixed(b2, name, data, damaged_id)
                result.update(status='complete', action='uploaded_new_version', version=version,
                              damaged_file_id=damaged_id)
        except Exception as exc:
            result.update(status='failed', error_type=type(exc).__name__)
            prior.write_json(receipt_path, result)
            raise RuntimeError('replacement_operation_failed') from None
        prior.write_json(receipt_path, result)


def readback(work):
    """Verify three resulting full bodies/current IDs and both preserved zero versions.

    Inputs: exclusive operation receipts. Outputs: independent readback evidence.
    Effects: bounded B2 reads only. Choose after replace; catalog/index success
    and historical installed-version identity are explicitly outside this proof.
    """
    b2, rows = RepairB2(), []
    scope_doc = prior.read_json(work/'scope.json')
    for name in [WHEEL, *DLLS]:
        result = prior.read_json(work/('replace-'+Path(name).name+'.json'))
        key = WHEEL_KEY if name == WHEEL else PREFIX+name
        expected = WHEEL_SHA if name == WHEEL else DLLS[name][1]
        if result['status'] != 'complete' or result['key'] != key:
            raise ValueError('operation_not_complete')
        current = b2.visible(key)
        version = b2.call('b2_get_file_info', {'fileId':result['version']['fileId']})
        data = exact_body(b2, version, MAX_WHEEL)
        if not current or current['fileId'] != version['fileId'] or version['fileName'] != key or sha(data) != expected:
            raise ValueError('replacement_readback_mismatch')
        row = {'key':key, 'file_id':version['fileId'], 'sha256':sha(data), 'size':len(data), 'current':True}
        if name in DLLS:
            old = scope_doc['versions'][name]
            old_info = b2.call('b2_get_file_info', {'fileId':old['fileId']})
            old_data = exact_body(b2, old_info, DLLS[name][0])
            if old_info != old or any(old_data):
                raise ValueError('preserved_damaged_version_changed')
            row.update(old_zero_version_retained=old['fileId'], old_sha256=sha(old_data))
        rows.append(row)
    prior.write_json(work/'readback.json', {'at':prior.stamp(), 'rows':rows,
        'classification':'source-linked vendor reconstruction; original installed version not uniquely known',
        'catalog':'not updated', 'index':'not refreshed', 'local_sources_changed':0,
        'damaged_versions_deleted':0})


def main():
    """Dispatch one fixed stage for its Temporal Activity; input CLI, output stage receipt.

    Effects: stage-specific bounded server operations. Choose the named stage
    individually; work must be a direct binary-repair-* child of the fixed root.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['scope','integrity','acquire','package','replace','readback'])
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    if work.parent != ROOT or not work.name.startswith('binary-repair-') or work.is_symlink():
        raise ValueError('invalid_work_directory')
    if not work.is_dir():
        raise ValueError('work_directory_must_already_exist')
    output = work/(args.stage+'.json')
    if args.stage != 'replace' and output.exists():
        prior.read_json(output)
        print(json.dumps({'stage':args.stage, 'status':'existing_receipt_retained'}))
        return
    try:
        globals()[args.stage](work)
    except Exception as exc:
        print(json.dumps({'stage':args.stage, 'status':'failed', 'error_type':type(exc).__name__}), flush=True)
        raise SystemExit(1) from None
    print(json.dumps({'stage':args.stage, 'status':'complete'}), flush=True)


if __name__ == '__main__':
    main()
