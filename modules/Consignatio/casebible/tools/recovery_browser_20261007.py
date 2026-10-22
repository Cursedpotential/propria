"""Build a filterable SQLite recovery database and a portable human-readable browser.

Inputs: the dated complete recovery-status register and its source damage register.
Outputs: SQLite files/candidates/history tables, missing/found/restored views, HTML and usage guide.
Effects: creates report-only artifacts in the existing wiki; no original or quarantine file changes.
Choose for browsing the remaining 8,472 locations and their linked candidate copies.
Byline: Codex / GPT-6 / 2026-10-07.
"""
import asyncio, collections, json, re, sqlite3
from pathlib import Path, PurePosixPath
from datetime import timedelta
from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.worker import Worker
import damaged_file_report_20261007 as report

OUT=report.ROOT/'recovery-browser-20261007-run02'

def normalized(value):
    """Normalize path separators for filtering; text in/out, no effects; preserve raw paths separately."""
    return re.sub(r'/+','/',str(value or '').replace('\\','/'))

def filetype(ext):
    """Classify filename extension for browsing; extension in/category out, no effects; not format validation."""
    groups={'image':'.jpg .jpeg .png .heic .heif .gif .webp .bmp .tif .tiff .dng', 'video':'.mp4 .mov .m4v .avi .mkv .3gp', 'audio':'.mp3 .wav .m4a .aac .amr .ogg .flac', 'archive':'.zip .7z .rar .tar .gz', 'document':'.pdf .doc .docx .odt .rtf .txt .md .html .htm', 'data/metadata':'.json .jsonl .ndjson .xml .csv .tsv .ini .yaml .yml .db .sqlite'}
    return next((g for g,types in groups.items() if ext and ext in types.split()),'other' if ext else 'no extension')

