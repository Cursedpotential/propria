"""Replace proven zero-filled B2 placements with source-bound, format-validated copies.

Inputs: an allowlisted stage and private server receipt directory. Outputs: pinned
scope, exact-version integrity evidence, replacement manifest and independent
readback. Effects: SELECT-only catalog access and bounded B2 reads; the copy stage
adds versions only at absent, previously quarantined damaged placements. Choose
for damaged-member repair, not canonical survivor selection or package admission.
Byline: Codex, GPT-6, 2026-10-06.
"""
from __future__ import annotations

import argparse
import base64
import collections
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import plistlib
import zipfile
import urllib.parse
import urllib.request
from pathlib import Path

import restoration_audit_20261005 as prior

ROOT = Path('/data/consignatio/restoration-audit-20261005')
ZERO_LIST = Path('/data/consignatio/court-ready-20261001/copy/zero.tsv')
MAX_BODY = 32 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024


class RepairB2(prior.MetadataB2):
    """Extend the metadata reader with exact-version reads and restricted server copies.

    Inputs: existing private credentials. Outputs: provider records and bytes.
    Effects: authenticated reads, and explicit copy calls only; no hide/delete API.
    Choose for the approved zero-replacement manifest, never general mutations.
    """

    def __init__(self):
        """Authorize private B2 access; retain download URL without logging credentials."""
        super().__init__()
        values = {}
        for line in Path('/data/consignatio/secrets/rclone-b2-intake.env').read_text().splitlines():
            m = re.match(r'^\s*(?:export\s+)?(RCLONE_CONFIG_B2_(?:ACCOUNT|KEY))\s*=\s*(.*?)\s*$', line)
            if m:
                values[m[1]] = m[2].strip('\"\'')
        credential = values['RCLONE_CONFIG_B2_ACCOUNT'] + ':' + values['RCLONE_CONFIG_B2_KEY']
        req = urllib.request.Request('https://api.backblazeb2.com/b2api/v3/b2_authorize_account',
              headers={'Authorization': 'Basic ' + base64.b64encode(credential.encode()).decode()})
        with urllib.request.urlopen(req, timeout=60) as response:
            auth = json.load(response)
        self.download = auth['apiInfo']['storageApi']['downloadUrl']

    def visible(self, key):
        """Read exactly one current key; output record or absence, metadata-read effect only."""
        rows = self.call('b2_list_file_names', {'bucketId': self.bucket, 'prefix': key,
                         'startFileName': key, 'maxFileCount': 1})['files']
        return next((r for r in rows if r['fileName'] == key and r.get('action') == 'upload'), None)

    def body(self, version):
        """Read one bounded exact file ID through EOF; reject size or provider checksum mismatch."""
        size = version['contentLength']
        if not 0 < size <= MAX_BODY:
            raise ValueError('body_budget')
        url = self.download + '/b2api/v3/b2_download_file_by_id?' + urllib.parse.urlencode({'fileId': version['fileId']})
        req = urllib.request.Request(url, headers={'Authorization': self.token})
        with urllib.request.urlopen(req, timeout=120) as response:
            data = response.read(size + 1)
        sha1 = version.get('fileInfo', {}).get('large_file_sha1') or version.get('contentSha1')
        if len(data) != size or hashlib.sha1(data).hexdigest() != sha1:
            raise ValueError('exact_version_size_or_hash_mismatch')
        return data

    def copy(self, version, key):
        """Copy an exact validated version into an absent damaged placement, retaining native metadata.

        Inputs: pinned source version and original vault key. Output: new provider
        version. Effects: one same-bucket copy; occupied destinations are refused.
        Choose only after independent validation and source-occurrence binding.
        """
        if not key.startswith('consignatio/vault/v1/') or self.visible(key):
            raise ValueError('destination_not_absent_damaged_placement')
        payload = {'sourceFileId': version['fileId'], 'fileName': key,
                   'destinationBucketId': self.bucket, 'metadataDirective': 'COPY'}
        req = urllib.request.Request(self.api + '/b2api/v3/b2_copy_file', data=json.dumps(payload).encode(),
                 headers={'Authorization': self.token, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=120) as response:
            return json.load(response)


def literal(value):
    """Quote a receipt-derived SQL literal; output escaped text, no effects."""
    return "'" + value.replace("'", "''") + "'"


def scope(work):
    """Pin the 103 quarantined placements and catalog candidate observations; no source changes."""
    with ZERO_LIST.open(encoding='utf-8', newline='') as stream:
        damaged = list(csv.DictReader(stream, delimiter='\t'))
    if len(damaged) != 103:
        raise ValueError('historical_scope_changed')
    for r in damaged:
        r['size'] = int(r['size'])
    target_path=work/'target_keys.json'
    if target_path.exists():
        target=prior.read_json(target_path)
        keys=target['keys']
        evidence=Path(target['candidate_receipt']).resolve()
        if evidence != ROOT/'zero-repair-20261006-run03/next_candidates.json' or prior.digest(evidence)!=target['candidate_receipt_sha256']:
            raise ValueError('unverified_bounded_target_receipt')
        allowed={r['damaged']['src_key'] for r in prior.read_json(evidence)['rows']}
        if not isinstance(keys,list) or not 0<len(keys)<=103 or len(set(keys))!=len(keys) or not set(keys)<=allowed or not set(keys)<={r['src_key'] for r in damaged}:
            raise ValueError('target_scope_not_pinned_damage_subset')
        damaged=[r for r in damaged if r['src_key'] in keys]
    already = set()
    for completed in sorted(ROOT.glob('zero-repair-*')):
        if work == completed or not (completed/'temporal_receipt.json').exists():
            continue
        receipt = prior.read_json(completed/'temporal_receipt.json')
        if receipt['completed']:
            already.update(r['dest_key'] for r in prior.read_json(completed/'readback.json')['rows']
                           if r['status'] == 'replacement_verified')
    damaged = [r for r in damaged if r['src_key'] not in already]
    if not damaged:
        raise ValueError('no_unrepaired_targets')
    pairs = ','.join('(' + literal(r['src_key'].rsplit('/', 1)[-1]) + ',' + str(r['size']) + ')' for r in damaged)
    base = 'WITH names(name,size) AS (VALUES ' + pairs + ') '
    objects = prior.pg_rows(base + "SELECT DISTINCT o.* FROM raw_duck.bucket_objects_current o JOIN names n ON regexp_replace(o.key,'^.*/','')=n.name AND o.size=n.size WHERE provider='b2' AND bucket='salem-data'")
    occurrences = prior.pg_rows(base + "SELECT DISTINCT o.* FROM raw_duck.source_occurrences o JOIN names n ON regexp_replace(o.path,'^.*/','')=n.name AND o.size=n.size")
    identities = []
    md5s = set()
    historical_keys = set()
    for o in occurrences:
        md5 = o.get('md5') or (o.get('metadata') or {}).get('md5_proxy')
        if md5 and re.fullmatch('[0-9a-fA-F]{32}',md5):
            md5s.add((md5.lower(),o['size']))
        if o.get('b2_key'):
            historical_keys.add((o['b2_key'],o['size']))
    if md5s:
        values = ','.join('('+literal(md5)+','+str(size)+')' for md5,size in sorted(md5s))
        identities += prior.pg_rows('WITH candidates(md5,size) AS (VALUES '+values+
            ') SELECT DISTINCT b.sha1,b.size FROM raw_duck.md5_sha1_bridge_20261002 b JOIN candidates c USING(md5,size)')
    if historical_keys:
        values = ','.join('('+literal(key)+','+str(size)+')' for key,size in sorted(historical_keys))
        identities += prior.pg_rows('WITH candidates(key,size) AS (VALUES '+values+
            ') SELECT DISTINCT b.sha1,b.size FROM raw_duck_superseded.b2_intake_objects_20260914 b JOIN candidates c USING(key,size)')
    unique = {(r['sha1'],r['size']) for r in identities if r.get('sha1') and re.fullmatch('[0-9a-f]{40}',r['sha1'])}
    if unique:
        values = ','.join('('+literal(sha1)+','+str(size)+')' for sha1,size in sorted(unique))
        objects += prior.pg_rows('WITH candidates(sha1,size) AS (VALUES '+values+
            ") SELECT DISTINCT o.* FROM raw_duck.bucket_objects_current o JOIN candidates c USING(sha1,size) WHERE provider='b2' AND bucket='salem-data'")
    objects = list({(o['provider'],o['bucket'],o['key']):o for o in objects}.values())
    if len(objects)>2000:
        raise ValueError('bounded_candidate_scope_exceeded')
    prior.write_json(work/'scope.json', {'at': prior.stamp(), 'host': 'ovh-files',
      'zero_list_sha256': prior.digest(ZERO_LIST), 'damaged': damaged,
      'previously_repaired_placements':len(already),
      'objects': objects, 'occurrences': occurrences,
      'historical_hash_identity_candidates':len(unique),
      'coverage': '103 known B2 damaged placements; all catalog source occurrences of their names/sizes; not global'})


def format_check(data, name=''):
    """Validate complete supported images, documents and containers; output evidence only.

    Inputs: complete checksum-verified bytes. Outputs: verified_good or explicit
    unsupported/corrupt status. Effects: bounded parsing and optional isolated media decoding; no extracted pixels
    or private metadata values leave the receipt. Choose for standalone image
    members; archive/attachment completeness and canonical selection are separate.
    """
    if not any(data):
        return {'status': 'all_zero'}
    from PIL import Image, ImageFile
    ImageFile.LOAD_TRUNCATED_IMAGES = False
    if name.lower().endswith(('.heic', '.heif')):
        return heif_check(data)
    if name.lower().endswith('.mp4') and data[4:8] == b'ftyp':
        return media_check(data)
    if name.lower().endswith(('.html','.htm')):
        return html_check(data)
    if data.startswith(b'%PDF-'):
        try:
            from pypdf import PdfReader
            pdf = PdfReader(io.BytesIO(data), strict=True)
            if pdf.is_encrypted:
                return {'status':'unknown', 'reason':'encrypted_pdf'}
            pages = len(pdf.pages)
            if not pages or pages > 1000:
                return {'status':'unknown', 'reason':'pdf_page_budget'}
            for page in pdf.pages:
                if page.get_contents() is not None:
                    page.get_contents().get_data()
                page.extract_text()
            return {'status':'verified_good', 'format':'PDF', 'pages':pages,
                    'check':'strict_pypdf_all_page_streams_and_text', 'external_attachments':'unassessed'}
        except Exception as exc:
            return {'status':'unknown', 'reason':'pdf_validation_failed', 'error_type':type(exc).__name__}
    if data.startswith(b'PK'):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                members = archive.infolist()
                if len(members) > 10000 or sum(m.file_size for m in members) > 128*1024*1024:
                    return {'status':'unknown', 'reason':'zip_expansion_budget'}
                if any(m.flag_bits & 1 for m in members):
                    return {'status':'unknown', 'reason':'encrypted_zip'}
                if archive.testzip() is not None:
                    return {'status':'corrupt', 'reason':'zip_crc_failed'}
                return {'status':'verified_good', 'format':'ZIP', 'members':len(members),
                        'check':'all_zip_member_crc', 'external_members':'unassessed'}
        except Exception as exc:
            return {'status':'corrupt', 'reason':'zip_validation_failed', 'error_type':type(exc).__name__}
    if name.lower().endswith(('.json','.plist')) or data.lstrip().startswith((b'{',b'[')):
        try:
            value = plistlib.loads(data) if name.lower().endswith('.plist') else json.loads(data.decode('utf-8-sig'))
            if not isinstance(value,(dict,list)):
                return {'status':'unknown', 'reason':'unexpected_document_root'}
            return {'status':'verified_good', 'format':'plist' if name.lower().endswith('.plist') else 'JSON',
                    'root_type':type(value).__name__, 'check':'complete_native_parse', 'linked_files':'unassessed'}
        except Exception as exc:
            return {'status':'unknown', 'reason':'native_parse_failed', 'error_type':type(exc).__name__}
    if name.lower().endswith(('.csv','.txt','.md','.py','.vcf')):
        try:
            text = data.decode('utf-8-sig')
            if any(ord(c) < 32 and c not in '\t\r\n' for c in text):
                return {'status':'unknown','reason':'binary_control_characters'}
            if name.lower().endswith('.csv'):
                records = list(csv.reader(io.StringIO(text),strict=True))
                if len(records)<2 or len(records[0])<2 or any(len(v)!=len(records[0]) for v in records):
                    return {'status':'unknown','reason':'csv_structure_unresolved'}
            elif name.lower().endswith('.py'):
                import ast
                ast.parse(text)
            elif name.lower().endswith('.vcf') and not (text.strip().startswith('BEGIN:VCARD') and text.strip().endswith('END:VCARD')):
                return {'status':'unknown','reason':'incomplete_vcard'}
            return {'status':'verified_good','format':name.rsplit('.',1)[-1].lower(),
                    'check':'complete_utf8_and_format_structure', 'linked_files':'unassessed'}
        except Exception as exc:
            return {'status':'unknown','reason':'text_structure_unresolved','error_type':type(exc).__name__}
    if data.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n', b'GIF87a', b'GIF89a')):
        try:
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                frames = getattr(image, 'n_frames', 1)
                if frames > 500 or image.width * image.height * frames > 150_000_000:
                    return {'status': 'unknown', 'reason': 'decoded_image_budget'}
                for frame in range(frames):
                    image.seek(frame)
                    image.load()
                return {'status': 'verified_good', 'format': image.format, 'width': image.width,
                        'height': image.height, 'frames': frames, 'check': 'Pillow.verify+all_frames.load',
                        'pillow_version': Image.__version__, 'embedded_metadata_keys': sorted(image.info)}
        except Exception as exc:
            return {'status': 'corrupt', 'error_type': type(exc).__name__}
    return {'status': 'unknown', 'reason': 'format_validator_not_in_this_slice'}


def heif_check(data):
    """Decode every HEIF image without changing the retained source bytes.

    Inputs: complete checksum-verified candidate bytes. Outputs: decoding evidence
    or an explicit unavailable/corrupt/budget status. Effects: bounded in-memory
    decoding on the VPS; no transcoded replacement or metadata rewrite.
    Choose for HEIC/HEIF candidates previously held for missing format support.
    Byline: Codex / GPT-6 / 2026-10-07.
    """
    try:
        import pillow_heif
    except ImportError:
        return {'status': 'unknown', 'reason': 'heif_decoder_unavailable'}
    try:
        images = pillow_heif.open_heif(io.BytesIO(data), convert_hdr_to_8bit=False)
        if not 0 < len(images) <= 500:
            return {'status': 'unknown', 'reason': 'decoded_image_budget'}
        pixels = sum(image.size[0] * image.size[1] for image in images)
        if pixels > 150_000_000:
            return {'status': 'unknown', 'reason': 'decoded_image_budget'}
        decoded = 0
        for image in images:
            payload = image.data
            if not payload or image.size[0] <= 0 or image.size[1] <= 0:
                return {'status': 'corrupt', 'reason': 'empty_heif_image'}
            decoded += len(payload)
        return {'status': 'verified_good', 'format': 'HEIF', 'frames': len(images),
                'pixels': pixels, 'decoded_bytes': decoded,
                'check': 'libheif_all_images_full_decode',
                'pillow_heif_version': pillow_heif.__version__,
                'auxiliary_images_and_external_members': 'unassessed'}
    except Exception as exc:
        return {'status': 'corrupt', 'reason': 'heif_full_decode_failed',
                'error_type': type(exc).__name__}


def html_check(data):
    """Parse a complete UTF-8 HTML document inertly; return structural evidence or unknown.

    Input: whole checksum-verified bytes. Output: root/body/visible-text evidence.
    Effects: memory-only parse, no scripts, requests or entity resolution. Choose
    for an original HTML member; linked export resources remain unassessed.
    """
    from html.parser import HTMLParser
    class Document(HTMLParser):
        """Observe HTML boundaries and inert visible text; no network or execution effects."""
        def __init__(self):
            """Initialize bounded parse observations; input none, output parser state only."""
            super().__init__(convert_charrefs=True)
            self.opened=[];self.closed=[];self.hidden=0;self.visible=[]
        def handle_starttag(self,tag,attrs):
            """Record structural tags and suppress script/style content; no external effects."""
            self.opened.append(tag)
            if tag in ('script','style'):
                self.hidden+=1
        def handle_endtag(self,tag):
            """Record closing tags; output internal state, no external effects."""
            self.closed.append(tag)
            if tag in ('script','style'):
                self.hidden=max(0,self.hidden-1)
        def handle_data(self,text):
            """Observe substantive visible text without interpreting markup or scripts."""
            if not self.hidden:
                self.visible.append(text.strip())
    try:
        text=data.decode('utf-8-sig')
        if '\x00' in text:
            raise ValueError('binary_control')
        parser=Document();parser.feed(text);parser.close()
        if any(parser.opened.count(t)!=1 or parser.closed.count(t)!=1 for t in ('html','body')) or not text.rstrip().lower().endswith('</html>') or len(' '.join(parser.visible).strip())<20 or parser.hidden:
            return {'status':'unknown','reason':'html_document_structure_incomplete'}
        return {'status':'verified_good','format':'HTML','check':'complete_utf8_inert_html_root_body_and_substantive_text',
                'linked_resources':'unassessed'}
    except Exception as exc:
        return {'status':'unknown','reason':'html_validation_failed','error_type':type(exc).__name__}


def media_check(data):
    """Decode complete MP4 audio/video streams with bounded FFmpeg; return integrity evidence.

    Input: checksum-verified complete bytes. Output: decoded stream progress or
    explicit unknown. Effects: isolated decoder subprocess and anonymous seekable
    memory descriptor; 120-second wall, 90-second CPU and 768-MiB address-space limits. Choose
    over a header/probe check when admitting a standalone recovered media member.
    """
    def limits():
        """Limit the decoder child resources; input none, output none, child-only effects."""
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(768*1024*1024,768*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(90,90))
    try:
        fd=os.memfd_create('restoration-mp4',os.MFD_CLOEXEC)
        try:
            with os.fdopen(os.dup(fd),'wb') as stream:
                stream.write(data)
            os.lseek(fd,0,os.SEEK_SET)
            proc=subprocess.run(['ffmpeg','-hide_banner','-v','error','-xerror',
                '-max_alloc','67108864','-err_detect','explode','-threads','1',
                '-i','/proc/self/fd/'+str(fd),'-map','0:v?','-map','0:a?','-threads','1',
                '-progress','pipe:1','-nostats','-f','null','-'],
                capture_output=True,timeout=120,preexec_fn=limits,pass_fds=(fd,))
        finally:
            os.close(fd)
        progress={}
        for line in proc.stdout.decode('utf-8','replace').splitlines():
            if '=' in line:
                key,value=line.split('=',1);progress[key]=value
        if proc.returncode or proc.stderr.strip() or progress.get('progress')!='end' or int(progress.get('out_time_us','0'))<=0:
            return {'status':'unknown','reason':'full_media_decode_failed',
                    'decoder_exit':proc.returncode,'decoder_diagnostic_sha256':hashlib.sha256(proc.stderr).hexdigest()}
        return {'status':'verified_good','format':'MP4','check':'ffmpeg_complete_audio_video_decode_xerror',
                'decoded_frames':int(progress.get('frame','0')),'decoded_duration_us':int(progress['out_time_us'])}
    except Exception as exc:
        return {'status':'unknown','reason':'media_validation_unavailable_or_budget','error_type':type(exc).__name__}


def validate(work):
    """Validate exact live B2 versions and full zero payloads; write evidence without changing sources."""
    s = prior.read_json(work/'scope.json')
    b2 = RepairB2()
    previous = {}
    for previous_path in sorted(ROOT.glob('zero-repair-*/validation.json')):
        if previous_path.parent == work:
            continue
        for r in prior.read_json(previous_path)['rows']:
            if 'version' in r and r.get('status') in ('verified_good','all_zero','corrupt'):
                previous[r['version']['fileId']] = (r,previous_path)
    keys = {o['key'] for o in s['objects']} | {r['dest_key'] for r in s['damaged']}
    results, total, cache = [], 0, {}
    for key in sorted(keys):
        row = {'key': key, 'at': prior.stamp()}
        try:
            visible = b2.visible(key)
            if not visible:
                row['status'] = 'absent'
            else:
                version = b2.call('b2_get_file_info', {'fileId': visible['fileId']})
                row['version'] = version
                fid, size = version['fileId'], version['contentLength']
                if fid in previous:
                    old, previous_path = previous[fid]
                    row.update({k:v for k,v in old.items() if k not in ('key','at','version')})
                    row['reused_exact_version_proof'] = {'path':str(previous_path), 'sha256':prior.digest(previous_path)}
                elif fid in cache:
                    row.update(cache[fid])
                elif size > MAX_BODY or total + size > MAX_TOTAL:
                    row.update(status='unknown', reason='read_budget')
                else:
                    data = b2.body(version)
                    total += len(data)
                    row.update(format_check(data,key))
                    row.update(bytes_read=len(data), sha256=hashlib.sha256(data).hexdigest(),
                               sha1=hashlib.sha1(data).hexdigest(), md5=hashlib.md5(data).hexdigest())
                    cache[fid] = {k:v for k,v in row.items() if k not in ('key','at','version')}
        except Exception as exc:
            row.update(status='unknown', error_type=type(exc).__name__)
        results.append(row)
        print(json.dumps({'checked':len(results), 'total':len(keys), 'bytes_read':total}), flush=True)
    prior.write_json(work/'validation.json', {'at':prior.stamp(), 'bytes_read':total, 'rows':results})


def context_matches(damaged_key, source_path):
    """Require matching original parent/filename context, beyond basename and byte length.

    Inputs: damaged placement and original occurrence path. Output: boolean.
    Effects: none. Choose as an additional conservative binding; never fabricate
    source equivalence for different album or export directories.
    """
    a, b = damaged_key.split('/'), source_path.replace('\\','/').split('/')
    return len(a) >= 3 and len(b) >= 3 and a[-3:] == b[-3:]


def select(work):
    """Build a bounded repair manifest from unique valid bytes and native source hashes.

    Inputs: pinned scope and full-version validations. Outputs: per-placement
    replace/hold decisions with source observations. Effects: derived writes only.
    Choose for zero-member replacement; this does not collapse source units or
    independently declare the oldest/richest canonical survivors.
    """
    s, v = prior.read_json(work/'scope.json'), prior.read_json(work/'validation.json')
    checks = {r['key']:r for r in v['rows']}
    rows = []
    for damaged in s['damaged']:
        result = {'damaged':damaged, 'action':'hold'}
        bad = checks.get(damaged['dest_key'], {})
        if bad.get('status') != 'all_zero' or bad.get('sha1') != damaged['sha1']:
            result['reason'] = 'quarantined_damage_not_verified'
        else:
            candidates = []
            for c in v['rows']:
                if c.get('status') != 'verified_good' or c['bytes_read'] != damaged['size']:
                    continue
                bindings = [o for o in s['occurrences'] if o['native_hash_kind']=='sha256'
                            and o['native_hash']==c['sha256'] and context_matches(damaged['src_key'],o['path'])]
                if bindings:
                    candidates.append({'check':c, 'bindings':bindings})
            hashes = {c['check']['sha256'] for c in candidates}
            if len(hashes) != 1:
                result.update(reason='no_unambiguous_source_bound_valid_copy', valid_content_variants=len(hashes))
            else:
                chosen = sorted(candidates, key=lambda c:c['check']['key'])[0]
                result.update(action='replace_absent', replacement=chosen,
                              reason='full_zero_verified; unique_decodable_content; native_sha256_and_original_path_context_match')
        rows.append(result)
    prior.write_json(work/'repair_manifest.json', {'at':prior.stamp(), 'rows':rows,
      'counts':dict(collections.Counter(r['action'] for r in rows)), 'local_sources_changed':0})


def copy(work):
    """Execute only pinned replacement rows as server-side copies into absent original placements.

    Inputs: immutable repair manifest. Outputs: append-only per-operation receipts.
    Effects: new B2 versions retaining native metadata; no damaged/source deletion.
    Choose only for the owner's authorized zero replacement, with retries disabled.
    """
    manifest = prior.read_json(work/'repair_manifest.json')
    b2, results = RepairB2(), []
    for row in manifest['rows']:
        if row['action'] != 'replace_absent':
            continue
        dest = row['damaged']['src_key']
        check = row['replacement']['check']
        result = {'dest_key':dest, 'source_file_id':check['version']['fileId'],
                  'source_sha256':check['sha256'], 'at':prior.stamp()}
        try:
            version = b2.call('b2_get_file_info', {'fileId':result['source_file_id']})
            if version != check['version']:
                raise ValueError('validated_source_metadata_changed')
            current = b2.visible(dest)
            if current:
                result.update(status='destination_occupied', current=current)
            else:
                copied = b2.copy(version, dest)
                result.update(status='copied_pending_independent_readback', copied=copied)
        except Exception as exc:
            result.update(status='failed', error_type=type(exc).__name__)
        prior.write_json(work/('copy-' + hashlib.sha256(dest.encode()).hexdigest() + '.json'), result)
        results.append(result)
    prior.write_json(work/'copy_results.json', {'at':prior.stamp(), 'rows':results})


def readback(work):
    """Independently re-read exact resulting versions through EOF and verify visible placement.

    Inputs: copy receipts. Outputs: final per-file integrity/metadata readbacks and
    hashes of derived receipts. Effects: read-only B2 and new derived files.
    Choose after copy; catalog/projection success is not inferred from this stage.
    """
    copies = prior.read_json(work/'copy_results.json')
    b2, rows = RepairB2(), []
    for r in copies['rows']:
        result = {'dest_key':r['dest_key'], 'status':r['status']}
        if 'copied' in r:
            try:
                current = b2.visible(r['dest_key'])
                version = b2.call('b2_get_file_info', {'fileId':r['copied']['fileId']})
                data = b2.body(version)
                source = b2.call('b2_get_file_info', {'fileId':r['source_file_id']})
                if not current or current['fileId'] != version['fileId']:
                    raise ValueError('visible_version_changed')
                if hashlib.sha256(data).hexdigest() != r['source_sha256'] or version['fileInfo'] != source['fileInfo']:
                    raise ValueError('full_hash_or_native_metadata_changed')
                result.update(status='replacement_verified', file_id=version['fileId'],
                              sha256=r['source_sha256'], size=len(data), native_metadata_preserved=True)
            except Exception as exc:
                result.update(status='readback_failed', error_type=type(exc).__name__)
        rows.append(result)
    prior.write_json(work/'readback.json', {'at':prior.stamp(), 'host':'ovh-files', 'rows':rows,
      'counts':dict(collections.Counter(r['status'] for r in rows)),
      'catalog_update':'pending_governed_registration', 'index_refresh':'not_run',
      'local_sources_changed':0, 'damaged_versions_deleted':0,
      'receipt_hashes':{p.name:prior.digest(p) for p in sorted(work.glob('*.json'))}})


def main():
    """Dispatch one allowlisted Temporal stage; inputs CLI, output receipts, stage-specific effects."""
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['scope','validate','select','copy','readback'])
    parser.add_argument('--work', required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve()
    if work.parent != ROOT or not work.name.startswith('zero-repair-'):
        raise ValueError('invalid_receipt_path')
    globals()[args.stage](work)


if __name__ == '__main__':
    main()
