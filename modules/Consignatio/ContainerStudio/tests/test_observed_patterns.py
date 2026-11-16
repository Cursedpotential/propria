"""Privacy-safe structural reproductions of VERIFIED Drive observations.

These are SYNTHETIC fixtures: counts and directory structures model observed
index discrepancies; no copied user messages, media, or account names.
"""
from __future__ import annotations
from pathlib import Path
import tempfile
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage


def create_snap_chat(root:Path,linked:int,present:int):
    target=root/'html'/'chat_history';target.mkdir(parents=True)
    names=[f'subpage_fixture_user_{i:03d}.html' for i in range(linked)]
    (root/'html'/'chat_history.html').write_text(''.join(f'<a href="chat_history/{name}">{i}</a>' for i,name in enumerate(names)))
    for name in names[:present]:(target/name).write_text('<div>Fixture</div>')
    return names


def test_snapchat_41_expected_16_present_25_scoped(tmp_path):
    d=tmp_path/'Apr';create_snap_chat(d,41,16)
    r=discover(LocalStorage(d),provider='snapchat')
    issue=next(x for x in r.unresolved if x['code']=='subpages_unresolved_in_scope')
    assert issue['expected_count']==41 and issue['unresolved_count']==25
    # Counts only since the HARD RULE (2026-11-16, S5): subpage names carry usernames and are not stored.
    assert 'references' not in issue
    assert issue['scoped'] is True


def test_snapchat_10_expected_8_present_2_scoped(tmp_path):
    d=tmp_path/'Jun';create_snap_chat(d,10,8)
    r=discover(LocalStorage(d),provider='snapchat')
    issue=next(x for x in r.unresolved if x['code']=='subpages_unresolved_in_scope')
    assert issue['expected_count']==10 and issue['unresolved_count']==2


def _mem_names():
    image=[f'2024-01-01_F{i:04d}-main.jpg' for i in range(653)]
    overlays=[f'2024-01-02_O{i:04d}-overlay.png' for i in range(18)]
    video=[f'2024-01-03_V{i:04d}-main.mp4' for i in range(25)]
    return image+overlays,video


def _mem_index(root:Path,images:list[str],videos:list[str],present:list[str]):
    sub=root/'memories';sub.mkdir(parents=True)
    html=''.join(f'<img src=".//{name}">' for name in images)
    html+=''.join(f'<video src=".//{name}"></video>' for name in videos)
    (sub/'memories.html').write_text('<html>'+html+'</html>')
    for name in present:(sub/name).write_bytes(b'fixture')


def test_memories_696_626_447_subsets_and_scoped_coverage(tmp_path):
    images,video=_mem_names()
    a=images+video
    b=images[:601]+video  # 601 image refs + 25 video refs = 626
    c=images[:425]+video[:22] # 425 + 22 = 447
    assert len(a)==696 and len(b)==626 and len(c)==447
    assert set(b)<set(a) and set(c)<set(a)
    # Physically dispersed: 65 with large index, 614 with alternate index.
    # Remaining 59 unique files in a third location: 673 unique of 696 total.
    _mem_index(tmp_path/'big',images,video,a[:65])
    _mem_index(tmp_path/'alt',images[:601],video,b[:614])
    _mem_index(tmp_path/'small',images[:425],video[:22],c[:7])
    results=[]
    for name,expected in [('big',696),('alt',626),('small',447)]:
        r=discover(LocalStorage(tmp_path/name),provider='snapchat')
        # Memories is part of the one export package now (HARD RULE 2026-11-16, S5); coverage is a finding.
        assert len(r.packages)==1
        p=next(x for x in r.unresolved if x['code']=='memories_index_coverage')
        assert p['expected_count']==expected
        assert p['unresolved_count']==expected-p['present_count']
        results.append(p)
    assert results[0]['present_count']==65
    assert results[1]['present_count']==614
    assert results[2]['present_count']==7
    # Same-named files in different occurrences must not be called byte duplicates.


def test_memories_null_file_is_unreadable_not_deleted(tmp_path):
    d=tmp_path/'null';(d/'memories').mkdir(parents=True)
    (d/'memories'/'memories.html').write_bytes(b'\0'*139784)
    r=discover(LocalStorage(d),provider='snapchat')
    assert any(x['code']=='memories_index_unreadable' for x in r.unresolved)
    assert len(r.containers[0].members)==1
