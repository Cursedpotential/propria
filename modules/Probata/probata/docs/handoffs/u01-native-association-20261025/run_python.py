"""Run focused portable-result tests in the existing VPS devbox, retaining all outputs."""
import pathlib
import subprocess
import sys
DEV='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857'
ROOT='/home/kasm-user/wb-u01-collections-20261024'
MODULE=ROOT+'/modules/Probata/probata'
args=['docker','exec','-w',MODULE,'-e','PYTHONDONTWRITEBYTECODE=1','-e','U01_LEGACY_RESULT_IO=/tmp/u01-native-association-legacy-result-io.py','-e','PYTHONPATH='+MODULE+':'+MODULE+'/tests','-e','U01_RESULT_TEST_ROOT='+ROOT+'/result-fixtures','-e','UV_CACHE_DIR=/home/kasm-user/wb-u01-transport-20261023/uv-cache',DEV,'uv','run','--no-project','--with','pytest','--with','sqlalchemy','--with','pydantic==2.13.4','--with','pyyaml','--with','rich','--with','requests','--with','temporalio==1.34.0','--with','jsonschema==4.26.0','--with','httpx==0.28.1','--with','boto3==1.43.118','python','/tmp/u01-native-association-audit.py','-q','tests/test_native_semantica_result.py','tests/test_native_semantica.py','tests/test_native_review.py','tests/test_semantica_worker_atomicity.py','tests/test_semantica_event_support.py','tests/test_semantica_failure_privacy.py','tests/test_semantica_phase1_worker.py','tests/test_retained_producer_association.py','tests/test_retained_result_io.py']
path=pathlib.Path('/tmp/u01-native-association-python-tests.log')
with path.open('wb') as log:
    result=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT)
print(path.read_text()[-16000:])
sys.exit(result.returncode)
