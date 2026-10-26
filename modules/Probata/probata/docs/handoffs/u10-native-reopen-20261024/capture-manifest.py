"""Capture compile inputs and final synthetic database state without changing them."""
import hashlib, json, pathlib, subprocess
base = pathlib.Path('/home/kasm-user/wb-u10-native-edit-20261024')
root = base / 'engine'
overlay = json.loads((base / 'reader-overlay.json').read_text())['Replace']
items = []
for p in sorted(root.rglob('*')):
    if not p.is_file() or 'vendor' in p.relative_to(root).parts:
        continue
    if p.suffix not in ('.go', '.sql') and p.name not in ('go.mod', 'go.sum'):
        continue
    actual = pathlib.Path(overlay.get(str(p), str(p)))
    raw = actual.read_bytes()
    items.append({'path': p.relative_to(root).as_posix(), 'overlay': actual != p,
                  'sha256': hashlib.sha256(raw).hexdigest(),
                  'lf_sha256': hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest()})
vendor = root / 'vendor/modules.txt'
receipt = {'dependency_commit': 'c1d778a35db9b2e26fcc72e485fa7feaf89fd398',
           'note': 'Go and SQL source inventory, not a claim every listed file was compiled; vendor contents beyond modules.txt not independently hashed.',
           'vendor_modules_sha256': hashlib.sha256(vendor.read_bytes()).hexdigest(),
           'inputs': items}
(base / 'reopen-receipts/source-manifest.json').write_text(json.dumps(receipt, indent=2)+'\n')
print(len(items), 'source inputs captured')
