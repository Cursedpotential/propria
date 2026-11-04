"""Inert safe-staging and launch-preflight implementation for the accepted U01 proposal.
Inputs: exact separately pinned plan/proposal/runtime controls at fixed owned paths.
Outputs when separately authorized: exclusive attempt, retained receipts and independent source copies.
Effects: local Linux file reads/writes and bounded du; launch mode execs the unchanged wrapper only.
Never import or execute during preparation. No cleanup, fallback, resume, installation or network action.
"""
import argparse
import hashlib
import io
import json
import os
import pathlib
import re
import signal
import stat
import subprocess
import sys
import tarfile
import time

ROOT = '/root/wb-u01-curated-20261026'
PLAN = 'metadata-safe-stage-20261026'
PROPOSAL = 'metadata-proposal-f8606feb8'
ATTEMPT = 'attempt4-metadata-53077c077'
RUNTIME = 'metadata-runtime-pin-20261026.json'
OUTER_SHA = '8cb5999904cce39e3942743ad78633183f8b226725be5ec09b23571480d03712'
WRAPPER_SHA = 'c6c53d106aa6369d5f1dffbbf2550fe439c4974d0651df33a716930a25f9f0bb'
SUPERVISOR_SHA = '6732cbbad6d0a92acd497bb61eebc5114a8ee3dc5b40e0a6c67c49d18370027f'
RUNTIME_SHA = '396348ca832a7f47362f6c53737a78b884b21ac8422eb36f4d2d438a0266a445'
SOURCE_COMMIT = '53077c077a71142c43dcca775c14fd632b60c48d'
ENV = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C'}
GIB = 1024**3
PREFIX = 'modules/Probata/probata/modules/engine/'
START = time.monotonic()
LAST_SAMPLE = 0.0
CHECKED_FILES = 0


def require(condition, message):
    """Enforce a guard even under optimized Python; inputs are a predicate and safe diagnostic."""
    if not condition:
        raise RuntimeError(message)


def deadline():
    """Refuse further staging work after 1800 seconds; bounded system calls may delay observation."""
    require(time.monotonic()-START < 1800, 'staging/preflight wall bound exceeded')


def parts(path):
    """Validate a canonical relative POSIX path; reject normalization tricks before descriptor traversal."""
    require(isinstance(path, str) and path and '\\' not in path and '\x00' not in path, 'invalid path')
    value=pathlib.PurePosixPath(path)
    require(not value.is_absolute() and all(p not in ('', '.', '..') for p in path.split('/')) and str(value)==path, 'unsafe path: '+path)
    return path.split('/')


def directory(base, path):
    """Open existing directories through O_NOFOLLOW descriptors; never follow a substituted path component."""
    fd=os.dup(base)
    try:
        for name in parts(path):
            nxt=os.open(name, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd);fd=nxt
            st=os.fstat(fd);require(st.st_uid==os.geteuid() and not st.st_mode & 0o022,'unsafe directory ownership/mode')
        return fd
    except BaseException:
        os.close(fd);raise


def owned_root():
    """Anchor the exact root from / through real, owner-controlled directories; allocate nothing."""
    fd=os.open('/', os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for name in ROOT.strip('/').split('/'):
            nxt=os.open(name, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd);fd=nxt
            s=os.fstat(fd)
            require(s.st_uid==os.geteuid() and not s.st_mode & 0o022, 'unsafe owned-root ancestor')
        return fd
    except BaseException:
        os.close(fd);raise


def signature(s):
    """Capture regular-file identity and mutation metadata for before/read/after comparisons."""
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def read_file(base, path, expected=None, maximum=128<<20):
    """Read a stable bounded regular single-link file through anchored descriptors and verify optional pins."""
    deadline();segments=parts(path)
    parent=directory(base,'/'.join(segments[:-1])) if len(segments)>1 else os.dup(base)
    fd=None;handle=None
    try:
        handle=os.open(segments[-1],os.O_PATH|os.O_NOFOLLOW,dir_fd=parent)
        before=os.fstat(handle)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=maximum, 'unsafe/oversized regular input: '+path)
        fd=os.open('/proc/self/fd/'+str(handle),os.O_RDONLY|os.O_NONBLOCK)
        require(signature(os.fstat(fd))==signature(before),'captured file identity changed')
        chunks=[];size=0;h=hashlib.sha256()
        while True:
            deadline();block=os.read(fd,1<<20)
            if not block:break
            size+=len(block);require(size<=maximum,'input grew beyond bound: '+path)
            chunks.append(block);h.update(block)
        after=os.fstat(fd);named=os.stat(segments[-1],dir_fd=parent,follow_symlinks=False)
        require(signature(before)==signature(after)==signature(named) and size==before.st_size,'input changed during read: '+path)
        pin={'bytes':size,'sha256':h.hexdigest(),'identity':signature(before),'mode':stat.S_IMODE(before.st_mode)}
        if expected:
            require(size==expected['bytes'] and pin['sha256']==expected['sha256'],'input pin mismatch: '+path)
        return b''.join(chunks),pin
    finally:
        if fd is not None:os.close(fd)
        if handle is not None:os.close(handle)
        os.close(parent)


