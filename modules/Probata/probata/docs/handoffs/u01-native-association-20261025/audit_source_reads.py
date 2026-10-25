"""Record repository files actually opened/imported by the focused pytest run without replacing tested code."""
import sys,os,json,runpy,importlib.util
from pathlib import Path
root=Path('/home/kasm-user/wb-u01-collections-20261024')
opened=set()
def observe(event,args):
 if event=='open' and args and isinstance(args[0],str):
  path=Path(args[0]).absolute()
  if path.is_relative_to(root) and '/modules/' in str(path):opened.add(str(path))
sys.addaudithook(observe)
try:
 sys.argv=['pytest',*sys.argv[1:]]
 runpy.run_module('pytest',run_name='__main__')
finally:
 for module in tuple(sys.modules.values()):
  name=getattr(module,'__file__',None)
  if name and Path(name).is_relative_to(root):opened.add(name)
 source=set()
 for name in opened:
  path=Path(name)
  if path.suffix=='.pyc':
   try:path=Path(importlib.util.source_from_cache(name))
   except ValueError:continue
  relative=path.relative_to(root).as_posix()
  if '/tests/_reports/' in relative or '/.pytest_cache/' in relative:continue
  if path.is_file():source.add(relative)
 (root/'native-association-opened-inputs.json').write_text(json.dumps(sorted(source),indent=2))
 runpy.run_path('/tmp/u01-native-association-deps.py')['capture'](str(root/'native-association-pytest-dependencies.json'))
