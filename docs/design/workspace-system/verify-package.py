"""Build design-only token projections and verify the approval package.

Inputs: files in this documentation directory and the exact owner PNG on first use.
Outputs: tokens.css, validation-report.json, and approval-manifest.json.
Side effects: writes only those package artifacts and copies the reference if absent.
Use for documentation integrity; this does not run or validate the application.
"""

from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re
import shutil
import struct
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent
REFERENCE = Path('F:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png')
IMAGE_HASH = '03c8f30f95204e5da105ad038305e9e7d68348a7d30b753ac536062f3a296241'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def luminance(value):
    rgb = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb]
    return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    values = sorted([luminance(a), luminance(b)])
    return (values[1] + 0.05) / (values[0] + 0.05)


tokens = json.loads((ROOT / 'tokens.json').read_text(encoding='utf-8'))
css = ['/* Proposed design artifact. Not imported by the application. */', tokens['scope'] + ' {']
for category in ('color', 'font', 'radius', 'shadow'):
    for key, value in tokens[category].items():
        css.append(f'  --pw-{category}-{key}: {value};')
for category in ('space', 'layout', 'breakpoint', 'focus'):
    for key, value in tokens[category].items():
        css.append(f'  --pw-{category}-{key}: {value}px;')
for key, roles in tokens['type'].items():
    for prop, value in roles.items():
        unit = '' if prop == 'weight' else 'px'
        css.append(f'  --pw-type-{key}-{prop}: {value}{unit};')
for key, value in tokens['motion'].items():
    css.append(f'  --pw-motion-{key}: {value}ms;')
for key, value in tokens['icon'].items():
    css.append(f'  --pw-icon-{key}: {value}px;')
css.append('}')
css_text = '\n'.join(css) + '\n'
(ROOT / 'tokens.css').write_text(css_text, encoding='utf-8', newline='\n')

image = ROOT / 'assets' / 'approved-workspace.png'
image.parent.mkdir(parents=True, exist_ok=True)
if not image.exists():
    if sha(REFERENCE) != IMAGE_HASH:
        raise RuntimeError('Original reference hash mismatch; copy refused.')
    shutil.copyfile(REFERENCE, image)
image_bytes = image.read_bytes()
dimensions = struct.unpack('>II', image_bytes[16:24])
checks = [dict(check='reference_hash', passed=sha(image) == IMAGE_HASH),
          dict(check='reference_dimensions', passed=dimensions == (1672, 941), actual=list(dimensions))]

broken = []
for doc in sorted(ROOT.glob('*.md')):
    for target in re.findall(r'\]\(([^\n)]+)\)', doc.read_text(encoding='utf-8')):
        target = target.strip('<>')
        if re.match(r'^(https?:|#|mailto:)', target):
            continue
        path = unquote(target.split('#')[0])
        if not (doc.parent / path).exists() and path not in ('approval-manifest.json',):
            broken.append(dict(file=doc.name, target=target))
checks.append(dict(check='local_markdown_links', passed=not broken, broken=broken))

pairs = []
color = tokens['color']
for background in ('canvas', 'surface', 'surface-raised', 'surface-hover', 'surface-selected'):
    for foreground in ('text-primary', 'text-secondary', 'text-muted', 'accent', 'positive', 'attention', 'danger'):
        pairs.append((foreground, background, 4.5))
pairs += [('on-accent', 'accent', 4.5), ('on-accent', 'accent-hover', 4.5)]
for background in ('canvas', 'surface', 'surface-raised', 'surface-hover', 'surface-selected'):
    pairs.append(('border-control', background, 3))
for foreground, background, minimum in pairs:
    ratio = contrast(color[foreground], color[background])
    checks.append(dict(check='token_contrast', foreground=foreground, background=background,
                       ratio=round(ratio, 3), minimum=minimum, passed=ratio >= minimum))
checks.append(dict(check='css_unique_properties', passed=len(re.findall(r'--pw-[\w-]+:', css_text)) == len(set(re.findall(r'--pw-[\w-]+:', css_text)))))

governed = sorted([p for p in ROOT.iterdir() if p.suffix == '.md' and p.name not in ('TASKS.md', 'APPROVAL.md')] +
                  [ROOT / 'tokens.json', ROOT / 'tokens.css', image])
members = [dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(p), bytes=p.stat().st_size) for p in governed]
digest_input = ''.join(f"{m['sha256']}  {m['path']}\n" for m in members).encode()
digest = hashlib.sha256(digest_input).hexdigest()
manifest = dict(version=tokens['version'], status='proposed-for-owner-approval',
                scope='Workbench design documents and token proposal only', package_sha256=digest,
                digest_method='SHA256 of sorted per-member SHA256 + two spaces + relative path + LF; ordered by absolute path',
                owner_approval=None, implementation_authorized=False, files=members,
                excluded_administrative_files=['TASKS.md', 'APPROVAL.md', 'verify-package.py', 'validation-report.json', 'approval-manifest.json', 'docstore-receipt.json'])
approval_path = ROOT / 'APPROVAL.md'
if approval_path.exists():
    approval_text = approval_path.read_text(encoding='utf-8')
    approved_digest = re.search(r'Exact reviewed package digest: `([a-f0-9]{64})`', approval_text).group(1)
    unchanged = digest == approved_digest
    manifest.update(status='approved-baseline' if unchanged else 'changed-since-approval',
                    owner_approval=dict(actor='Matthew', at='2026-11-05T14:26:00-05:00', source='APPROVAL.md',
                                        reviewed_package_sha256=approved_digest), implementation_authorized=unchanged)
    checks.append(dict(check='approved_baseline_unchanged', passed=unchanged))
(ROOT / 'approval-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
report = dict(checked_at=datetime.now(timezone.utc).isoformat(), package_sha256=digest,
              checks=checks, passed=all(c['passed'] for c in checks),
              limits=['No application implementation, rendered UI, runtime, accessibility interaction or deployment verification.',
                      'Contrast checks cover listed solid token pairs, not every possible rendered composite.',
                      'Web source verification is recorded in donor/source documents; this checks local links only.'])
(ROOT / 'validation-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
print(json.dumps(dict(passed=report['passed'], checks=len(checks), files=len(members), package_sha256=digest,
                      failures=[c for c in checks if not c['passed']]), indent=2))