def inventory(base, expected_paths=None):
    """List only regular single-link files and real directories; reject links/devices and path substitution."""
    found={}
    allowed_dirs=None if expected_paths is None else {'/'.join(parts(p)[:i]) for p in expected_paths for i in range(1,len(parts(p)))}
    def visit(fd, prefix):
        deadline();before=os.fstat(fd)
        with os.scandir(fd) as iterator:names=sorted(e.name for e in iterator)
        for name in names:
            parts(name);p=prefix+name;s=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if stat.S_ISDIR(s.st_mode):
                require(allowed_dirs is None or p in allowed_dirs,'unexpected directory: '+p)
                child=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                try:
                    require((s.st_dev,s.st_ino)==(os.fstat(child).st_dev,os.fstat(child).st_ino),'directory swapped')
                    visit(child,p+'/')
                    now=os.stat(name,dir_fd=fd,follow_symlinks=False)
                    require((s.st_dev,s.st_ino)==(now.st_dev,now.st_ino),'directory renamed/replaced')
                finally:os.close(child)
            else:
                require(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'non-regular/link object: '+p)
                found[p]=signature(s)
        after=os.fstat(fd)
        require((before.st_dev,before.st_ino,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_mtime_ns,after.st_ctime_ns),'directory changed during inventory')
    visit(base,'');return found


def emit(value):
    """Flush a structured receipt to the externally retained invocation transcript."""
    print(json.dumps(value,sort_keys=True),flush=True)


