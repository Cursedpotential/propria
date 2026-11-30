"""Portable, source-safe Vault, Cell and Package sidecars with JSON, YAML, optional Parquet."""
from __future__ import annotations
import json
from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timezone
import yaml
from .models import Container,Package,DiscoveryReport,InventoryRow
from .metadata_paths import CELL_METADATA, VAULT_METADATA, package_metadata_prefix

SCHEMA_VERSION='1.0.0'


def validate_report(report:DiscoveryReport)->None:
    ids=[c.id for c in report.containers]
    if len(set(ids))!=len(ids):raise ValueError('Duplicate container ID')
    pkg_ids=[p.id for p in report.packages]
    if len(pkg_ids)!=len(set(pkg_ids)):raise ValueError('Duplicate package ID')
    for p in report.packages:
        if p.container_id not in ids:raise ValueError('Package references unknown container')
        if p.selection not in ('pending','keep','exclude','priority','review'):raise ValueError('Invalid selection')
        if not p.group_key:raise ValueError('Empty package group key')


def source_manifest(report:DiscoveryReport,container:Container)->dict:
    known=set(container.members)
    original=[row.as_dict() for row in report.inventory if row.kind=='file' and row.path in known]
    pkg=[p for p in report.packages if p.container_id==container.id and p.selection=='keep']
    return {'schema_version':SCHEMA_VERSION,'manifest_type':'container_manifest','kind':'container_manifest','container':container.as_dict(),
      'source_occurrences':original,'package_ids':[p.id for p in pkg],
      'discovered_package_candidates':len([p for p in report.packages if p.container_id==container.id and p.selection!='keep']),
      'unassigned_in_packages':sorted(known-{x.path for p in pkg for x in p.members}),
      'verification':{'source_files_untouched':True,'byte_hash_check':'not_automatically_performed',
       'scoped_unresolved':sum(1 for x in report.unresolved if x.get('container_id')==container.id)},
      'generated_by':'container-studio'}


def package_manifest(package:Package)->dict:
    return {'schema_version':SCHEMA_VERSION,'manifest_type':'package_manifest',**package.as_dict()}


def _json(path:Path,value)->None:
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')


def write_sidecars(report:DiscoveryReport,out_root:str|Path,*,source_root:str|Path|None=None,
                  parquet_required:bool=False)->list[dict]:
    """Write into AN EXTERNAL destination only, never inside scanned originals.

    JSONL is an honest fallback if optional pyarrow isn't installed. Parquet files
    are only created when actually valid PyArrow output was generated.
    """
    validate_report(report)
    output=Path(out_root).expanduser().resolve()
    if source_root is not None:
        source=Path(source_root).expanduser().resolve()
        if output==source or output.is_relative_to(source):
            raise ValueError('Sidecar output must be outside the scanned source tree')
    if parquet_required:
        try:import pyarrow  # noqa:F401
        except ImportError as exc:raise RuntimeError('Install container-studio[analytics] for Parquet output') from exc
    results=[]
    for container in report.containers:
        cell = output / container.id
        directory = cell / CELL_METADATA
        directory.mkdir(parents=True,exist_ok=True)
        _json(directory/'manifest.json',source_manifest(report,container))
        (directory/'container.yaml').write_text(yaml.safe_dump(container.as_dict(),sort_keys=False,allow_unicode=True),encoding='utf-8')
        packages=[p for p in report.packages if p.container_id==container.id and p.selection=='keep']
        for p in packages:
            loc = cell / package_metadata_prefix(p.id)
            loc.mkdir(parents=True,exist_ok=True)
            doc=package_manifest(p)
            _json(loc/'manifest.json',doc)
            (loc/'package.yaml').write_text(yaml.safe_dump(doc,sort_keys=False,allow_unicode=True),encoding='utf-8')
        inventory=[x.as_dict() for x in report.inventory if x.kind=='file' and x.path in set(container.members)]
        # Each package includes source pointers; Parquet projectors separately
        # use source_occurrences, package_members, relations and unresolved rows.
        inventory_path=directory/'inventory.parquet'
        format='parquet'
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
            data=[{'uri':r['uri'],'path':r['path'],'size':r['size'],
                   'sha256':r['sha256'],'version_id':r['version_id'],
                   'kind':r['kind'],'archive_uri':r['archive_uri'],
                   'record_pointer':r['record_pointer'],
                   'metadata_json':json.dumps(r['metadata'],ensure_ascii=False)} for r in inventory]
            schema=pa.schema([('uri',pa.string()),('path',pa.string()),('size',pa.int64()),
                ('sha256',pa.string()),('version_id',pa.string()),('kind',pa.string()),
                ('archive_uri',pa.string()),('record_pointer',pa.string()),('metadata_json',pa.string())])
            table=pa.Table.from_pylist(data,schema=schema)
            pq.write_table(table,inventory_path)
        except ImportError:
            format='jsonl_fallback_optional_pyarrow_not_installed'
            inventory_path=directory/'inventory.jsonl'
            inventory_path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in inventory),encoding='utf-8')
        _json(directory/'verification.json',{'schema_version':SCHEMA_VERSION,
            'state':'pending_integrity_verification','issues':[x for x in report.unresolved if x.get('container_id')==container.id],
            'inventory_format':format})
        results.append({'container_id':container.id,'path':str(directory),
                        'packages':len(packages),'inventory_format':format})
    vault_metadata = output / VAULT_METADATA
    vault_metadata.mkdir(parents=True, exist_ok=True)
    _json(vault_metadata / "manifest.json", {
        "schema_version": SCHEMA_VERSION,
        "manifest_type": "vault_sidecar_index",
        "cells": [
            {"container_id": entry["container_id"],
             "manifest": f"{entry['container_id']}/{CELL_METADATA}/manifest.json"}
            for entry in results
        ],
    })
    return results
