import urllib.request,json,re,http.cookiejar
from pathlib import Path
cfg=dict(re.findall(r'^([A-Z_]+)=(.*)$',Path('C:/Users/matts/.secrets/openlist.env').read_text(),re.M))
base='http://100.91.190.107:5244'; op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def post(url,data,headers=None):
 r=op.open(urllib.request.Request(url,json.dumps(data).encode(),{'Content-Type':'application/json',**(headers or {})}));b=r.read();return json.loads(b)
token=post(base+'/api/auth/login',{'username':cfg['OPENLIST_ADMIN_USER'],'password':cfg['OPENLIST_ADMIN_PASSWORD']})['data']['token']
for kind in ['user','storage']:
 r=json.loads(op.open(urllib.request.Request(base+'/api/admin/'+kind+'/list',headers={'Authorization':token})).read())
 print(kind,[{k:x.get(k) for k in (['username','permission','disabled','base_path'] if kind=='user' else ['id','mount_path','driver','status','disabled'])} for x in r.get('data',{}).get('content',[])])
jar=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(jar))
f='http://100.72.169.40:3023';h={'Origin':f,'Referer':f+'/','X-Requested-With':'XmlHttpRequest'}
r=post(f+'/api/session',{'type':'webdav','url':base+'/dav','username':cfg['OPENLIST_ADMIN_USER'],'password':cfg['OPENLIST_ADMIN_PASSWORD']},h);print('FILESTASH_LOGIN',r.get('status'))

from urllib.parse import quote
from uuid import uuid4
run='filestash-delete-check-'+uuid4().hex[:10]
def api(action,path,method='GET',body=None):
 req=urllib.request.Request(f+'/api/files/'+action+'?path='+quote(path,safe=''),data=body,headers=h,method=method)
 return json.loads(op.open(req).read())
for mount in ['/exchange','/SurrealFS/openlist']:
 folder=mount+'/'+run+'/'
 print('MKDIR',mount,api('mkdir',folder,'POST',b'').get('status'))
 file=folder+'disposable.txt'
 print('CREATE',mount,api('touch',file,'POST',b'').get('status'))
 before=api('ls',folder)
 print('BEFORE',mount,[x['name'] for x in before.get('results',[])], 'PERMISSIONS',before.get('permissions'))
 print('DELETE_FILE',mount,api('rm',file,'POST',b'').get('status'))
 after=api('ls',folder)
 assert 'disposable.txt' not in [x['name'] for x in after.get('results',[])];print('FILE_ABSENT',mount,True)
 print('CREATE_NESTED',mount,api('touch',folder+'nested.txt','POST',b'').get('status'))
 print('DELETE_FOLDER_WITH_CONTENT',mount,api('rm',folder,'POST',b'').get('status'))
 final=api('ls',mount+'/')
 assert run not in [x['name'].rstrip('/') for x in final.get('results',[])];print('FOLDER_ABSENT',mount,True)
print('RUN',run)