def capacity(root, reserve=0, admission=False):
    """Sample memory, distinct root/data disks and entire owned-root allocation; no reservation is implied."""
    deadline()
    named=os.stat(ROOT,follow_symlinks=False);anchored=os.fstat(root)
    require((named.st_dev,named.st_ino)==(anchored.st_dev,anchored.st_ino),'owned root replaced')
    require(os.stat('/root').st_dev!=os.stat('/data').st_dev,'root and data are not distinct filesystems')
    mem={line.split(':')[0]:int(line.split(':')[1].split()[0])*1024 for line in pathlib.Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:')}
    process=subprocess.run(['/usr/bin/du','-s','-B1','--',ROOT],env=ENV,capture_output=True,text=True,timeout=30)
    match=re.fullmatch(r'(\d+)\t'+re.escape(ROOT)+r'\n?',process.stdout)
    require(process.returncode==0 and not process.stderr and match is not None,'owned-root du failed; no disappearance exception during staging')
    free=lambda p:os.statvfs(p).f_bavail*os.statvfs(p).f_frsize
    value={'phase':'capacity','elapsed':time.monotonic()-START,'memory':mem['MemAvailable'],'root_free':free('/root'),'data_free':free('/data'),'task_allocated':int(match[1]),'reserve':reserve,'admission':admission}
    emit(value)
    require(value['memory'] >= (8 if admission else 4)*GIB,'memory floor')
    require(value['root_free'] >= 20*GIB+reserve and value['data_free']>=GIB,'disk reserve')
    require(value['task_allocated']+reserve < 12*GIB,'whole-root task cap')
    return value


def sample(root):
    """Recheck soft resource floors at most every 64 files or after two seconds of active staging work."""
    global LAST_SAMPLE,CHECKED_FILES
    CHECKED_FILES+=1
    if CHECKED_FILES%64==0 or time.monotonic()-LAST_SAMPLE>=2:
        capacity(root);LAST_SAMPLE=time.monotonic()


def json_bytes(raw):
    """Decode pinned JSON without accepting duplicate object keys."""
    def unique(pairs):
        obj={}
        for key,value in pairs:
            require(key not in obj,'duplicate JSON key');obj[key]=value
        return obj
    return json.loads(raw,object_pairs_hook=unique)


def validate_bundle(fd, manifest_name, expected_sha):
    """Pin complete immutable bundle membership and each artifact before any attempt allocation."""
    raw,pin=read_file(fd,manifest_name)
    require(pin['sha256']==expected_sha,'bundle manifest mismatch')
    manifest=json_bytes(raw);rows=manifest['files'];expected={manifest_name}
    blobs={manifest_name:raw};identities={manifest_name:pin}
    for row in rows:
        name=row['path'];parts(name)
        require('/' not in name and name not in expected,'duplicate/nested bundle artifact')
        expected.add(name);blobs[name],identities[name]=read_file(fd,name,row)
    require(set(inventory(fd,expected))==expected,'bundle membership mismatch')
    return manifest,blobs,identities


def runtime_check(root, expected_sha):
    """Require pinned Python and non-optimized isolation; capture du identity for drift detection."""
    require(sys.flags.optimize==0 and sys.flags.isolated==1 and sys.flags.no_site==1 and sys.dont_write_bytecode,'require Python -I -S -B without optimization')
    require('PYTHONOPTIMIZE' not in os.environ and not any(x in ('-O','-OO') for x in sys.orig_argv),'optimization prohibited')
    require(dict(os.environ)==ENV,'unexpected launcher environment')
    raw,pin=read_file(root,RUNTIME);require(pin['sha256']==expected_sha==RUNTIME_SHA,'runtime control pin mismatch')
    control=json_bytes(raw)
    require(control['requested_path']=='/usr/bin/python3' and control['resolved_path']=='/usr/bin/python3.14','unexpected runtime receipt')
    link=os.lstat('/usr/bin/python3')
    require(stat.S_ISLNK(link.st_mode) and os.readlink('/usr/bin/python3')==control['symlink_target'] and os.path.realpath('/usr/bin/python3')==control['resolved_path'],'Python symlink changed')
    exe=os.readlink('/proc/self/exe');require(exe==control['resolved_path'],'interpreter path mismatch')
    slash=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
    try:
        _,python=read_file(slash,exe[1:]);_,du=read_file(slash,'usr/bin/du')
    finally:os.close(slash)
    require(python['sha256']==control['sha256'] and python['bytes']==control['bytes'] and python['mode']==int(control['mode'],8),'runtime executable changed')
    require(tuple(python['identity'][:2])==(control['device'],control['inode']) and python['identity'][5]==control['mtime_ns'],'runtime executable replaced since parent observation')
    return {'pin_sha256':pin['sha256'],'python':python,'python_realpath':exe,'version':sys.version,'optimize':sys.flags.optimize,'argv':sys.orig_argv,'environment':ENV,'du':du,'python_link_identity':signature(link),'parent_observed_at':control['at']}


def verify_original(root, proposal_blobs, source_manifest):
    """Verify the entire old source/toolchain plus host pins without mutating or importing any helper."""
    oldraw,oldpin=read_file(root,'logs/source-manifest.json')
    require(oldpin['sha256']==source_manifest['prior_manifest_sha256'],'old source manifest changed')
    old=json_bytes(oldraw);oldrows=[r for r in old['files'] if not r['excluded_build_output']]
    toolraw,toolpin=read_file(root,'logs/toolchain-before.json')
    require(toolraw==proposal_blobs['toolchain-before.json'],'old toolchain manifest changed')
    tools=json_bytes(toolraw);require(not any('symlink' in r for r in tools),'unexpected link in pinned toolchain')
    result={}
    for dirname,rows in [('source',oldrows),('toolchain',tools)]:
        fd=directory(root,dirname)
        try:
            require(set(inventory(fd,{r['path'] for r in rows}))=={r['path'] for r in rows},'original membership changed: '+dirname)
            for row in rows:
                sample(root);_,pin=read_file(fd,row['path'],row)
                if dirname=='toolchain':require(pin['mode']==row['mode'],'original toolchain mode changed')
                result[dirname+'/'+row['path']]=pin
        finally:os.close(fd)
    env,_=read_file(root,'logs/environment.json');require(env==proposal_blobs['environment.json'],'old environment changed')
    host=json_bytes(proposal_blobs['host-toolchain.json']);slash=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
    try:
        for name,sha in host['hashes'].items():
            # Host libc/compiler paths may contain distribution directory symlinks; their resolution is explicit.
            resolved=os.path.realpath(name)
            require(resolved.startswith(('/usr/','/lib/')),'unexpected host-tool resolution')
            _,pin=read_file(slash,resolved[1:]);require(pin['sha256']==sha,'host-tool pin mismatch')
            result['host:'+name]={'resolved':resolved,**pin}
    finally:os.close(slash)
    return result


def archive_inputs(blobs, manifest):
    """Validate all pinned archive members before extraction; return bounded regular-file bytes only."""
    rows=manifest['files'];require(len(rows)==5499 and sum(r['bytes'] for r in rows)==70107733,'current manifest shape')
    require(len({r['path'] for r in rows})==len(rows),'duplicate source path')
    for row in rows:
        parts(row['path']);require(row['path'].startswith(PREFIX) and row['git_mode'] in ('100644','100755'),'source path/mode')
    wanted={r['path']:r for r in rows if not r['vendor_reused']};require(len(wanted)==710,'nonvendor membership')
    result={}
    with tarfile.open(fileobj=io.BytesIO(blobs['current-source.tar.gz']),mode='r:gz') as archive:
        for member in archive:
            deadline();parts(member.name)
            require(member.isfile() and member.type in (tarfile.REGTYPE,tarfile.AREGTYPE) and not member.linkname,'archive link/device/nonregular')
            require(member.name in wanted and member.name not in result,'unexpected/duplicate archive member')
            row=wanted[member.name]
            require(member.size==row['bytes'] and member.mode==int(row['git_mode'][-3:],8),'archive size/mode')
            stream=archive.extractfile(member);data=stream.read(row['bytes']+1);stream.close()
            require(len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],'archive byte mismatch')
            result[member.name]=data
    require(set(result)==set(wanted),'archive missing members');return result


