"""Build the native Python sidecar ON its target OS, with native persistence gates.

This does not produce an installer or claim that Tauri compiled. A real native
SurrealKV test AND a frozen-sidecar protocol smoke must pass before staging.
"""
from __future__ import annotations
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def native_modules() -> list[str]:
    """Discover the native wheel's import names; do not guess its package layout."""
    dist = metadata.distribution('surrealdb-embedded')
    modules = set()
    for item in dist.files or []:
        text = str(item).replace('\\','/')
        if '.dist-info/' in text or text.startswith('../'):
            continue
        if text.endswith(('.py','.so','.pyd')):
            top = text.split('/')[0].split('.')[0]
            if top.isidentifier(): modules.add(top)
    if not modules:
        raise RuntimeError('Could not identify native extension modules from installed wheel metadata')
    return sorted(modules)


def preflight() -> tuple[list[str], str | None]:
    blockers = []
    for name in ('surrealdb','surrealdb-embedded','pyinstaller','httpx','fastapi'):
        try: version = metadata.version(name)
        except metadata.PackageNotFoundError:
            blockers.append(f'Missing {name}')
            continue
        if name in ('surrealdb','surrealdb-embedded') and version != '3.0.0b10':
            blockers.append(f'{name} must be pinned to 3.0.0b10, found {version}')
    target = None
    if not shutil.which('rustc') or not shutil.which('cargo'):
        blockers.append('Rust/Cargo unavailable; install Rust 1.90+ and the native OS build prerequisites')
    else:
        result = subprocess.run(['rustc','-vV'],capture_output=True,text=True,timeout=20,check=True)
        match = re.search(r'^host: (\S+)',result.stdout,re.M)
        if match: target = match.group(1)
        else: blockers.append('Cannot determine rustc target triple')
    return blockers,target


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Report toolchain/dependency availability only')
    parser.add_argument('--target',help='Must equal rustc host; cross-compiling Python sidecars is not supported')
    args=parser.parse_args()
    blockers,target=preflight()
    if args.target and args.target!=target: blockers.append('Target must match native build host')
    if blockers:
        print(json.dumps({'status':'blocked','blockers':blockers},indent=2))
        return 2
    if args.check:
        print(json.dumps({'status':'prerequisites_present','target':target,'native_tests_run':False}))
        return 0
    subprocess.run([sys.executable,str(ROOT/'scripts/validate_native.py')],cwd=ROOT,check=True)
    build=ROOT/'build'/'desktop';build.mkdir(parents=True,exist_ok=True)
    command=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--console',
             '--name','container-studio-core','--paths',str(ROOT/'src'),
             '--distpath',str(build/'dist'),'--workpath',str(build/'work'),'--specpath',str(build),
             '--collect-all','propria_containerkit','--collect-all','surrealdb',
             '--copy-metadata','surrealdb','--copy-metadata','surrealdb-embedded']
    for module in native_modules(): command+=['--collect-all',module]
    command.append(str(ROOT/'desktop/sidecar_entry.py'))
    subprocess.run(command,cwd=ROOT,check=True)
    suffix='.exe' if os.name=='nt' else ''
    binary=build/'dist'/('container-studio-core'+suffix)
    with tempfile.TemporaryDirectory(prefix='container-studio-frozen-test-') as temp:
        state=Path(temp)/'state'
        env={k:v for k,v in os.environ.items() if not k.startswith(('CS_','CONTAINER_STUDIO_'))}
        env.update(CS_DB_MODE='embedded',CS_DB_URL='surrealkv://'+(state/'db').as_posix(),
                   CS_DATA_DIR=str(state),CS_SCAN_ROOTS_JSON='{}')
        frames=b'{"id":"smoke","method":"GET","path":"/api/health"}\n{"kind":"shutdown"}\n'
        result=subprocess.run([str(binary),'--stdio','--state-dir',str(state)],input=frames,
                              capture_output=True,timeout=180,env=env,check=True)
        events=[json.loads(line) for line in result.stdout.splitlines() if line]
        if not events or events[0].get('protocol')!='container-studio.desktop/v1' or not events[0].get('database_ready'):
            raise RuntimeError('Frozen sidecar failed to open real embedded database; binary will not be staged')
        if events[-1].get('kind')!='stopped': raise RuntimeError('Frozen sidecar did not close cleanly')
    destination=ROOT/'web/src-tauri/binaries'/('container-studio-core-'+str(target)+suffix)
    shutil.copy2(binary,destination)
    print(json.dumps({'status':'sidecar_built_and_native_smoke_passed','target':target,
                      'binary':str(destination),'tauri_compiled':False},indent=2))
    return 0

if __name__=='__main__':
    try: raise SystemExit(main())
    except (subprocess.SubprocessError,RuntimeError,OSError) as exc:
        print('BUILD BLOCKED: '+str(exc),file=sys.stderr)
        raise SystemExit(2)
