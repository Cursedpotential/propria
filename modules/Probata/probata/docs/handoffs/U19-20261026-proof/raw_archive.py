"""Package exact committed U19 web blobs without Git archive line-ending conversion.

Inputs: final source ref and Git tree. Output: raw-source.tar and line-ending comparison.
Effects: writes only proof files. Use for Linux source verification from a Windows checkout.
"""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

ref = '28605226289e7a316441f14fa0e8db51871a8b5d'
proof = Path('modules/Probata/probata/docs/handoffs/U19-20261026-proof')
old = json.loads((proof / 'source-readback.json').read_text())
paths = [entry['path'] for entry in old['sources']]
raw = subprocess.check_output(['git', 'cat-file', '--batch'], input=''.join(f'{ref}:{path}\n' for path in paths).encode())
offset = 0
differences = []
with tarfile.open(proof / 'raw-source.tar', 'w') as archive:
    for entry in old['sources']:
        end = raw.index(b'\n', offset)
        oid, kind, size = raw[offset:end].decode().split()
        assert kind == 'blob'
        offset = end + 1
        blob = raw[offset:offset + int(size)]
        offset += int(size) + 1
        sha = hashlib.sha256(blob).hexdigest()
        if sha != entry['current_sha256']:
            differences.append({'path': entry['path'], 'raw_sha256': sha, 'old_archive_sha256': entry['current_sha256'], 'crlf_export_explains_difference': hashlib.sha256(blob.replace(b'\n', b'\r\n')).hexdigest() == entry['current_sha256']})
        member = tarfile.TarInfo(entry['path'])
        member.size = len(blob)
        member.mode = 0o644
        archive.addfile(member, io.BytesIO(blob))
(proof / 'archive-line-ending-differences.json').write_text(json.dumps(differences, indent=2))
print(json.dumps({'raw_archive_sha256': hashlib.sha256((proof / 'raw-source.tar').read_bytes()).hexdigest(), 'files': len(paths), 'differences': len(differences), 'all_explained_by_crlf': all(x['crlf_export_explains_difference'] for x in differences)}))
