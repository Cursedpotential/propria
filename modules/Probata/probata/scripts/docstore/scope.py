"""Approved Docstore roots and stable identities. Repository and staged layouts are distinct."""

ROOTS = {
    'propria': ('docs', 'propria/docs/'),
    'probata': ('docs/probata', 'docs/'),
    'consignatio': ('docs/consignatio', 'consignatio/docs/'),
    'consignatio-intake': ('docs/consignatio-intake', 'consignatio/Intake/docs/'),
    'advocatio': ('docs/advocatio', 'advocatio/docs/'),
    'vestigia': ('docs/vestigia', 'vestigia/traceiq-rebuild/docs/'),
    'family-court-workbench': ('docs/family-court', 'family-court-workbench/docs/'),
}


# Runtime staging aliases above are intentionally stable. These are the actual
# repository owners, not junctions; the projector translates between layouts.
REPOSITORY_ROOTS = {
    'propria': 'docs',
    'probata': 'modules/Probata/probata/docs',
    'consignatio': 'modules/Consignatio/docs',
    'consignatio-intake': 'modules/Consignatio/Intake/docs',
    'advocatio': 'modules/Legal-desktop/docs',
    'vestigia': 'modules/vestigia-geodata_processor/vestigia/docs',
    'family-court-workbench': 'modules/family-court/workbench/docs',
}

HISTORICAL_EXCLUSIONS = (
    'archive/**', '**/archive/**', 'adr/generated/**', '**/adr/generated/**',
    'adr/00*.md', '**/adr/00*.md', 'DECISION_LOG.md', '**/DECISION_LOG.md',
    'agents-md-restructure/**', '**/agents-md-restructure/**',
)


def registry_layout(payload):
    # An existing deployed registry without a layout is the staged mirror.
    layout = payload.get('layout', 'staged')
    if layout not in ('repository', 'staged'):
        raise ValueError('Unknown Docstore registry layout')
    return layout


def validate_registry(payload):
    layout = registry_layout(payload)
    active = [p for p in payload.get('projects', []) if p.get('registration_status') == 'active']
    if len(active) != len(ROOTS) or {p.get('project_id') for p in active} != set(ROOTS):
        raise ValueError(
            f'Docstore requires exactly the {len(ROOTS)} approved docs roots: '
            f'{", ".join(sorted(ROOTS))}'
        )
    for entry in active:
        staged_root, prefix = ROOTS[entry['project_id']]
        root = REPOSITORY_ROOTS[entry['project_id']] if layout == 'repository' else staged_root
        if entry.get('source_root', '').replace('\\', '/').rstrip('/') != root:
            raise ValueError(
                f"Source root is outside approved docs scope: {entry['project_id']} "
                f"declares {entry.get('source_root')!r}, approved is {root!r} "
                f'(registry layout: {layout})'
            )
        if entry.get('canonical_prefix') != prefix:
            raise ValueError(
                f"Canonical prefix change requires an identity migration: "
                f"{entry['project_id']} declares {entry.get('canonical_prefix')!r}, "
                f'the store was built with {prefix!r}'
            )
        if entry.get('ingestion_status') == 'excluded' or not entry.get('required', True):
            raise ValueError(f"All {len(ROOTS)} roots are required: {entry['project_id']} is not")
        exclusions = entry.get('excluded_patterns', [])
        if 'private/**' not in exclusions or '**/to_be_deleted/**' not in exclusions:
            raise ValueError(
                f"Private/quarantine exclusions are mandatory: {entry['project_id']} "
                f'must exclude both private/** and **/to_be_deleted/**'
            )
    return payload
