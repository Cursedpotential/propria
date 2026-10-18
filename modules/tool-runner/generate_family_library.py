"""Copy reviewed Family Court source units without modifying the canonical plugin.

Inputs: --source canonical plugin, --output public bundle, and explicit
--private-output outside Git for content/ units. Output: byte-identical public and
private source files, a storage-aware SHA-256 manifest and public Git attributes.
Effects: local additive writes only; refuses changed files, symlinks and private
content without a separate destination outside every Git working tree.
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


def git_working_tree(path):
    """Find an enclosing Git checkout without running Git or reading repository data.

    Input: resolved file or directory path. Output: nearest ancestor containing a
    .git file/directory, or None. No side effects; includes linked worktrees.
    """
    return next((parent for parent in (path, *path.parents) if (parent / '.git').exists()), None)


def generate(source=SOURCE_ROOT, output=OUTPUT_ROOT, private_output=None, manifest_output=None):
    """Create separate public/private source units and a storage-aware manifest.

    Inputs: canonical source, public output, explicit private output outside Git,
    and optional new manifest path for review. Output: manifest dict. Validates
    every destination before writing; changed files require owner review/quarantine.
    Content bytes never enter the public bundle or canonical source directory.
    """
    source = source.resolve()
    output = output.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError('Output must not modify the canonical source plugin.')
    paths = source_files(source)
    has_private = any(path.relative_to(source).parts[0] == 'content' for path in paths)
    if has_private and private_output is None:
        raise ValueError('Local-only content requires explicit --private-output outside Git.')
    private = private_output.resolve() if private_output is not None else None
    if private is not None:
        if git_working_tree(private) is not None:
            raise ValueError('Private output must be outside every Git working tree.')
        if private == source or private.is_relative_to(source) or source.is_relative_to(private):
            raise ValueError('Private output must not contain or modify canonical source.')
        if private == output or private.is_relative_to(output) or output.is_relative_to(private):
            raise ValueError('Private and public output trees must not overlap.')
    if (output / 'content').exists():
        raise ValueError('Public content/ copy must be reviewed/quarantined before generation.')
    entries = []
    writes = []
    for path in paths:
        relative = path.relative_to(source).as_posix()
        data = path.read_bytes()
        storage = 'private' if relative.startswith('content/') else 'public'
        destination = (private if storage == 'private' else output) / relative
        writes.append((destination, data))
        kind = 'skill' if relative.startswith('skills/') and path.name == 'SKILL.md' else 'resource'
        if relative.startswith('commands/'): kind = 'command'
        if relative.startswith('agents/'): kind = 'agent'
        entries.append({'path': relative, 'source': relative, 'sha256': hashlib.sha256(data).hexdigest(),
                        'bytes': len(data), 'kind': kind, 'storage': storage})
    manifest = {'format': 'propria-family-library/v2', 'source_plugin': 'family-court-toolkit',
                'source_version': json.loads((source / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))['version'],
                'source_root': source.as_posix(), 'files': entries,
                'counts': {kind: sum(entry['kind'] == kind for entry in entries) for kind in ('skill', 'command', 'agent', 'resource')},
                'storage_counts': {storage: sum(entry['storage'] == storage for entry in entries) for storage in ('public', 'private')},
                'private_root_required': has_private,
                'excluded': ['Private case data and credentials', 'mcp-app runtime, hooks and connection configuration',
                             'Unpublished custody-guide drafts, council deliberations and archived source corpus',
                             'Examples, tests, diagnostic logs and caches'],
                'limitations': ['Historical tool counts/local-server descriptions are source text, not current runtime claims.',
                                'Preservation does not validate legal currency or satisfy attorney-review publication gates.',
                                'Missing private treatise references remain with the canonical plugin and hosted console.',
                                'All content/ units stay outside Git and require an explicitly configured protected runtime asset root.'],
                'compatibility_aliases': 'Export adds references/<member> aliases for sibling skills without changing originals.'}
    encoded = (json.dumps(manifest, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    destination = manifest_output.resolve() if manifest_output is not None else output / 'manifest.json'
    if destination == source or destination.is_relative_to(source):
        raise ValueError('Manifest output must not modify canonical source.')
    writes.extend(((destination, encoded), (output / '.gitattributes', b'* -text -eol\n')))
    for destination, data in writes:
        if destination.exists() and (not destination.is_file() or destination.read_bytes() != data):
            raise ValueError('Changed destination must be reviewed/quarantined first: ' + str(destination))
    for destination, data in writes:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE_ROOT)
    parser.add_argument('--output', type=Path, default=OUTPUT_ROOT)
    parser.add_argument('--private-output', type=Path, help='Explicit protected asset directory outside every Git checkout.')
    parser.add_argument('--manifest-output', type=Path, help='Optional new manifest path for review; existing differing files are never overwritten.')
    args = parser.parse_args()
    result = generate(args.source, args.output, args.private_output, args.manifest_output)
    print(json.dumps({'files': len(result['files']), 'counts': result['counts'], 'storage_counts': result['storage_counts']}))
