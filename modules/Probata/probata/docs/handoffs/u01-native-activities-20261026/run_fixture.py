import json,pathlib,subprocess,time,sys
DEV='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857';PG='u01-pg-collections-20261024';ROOT='/home/kasm-user/wb-u01-collections-20261024';MODULE=ROOT+'/modules/Probata/probata';ENGINE=MODULE+'/modules/engine'
def run(*args):subprocess.run(args,check=True)
run('docker','cp','/tmp/u01-native-activities-source.tar',DEV+':/tmp/u01-native-activities-source.tar');run('docker','exec',DEV,'tar','-xf','/tmp/u01-native-activities-source.tar','-C',ROOT)
run('python3','/tmp/u01-native-activities-python-tests.py')
venv=ROOT+'/native-review-venv'
python=venv+'/bin/python'
net=json.loads(subprocess.check_output(['docker','inspect',DEV]))[0]['HostConfig']['NetworkMode'];ip=json.loads(subprocess.check_output(['docker','inspect',PG]))[0]['NetworkSettings']['Networks'][net]['IPAddress']
db='u01_native_'+str(time.time_ns());run('docker','exec',PG,'createdb','-U','postgres',db)
docdb='u01_collection_'+str(time.time_ns());run('docker','exec',PG,'createdb','-U','postgres',docdb)
args=['docker','exec','-w',ENGINE,'-e','GOFLAGS=-mod=vendor','-e','GOMAXPROCS=2','-e','U01_NATIVE_TEST_DSN=postgres://postgres@'+ip+':5432/'+db+'?sslmode=disable','-e','U01_COLLECTION_TEST_DSN=postgres://postgres@'+ip+':5432/'+docdb+'?sslmode=disable','-e','U01_COLLECTION_TEST_ROOT='+ROOT+'/result-fixtures','-e','U01_NATIVE_REPO='+ROOT,'-e','U01_NATIVE_PYTHON='+python,'-e','U01_NATIVE_TEST_ROOT='+ROOT+'/native-fixtures','-e','GOTOOLCHAIN=local',DEV,'/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go','test','-race','-p','2','-v','./nativeextraction','./profferworker','./nativereview','./collectionreview','./postgres','./runtimeapi','./temporal/cmd/starter','-run','Test(Native|RegisterAll|PortableTransport|ContextCollection|ContextDocumentUnit|Collection)','-count=1']
log=pathlib.Path('/tmp/u01-native-activities-go-'+db+'.log')
with log.open('wb') as out:result=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT)
print(log.read_text()[-12000:]);print('log='+str(log));sys.exit(result.returncode)