def new_file(base,path,data,mode=0o444,source_identity=None,enforce_deadline=True):
    """Create independent regular output exclusively; retain partial data on failure and never replace or link."""
    segments=parts(path);fd=os.dup(base)
    try:
        for name in segments[:-1]:
            try:os.mkdir(name,0o700,dir_fd=fd)
            except FileExistsError:pass
            nxt=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=nxt
            st=os.fstat(fd);require(st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700,'unsafe output directory')
        out=os.open(segments[-1],os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            s=os.fstat(out);require(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'output not independent regular file')
            if source_identity:require((s.st_dev,s.st_ino)!=tuple(source_identity[:2]),'output aliases original')
            view=memoryview(data)
            while view:
                if enforce_deadline:deadline()
                count=os.write(out,view);require(count>0,'short output write');view=view[count:]
            os.fchmod(out,mode);os.fsync(out)
            named=os.stat(segments[-1],dir_fd=fd,follow_symlinks=False)
            require(signature(os.fstat(out))==signature(named),'output path substituted')
        finally:os.close(out)
        os.fsync(fd)
    finally:os.close(fd)


def receipt(base,name,value):
    """Write an exclusive fsynced receipt; existing receipts cannot be overwritten or resumed."""
    data=json.dumps(value,indent=2,sort_keys=True).encode()
    require(len(data)<=16<<20,'receipt exceeds bound')
    new_file(base,name,data,0o444,enforce_deadline=False)


def verify_current(root, attempt, blobs, source_manifest):
    """Verify exact final input/source membership, lengths, hashes, modes and regular-copy semantics."""
    result={}
    for dirname,rows in [('input',[{'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_mode':'100644'} for n,b in blobs.items()]),('source',source_manifest['files'])]:
        fd=directory(attempt,dirname)
        try:
            require(set(inventory(fd,{r['path'] for r in rows}))=={r['path'] for r in rows},'current membership mismatch: '+dirname)
            for row in rows:
                sample(root);_,pin=read_file(fd,row['path'],row)
                require(pin['mode']==(0o555 if row['git_mode']=='100755' else 0o444),'current mode mismatch')
                result[dirname+'/'+row['path']]=pin
        finally:os.close(fd)
    return result


def interrupted(signum, frame):
    """Retain a failure receipt on catchable termination; never signal another process or remove output."""
    raise RuntimeError('staging/preflight interrupted by signal '+str(signum))


def main():
    """Run only an explicitly scheduled stage or launch preflight; separate authorities are required for each."""
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['stage','launch'])
    parser.add_argument('--plan-sha256',required=True);parser.add_argument('--runtime-sha256',required=True)
    args=parser.parse_args()
    for sha in (args.plan_sha256,args.runtime_sha256):require(re.fullmatch('[0-9a-f]{64}',sha) is not None,'missing trusted digest')
    require(os.name=='posix' and sys.platform=='linux','Linux only')
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):signal.signal(sig,interrupted)
    root=owned_root();attempt=None;created=False
    state={'action':args.action,'accepted':False,'source':SOURCE_COMMIT,'plan_sha256':args.plan_sha256,'runtime_sha256':args.runtime_sha256,'argv':sys.orig_argv,'environment':ENV,'provided_environment_keys':sorted(os.environ)}
    try:
        state['runtime']=runtime_check(root,args.runtime_sha256)
        if args.action=='stage':
            try:os.stat(ATTEMPT,dir_fd=root,follow_symlinks=False)
            except FileNotFoundError:pass
            else:raise RuntimeError('attempt already exists; no retry or resume')
        state['initial_capacity']=capacity(root,admission=True)
        planfd=directory(root,PLAN);propfd=directory(root,PROPOSAL)
        try:
            plan,planblobs,planids=validate_bundle(planfd,'STAGING-MANIFEST.json',args.plan_sha256)
            require(plan['accepted_outer_manifest_sha256']==OUTER_SHA,'wrong proposal dependency')
            me,me_pin=read_file(planfd,'stage.py');require(os.path.abspath(__file__)==ROOT+'/'+PLAN+'/stage.py' and me==planblobs['stage.py'],'wrong staging entry point')
            outer,blobs,bundleids=validate_bundle(propfd,'MANIFEST.json',OUTER_SHA)
            require(hashlib.sha256(blobs['wrapper.py']).hexdigest()==WRAPPER_SHA and hashlib.sha256(blobs['supervisor-metadata.py']).hexdigest()==SUPERVISOR_SHA,'wrong reviewed helper')
            manifest=json_bytes(blobs['CURRENT-SOURCE-MANIFEST.json']);require(manifest['source_commit']==SOURCE_COMMIT,'wrong candidate')
            archive=archive_inputs(blobs,manifest)
            original=verify_original(root,blobs,manifest)
            state['original_input_count']=len(original)
            state['original_identity_sha256']=hashlib.sha256(json.dumps(original,sort_keys=True).encode()).hexdigest()
            old_vendor={k[7:]:v for k,v in original.items() if k.startswith('source/'+PREFIX+'vendor/')}
            require({r['path'] for r in manifest['files'] if r['vendor_reused']}==set(old_vendor),'vendor membership changed')
            for r in manifest['files']:
                if r['vendor_reused']:require(old_vendor[r['path']]['sha256']==r['sha256'] and old_vendor[r['path']]['bytes']==r['bytes'],'vendor differs from original')
            reserve=sum(r['bytes'] for r in manifest['files'])+sum(len(b) for b in blobs.values())+len(manifest['files'])*8192+256*(1<<20)
            state['capacity_margin_bytes']=reserve
            state['preallocation_capacity']=capacity(root,reserve=reserve if args.action=='stage' else GIB,admission=True)
            if args.action=='stage':
                # mkdir, not an existence check, establishes exclusive allocation. Existing links/files also fail.
                os.mkdir(ATTEMPT,0o700,dir_fd=root);created=True
                attempt=directory(root,ATTEMPT)
                state['attempt_identity']=signature(os.fstat(attempt));receipt(attempt,'STAGE-CLAIM.json',state)
                for name,data in blobs.items():sample(root);new_file(attempt,'input/'+name,data)
                oldsource=directory(root,'source')
                try:
                    for row in manifest['files']:
                        sample(root)
                        current=os.stat(ATTEMPT,dir_fd=root,follow_symlinks=False);anchored=os.fstat(attempt)
                        require((current.st_dev,current.st_ino)==(anchored.st_dev,anchored.st_ino),'attempt directory substituted')
                        identity=None
                        if row['vendor_reused']:
                            data,pin=read_file(oldsource,row['path'],row)
                            require(pin==old_vendor[row['path']],'vendor identity changed before copying');identity=pin['identity']
                        else:data=archive[row['path']]
                        new_file(attempt,'source/'+row['path'],data,0o555 if row['git_mode']=='100755' else 0o444,identity)
                finally:os.close(oldsource)
            else:
                attempt=directory(root,ATTEMPT)
                raw,_=read_file(attempt,'STAGE-RESULT.json');prior=json_bytes(raw)
                require(prior['accepted'] is True and prior['plan_sha256']==args.plan_sha256 and prior['runtime_sha256']==args.runtime_sha256,'stage not accepted for these controls')
                require(not any(e.name.startswith('LAUNCH-') or e.name in ('RESULT.json','EXECUTION-CLAIM.json') for e in os.scandir(attempt)),'launch already attempted')
            expected_attempt={'input/'+n for n in blobs}|{'source/'+r['path'] for r in manifest['files']}|{'STAGE-CLAIM.json'}
            if args.action=='launch':expected_attempt.add('STAGE-RESULT.json')
            require(set(inventory(attempt,expected_attempt))==expected_attempt,'unexpected attempt content')
            state['current_inputs']=verify_current(root,attempt,blobs,manifest)
            if args.action=='launch':require(state['current_inputs']==prior['current_inputs'],'staged inputs replaced since accepted staging')
            require(verify_original(root,blobs,manifest)==original,'original inputs changed')
            require(validate_bundle(propfd,'MANIFEST.json',OUTER_SHA)[2]==bundleids,'proposal changed')
            require(validate_bundle(planfd,'STAGING-MANIFEST.json',args.plan_sha256)[2]==planids,'plan changed')
            after_runtime=runtime_check(root,args.runtime_sha256)
            for field in ('python','du','python_link_identity','version'):require(after_runtime[field]==state['runtime'][field],'runtime changed during preflight: '+field)
            state['final_capacity']=capacity(root,admission=True);state['accepted']=True
            if args.action=='stage':receipt(attempt,'STAGE-RESULT.json',state);emit(state);return 0
            executable=state['runtime']['python_realpath'];argv=[executable,'-I','-S','-B',ROOT+'/'+ATTEMPT+'/input/wrapper.py','--execute-current-source']
            named=os.stat(ATTEMPT,dir_fd=root,follow_symlinks=False);anchored=os.fstat(attempt)
            require((named.st_dev,named.st_ino)==(anchored.st_dev,anchored.st_ino),'attempt replaced before exec')
            state['wrapper_argv']=argv;state['cwd']=ROOT+'/'+ATTEMPT;receipt(attempt,'LAUNCH-PREFLIGHT.json',state);emit(state)
            os.fchdir(attempt);os.execve(executable,argv,ENV)
        finally:os.close(planfd);os.close(propfd)
    except BaseException as error:
        state['accepted']=False;state['failure']=type(error).__name__+': '+str(error);state['retained_partial_attempt']=created
        if attempt is not None:
            try:receipt(attempt,'STAGE-FAILURE.json' if args.action=='stage' else 'LAUNCH-FAILURE.json',state)
            except BaseException as failure:state['receipt_failure']=type(failure).__name__+': '+str(failure)
        emit(state);return 1
    finally:
        if attempt is not None:os.close(attempt)
        os.close(root)


if __name__=='__main__':raise SystemExit(main())
