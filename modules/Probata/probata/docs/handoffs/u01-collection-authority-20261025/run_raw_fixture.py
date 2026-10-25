"""Run focused U01 tests in devbox against only the retained synthetic PostgreSQL fixture."""
import json
import pathlib
import subprocess
import sys
import time

DEV='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857'
PG='u01-pg-collections-20261024'
ROOT='/home/kasm-user/wb-u01-collections-20261024'
ENGINE=ROOT+'/modules/Probata/probata/modules/engine'
def call(*args):
    """Run fixed fixture argv and fail on nonzero exit; outputs retained logs, no production access."""
    subprocess.run(args,check=True)

call('docker','cp','/tmp/u01-raw-git-alignment.tar',DEV+':/tmp/u01-raw-git-alignment.tar')
call('docker','exec',DEV,'tar','-xf','/tmp/u01-raw-git-alignment.tar','-C',ROOT)
dev=json.loads(subprocess.check_output(['docker','inspect',DEV]))[0]
network=dev['HostConfig']['NetworkMode']
pg=json.loads(subprocess.check_output(['docker','inspect',PG]))[0]
if network not in pg['NetworkSettings']['Networks']:
    call('docker','network','connect',network,PG)
pg=json.loads(subprocess.check_output(['docker','inspect',PG]))[0]
ip=pg['NetworkSettings']['Networks'][network]['IPAddress']
database='u01_collection_'+str(time.time_ns())
call('docker','exec',PG,'createdb','-U','postgres',database)
dsn='postgres://postgres@'+ip+':5432/'+database+'?sslmode=disable'
files=['collectionreview/contracts.go','collectionreview/result_activity.go','collectionreview/result_activity_test.go','postgres/context_collection_registry.go','postgres/context_collection_registry_integration_test.go','runtimeapi/context_collections.go','runtimeapi/context_collections_test.go']
call('docker','exec','-w',ENGINE,DEV,'gofmt','-w',*files)
log=pathlib.Path('/tmp/u01-collections-go-tests-'+database+'.log')
with log.open('wb') as out:
    result=subprocess.run(['docker','exec','-w',ENGINE,'-e','GOFLAGS=-mod=vendor','-e','GOMAXPROCS=2','-e','U01_COLLECTION_TEST_ROOT='+ROOT+'/result-fixtures','-e','U01_COLLECTION_TEST_DSN='+dsn,DEV,'go','test','-race','-p','2','-v','./collectionreview','./postgres','./runtimeapi','./temporal/cmd/starter','-run','Test(ContextCollection|ContextDocumentUnit|CollectionRevision|CollectionResult)','-count=1'],stdout=out,stderr=subprocess.STDOUT)
print(log.read_text()[-12000:])
sys.exit(result.returncode)

