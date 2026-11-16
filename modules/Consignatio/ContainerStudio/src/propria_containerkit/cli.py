# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired); B2 prefix consignatio/ -> archive/, Claude Code · Opus 5.5 · 2026-11-12
"""Container Studio CLI. Read-only by default; explicit sidecar/copy writes only."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .storage import LocalStorage,S3Storage
from .engine import discover,discover_from_catalog,roster
from .catalog import CatalogQuery,ParquetIndex,DuckDBIndex,MemoryIndex
from .inventory import inventory_from_records
from .manifest import write_sidecars,validate_report
from .compare import compare_json_files
from .rules import propose_rule,test_rule,approve_rule
from .detectors import DETECTORS
from .vault import copy_verified_container
from .triage import apply_triage


def _dump(value):
    print(json.dumps(value,indent=2,ensure_ascii=False,default=str))


def _make_storage(args):
    if getattr(args,'drive_folder',None):
        from .drive import GoogleDriveStorage
        return GoogleDriveStorage(args.drive_folder)
    if getattr(args,'bucket',None):
        return S3Storage(bucket=args.bucket,endpoint_url=args.endpoint,region_name=args.region,
                         profile=args.profile,prefix=args.prefix)
    if not args.root:raise ValueError('--root or --bucket or --drive-folder is required')
    return LocalStorage(args.root)


def _discover(args):
    storage=_make_storage(args)
    keep=list(args.keep or [])
    if args.keep_file:
        keep += [x.strip() for x in Path(args.keep_file).read_text(encoding='utf-8').splitlines() if x.strip() and not x.startswith('#')]
    report=discover(storage,provider=args.provider,inspect_zip=args.inspect_zip,
                    source_id=getattr(storage,'identity',None),keep=keep)
    if getattr(args,'triage_file',None):
        import yaml
        data=yaml.safe_load(Path(args.triage_file).read_text(encoding='utf-8'))
        if not isinstance(data,dict):raise ValueError('Triage policy must be mapping')
        apply_triage(report,data)
    return report


def _summary(report):
    return {'status':report.status,'source_occurrences':report.source_observations,
            'containers':len(report.containers),'packages':len(report.packages),
            'kept_packages':sum(p.selection=='keep' for p in report.packages),
            'unresolved_findings':len(report.unresolved),
            'container_summaries':[{'id':c.id,'provider':c.provider,
                'export_key':c.export_key,'account_id':c.account_id,
                'members':len(c.members),'packages':sum(p.container_id==c.id for p in report.packages)} for c in report.containers]}


def _add_source(p):
    group=p.add_mutually_exclusive_group()
    group.add_argument('--root',help='Read-only local directory')
    group.add_argument('--bucket',help='S3-compatible bucket; credentials from runtime SDK')
    group.add_argument('--drive-folder',help='Google Drive folder ID; ADC read-only credentials')
    p.add_argument('--endpoint',help='S3-compatible endpoint URL; B2/R2/AWS supported')
    p.add_argument('--region',help='S3 region')
    p.add_argument('--profile',help='SDK credential profile; never saved to manifests')
    p.add_argument('--prefix',default='',help='Storage key prefix')
    p.add_argument('--provider',choices=['auto','phone','snapchat','facebook','google_takeout','ai_chat','sms_backup','generic'],default='auto')
    p.add_argument('--inspect-zip',action='store_true',help='Read ZIP central directories via seek or S3 ranges')
    p.add_argument('--keep',action='append',default=[],help='Exact counterpart thread/group key to Keep; repeatable')
    p.add_argument('--keep-file',help='Newline-separated counterparts to Keep')
    p.add_argument('--triage-file',help='YAML or JSON selection policy: keep/exclude/priority/review/overrides')


def parser():
    root=argparse.ArgumentParser(prog='container-studio',description='Non-destructive export container and package discovery')
    sub=root.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('scan',help='Discover and classify; source never modified')
    _add_source(s)
    s.add_argument('--details',action='store_true',help='Print full findings and packages (may be long)')
    s.add_argument('--output',help='Separate directory where generated .propria sidecars may be written')
    s.add_argument('--write-sidecars',action='store_true',help='Explicitly write sidecar manifests; requires --output')
    s.add_argument('--require-parquet',action='store_true',help='Fail if PyArrow is unavailable')
    r=sub.add_parser('roster',help='List discovered human conversation counterpart keys')
    _add_source(r)
    c=sub.add_parser('compare-json',help='Compare two source JSON documents by record fingerprints')
    c.add_argument('left');c.add_argument('right');c.add_argument('--provider',choices=['snapchat','facebook'],default='snapchat')
    d=sub.add_parser('catalog-scan',help='Catalog-only classification, no source bytes')
    d.add_argument('--parquet',help='Read existing Parquet inventory')
    d.add_argument('--jsonl',help='Read existing JSONL inventory')
    d.add_argument('--use-duckdb',action='store_true')
    d.add_argument('--superindex',action='store_true',help='Read the live Superindex (si.si_catalog_current); DSN from CS_SUPERINDEX_DSN')
    d.add_argument('--prefix',default='archive/vault/v1/',help='Superindex key prefix to scan (default: the vault/v1 origin)')
    d.add_argument('--save',action='store_true',help='Save the proposals to the configured workspace database')
    d.add_argument('--provider',default='auto');d.add_argument('--limit',type=int,default=100000)
    ra=sub.add_parser('reassemble',help='Confirm Superindex proposals from their own indexes and look bucket-wide for what they expect')
    ra.add_argument('--prefix',required=True,help='Superindex key prefix, e.g. archive/vault/v1/Evidence/Phone Records/')
    ra.add_argument('--provider',default='auto');ra.add_argument('--details',action='store_true')
    ra.add_argument('--save',action='store_true',help='Save the confirmed proposals to the configured workspace')
    p=sub.add_parser('promote-local',help='Explicit COPY-only verified promotion into a new Vault')
    _add_source(p);p.add_argument('--destination',required=True)
    p.add_argument('--approve-copy',action='store_true',help='Explicit copy and SHA-256 verification; never delete source')
    st=sub.add_parser('plugins',help='Show implemented detectors and declared capabilities')
    new=sub.add_parser('new-provider',help='Generate a new inert provider plugin template in an external dir')
    new.add_argument('name');new.add_argument('--output',required=True)
    ru=sub.add_parser('rule',help='Propose or test/approve a scoped path rule from examples')
    ru.add_argument('--positive',action='append',default=[]);ru.add_argument('--negative',action='append',default=[])
    ru.add_argument('--provider',default='unknown');ru.add_argument('--scope',choices=['container','package'],default='package')
    ru.add_argument('--approve-actor');ru.add_argument('--approve-reason')
    db=sub.add_parser('db',help='Embedded/hosted SurrealDB configuration and explicit transfer')
    dbsub=db.add_subparsers(dest='db_cmd',required=True)
    st=dbsub.add_parser('status',help='Show safe backend mode and namespace, optionally connect')
    st.add_argument('--probe',action='store_true',help='Connect to database and verify the configured backend')
    exp=dbsub.add_parser('snapshot-export',help='Export selected workspace to a private JSON snapshot')
    exp.add_argument('--output',required=True)
    imp=dbsub.add_parser('snapshot-import',help='Explicit import to currently configured backend')
    imp.add_argument('--input',required=True)
    imp.add_argument('--apply',action='store_true',help='Actually write to configured backend (default dry-run)')
    imp.add_argument('--allow-replace',action='store_true',help='Allow replacement of IDs existing in destination')
    # Stale candidate sources (Matt C5, 2026-11-16; locations.py). Claude Code · Opus 5.5 · 2026-11-16 (task S5).
    cand=sub.add_parser('candidates',help='Check and rescan saved candidates against the current source roots')
    candsub=cand.add_subparsers(dest='cand_cmd',required=True)
    chk=candsub.add_parser('check-sources',help='Resolve every candidate source (progress on stderr); exit 3 when any does not resolve')
    chk.add_argument('--container',action='append',default=[],help='Candidate container ID; repeatable (default: all)')
    res=candsub.add_parser('rescan',help='Re-run the detectors on saved candidates over their current locations; unresolved sources are flagged, never block (exit 0)')
    res.add_argument('--container',action='append',default=[],help='Candidate container ID; repeatable (default: all)')
    res.add_argument('--apply',action='store_true',help='Replace the candidate rows (default: dry run, writes nothing)')
    res.add_argument('--no-unity',action='store_true',help='Skip the Unity hash-and-size lookup for sources not found under the roots')
    serve=sub.add_parser('serve',help='Run local Unit API and compiled TanStack React UI')
    serve.add_argument('--host',default='127.0.0.1')
    serve.add_argument('--port',type=int,default=8765)
    serve.add_argument('--allow-remote',action='store_true',help='Allow non-loopback bind; protect with an authenticated proxy')
    return root


def main(argv=None):
    p=parser()
    args=p.parse_args(argv)
    try:
        if args.cmd=='db':
            from .workspace import WorkspaceConfig, SurrealWorkspace
            cfg=WorkspaceConfig.load()
            if args.db_cmd=='status':
                if args.probe:
                    with SurrealWorkspace(cfg) as ws:
                        _dump({'configuration':cfg.public(),'connection':'verified','runtime':ws.runtime_status()})
                else:
                    _dump({'configuration':cfg.public(),'connection':'not_probed'})
            elif args.db_cmd=='snapshot-export':
                with SurrealWorkspace(cfg) as ws:
                    snapshot=ws.snapshot()
                dest=Path(args.output).expanduser().resolve()
                if dest.exists():raise FileExistsError('Snapshot destination already exists')
                dest.parent.mkdir(parents=True,exist_ok=True)
                import os
                fd=os.open(str(dest),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                with os.fdopen(fd,'w',encoding='utf-8') as f:
                    json.dump(snapshot,f,ensure_ascii=False,indent=2)
                    f.write('\n')
                _dump({'status':'exported','path':str(dest),'table_counts':{k:len(v) for k,v in snapshot['tables'].items()}})
            elif args.db_cmd=='snapshot-import':
                snapshot=json.loads(Path(args.input).read_text(encoding='utf-8'))
                if snapshot.get('format')!='container-studio.workspace-snapshot/v1':
                    raise ValueError('Unrecognized snapshot format')
                if not args.apply:
                    _dump({'status':'dry_run','target':cfg.public(),'source':snapshot.get('source_backend'),
                           'table_counts':{k:len(v) for k,v in snapshot.get('tables',{}).items()},
                           'will_write':False})
                else:
                    with SurrealWorkspace(cfg) as ws:
                        _dump(ws.import_snapshot(snapshot,explicit=True,allow_replace=args.allow_replace))
        elif args.cmd=='candidates':
            # Workspace from CS_DB_* (WorkspaceConfig.load); roots from CS_SCAN_ROOTS_JSON and friends (locations.py).
            from .workspace import WorkspaceConfig, SurrealWorkspace
            from .locations import SourceLocations, check_candidate_sources, rescan_candidates, unity_copies_finder
            import os
            env=dict(os.environ)
            if not env.get('CS_DB_PASSWORD') and env.get('CS_DB_PASSWORD_FILE'):
                # The Platform API container carries the hosted login as a file; never on the command line.
                env['CS_DB_PASSWORD']=Path(env['CS_DB_PASSWORD_FILE']).read_text(encoding='utf-8').strip()
            locations=SourceLocations.from_environment(env)

            def progress(line):
                """One progress line on stderr, flushed, so a long run shows where it is (task studio, 2026-11-16)."""
                print(line,file=sys.stderr,flush=True)

            with SurrealWorkspace(WorkspaceConfig.load(env)) as ws:
                if args.cand_cmd=='check-sources':
                    result=check_candidate_sources(ws,locations,container_ids=args.container or None,progress=progress)
                    _dump(result)
                    if not result['ok']:
                        print(f"container-studio: {result['unresolved']} candidate source(s) do not resolve",file=sys.stderr)
                        return 3
                else:
                    # A source not found is a flag on its candidate, never a blocked container or a failed run (Matt
                    # 2026-11-16 11:18). Claude Code · Opus 5.5 · 2026-11-16 (task studio).
                    finder=None if args.no_unity else unity_copies_finder()
                    result=rescan_candidates(ws,locations,container_ids=args.container or None,apply=args.apply,
                                             finder=finder,progress=progress)
                    _dump(result)
                    totals=result['totals']
                    if totals['unresolved_sources']:
                        print(f"container-studio: {totals['unresolved_sources']} source(s) in "
                              f"{totals['with_unresolved_sources']} container(s) not found; flagged on their candidates "
                              f"(source_state=unresolved){'' if args.apply else ' in this dry run'}",file=sys.stderr)
        elif args.cmd=='serve':
            if args.host not in ('127.0.0.1','localhost','::1') and not args.allow_remote:
                raise PermissionError('Non-loopback listen requires --allow-remote and a trusted gateway')
            try:import uvicorn
            except ImportError as exc:raise RuntimeError('Install container-studio-buildkit[ui]') from exc
            uvicorn.run('propria_containerkit.api:create_app',factory=True,host=args.host,port=args.port,log_level='info')
        elif args.cmd in ('scan','roster','promote-local'):
            if args.cmd=='promote-local' and (not args.root or args.bucket or args.drive_folder):
                raise ValueError('Only --root local source is supported for this copy-only promoter')
            report=_discover(args)
            if args.cmd=='roster':_dump(roster(report))
            elif args.cmd=='promote-local':
                if not args.approve_copy:raise PermissionError('Supply --approve-copy after reviewing the destination')
                receipt=[]
                for cont in report.containers:
                    receipt.append(copy_verified_container(cont,args.root,args.destination,explicit=True))
                _dump({'status':'copy_verified','receipts':receipt})
            else:
                if args.write_sidecars:
                    if not args.output:raise ValueError('--write-sidecars requires --output')
                    if not args.root:raise ValueError('Sidecar writing requires local --root; remote sources are read-only in this CLI')
                    results=write_sidecars(report,args.output,source_root=args.root,parquet_required=args.require_parquet)
                else:results=[]
                _dump({'summary':_summary(report),'sidecars':results,
                       'details':report.as_dict() if args.details else None})
        elif args.cmd=='compare-json':
            _dump(compare_json_files(args.left,args.right,provider=args.provider))
        elif args.cmd=='catalog-scan':
            if sum(map(bool,(args.parquet,args.jsonl,args.superindex)))!=1:raise ValueError('Choose exactly one of --parquet, --jsonl or --superindex')
            if args.superindex:
                import os
                from .catalog import SuperindexCatalog
                dsn=os.environ.get('CS_SUPERINDEX_DSN','')
                if not dsn:raise ValueError('Set CS_SUPERINDEX_DSN (read-only catalog login); it is never taken from the command line')
                store=SuperindexCatalog(dsn=dsn,key_prefix=args.prefix)
            elif args.parquet:store=DuckDBIndex(args.parquet) if args.use_duckdb else ParquetIndex(args.parquet)
            else:
                records=[json.loads(line) for line in Path(args.jsonl).read_text(encoding='utf-8').splitlines() if line.strip()]
                store=MemoryIndex(inventory_from_records(records))
            report=discover_from_catalog(store,CatalogQuery(limit=args.limit),provider=args.provider,
                                         source_id='superindex:'+args.prefix if args.superindex else 'catalog')
            saved=None
            if args.save:
                from .workspace import SurrealWorkspace,WorkspaceConfig
                with SurrealWorkspace(WorkspaceConfig.load()) as ws:
                    saved=ws.save_report(report,source_label='superindex-catalog-scan')['saved']
            _dump({'summary':_summary(report),'saved':saved,'note':'Content and package bytes were not inspected'})
        elif args.cmd=='reassemble':
            import os
            from .catalog import SuperindexCatalog
            from .reassembly import reassemble
            from .storage import S3Storage
            dsn=os.environ.get('CS_SUPERINDEX_DSN','')
            region=os.environ.get('CS_B2_REGION','')
            if not dsn or not region:raise ValueError('Set CS_SUPERINDEX_DSN and CS_B2_REGION; B2 keys come from the AWS_* credential chain')
            cat=SuperindexCatalog(dsn=dsn,key_prefix=args.prefix)
            rows=list(cat.scan(CatalogQuery(limit=10_000_000)))
            b2=S3Storage.b2(bucket=cat.bucket,region=region,prefix=args.prefix.rstrip('/'))
            report,stats=reassemble(rows,opener=b2.open,lookup=cat.find_name,scope='superindex:'+args.prefix,
                                    provider=args.provider,identity='superindex:'+args.prefix)
            saved=None
            if args.save:
                from .workspace import SurrealWorkspace,WorkspaceConfig
                with SurrealWorkspace(WorkspaceConfig.load()) as ws:
                    saved=ws.save_report(report,source_label='superindex-reassemble')['saved']
            found=[r for r in report.relationships if r.get('type')=='FOUND_ELSEWHERE_CANDIDATE']
            _dump({'stats':stats,'summary':_summary(report),'saved':saved,
                   'found_elsewhere':found if args.details else found[:20],
                   'not_found':[u for u in report.unresolved if u.get('code')=='expected_not_found'][:50]})
        elif args.cmd=='plugins':
            _dump({'implemented':[{'name':p.name,'version':p.version,'capabilities':getattr(p,'capabilities',{})} for p in DETECTORS.values()],
                   'planned_only':['instagram','whatsapp','sms_mms','chatgpt','claude','perplexity']})
        elif args.cmd=='new-provider':
            import re
            if not re.fullmatch('[a-z][a-z0-9_]{1,50}',args.name):raise ValueError('Provider must be snake_case (2-51 chars)')
            out=Path(args.output).expanduser().resolve()
            directory=out/args.name
            if directory.exists():raise FileExistsError('Provider directory already exists: '+str(directory))
            directory.mkdir(parents=True)
            (directory/'__init__.py').write_text('"""Inactive external provider draft."""\n',encoding='utf-8')
            classname=''.join(x.title() for x in args.name.split('_'))+'Detector'
            body=(f'"""Inert provider template. Implement and review before registering."""\n'
                  f'class {classname}:\n'
                  f'    name={args.name!r}\n'
                  "    version='0.0.1-draft'\n"
                  "    capabilities={'auto_rules':False,'status':'unimplemented'}\n"
                  "    def detect(self, container, reader):\n"
                  "        return [],[{'code':'provider_not_implemented','name':self.name}]\n")
            (directory/'plugin.py').write_text(body,encoding='utf-8')
            manifest={'api_version':'1.0','name':args.name,'version':'0.0.1-draft',
              'module':args.name+'.plugin','class_name':classname,'package_kinds':[],
              'source_indexes':[],'record_strategy':'not_implemented',
              'rules_global_by_default':False,'status':'draft_unregistered'}
            (directory/'plugin.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
            (directory/'README.md').write_text(f'# {args.name}\n\nDRAFT only. Supply fixtures, implement read-only detection, set version, and obtain operator approval before registration.\n')
            (directory/'test_provider.py').write_text(
              f'from {args.name}.plugin import {classname}\n\n'
              f'def test_not_implicitly_enabled():\n    p={classname}()\n'
              "    assert p.capabilities['auto_rules'] is False\n")
            _dump({'status':'draft_only','directory':str(directory),'registered':False,'files':5})
        elif args.cmd=='rule':
            rule=propose_rule(args.positive,args.negative,provider=args.provider,scope=args.scope)
            check=test_rule(rule)
            if args.approve_actor:
                if not args.approve_reason:raise ValueError('--approve-reason required')
                approve_rule(rule,actor=args.approve_actor,reason=args.approve_reason)
            _dump({'draft':rule.as_dict(),'test':check,'installed_globally':False})
        else:p.error('Unknown command')
    except Exception as exc:
        print('container-studio: '+str(exc),file=sys.stderr)
        return 2
    return 0

if __name__=='__main__':sys.exit(main())
