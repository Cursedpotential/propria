from pathlib import Path as P
import hashlib,zipfile,json,re
def pack(root,filename):
    with zipfile.ZipFile(filename,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as f:
        for p in sorted(P(root).rglob('*')):
            rp=p.relative_to(root)
            if root=='cloud' and rp.parts[0] not in {'.app.json','.codex-plugin','skills','references','LICENSE','LICENSE-MIT','NOTICE.md','README.md'}: continue
            if not p.is_file() or set(rp.parts)&{'.venv','__pycache__','.pytest_cache','.ruff_cache','node_modules','.git'}: continue
            if p.is_symlink(): raise RuntimeError(p)
            data=p.read_bytes()
            if root in ['release','cloud']:
                assert not re.search(rb'(?i)vestigia|mitechconsult|matt[.]salem|[a-z]:[\\/]users[\\/]|root[:/]root|root[:/]secret|BEGIN PRIVATE KEY|\.tilapia-skilift\.',data),p
            f.writestr(zipfile.ZipInfo(rp.as_posix(),date_time=(2026,12,18,0,0,0)),data,compress_type=zipfile.ZIP_DEFLATED)
    z=zipfile.ZipFile(filename)
    assert z.testzip() is None
    if root in ['release','cloud']:assert len([p for p in z.namelist() if p.endswith('SKILL.md')])==6
    print(filename,len(z.namelist()),hashlib.sha256(P(filename).read_bytes()).hexdigest())

if __name__=='__main__':
    import tempfile,shutil,os
    base=P.cwd()
    pack('release','Geospatial-Intelligence.zip')
    with tempfile.TemporaryDirectory() as tmp:
        dest=P(tmp)/'cloud'
        shutil.copytree('binding',dest)
        for name in ('skills','references'):
            shutil.copytree(P('release')/name,dest/name)
        for name in ('LICENSE','LICENSE-MIT','NOTICE.md','README.md'):
            shutil.copyfile(P('release')/name,dest/name)
        os.chdir(tmp)
        try:
            pack('cloud',base/'Geo-private-binding.zip')
        finally:
            os.chdir(base)
