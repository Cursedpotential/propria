from pathlib import Path
import subprocess,json
b=Path('.local/u01-native-activities-20261026');p='modules/Probata/probata/modules/engine/profferworker/worker.go'
(b/'baseline-worker.go').write_bytes(subprocess.check_output(['git','show','HEAD:'+p]));(b/'empty-test.go').write_text('package profferworker\n')
root='/home/kasm-user/wb-u01-collections-20261024/'
(b/'baseline-overlay.json').write_text(json.dumps({'Replace':{root+p:'/tmp/u01-baseline-worker.go',root+'modules/Probata/probata/modules/engine/profferworker/native_extraction_test.go':'/tmp/u01-empty-test.go'}}))
