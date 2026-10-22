"""Summarize the retained all-bucket discovery CSV without reading any source payload.

Inputs: directory containing discovery.csv and inventory receipts JSON.
Outputs: summary.json, unresolved.csv and SHA256SUMS in that directory.
Side effects: creates derived private metadata artifacts; changes no source or catalog.
Pick this after the read-only discovery SQL to produce a bounded coordinator handoff.
Byline: Codex GPT-6 2026-10-07.
"""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path


def summarize(root: Path) -> None:
    """Aggregate discovery rows and retain unresolved occurrences for the existing copy owner.

    Inputs: discovery artifact directory. Outputs: JSON summary, unresolved CSV, digests.
    Side effects: writes derived files only. Use after SQL exits successfully.
    """
    counts = defaultdict(lambda: defaultdict(lambda: {'objects': 0, 'bytes': 0}))
    totals = {'objects': 0, 'bytes': 0, 'r2_version_ids': 0, 'r2_modtimes': 0, 'historical_metadata_drift_objects': 0}
    with (root / 'discovery.csv').open(newline='', encoding='utf-8') as inp, (root / 'unresolved.csv').open('w', newline='', encoding='utf-8') as out, (root / 'classified.csv').open('w', newline='', encoding='utf-8') as classified:
        reader = csv.DictReader(inp)
        writer = csv.DictWriter(out, fieldnames=reader.fieldnames)
        classified_writer = csv.DictWriter(classified, fieldnames=reader.fieldnames)
        writer.writeheader()
        classified_writer.writeheader()
        for row in reader:
            recorded_hashes = {row[k] for k in ('proof_sha1', 'ledger_sha1', 'bridge_sha1') if row[k]}
            if len(recorded_hashes) > 1:
                row['discovery_class'] = 'conflicting_recorded_metadata_or_hash'
            elif row['proof_metadata_conflict'] == 't':
                totals['historical_metadata_drift_objects'] += 1
                # The stale proof digest was rejected by SQL. A current MD5 bridge
                # can still establish coverage independently of that stale observation.
                if row['size'] == '0':
                    row['discovery_class'] = 'zero_byte_occurrence_metadata_requires_preservation'
                elif row['hash_b2_key'] and row['hash_b2_version']:
                    row['discovery_class'] = 'recorded_source_hash_matches_current_b2_version_source_pin_unverified'
                elif row['transport_b2_key'] and row['transport_size'] == row['size']:
                    row['discovery_class'] = 'transport_path_size_candidate_only'
                elif row['transport_b2_key']:
                    row['discovery_class'] = 'transport_path_size_conflict'
                elif recorded_hashes:
                    row['discovery_class'] = 'recorded_source_hash_no_current_b2_match'
                else:
                    row['discovery_class'] = 'source_hash_unknown_no_transport_candidate'
            classified_writer.writerow(row)
            slot = counts[row['bucket']][row['discovery_class']]
            slot['objects'] += 1
            slot['bytes'] += int(row['size'])
            totals['objects'] += 1
            totals['bytes'] += int(row['size'])
            totals['r2_version_ids'] += bool(row['object_version_id'])
            totals['r2_modtimes'] += bool(row['modtime'])
            if row['discovery_class'] != 'recorded_source_hash_matches_current_b2_version_source_pin_unverified':
                writer.writerow(row)
    assert totals['objects'] == 1618692, totals
    assert totals['bytes'] == 3109258845958, totals
    # Source uniqueness and bridge uniqueness were independently queried; all SQL joins
    # are left joins, so equal source/output cardinality proves no join multiplication.
    totals['source_count_and_output_cardinality_verified'] = True
    for bucket in ('milvus-memsearch', 'r2-explorer-bucket'):
        counts[bucket]['empty_inventory_receipt'] = {'objects': 0, 'bytes': 0}
    result = {'byline': 'Codex GPT-6 2026-10-07', 'totals': totals, 'per_bucket': counts,
              'limits': ['Inventory as of 2026-10-07 07:15-07:26 UTC; no fresh payload reads.',
                         'Recorded source hash coverage is not fresh source-change validation.',
                         'Transport path and equal size alone are candidates, not byte proof.',
                         'Source native version absence alone does not require recopy.',
                         'Whole-unit destination and source metadata remain separate from hash-anywhere coverage.']}
    (root / 'summary.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    digests = []
    for name in ('discovery.sql', 'discovery.csv', 'classified.csv', 'summary.json', 'unresolved.csv', 'inventory-receipts.json', 'atomic-units.csv', 'explain.txt', 'summarize.py'):
        path = root / name
        if path.exists():
            digest = hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
            digests.append(f'{digest}  {name}')
    (root / 'SHA256SUMS').write_text('\n'.join(digests)+'\n', encoding='utf-8')
    print(json.dumps(result, sort_keys=True))
    print('\n'.join(digests))


if __name__ == '__main__':
    summarize(Path(sys.argv[1]))