@activity.defn
async def build():
    """Create, validate and publish a SQLite database and filterable HTML snapshot.

    Inputs: fixed recovery status JSONL and source register. Outputs: row counts and publication hashes.
    Effects: writes dated derived artifacts and adds an existing wiki index link.
    Choose to inspect remaining damage with SQL or ordinary browser controls.
    Byline: Codex / GPT-6 / 2026-10-07.
    """
    OUT.mkdir(exist_ok=False)
    source=report.ROOT/'recovery-progress-20261007-run01/all-file-statuses.jsonl'
    originals={report.identity(r):r for r in map(json.loads,(report.ROOT/'damage-report-20261007-run01/damaged-files.jsonl').open())}
    db=sqlite3.connect(OUT/'recovery.sqlite');db.execute('PRAGMA foreign_keys=ON')
    db.executescript('''
    CREATE TABLE files(file_id INTEGER PRIMARY KEY, source TEXT NOT NULL, relative_path TEXT NOT NULL, directory TEXT NOT NULL, filename TEXT NOT NULL, extension TEXT NOT NULL, file_type TEXT NOT NULL, size_bytes INTEGER NOT NULL, source_location TEXT, quarantine_location TEXT, status TEXT NOT NULL CHECK(status IN ('STILL_SEARCHING','REPLACEMENT_FOUND','MULTIPLE_GOOD_ALTERNATIVES','RESTORED_VERIFIED')), source_id TEXT, recorded_b2_key TEXT, original_observation_at TEXT, damaged_hash_kind TEXT, damaged_hash TEXT, match_basis TEXT, repair_evidence_json TEXT, snapshot_at TEXT, UNIQUE(source,relative_path,size_bytes));
    CREATE TABLE candidates(candidate_row_id INTEGER PRIMARY KEY, file_id INTEGER NOT NULL REFERENCES files(file_id), candidate_id TEXT NOT NULL, provider TEXT, bucket TEXT, object_key TEXT, object_version_id TEXT, size_bytes INTEGER, sha256 TEXT, sha1 TEXT, md5 TEXT, format_status TEXT, match_basis TEXT, UNIQUE(file_id,candidate_id));
    CREATE TABLE status_history(event_id INTEGER PRIMARY KEY, file_id INTEGER REFERENCES files(file_id), old_status TEXT, new_status TEXT, changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, note TEXT);
    CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE INDEX files_status ON files(status); CREATE INDEX files_directory ON files(directory); CREATE INDEX files_extension ON files(extension); CREATE INDEX files_type ON files(file_type); CREATE INDEX files_source ON files(source); CREATE INDEX candidates_file ON candidates(file_id); CREATE INDEX candidates_hash ON candidates(sha256);
    CREATE VIEW missing AS SELECT * FROM files WHERE status='STILL_SEARCHING';
    CREATE VIEW candidate_files AS SELECT f.*, (SELECT count(*) FROM candidates c WHERE c.file_id=f.file_id) AS candidate_count FROM files f WHERE status IN ('REPLACEMENT_FOUND','MULTIPLE_GOOD_ALTERNATIVES');
    CREATE VIEW restored AS SELECT * FROM files WHERE status='RESTORED_VERIFIED';
    CREATE VIEW counts_by_status AS SELECT status,count(*) AS files,sum(size_bytes) AS bytes FROM files GROUP BY status;
    CREATE VIEW missing_by_directory AS SELECT source,directory,count(*) AS files,sum(size_bytes) AS bytes FROM missing GROUP BY source,directory;
    CREATE VIEW missing_by_type AS SELECT file_type,extension,count(*) AS files,sum(size_bytes) AS bytes FROM missing GROUP BY file_type,extension;
    ''')
    browser=[]
    for n,r in enumerate(map(json.loads,source.open()),1):
        o=originals[report.identity(r)];p=PurePosixPath(normalized(r['path']));ext=p.suffix.lower();q=normalized(r.get('quarantined_to'))
        location=q.replace('/_quarantine_zero_filled/','/') if '/_quarantine_zero_filled/' in q else r['source']+':'+r['path']
        row=(n,r['source'],r['path'],str(p.parent),p.name,ext,filetype(ext),r['size'],location,r.get('quarantined_to'),r['status'],o.get('source_id'),o.get('b2_key'),o.get('source_observation_recorded_at'),o.get('native_hash_kind'),o.get('native_hash'),r.get('match_basis'),json.dumps(r.get('completed_repair_evidence'),ensure_ascii=False),r['as_of_utc'])
        db.execute('INSERT INTO files VALUES('+','.join('?'*len(row))+')',row)
        db.execute('INSERT INTO status_history(file_id,new_status,note) VALUES(?,?,?)',(n,r['status'],'Imported dated recovery snapshot'))
        for c in r.get('replacement_locations',[]):
            db.execute('INSERT OR IGNORE INTO candidates(file_id,candidate_id,provider,bucket,object_key,object_version_id,size_bytes,sha256,sha1,md5,format_status,match_basis) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(n,c['candidate_id'],c.get('provider'),c.get('bucket'),c.get('key'),c.get('object_version_id'),c.get('size'),c.get('sha256'),c.get('sha1'),c.get('md5'),c.get('format_status'),r.get('match_basis')))
        browser.append({'id':n,'source':r['source'],'directory':str(p.parent),'filename':p.name,'extension':ext,'type':filetype(ext),'bytes':r['size'],'path':r['path'],'quarantine':r.get('quarantined_to'),'status':r['status'],'candidates':r.get('replacement_locations',[])})
    counts=dict(db.execute('SELECT status,count(*) FROM files GROUP BY status'))
    assert counts=={'STILL_SEARCHING':8472,'REPLACEMENT_FOUND':11428,'MULTIPLE_GOOD_ALTERNATIVES':26,'RESTORED_VERIFIED':91}
    db.executescript('''
    CREATE TRIGGER record_status_change AFTER UPDATE OF status ON files WHEN OLD.status<>NEW.status BEGIN INSERT INTO status_history(file_id,old_status,new_status,note) VALUES(NEW.file_id,OLD.status,NEW.status,'Status updated; original row and candidates retained'); END;
    CREATE TRIGGER candidate_added AFTER INSERT ON candidates WHEN (SELECT status FROM files WHERE file_id=NEW.file_id)<>'RESTORED_VERIFIED' BEGIN UPDATE files SET status=CASE WHEN (SELECT count(DISTINCT sha256) FROM candidates WHERE file_id=NEW.file_id AND sha256 IS NOT NULL)>1 THEN 'MULTIPLE_GOOD_ALTERNATIVES' ELSE 'REPLACEMENT_FOUND' END WHERE file_id=NEW.file_id; END;
    ''')
    meta={'byline':report.BYLINE,'snapshot_at':browser[0] and row[-1],'counts':counts,'candidate_rows':db.execute('SELECT count(*) FROM candidates').fetchone()[0],'source_status_register_sha256':report.digest(source.read_bytes()),'file_type_basis':'extension-derived browsing category; not detected MIME or integrity proof','snapshot_note':'SQLite is editable locally. HTML is a separate static snapshot and does not write back to SQLite. Neither automatically updates the canonical PostgreSQL catalog.'}
    for k,v in meta.items():db.execute('INSERT INTO metadata VALUES(?,?)',(k,json.dumps(v)))
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok';assert not db.execute('PRAGMA foreign_key_check').fetchall()
    # Meaningful transaction test: a newly recorded candidate removes a missing row from its view, while rollback preserves this snapshot.
    db.commit();db.execute('SAVEPOINT test_change');fid=db.execute('SELECT file_id FROM missing LIMIT 1').fetchone()[0]
    db.execute("INSERT INTO candidates(file_id,candidate_id,sha256) VALUES(?, 'test-only', 'test-only')",(fid,))
    assert db.execute('SELECT count(*) FROM missing WHERE file_id=?',(fid,)).fetchone()[0]==0
    assert db.execute('SELECT count(*) FROM status_history WHERE file_id=? AND old_status IS NOT NULL',(fid,)).fetchone()[0]==1
    db.execute('ROLLBACK TO test_change');db.execute('RELEASE test_change');assert db.execute('SELECT count(*) FROM missing').fetchone()[0]==8472
    db.commit();db.close()
    html=r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Case Bible recovery browser</title><style>
    :root{--ivory:#FAF9F5;--clay:#D97757;--oat:#E3DACC;--olive:#788C5D;--rust:#B04A3F}body{font:15px system-ui;background:var(--ivory);color:#141413;margin:24px}h1{font:32px Georgia}header,p{max-width:1100px}.controls{display:flex;gap:10px;flex-wrap:wrap;position:sticky;top:0;background:var(--ivory);padding:12px 0}input,select,button{font:inherit;padding:9px;border:1px solid #D1CFC5;border-radius:6px}input{min-width:230px}button{cursor:pointer;background:white}table{border-collapse:collapse;width:100%;background:white}th,td{text-align:left;padding:9px;border-bottom:1px solid #E6E3DA;vertical-align:top}th{background:var(--oat);cursor:pointer}td{overflow-wrap:anywhere}tr:hover{background:#F0EEE6}.path{font:12px ui-monospace;max-width:580px}#detail{white-space:pre-wrap;background:white;padding:18px;max-height:420px;overflow:auto;border:1px solid #D1CFC5}summary{cursor:pointer}#count{font-weight:700;margin:12px 0}.pager{display:flex;gap:12px;margin:12px 0}</style>
    <h1>Case Bible recovery browser</h1><p><strong>Default view: only the 8,472 still-searching locations.</strong> Switch to candidates or restored files below. File types are based on extensions. This is a dated snapshot; it does not imply permanent loss. Byline: Codex / GPT-6 / 2026-10-07.</p><p id="date"></p>
    <div class="controls"><select id="status"><option value="STILL_SEARCHING">Still missing / searching</option><option value="CANDIDATES">Candidates found</option><option value="RESTORED_VERIFIED">Restored and verified</option><option value="ALL">All statuses</option></select><input id="search" placeholder="Search any path or filename"><input id="folder" placeholder="Directory contains…"><select id="source"><option value="">All sources</option></select><select id="type"><option value="">All file types</option></select><select id="ext"><option value="">All extensions</option></select><input id="min" type="number" min="0" placeholder="Minimum bytes"><input id="max" type="number" min="0" placeholder="Maximum bytes"><button id="reset">Reset</button><button id="export">Download filtered CSV</button><button id="copy">Copy filter summary</button></div>
    <div id="count"></div><div class="pager"><button id="prev">Previous</button><span id="page"></span><button id="next">Next</button></div><table><thead><tr><th data-sort="filename">Filename ↕</th><th data-sort="directory">Directory ↕</th><th data-sort="source">Source ↕</th><th data-sort="type">Type ↕</th><th data-sort="bytes">Bytes ↕</th><th>Status / candidates</th></tr></thead><tbody id="rows"></tbody></table><details><summary>Selected file: original, quarantine and candidate locations</summary><pre id="detail">Click a row to inspect its locations.</pre></details>
    <script id="data" type="application/json">__DATA__</script><script>
    const data=JSON.parse(document.getElementById('data').textContent),$=id=>document.getElementById(id);let page=0,sort='directory',ascending=true,filtered=[];const limit=100;
    for(const [id,key] of [['source','source'],['type','type'],['ext','extension']])for(const value of [...new Set(data.map(r=>r[key]))].sort()){const o=document.createElement('option');o.value=value;o.textContent=value||'(no extension)';$(id).append(o)}
    $('date').textContent='Snapshot: __DATE__. SQLite database: recovery.sqlite. HTML filters do not modify the database.';
    function render(){const s=$('status').value,q=$('search').value.toLowerCase(),dir=$('folder').value.toLowerCase();filtered=data.filter(r=>(s==='ALL'||(s==='CANDIDATES'?['REPLACEMENT_FOUND','MULTIPLE_GOOD_ALTERNATIVES'].includes(r.status):r.status===s))&&(!q||[r.path,r.source,r.quarantine,...r.candidates.map(c=>c.key)].join(' ').toLowerCase().includes(q))&&r.directory.toLowerCase().includes(dir)&&(!$('source').value||r.source===$('source').value)&&(!$('type').value||r.type===$('type').value)&&(!$('ext').value||r.extension===$('ext').value)&&(!$('min').value||r.bytes>=Number($('min').value))&&(!$('max').value||r.bytes<=Number($('max').value)));filtered.sort((a,b)=>(typeof a[sort]==='number'?a[sort]-b[sort]:String(a[sort]).localeCompare(String(b[sort])))*(ascending?1:-1));page=Math.min(page,Math.max(0,Math.ceil(filtered.length/limit)-1));$('count').textContent=filtered.length.toLocaleString()+' matching locations · '+filtered.reduce((n,r)=>n+r.bytes,0).toLocaleString()+' bytes';$('page').textContent='Page '+(page+1)+' of '+Math.max(1,Math.ceil(filtered.length/limit));$('prev').disabled=page===0;$('next').disabled=(page+1)*limit>=filtered.length;const body=$('rows');body.replaceChildren();for(const r of filtered.slice(page*limit,(page+1)*limit)){const tr=document.createElement('tr');for(const value of [r.filename,r.directory,r.source,r.type,r.bytes.toLocaleString(),r.status+' · '+r.candidates.length+' candidates']){const td=document.createElement('td');td.textContent=value;td.className='path';tr.append(td)}tr.onclick=()=>{$('detail').textContent=JSON.stringify(r,null,2);$('detail').parentElement.open=true};body.append(tr)}}
    for(const id of ['status','search','folder','source','type','ext','min','max'])$(id).addEventListener('input',()=>{page=0;render()});$('prev').onclick=()=>{page--;render()};$('next').onclick=()=>{page++;render()};for(const th of document.querySelectorAll('[data-sort]'))th.onclick=()=>{ascending=sort===th.dataset.sort?!ascending:true;sort=th.dataset.sort;render()};$('reset').onclick=()=>{for(const id of ['search','folder','source','type','ext','min','max'])$(id).value='';$('status').value='STILL_SEARCHING';page=0;render()};$('copy').onclick=async()=>{const text=JSON.stringify({matching:filtered.length,filters:Object.fromEntries(['status','search','folder','source','type','ext','min','max'].map(id=>[id,$(id).value]))},null,2);try{await navigator.clipboard.writeText(text);$('copy').textContent='Copied'}catch{$('detail').textContent=text;$('detail').parentElement.open=true}};$('export').onclick=()=>{const keys=['id','source','directory','filename','extension','type','bytes','path','quarantine','status'];const esc=v=>'"'+String(v??'').replaceAll('"','""')+'"';const csv=[keys.join(','),...filtered.map(r=>keys.map(k=>esc(r[k])).join(','))].join('\r\n');const u=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=u;a.download='filtered-recovery-files.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};render();
    </script></html>'''
    (OUT/'recovery-browser.html').write_text(html.replace('__DATA__',json.dumps(browser,ensure_ascii=False).replace('<','\\u003c')).replace('__DATE__',meta['snapshot_at']),encoding='utf-8')
    guide='''# Recovery database usage

Byline: Codex / GPT-6 / 2026-10-07.

Open recovery-browser.html for a portable searchable table: default is only 8,472 still-searching files. Filter directory/source/type/extension/size; click column headings to sort, click a row for source/quarantine/candidate locations, download filtered CSV or copy the filter summary.

Open recovery.sqlite in a SQLite database browser. The `missing` view contains only the 8,472 still-searching rows. `candidates` is a physical table of linked healthy copies. `candidate_files` shows the 11,454 locations with found replacements or competing alternatives. `restored` contains 91 verified repairs. `files` retains all 20,017 original locations so history and candidate links survive status changes. `missing_by_directory`, `missing_by_type`, and `counts_by_status` provide summaries.

```sql
SELECT * FROM missing WHERE extension = '.jpg' ORDER BY directory,filename;
SELECT * FROM missing WHERE directory LIKE '%Takeout%' ORDER BY source,directory;
SELECT f.filename,f.directory,c.provider,c.bucket,c.object_key,c.sha256
FROM candidate_files f JOIN candidates c USING(file_id);
SELECT * FROM counts_by_status;
```

New candidate inserts automatically move the linked file out of `missing` and into the found/alternative status; distinct candidate hashes produce the multiple-alternatives status. A completed restoration can be marked by updating `files.status` to `RESTORED_VERIFIED` and storing its actual readback evidence in `repair_evidence_json`. The status-change trigger records history. Never mark a copy restored merely because a candidate exists. No rows need deletion or physical movement between tables.

The SQLite file is an editable dated export, not another canonical catalog. Editing it does not change PostgreSQL or source files. The HTML is a separate snapshot and does not write into SQLite. Types are extension-derived; source paths and raw quarantine locations are retained. `source_location` is reconstructed by removing the recorded quarantine path component where available; otherwise it retains source plus relative path. Hashes on `files` describe damaged bytes, not original identity. Healthy hashes belong to `candidates`.
'''
    (OUT/'usage.md').write_text(guide)
    (OUT/'summary.json').write_text(json.dumps(meta,indent=2))
    receipt=[]
    for p in sorted(OUT.iterdir()):
        rel='assets/recovery-browser-20261007-v2/'+p.name;target=report.REMOTE+'/'+rel
        report.remote('copyto',str(p),target,'--immutable');assert report.digest(report.remote('cat',target))==report.digest(p.read_bytes())
        receipt.append({'path':rel,'sha256':report.digest(p.read_bytes()),'bytes':p.stat().st_size})
    (OUT/'publication-readback.json').write_text(json.dumps({'byline':report.BYLINE,'files':receipt,'summary':meta},indent=2))
    return meta

@workflow.defn
class BrowserWorkflow:
    """Track filterable recovery export; no inputs, verified artifact metadata out, report-only effects."""
    @workflow.run
    async def run(self):
        """Build and publish the SQLite/HTML snapshot; receipt out; no source mutation."""
        return await workflow.execute_activity(build,start_to_close_timeout=timedelta(minutes=20))

async def main():
    """Run the finite server export workflow; no input, metadata out, temporary worker only."""
    c=await Client.connect('100.91.190.107:7233')
    async with Worker(c,task_queue='recovery-browser-20261007-run02',workflows=[BrowserWorkflow],activities=[build]):
        print(json.dumps(await c.execute_workflow(BrowserWorkflow.run,id='recovery-browser-20261007-run02',task_queue='recovery-browser-20261007-run02')))

if __name__=='__main__':asyncio.run(main())
