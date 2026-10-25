import json,pathlib,subprocess,time,sys
DEV='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857';PG='u01-pg-collections-20261024';ROOT='/home/kasm-user/wb-u01-collections-20261024';MODULE=ROOT+'/modules/Probata/probata';ENGINE=MODULE+'/modules/engine'
def run(*args):subprocess.run(args,check=True)
run('docker','cp','/tmp/u01-native-association-source.tar',DEV+':/tmp/u01-native-association-source.tar');run('docker','exec',DEV,'tar','-xf','/tmp/u01-native-association-source.tar','-C',ROOT)
run('python3','/tmp/u01-native-association-python-tests.py')
venv=ROOT+'/native-review-venv'
exists=subprocess.run(['docker','exec',DEV,'test','-x',venv+'/bin/python']).returncode==0
if not exists:
 run('docker','exec',DEV,'uv','venv',venv)
 run('docker','exec',DEV,'uv','pip','install','--python',venv+'/bin/python','jsonschema==4.26.0')
python=venv+'/bin/python'
run('docker','exec',DEV,'uv','pip','install','--python',python,'pydantic==2.13.4','rich','requests','pyyaml','sqlalchemy')

net=json.loads(subprocess.check_output(['docker','inspect',DEV]))[0]['HostConfig']['NetworkMode'];ip=json.loads(subprocess.check_output(['docker','inspect',PG]))[0]['NetworkSettings']['Networks'][net]['IPAddress']
db='u01_native_'+str(time.time_ns());run('docker','exec',PG,'createdb','-U','postgres',db)
docdb='u01_collection_'+str(time.time_ns());run('docker','exec',PG,'createdb','-U','postgres',docdb)
args=['docker','exec','-w',ENGINE,'-e','GOFLAGS=-mod=vendor','-e','GOMAXPROCS=2','-e','U01_NATIVE_TEST_DSN=postgres://postgres@'+ip+':5432/'+db+'?sslmode=disable','-e','U01_COLLECTION_TEST_DSN=postgres://postgres@'+ip+':5432/'+docdb+'?sslmode=disable','-e','U01_COLLECTION_TEST_ROOT='+ROOT+'/result-fixtures','-e','U01_NATIVE_REPO='+ROOT,'-e','U01_NATIVE_PYTHON='+python,'-e','U01_NATIVE_TEST_ROOT='+ROOT+'/native-fixtures',DEV,'go','test','-race','-p','2','-v','./nativereview','./collectionreview','./postgres','./runtimeapi','./temporal/cmd/starter','-run','Test(NativeReviewIsolated|ContextCollection|ContextDocumentUnit|Collection)','-count=1']
log=pathlib.Path('/tmp/u01-native-association-go-'+db+'.log')
with log.open('wb') as out:result=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT)
print(log.read_text()[-12000:]);print('log='+str(log));sys.exit(result.returncode)
