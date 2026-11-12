"""Pull every page of a Twelve Labs search by token and append it to search_index.csv.
Usage: python3 tl_pull.py <next_page_token_or_search_id> "<query label>"
API key is read from ../.secrets/twelvelabs.env (TWELVELABS_API_KEY).
"""
import json,csv,subprocess,os,sys,glob,re,datetime
_env=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','.secrets','twelvelabs.env')
K=dict(l.strip().split('=',1) for l in open(_env) if '=' in l)['TWELVELABS_API_KEY']
T,Q=sys.argv[1],sys.argv[2]
S=T.rsplit('-',1)[0]
n=max([int(re.search(r'search(\d+)_',f).group(1)) for f in glob.glob('*_search*_p*.json')]+[0])+1
day=datetime.date.today().isoformat()
def get(tok,out):
    return subprocess.run(['curl','-sS','-o',out,'-w','%{http_code}','-H',f'x-api-key: {K}',f'https://api.twelvelabs.io/v1.3/search/{tok}'],capture_output=True,text=True).stdout
files=[];p=1;tok=f'{S}-0'
while tok:
    out=f'{day}_search{n:02d}_p{p}.json'
    c=get(tok,out)
    if c!='200': print('page',p,'HTTP',c); os.path.exists(out) and os.remove(out); break
    files.append(out); tok=json.load(open(out)).get('page_info',{}).get('next_page_token'); p+=1
lk={r['video_id']:r for r in csv.DictReader(open('video_lookup.csv'))}
def ts(s): s=float(s); return f"{int(s//60):02d}:{s%60:05.2f}"
rows=0
with open('search_index.csv','a',newline='') as f:
    w=csv.writer(f)
    for fn in files:
        d=json.load(open(fn))
        for r in d['data']:
            v=lk.get(r['video_id'],{})
            w.writerow([fn,Q,d['search_pool']['index_id'],r['rank'],r['video_id'],v.get('filename','[not found]'),v.get('drive_url',''),round(r['start'],2),round(r['end'],2),ts(r['start']),ts(r['end']),r.get('transcription') or '[no transcription]']); rows+=1
print(f'search{n:02d}: {len(files)} pages, {rows} rows, query={Q!r}')
