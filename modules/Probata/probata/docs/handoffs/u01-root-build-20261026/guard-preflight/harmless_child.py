import os,pathlib,signal,subprocess,sys,json
mode=sys.argv[1]; receipt=pathlib.Path(sys.argv[2])
if mode=='normal':
 receipt.write_text(json.dumps({'pid':os.getpid(),'pgid':os.getpgrp(),'sid':os.getsid(0)}));sys.exit(0)
desc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])
def stop(sig,frame):
 code=desc.wait(timeout=4)
 receipt.with_suffix('.reaped.json').write_text(json.dumps({'descendant_pid':desc.pid,'exit':code}))
 sys.exit(0)
signal.signal(signal.SIGTERM,stop)
receipt.write_text(json.dumps({'pid':os.getpid(),'pgid':os.getpgrp(),'sid':os.getsid(0),'descendant_pid':desc.pid,'descendant_pgid':os.getpgid(desc.pid),'descendant_sid':os.getsid(desc.pid)}))
signal.pause()
