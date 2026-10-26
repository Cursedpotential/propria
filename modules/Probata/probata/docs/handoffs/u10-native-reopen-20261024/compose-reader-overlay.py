"""Overlay only U10's reserved list function on the exact U01 decision-helper dependency."""
import json,pathlib
base=pathlib.Path('/home/kasm-user/wb-u10-native-edit-20261024')
relative='postgres/ai_content_review_store.go'
peer=base/'dependency/modules/Probata/probata/modules/engine'/relative
local=base/'engine'/relative
start='// ListAICandidates reads retained-source proposal rows'
end='// DecideAICandidate applies an attributed'
def section(text):
    assert text.count(start)==1 and text.count(end)==1
    return text.index(start),text.index(end)
p=peer.read_text(); s=local.read_text()
a,b=section(p); c,d=section(s)
combined=p[:a]+s[c:d]+p[b:]
out=base/'combined-reader'
out.mkdir(exist_ok=True)
target=out/'ai_content_review_store.go'
target.write_text(combined)
overlay=json.loads((base/'overlay.json').read_text())
overlay['Replace'][str(local)]=str(target)
(base/'reader-overlay.json').write_text(json.dumps(overlay,indent=2)+'\n')
print('Composed U01 dependency plus only the U10 ListAICandidates section.')
