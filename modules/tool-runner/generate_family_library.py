"""Copy reviewed Family Court source units without modifying the canonical plugin.

Inputs: --source canonical family-court-toolkit directory and --output new bundle
directory. Output: byte-identical source files, SHA-256 manifest and Git attributes. Effects:
local additive writes only; refuses to overwrite changed files or follow symlinks.
Run after source/privacy review; this is packaging, not legal-source validation.
Private case files, runtime code/configuration, and unpublished treatise drafts are
outside the explicit allowlist. No network or case-store operations are performed.
"""
import argparse
import hashlib
import json
from pathlib import Path

SOURCE_ROOT = Path('E:/AI_Workspace/plugins/plugins/family-court-toolkit')
OUTPUT_ROOT = Path(__file__).parent / 'family-library'
TREES = ('skills', 'commands', 'agents', 'content/toolkit', 'content/tools')
FILES = ('LICENSE', 'content/custody-guide/GUARDRAILS.md',
         'content/custody-guide/UPDATE_POLICY.md',
         'content/custody-guide/MICOURT-CASE-SEARCH-INTEGRATION.md')
SUFFIXES = {'.md', '.json', '.csv', '.yaml', '.yml', '.py', '.txt'}


def source_files(source):
    """Select approved instruction/reference units, excluding examples, caches and tests.

    Input: canonical plugin root. Output: sorted resolved file list. No mutations;
    unsafe symlink or unexpected suffix fails rather than silently broadening scope.
    """
    chosen = set()
    for tree in TREES:
        for path in (source / tree).rglob('*'):
            relative = path.relative_to(source)
            if any(part in {'tests', 'examples', '__pycache__', '.pytest_cache'} for part in relative.parts):
                continue
            if path.is_symlink():
                raise ValueError('Symlinks are not approved source units: ' + str(relative))
            if path.suffix == '.log':
                continue
            if path.is_file():
                if path.suffix not in SUFFIXES:
                    raise ValueError('Review unexpected source type: ' + str(relative))
                chosen.add(path)
    chosen.update(source / name for name in FILES if (source / name).is_file())
    return sorted(chosen)


def generate(source=SOURCE_ROOT, output=OUTPUT_ROOT):
    """Create an additive byte-preserved library and a deterministic provenance manifest.

    Inputs: reviewed source and destination paths. Output: manifest dict. Writes
    approved source copies, manifest and attributes; refuses changed destination bytes.
    """
    source = source.resolve()
    output = output.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError('Output must not modify the canonical source plugin.')
    entries = []
    for path in source_files(source):
        relative = path.relative_to(source).as_posix()
        data = path.read_bytes()
        destination = output / relative
        if destination.exists() and destination.read_bytes() != data:
            raise ValueError('Changed bundle file must be reviewed/quarantined first: ' + relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        kind = 'skill' if relative.startswith('skills/') and path.name == 'SKILL.md' else 'resource'
        if relative.startswith('commands/'): kind = 'command'
        if relative.startswith('agents/'): kind = 'agent'
        entries.append({'path': relative, 'source': relative, 'sha256': hashlib.sha256(data).hexdigest(),
                        'bytes': len(data), 'kind': kind})
    manifest = {'format': 'propria-family-library/v1', 'source_plugin': 'family-court-toolkit',
                'source_version': json.loads((source / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))['version'],
                'source_root': source.as_posix(), 'files': entries,
                'counts': {kind: sum(entry['kind'] == kind for entry in entries) for kind in ('skill', 'command', 'agent', 'resource')},
                'excluded': ['Private case data and credentials', 'mcp-app runtime, hooks and connection configuration',
                             'Unpublished custody-guide drafts, council deliberations and archived source corpus',
                             'Examples, tests, diagnostic logs and caches'],
                'limitations': ['Historical tool counts/local-server descriptions are source text, not current runtime claims.',
                                'Preservation does not validate legal currency or satisfy attorney-review publication gates.',
                                'Missing private treatise references remain with the canonical plugin and hosted console.'],
                'compatibility_aliases': 'Export adds references/<member> aliases for sibling skills without changing originals.'}
    output.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(manifest, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    destination = output / 'manifest.json'
    if destination.exists() and destination.read_bytes() != encoded:
        raise ValueError('Changed manifest must be reviewed/quarantined first.')
    destination.write_bytes(encoded)
    attributes = output / '.gitattributes'
    preserved = b'* -text -eol\n'
    if attributes.exists() and attributes.read_bytes() != preserved:
        raise ValueError('Changed bundle attributes must be reviewed/quarantined first.')
    attributes.write_bytes(preserved)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE_ROOT)
    parser.add_argument('--output', type=Path, default=OUTPUT_ROOT)
    args = parser.parse_args()
    result = generate(args.source, args.output)
    print(json.dumps({'files': len(result['files']), 'counts': result['counts']}))
