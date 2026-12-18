from pathlib import Path as P
import hashlib,json,zipfile,io
h=lambda b: hashlib.sha256(b).hexdigest()
def z(name):
 p=next(P('.').glob(name+'*.zip')); f=zipfile.ZipFile(p);assert f.testzip()==None
 print(p,len(f.namelist()),h(p.read_bytes()));return f
a,b,c=map(z,['geo','propria','Gem'])
r=P('src/geospatial-intelligence'); v=r/'propria-vestigia';m=json.loads((v/'source-manifest.json').read_text())
print("nested",c.read('downloads/geospatial-intelligence-complete.zip')==P(a.filename).read_bytes())
nested=zipfile.ZipFile(io.BytesIO(c.read('downloads/geospatial-intelligence-complete.zip')))
assert sorted(nested.namelist())==sorted(a.namelist())
assert all(a.read(n)==nested.read(n) for n in a.namelist())
print('member bytes verified',len(a.namelist()))
patch=(r/'patches/propria_geo_hardening.patch').read_bytes()
print('patch',patch==b.read('propria-geo-hardening-patch/propria_geo_hardening.patch')==c.read('downloads/propria_geo_hardening.patch'),h(patch))
tree=P('tree.txt').read_text()
for f in m['files']:
 data=(v/f['path']).read_bytes()
 assert h(data)==f['sha256'] and hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==f['git_blob_sha1']
 if ('a/'+m['repository_directory']+f['path']+' ').encode() in patch:print(f['path'],f['git_blob_sha1'],'current',f['git_blob_sha1']+'\t'+m['repository_directory']+f['path'] in tree)
print('verified',len(m['files']))
for root in map(P,['geospatial-data-pipeline','geomaster']):
 for p in sorted(root.rglob('*')):
  if p.is_file():
   target=r/p.relative_to(root)
   print(p,h(p.read_bytes()),'identical' if target.exists() and target.read_bytes()==p.read_bytes() else 'changed' if target.exists() else 'absent')
