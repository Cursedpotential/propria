import sys,json
from pathlib import Path
sys.path.insert(0,'/home/kasm-user/wb-u03-archive-verified-20261021')
from server.analysis.portable_master.files import load_context
p=Path('/home/kasm-user/wb-u03-archive-verified-20261021/demonstration/store/masters/e3728ed494d054c9a3a8eacdbd0863fc/1')
print(json.dumps(load_context(p),ensure_ascii=False,indent=2))
