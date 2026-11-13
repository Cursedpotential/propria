# Watch propria/index chunk_hnsw until compaction ends, then time a KNN query. Claude Code · Opus 5.5 · 2026-11-13.
import json,base64,urllib.request,time
pw=json.load(open("/root/.secrets/surreal-cutover-users.json"))["propria_admin"]
A="Basic "+base64.b64encode(("propria_admin:"+pw).encode()).decode()
def q(s):
    r=urllib.request.Request("http://100.91.190.107:8471/sql",data=s.encode(),method="POST",headers={"Authorization":A,"Accept":"application/json","surreal-ns":"propria","surreal-db":"index"})
    return json.load(urllib.request.urlopen(r,timeout=900))
for i in range(240):
    b=q("INFO FOR INDEX chunk_hnsw ON chunk;")[0]["result"].get("building",{})
    print(time.strftime("%H:%M:%S"),json.dumps(b),flush=True)
    if not b.get("compacting") and not b.get("active"): break
    time.sleep(60)
for i in range(3):
    t=time.time(); r=q("LET $v=(SELECT VALUE embedding FROM chunk LIMIT 1 START %d)[0]; SELECT id FROM chunk WHERE embedding <|10,64|> $v;" % (i*5000+7)); print("knn",r[1]["status"],len(r[1]["result"]),"secs",round(time.time()-t,2),flush=True)
print("WATCHDONE",flush=True)
