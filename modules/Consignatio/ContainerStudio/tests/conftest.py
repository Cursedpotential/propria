from __future__ import annotations
import json
import zipfile
from pathlib import Path
import pytest

@pytest.fixture
def phone_files(tmp_path):
    d=tmp_path/'input';d.mkdir()
    stem='+19062044529'
    contents=[f'IMG_{n}.PNG' for n in range(19)]
    with zipfile.ZipFile(d/(stem+'.zip'),'w') as z:
        z.writestr('index.html','<html><h1>Conversation</h1></html>')
        for name in contents:z.writestr('attachments/'+name,name.encode())
    (d/(stem+'.txt')).write_text('Conversation: '+stem+'\n[Attachment(s): '+', '.join(contents)+']',encoding='utf8')
    (d/(stem+'.pdf')).write_bytes(b'%PDF-1.4\n%%EOF\n')
    child=d/(stem+' - Contact');(child/'attachments').mkdir(parents=True)
    (child/'.trash').mkdir(parents=True)
    (child/'.trash'/'index.html').write_text('<html></html>',encoding='utf8')
    for name in contents:(child/'attachments'/name).write_bytes(name.encode())
    (child/'BooBoo.pdf').write_bytes(b'candidate companion')
    (d/'other-legal.pdf').write_bytes(b'unrelated')
    return d

@pytest.fixture
def snapchat_files(tmp_path):
    d=tmp_path/'snap';(d/'json').mkdir(parents=True);(d/'html'/'chat_history').mkdir(parents=True)
    (d/'html'/'snap_history').mkdir(parents=True)
    (d/'memories').mkdir()
    (d/'json'/'account.json').write_text(json.dumps({'Basic Information':{'Username':'account_one','Name':'Person A'}}))
    (d/'json'/'friends.json').write_text(json.dumps({'Friends':[{'Username':'alice','Display Name':'Alice'}]}))
    doc={'alice':[{'From':'alice','Created(microseconds)':1,'Content':'hello','Media IDs':''}],
         'bob':[{'From':'account_one','Created(microseconds)':2,'Content':'hi','IsSender':True}]}
    (d/'json'/'chat_history.json').write_text(json.dumps(doc))
    (d/'json'/'snap_history.json').write_text(json.dumps({'alice':[{'From':'alice','Media Type':'IMAGE'}]}))
    index='<a href="html/chat_history.html">chat</a><a href="html/snap_history.html">snap</a>'
    (d/'index.html').write_text(index)
    (d/'html'/'chat_history.html').write_text('<a href="chat_history/subpage_alice.html">Alice</a><a href="chat_history/subpage_bob.html">Bob</a>')
    (d/'html'/'chat_history'/'subpage_alice.html').write_text('<div>Hi</div>')
    (d/'html'/'snap_history.html').write_text('<a href="snap_history/subpage_alice.html">Alice snaps</a>')
    (d/'html'/'snap_history'/'subpage_alice.html').write_text('<div>IMAGE</div>')
    (d/'memories'/'memories.html').write_text('<img src=".//2024-01-01_A-main.jpg"><video src=".//2024-01-01_B-main.mp4"></video>')
    (d/'memories'/'2024-01-01_A-main.jpg').write_bytes(b'A')
    return d

@pytest.fixture
def facebook_files(tmp_path):
    d=tmp_path/'fb';t=d/'your_facebook_activity'/'messages'/'inbox'/'alice_thread_123'
    t.mkdir(parents=True)
    for i in range(1,10):
        (t/f'message_{i}.json').write_text(json.dumps({'title':'Alice','thread_path':'inbox/alice_thread_123',
           'participants':[{'name':'Alice'},{'name':'Me'}], 'messages':[{'sender_name':'Alice','timestamp_ms':i,'content':'hi'}]}))
    for i in range(1,6):
        (t/f'message_{i}.html').write_text('<html><div>Alice</div></html>')
    for cat in ('photos','videos','audio','gifs','files'):
        (t/cat).mkdir()
        (t/cat/'media.bin').write_bytes(b'dummy')
    lonely=d/'your_facebook_activity'/'messages'/'archived_threads'/'orphan_456'/'gifs'
    lonely.mkdir(parents=True);(lonely/'orphan.gif').write_bytes(b'GIF')
    return d

@pytest.fixture
def takeout_files(tmp_path):
    d=tmp_path/'takeout';d.mkdir()
    with zipfile.ZipFile(d/'takeout-20250101T000000Z-1-001.zip','w') as z:
        z.writestr('archive_browser.html', '<a href="Takeout/Drive/important.txt">Drive</a>')
    with zipfile.ZipFile(d/'takeout-20250101T000000Z-1-002.zip','w') as z:
        z.writestr('Takeout/Drive/important.txt','payload')
    return d
