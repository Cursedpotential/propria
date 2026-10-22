import sys,json
from pathlib import Path
sys.path.insert(0,'/home/kasm-user/wb-u03-profiles-final-20261021')
from server.analysis.portable_master.files import load_context
from server.analysis.portable_master.native import source_value
loaded=load_context(Path("/home/kasm-user/wb-u03-profiles-final-20261021/.local/u03-profiles/071133cf316f4e42be95d941dd196d11/test_crossformat_union_factors_overlap_and_preserves_repeated_positions/masters/fc001200020a5510847023261ba1cb8d/2"))
units={u['id']:u for u in loaded['units']}
expected=[{'ref':ref,'unit_id':u['id'],'value':source_value(u,ref,units)} for u in loaded['units'] for ref in u['source_refs']]
print(json.dumps({'loaded':loaded,'expected':expected},ensure_ascii=False,indent=2))
